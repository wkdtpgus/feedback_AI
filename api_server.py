import os
import logging
import json
import asyncio
import re
from typing import Optional, Dict, Any, List, Callable
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from contextlib import asynccontextmanager
from langgraph.graph.state import CompiledStateGraph
from langchain_core.runnables import RunnableConfig

# Import project modules
from src.models.feedback_generator.feedback_graph import scoring_graph, optimization_graph
from src.models.feedback_generator.core_value_recommender import recommend_core_values_for_recipient
from src.utils.mock_db import MockDB

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("feedback_api")

# Initialize global services
mock_db = None

# JSON 안전 문자열 정제 함수
def sanitize_json_string(text: str) -> str:
    """
    JSON으로 직렬화하기 안전하도록 문자열을 정제합니다.
    줄바꿈, 탭, 따옴표 등을 제거하거나 대체합니다.
    """
    if not text:
        return ""
    
    # 줄바꿈 문자를 공백으로 대체
    text = re.sub(r'\r?\n', ' ', text)
    
    # 탭 문자를 공백으로 대체
    text = re.sub(r'\t', ' ', text)
    
    # 연속된 공백을 하나로 압축
    text = re.sub(r'\s+', ' ', text)
    
    # 앞뒤 공백 제거
    text = text.strip()
    
    # 백슬래시 이스케이프 (단, 이미 이스케이프된 것은 제외)
    text = re.sub(r'(?<!\\)\\(?!["\\nrtbf/])', r'\\\\', text)
    
    return text

# Streaming utility function
async def astream_graph_response(
    graph: CompiledStateGraph,
    inputs: Dict[str, Any],
    config: RunnableConfig,
    node_names: List[str] = [],
    callback: Callable[[Dict[str, str]], None] = None,
    stream_final_rewrite_only: bool = False,
    return_final_state: bool = False,
):
    """
    Stream graph execution responses in real-time
    stream_final_rewrite_only: True이면 마지막 rewrite에서만 스트리밍
    return_final_state: True이면 최종 상태도 함께 반환
    """
    final_state = None
    
    if not stream_final_rewrite_only:
        # 일반 스트리밍 모드
        prev_node = ""
        async for chunk_msg, metadata in graph.astream(
            inputs, config, stream_mode="messages"
        ):
            curr_node = metadata["langgraph_node"]

            if not node_names or curr_node in node_names:
                message = {"node": curr_node, "content": chunk_msg.content}

                if hasattr(chunk_msg, "additional_kwargs") and chunk_msg.additional_kwargs:
                    message["additional_kwargs"] = chunk_msg.additional_kwargs
                    logger.info(
                        f"Additional kwargs for node {curr_node}: {chunk_msg.additional_kwargs}"
                    )

                yield message

            prev_node = curr_node
    else:
        # 마지막 리라이트에서만 스트리밍하는 모드
        prev_node = ""
        current_rewrite_count = 0
        current_state = {}
        should_stream_this_rewrite = False
        
        # 전체 그래프 실행하여 최종 상태 캡처
        if return_final_state:
            # 스트리밍과 동시에 최종 상태도 수집
            final_state_task = asyncio.create_task(graph.ainvoke(inputs, config))
        
        async for chunk_msg, metadata in graph.astream(
            inputs, config, stream_mode="messages"
        ):
            curr_node = metadata["langgraph_node"]
            
            # 현재 state 업데이트 (scoring_feedback 노드에서)
            if curr_node == "scoring_feedback" and hasattr(chunk_msg, 'content'):
                try:
                    content = chunk_msg.content.strip()
                    if content.startswith("```json"):
                        content = content[7:]
                    if content.endswith("```"):
                        content = content[:-3]
                    content = content.strip()
                    
                    if content.startswith("{") and content.endswith("}"):
                        import json
                        score_data = json.loads(content)
                        if "final_score" in score_data:
                            current_state.update({
                                "final_score": score_data["final_score"],
                                "iteration": current_rewrite_count
                            })
                            logger.info(f"Updated state: score={score_data['final_score']}, iteration={current_rewrite_count}")
                except:
                    pass

            if not node_names or curr_node in node_names:
                message = {"node": curr_node, "content": chunk_msg.content}

                if hasattr(chunk_msg, "additional_kwargs") and chunk_msg.additional_kwargs:
                    message["additional_kwargs"] = chunk_msg.additional_kwargs

                # rewrite_feedback 노드인 경우
                if curr_node == "rewrite_feedback":
                    if prev_node != "rewrite_feedback":
                        current_rewrite_count += 1
                        
                        # should_continue 로직을 사용하여 이번이 마지막 리라이트인지 판단
                        # 점수 >= 25이거나 iteration >= 2이면 마지막
                        final_score = current_state.get("final_score", 0)
                        
                        # 이전 iteration 결과를 기반으로 판단
                        will_continue_after_this = (final_score < 25 and current_rewrite_count < 2)
                        should_stream_this_rewrite = not will_continue_after_this
                        
                        logger.info(f"Rewrite {current_rewrite_count}: score={final_score}, will_continue={will_continue_after_this}, should_stream={should_stream_this_rewrite}")
                    
                    # 마지막 리라이트인 경우에만 스트리밍
                    if should_stream_this_rewrite:
                        yield message
                elif curr_node != "rewrite_feedback":
                    # rewrite_feedback가 아닌 다른 노드는 그대로 출력
                    yield message

            prev_node = curr_node
            
        # 최종 상태 수집이 요청된 경우
        if return_final_state and final_state_task:
            try:
                final_state = await final_state_task
                logger.info("Final state captured from streaming process")
            except Exception as e:
                logger.error(f"Error capturing final state: {e}")
    
    # 최종 상태가 요청되고 수집된 경우 반환
    if return_final_state and final_state:
        yield {"final_state": final_state}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize services on startup and cleanup on shutdown"""
    global mock_db
    
    # Startup
    try:
        # Initialize MockDB
        mock_db = MockDB()
        logger.info("MockDB initialized successfully")
        logger.info("Feedback scoring and optimization graphs are ready")
        
    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down services...")

# Initialize FastAPI app
app = FastAPI(
    title="Feedback Scoring API",
    description="API for feedback scoring and optimization using LangGraph workflows",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request/Response models
class FeedbackScoreRequest(BaseModel):
    feedback_text: str
    recipient_id: Optional[str] = "kim_joon_hee"
    selected_tasks: Optional[List[str]] = []

class FeedbackScoreResponse(BaseModel):
    final_score: int
    categories: list
    summary: Optional[str] = None
    status: str = "success"

class FeedbackOptimizeRequest(BaseModel):
    feedback_text: str
    recipient_id: Optional[str] = "kim_joon_hee"
    selected_tasks: Optional[List[str]] = []
    selected_strengths: Optional[List[str]] = []
    selected_improvements: Optional[List[str]] = []

class FeedbackOptimizeResponse(BaseModel):
    original_feedback: str
    original_score: int
    optimized_feedback: str
    optimized_score: int
    comparison: list
    iterations: int
    summary: Optional[str] = None  # 개선 항목 (스코어링에서 가져옴)
    status: str = "success"

class CoreValueRecommendRequest(BaseModel):
    feedback_text: str
    recipient_id: Optional[str] = "kim_joon_hee"
    selected_tasks: Optional[List[str]] = []

class CoreValueRecommendResponse(BaseModel):
    strengths: list[str]
    improvements: list[str]
    status: str = "success"

# API Endpoints
@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Feedback Scoring API is running", "status": "healthy"}

@app.post("/api/score-feedback", response_model=FeedbackScoreResponse)
async def score_feedback(request: FeedbackScoreRequest):
    """
    Score feedback using the LangGraph scoring workflow
    """
    try:
        logger.info(f"Received scoring request for recipient: {request.recipient_id}")
        
        # Validate input
        if not request.feedback_text or len(request.feedback_text.strip()) < 10:
            raise HTTPException(
                status_code=400, 
                detail="Feedback text must be at least 10 characters long"
            )
        
        # Get user context for scoring
        logger.info(f"Getting user context for: {request.recipient_id}")
        user_context = mock_db.get_user_context(request.recipient_id)
        
        # 선택된 태스크만 가져오기
        if request.selected_tasks:
            current_tasks = mock_db.get_selected_tasks_only(request.recipient_id, request.selected_tasks)
            logger.info(f"Using selected tasks: {len(current_tasks)} out of {request.selected_tasks}")
        else:
            current_tasks = []
            logger.info(f"No tasks selected, using empty list.")
            
        profile = user_context.get("recipient_profile", {}) if user_context else {}
        logger.info(f"User context loaded. Profile: {bool(profile)}, Tasks: {len(current_tasks)}")
        
        # Prepare initial state for scoring workflow
        initial_state = {
            "original": request.feedback_text.strip(),
            "feedback": request.feedback_text.strip(),
            "profile": profile,
            "current_tasks": current_tasks,
            "iteration": 0,
            "status": "initialized"
        }
        
        # Add core values if available
        if profile.get("use_core_values") and profile.get("core_values"):
            initial_state["core_values"] = profile.get("core_values")
            initial_state["use_core_values"] = True
            logger.info(f"Core values added: {profile.get('core_values')}")
        
        # Execute scoring workflow
        logger.info(f"Starting feedback scoring workflow...")
        response = await scoring_graph.ainvoke(initial_state)
        logger.info(f"Scoring workflow completed. Response keys: {list(response.keys()) if response else 'None'}")
        
        if response and response.get("scores"):
            scores_dict = response.get("scores")
            summary = response.get("improvement_plan", "")
            logger.info(f"Scores extracted: {scores_dict}")
            
            # Convert categories to serializable format
            categories = []
            final_score = scores_dict.get("final_score", 0)
            raw_categories = scores_dict.get("categories", [])
            
            # Process categories if they exist
            for category in raw_categories:
                if isinstance(category, dict):
                    category_total = sum(category.get("scores", []))
                    categories.append({
                        "category": category.get("category", "Unknown"),
                        "scores": category.get("scores", []),
                        "total_score": category_total
                    })
            
            logger.info(f"Scoring completed successfully. Final score: {final_score}")
            
            return FeedbackScoreResponse(
                final_score=final_score,
                categories=categories,
                summary=summary,
                status="success"
            )
        else:
            logger.error(f"Scoring workflow failed. Response: {response}")
            raise HTTPException(
                status_code=500,
                detail="Feedback scoring failed"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in score_feedback: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.post("/api/optimize-feedback", response_model=FeedbackOptimizeResponse)
async def optimize_feedback(request: FeedbackOptimizeRequest):
    """
    Optimize feedback using the LangGraph optimization workflow
    """
    try:
        # Validate input
        if not request.feedback_text or len(request.feedback_text.strip()) < 10:
            raise HTTPException(
                status_code=400,
                detail="Feedback text must be at least 10 characters long"
            )
        
        # First, score the feedback
        scoring_state = {
            "original": request.feedback_text.strip(),
            "feedback": request.feedback_text.strip(),
            "iteration": 0,
            "status": "initialized"
        }
        
        scoring_response = await scoring_graph.ainvoke(scoring_state)
        
        if not scoring_response or not scoring_response.get("scores"):
            raise HTTPException(
                status_code=500,
                detail="Initial feedback scoring failed"
            )
        
        # Get user context for optimization
        user_context = mock_db.get_user_context(request.recipient_id)
        
        # 선택된 태스크만 가져오기
        if request.selected_tasks:
            current_tasks = mock_db.get_selected_tasks_only(request.recipient_id, request.selected_tasks)
        else:
            current_tasks = []
            
        profile = user_context.get("recipient_profile", {}) if user_context else {}
        
        # Prepare optimization state
        optimization_state = {
            "original": request.feedback_text.strip(),
            "scores": scoring_response.get("scores"),
            "best_feedback": request.feedback_text.strip(),
            "best_scores": scoring_response.get("scores"),
            "profile": profile,
            "current_tasks": current_tasks,
            "iteration": 0
        }
        
        # Add core values if available
        if profile.get("use_core_values") and profile.get("core_values"):
            optimization_state["core_values"] = profile.get("core_values")
            optimization_state["use_core_values"] = True
        
        # Then optimize if needed
        logger.info(f"Starting feedback optimization for recipient: {request.recipient_id}")
        optimization_result = await optimization_graph.ainvoke(optimization_state)
        
        if not optimization_result:
            raise HTTPException(
                status_code=500,
                detail="Optimization failed"
            )
        
        # Extract results
        original_scores = scoring_response.get("scores")
        final_scores = optimization_result.get("best_scores", original_scores)
        
        logger.info("Optimization completed successfully")
        
        return FeedbackOptimizeResponse(
            original_feedback=optimization_result.get("original", request.feedback_text.strip()),
            original_score=original_scores.get("final_score", 0) if original_scores else 0,
            optimized_feedback=optimization_result.get("best_feedback", request.feedback_text.strip()),
            optimized_score=final_scores.get("final_score", 0) if final_scores else 0,
            comparison=optimization_result.get("comparison_result", []),
            iterations=optimization_result.get("iteration", 0),
            summary=scoring_response.get("improvement_plan", ""),  # 스코어링에서 받은 개선 계획 전달
            status="success"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in optimize_feedback: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.post("/api/recommend-core-values", response_model=CoreValueRecommendResponse)
async def recommend_core_values(request: CoreValueRecommendRequest):
    """
    Recommend core values based on feedback content using AI analysis
    """
    try:
        # Validate input
        if not request.feedback_text or len(request.feedback_text.strip()) < 10:
            raise HTTPException(
                status_code=400,
                detail="Feedback text must be at least 10 characters long"
            )
        
        # Get user context from mock database
        user_context = mock_db.get_user_context(request.recipient_id)
        
        # 선택된 태스크만 가져오기
        if request.selected_tasks:
            current_tasks = mock_db.get_selected_tasks_only(request.recipient_id, request.selected_tasks)
        else:
            current_tasks = []
        
        logger.info(f"Starting core value recommendation for recipient: {request.recipient_id}")
        
        # Call the AI recommendation function
        recommendation_result = recommend_core_values_for_recipient(
            feedback_text=request.feedback_text.strip(),
            current_tasks=current_tasks
        )
        
        # Extract strengths and improvements from the result
        strengths = recommendation_result.get("positive", [])
        improvements = recommendation_result.get("negative", [])
        
        logger.info(f"Core value recommendation completed. Strengths: {strengths}, Improvements: {improvements}")
        
        return CoreValueRecommendResponse(
            strengths=strengths,
            improvements=improvements,
            status="success"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in recommend_core_values: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.get("/api/user-context/{user_id}")
async def get_user_context(user_id: str):
    """
    Get user context from mock database
    """
    try:
        context = mock_db.get_user_context(user_id)
        if context:
            return {"user_id": user_id, "context": context, "status": "success"}
        else:
            raise HTTPException(
                status_code=404,
                detail=f"User context not found for ID: {user_id}"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in get_user_context: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.get("/api/user-tasks/{user_id}")
async def get_user_tasks_by_project(user_id: str):
    """
    Get user tasks grouped by project from mock database
    """
    try:
        projects = mock_db.get_user_tasks_by_project(user_id)
        if projects:
            return {"user_id": user_id, "projects": projects, "status": "success"}
        else:
            return {"user_id": user_id, "projects": {}, "status": "success"}
    except Exception as e:
        logger.error(f"Error in get_user_tasks_by_project: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.post("/api/score-and-stream-plan")
async def score_and_stream_plan(request: FeedbackScoreRequest):
    """
    Score feedback and stream improvement plan in a single API call.
    First returns scoring results, then streams improvement plan.
    """
    async def generate_stream():
        try:
            # Validate input
            if not request.feedback_text or len(request.feedback_text.strip()) < 10:
                error_msg = {"error": "Feedback text must be at least 10 characters long", "type": "validation_error"}
                yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\\n\\n"
                return

            logger.info(f"Starting score-and-stream-plan for recipient: {request.recipient_id}")

            # Get user context
            user_context = mock_db.get_user_context(request.recipient_id)
            
            # 선택된 태스크만 가져오기
            if request.selected_tasks:
                current_tasks = mock_db.get_selected_tasks_only(request.recipient_id, request.selected_tasks)
            else:
                current_tasks = []
                
            profile = user_context.get("recipient_profile", {}) if user_context else {}

            # Prepare state for scoring workflow
            scoring_state = {
                "original": request.feedback_text.strip(),
                "feedback": request.feedback_text.strip(),
                "profile": profile,
                "current_tasks": current_tasks,
                "iteration": 0,
                "status": "initialized"
            }

            # Add core values if available
            if profile.get("use_core_values") and profile.get("core_values"):
                scoring_state["core_values"] = profile.get("core_values")
                scoring_state["use_core_values"] = True

            # Send initial status
            initial_msg = {
                "type": "status",
                "message": "피드백 점수를 분석하고 있습니다..."
            }
            yield f"data: {json.dumps(initial_msg, ensure_ascii=False)}\\n\\n"

            # Execute scoring workflow to get the full result
            logger.info("Invoking scoring graph for unified score and plan...")
            response = await scoring_graph.ainvoke(scoring_state)
            logger.info("Scoring graph invocation complete.")

            if response and response.get("scores"):
                scores_dict = response.get("scores")
                final_score = scores_dict.get("final_score", 0)
                raw_categories = scores_dict.get("categories", [])
                
                # Convert categories to serializable format
                categories = []
                for category in raw_categories:
                    if isinstance(category, dict):
                        category_total = sum(category.get("scores", []))
                        categories.append({
                            "category": category.get("category", "Unknown"),
                            "scores": category.get("scores", []),
                            "total_score": category_total
                        })

                # Send scoring results first
                score_msg = {
                    "type": "scoring_result",
                    "final_score": final_score,
                    "categories": categories
                }
                yield f"data: {json.dumps(score_msg, ensure_ascii=False)}\\n\\n"

                # Now stream improvement plan
                improvement_plan = response.get("improvement_plan", "")
                if improvement_plan:
                    logger.info(f"Streaming improvement plan. Length: {len(improvement_plan)}")
                    
                    # Send plan start message
                    plan_start_msg = {
                        "type": "plan_start",
                        "message": "개선 계획을 생성하고 있습니다..."
                    }
                    yield f"data: {json.dumps(plan_start_msg, ensure_ascii=False)}\\n\\n"
                    
                    # JSON 안전하게 정제된 개선계획으로 스트리밍
                    sanitized_plan = sanitize_json_string(improvement_plan)
                    words = sanitized_plan.split(' ')
                    for i, word in enumerate(words):
                        token = word + " " if i < len(words) - 1 else word
                        stream_msg = {
                            "type": "token_stream",
                            "token": token,
                            "node": "generate_improvement_plan"
                        }
                        yield f"data: {json.dumps(stream_msg, ensure_ascii=False)}\\n\\n"
                        await asyncio.sleep(0.05)  # 50ms delay
                else:
                    logger.warning("No improvement plan was generated by the scoring graph.")

                # Send final result (정제된 개선계획 사용)
                final_msg = {
                    "type": "final_result",
                    "improvement_plan": sanitize_json_string(improvement_plan),
                    "final_score": final_score,
                    "categories": categories
                }
                yield f"data: {json.dumps(final_msg, ensure_ascii=False)}\\n\\n"

            else:
                error_msg = {
                    "type": "error",
                    "error": "Scoring failed",
                    "message": "피드백 점수 분석에 실패했습니다."
                }
                yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\\n\\n"

            # Send completion message
            complete_msg = {"type": "complete", "message": "점수 분석 및 개선 계획 생성이 완료되었습니다."}
            yield f"data: {json.dumps(complete_msg, ensure_ascii=False)}\\n\\n"

        except Exception as e:
            logger.error(f"Error in score_and_stream_plan: {e}", exc_info=True)
            error_msg = {
                "type": "error",
                "error": str(e),
                "message": "점수 분석 및 개선 계획 생성 중 오류가 발생했습니다."
            }
            yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\\n\\n"

    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
        }
    )

@app.post("/api/stream-improvement-plan")
async def stream_improvement_plan(request: FeedbackScoreRequest):
    """
    Stream improvement plan generation using LangGraph scoring workflow.
    This is a pseudo-stream that gets the full result from the graph and then sends it word by word.
    """
    async def generate_stream():
        try:
            # Validate input
            if not request.feedback_text or len(request.feedback_text.strip()) < 10:
                error_msg = {"error": "Feedback text must be at least 10 characters long", "type": "validation_error"}
                yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\n\n"
                return

            logger.info(f"Starting streaming improvement plan for recipient: {request.recipient_id}")

            # Get user context
            user_context = mock_db.get_user_context(request.recipient_id)
            
            # 선택된 태스크만 가져오기
            if request.selected_tasks:
                current_tasks = mock_db.get_selected_tasks_only(request.recipient_id, request.selected_tasks)
            else:
                current_tasks = []
                
            profile = user_context.get("recipient_profile", {}) if user_context else {}

            # Send initial status
            initial_msg = {
                "type": "status",
                "message": "개선 계획 분석을 시작합니다..."
            }
            yield f"data: {json.dumps(initial_msg, ensure_ascii=False)}\n\n"

            # Prepare state for scoring workflow
            scoring_state = {
                "original": request.feedback_text.strip(),
                "feedback": request.feedback_text.strip(),
                "profile": profile,
                "current_tasks": current_tasks,
                "iteration": 0,
                "status": "initialized"
            }

            # Add core values if available
            if profile.get("use_core_values") and profile.get("core_values"):
                scoring_state["core_values"] = profile.get("core_values")
                scoring_state["use_core_values"] = True

            # Execute scoring workflow to get the full result
            logger.info("Invoking scoring graph to get improvement plan...")
            response = await scoring_graph.ainvoke(scoring_state)
            logger.info("Scoring graph invocation complete.")

            final_improvement_plan = ""
            if response and response.get("scores"):
                final_improvement_plan = response.get("improvement_plan", "")

            if final_improvement_plan:
                logger.info(f"Improvement plan found. Starting pseudo-stream. Length: {len(final_improvement_plan)}")
                # JSON 안전하게 정제된 개선계획으로 스트리밍
                sanitized_plan = sanitize_json_string(final_improvement_plan)
                words = sanitized_plan.split(' ')
                for i, word in enumerate(words):
                    token = word + " " if i < len(words) - 1 else word
                    stream_msg = {
                        "type": "token_stream",
                        "token": token,
                        "node": "generate_improvement_plan"
                    }
                    yield f"data: {json.dumps(stream_msg, ensure_ascii=False)}\n\n"
                    await asyncio.sleep(0.05)  # 50ms delay
            else:
                logger.warning("No improvement plan was generated by the scoring graph.")


            # Send final result object (정제된 개선계획 사용)
            final_msg = {
                "type": "final_result",
                "improvement_plan": sanitize_json_string(final_improvement_plan)
            }
            yield f"data: {json.dumps(final_msg, ensure_ascii=False)}\n\n"

            # Send completion message
            complete_msg = {"type": "complete", "message": "개선 계획 생성이 완료되었습니다."}
            yield f"data: {json.dumps(complete_msg, ensure_ascii=False)}\n\n"

        except Exception as e:
            logger.error(f"Error in stream_improvement_plan: {e}", exc_info=True)
            error_msg = {
                "type": "error",
                "error": str(e),
                "message": "개선 계획 생성 중 오류가 발생했습니다."
            }
            yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
        }
    )

@app.post("/api/stream-optimize-feedback")
async def stream_optimize_feedback(request: FeedbackOptimizeRequest):
    """
    Stream feedback optimization using LangGraph workflow
    """
    async def generate_stream():
        try:
            # Validate input
            if not request.feedback_text or len(request.feedback_text.strip()) < 10:
                error_msg = {"error": "Feedback text must be at least 10 characters long", "type": "validation_error"}
                yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\n\n"
                return

            logger.info(f"Starting streaming optimization for recipient: {request.recipient_id}")
            
            # Get user context for optimization
            user_context = mock_db.get_user_context(request.recipient_id)
            
            # 선택된 태스크만 가져오기
            if request.selected_tasks:
                current_tasks = mock_db.get_selected_tasks_only(request.recipient_id, request.selected_tasks)
            else:
                current_tasks = []
                
            profile = user_context.get("recipient_profile", {}) if user_context else {}
            
            # Prepare selected core values (separate from profile)
            use_core_values = bool(request.selected_strengths or request.selected_improvements)
            core_values = {}
            if use_core_values:
                core_values = {
                    "positive_core_values": request.selected_strengths or [],
                    "negative_core_values": request.selected_improvements or []
                }

            # First, score the original feedback
            scoring_state = {
                "original": request.feedback_text.strip(),
                "feedback": request.feedback_text.strip(),
                "profile": profile,
                "current_tasks": current_tasks,
                "iteration": 0,
                "status": "initialized"
            }
            
            # Add core values if available
            if use_core_values and core_values:
                scoring_state["core_values"] = core_values
                scoring_state["use_core_values"] = True
            
            # Send initial status
            initial_msg = {
                "type": "status", 
                "message": "피드백 분석을 시작합니다...", 
                "stage": "scoring"
            }
            yield f"data: {json.dumps(initial_msg, ensure_ascii=False)}\n\n"
            
            # Score original feedback (non-streaming for now)
            original_scoring_result = await scoring_graph.ainvoke(scoring_state)
            
            if not original_scoring_result or not original_scoring_result.get("scores"):
                error_msg = {"error": "Initial feedback scoring failed", "type": "scoring_error"}
                yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\n\n"
                return
            
            # Send original score
            original_score_msg = {
                "type": "original_score",
                "score": original_scoring_result.get("scores", {}).get("final_score", 0),
                "summary": original_scoring_result.get("improvement_plan", "")
            }
            yield f"data: {json.dumps(original_score_msg, ensure_ascii=False)}\n\n"
            
            # Prepare optimization state
            optimization_state = {
                "original": request.feedback_text.strip(),
                "scores": original_scoring_result.get("scores"),
                "best_feedback": request.feedback_text.strip(),
                "best_scores": original_scoring_result.get("scores"),
                "profile": profile,
                "current_tasks": current_tasks,
                "iteration": 0
            }
            
            # Add core values if available
            if use_core_values and core_values:
                optimization_state["core_values"] = core_values
                optimization_state["use_core_values"] = True
            
            # Send optimization start message
            opt_start_msg = {
                "type": "status",
                "message": "AI 최적화를 진행합니다...",
                "stage": "optimization"
            }
            yield f"data: {json.dumps(opt_start_msg, ensure_ascii=False)}\n\n"
            
            # RunnableConfig 생성
            config = RunnableConfig()
            
            # 최적화 워크플로우를 한 번만 실행하여 스트리밍과 최종 결과를 모두 처리
            final_result = None
            streamed_content = ""
            
            # Stream optimization process - 최종 상태도 함께 수집
            async for message in astream_graph_response(
                optimization_graph, 
                optimization_state, 
                config,
                node_names=["rewrite_feedback"],  # rewriter 노드만 스트리밍
                stream_final_rewrite_only=True,  # 마지막 리라이트에서만 스트리밍
                return_final_state=True  # 최종 상태도 함께 반환 받기
            ):
                # 최종 상태가 반환된 경우
                if "final_state" in message:
                    final_result = message["final_state"]
                    logger.info("Final state received from streaming process")
                    continue
                    
                logger.info(f"Stream message from final rewriter: {message.get('content')[:50] if message.get('content') else 'No content'}...")
                
                # 마지막 rewriter 노드에서 실시간 토큰 스트리밍
                if message.get("content"):
                    streamed_content += message.get("content", "")
                    stream_msg = {
                        "type": "token_stream",
                        "node": "rewriter",
                        "token": message.get("content", ""),
                        "stage": "streaming"
                    }
                    yield f"data: {json.dumps(stream_msg, ensure_ascii=False)}\n\n"
            
            # 스트리밍에서 수집된 최종 결과 사용 (추가 그래프 호출 없음)
            logger.info("Using final result collected from streaming process...")
            
            if final_result and final_result.get("best_scores"):
                # Send final result - 스트리밍에서 이미 최적화와 스코어링이 완료됨
                final_msg = {
                    "type": "final_result",
                    "original_feedback": final_result.get("original", request.feedback_text.strip()),
                    "original_score": original_scoring_result.get("scores", {}).get("final_score", 0),
                    "optimized_feedback": final_result.get("best_feedback", request.feedback_text.strip()),
                    "optimized_score": final_result.get("best_scores", {}).get("final_score", 0),
                    "comparison_result": final_result.get("comparison_result", []),
                    "iterations": final_result.get("iteration", 0),
                    "summary": original_scoring_result.get("improvement_plan", ""),
                    "stage": "completed"
                }
                yield f"data: {json.dumps(final_msg, ensure_ascii=False)}\n\n"
                logger.info(f"Final optimization completed without extra graph call - Score: {original_scoring_result.get('scores', {}).get('final_score', 0)} → {final_result.get('best_scores', {}).get('final_score', 0)}")
            else:
                # 최적화 결과가 없는 경우 원본 피드백 반환
                logger.warning("No final result received from streaming, using original feedback")
                final_msg = {
                    "type": "final_result", 
                    "original_feedback": request.feedback_text.strip(),
                    "original_score": original_scoring_result.get("scores", {}).get("final_score", 0),
                    "optimized_feedback": request.feedback_text.strip(),
                    "optimized_score": original_scoring_result.get("scores", {}).get("final_score", 0),
                    "comparison_result": [],
                    "iterations": 0,
                    "summary": original_scoring_result.get("improvement_plan", ""),
                    "stage": "no_improvement"
                }
                yield f"data: {json.dumps(final_msg, ensure_ascii=False)}\n\n"
            
            # Send completion message
            complete_msg = {"type": "complete", "message": "최적화가 완료되었습니다."}
            yield f"data: {json.dumps(complete_msg, ensure_ascii=False)}\n\n"
            
        except Exception as e:
            logger.error(f"Error in stream_optimize_feedback: {e}", exc_info=True)
            error_msg = {
                "type": "error", 
                "error": str(e),
                "message": "최적화 중 오류가 발생했습니다."
            }
            yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(
        generate_stream(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
        }
    )

@app.post("/api/test-optimization-streaming")
async def test_optimization_streaming(request: FeedbackOptimizeRequest):
    """
    참고 코드 스타일의 최적화 스트리밍 테스트 엔드포인트
    """
    async def generate_stream():
        try:
            logger.info(f"Starting test optimization streaming for recipient: {request.recipient_id}")
            
            # Get user context for optimization
            user_context = mock_db.get_user_context(request.recipient_id)
            
            # 선택된 태스크만 가져오기
            if request.selected_tasks:
                current_tasks = mock_db.get_selected_tasks_only(request.recipient_id, request.selected_tasks)
            else:
                current_tasks = []
                
            profile = user_context.get("recipient_profile", {}) if user_context else {}
            
            # Prepare optimization state
            optimization_state = {
                "original": request.feedback_text.strip(),
                "feedback": request.feedback_text.strip(),
                "profile": profile,
                "current_tasks": current_tasks,
                "iteration": 0
            }
            
            # Add core values if available
            if profile.get("use_core_values") and profile.get("core_values"):
                optimization_state["core_values"] = profile.get("core_values")
                optimization_state["use_core_values"] = True
            
            # RunnableConfig 생성
            config = RunnableConfig()
            
            # astream_graph_response를 사용하여 마지막 rewriter에서만 스트리밍 실행
            async for message in astream_graph_response(
                optimization_graph, 
                optimization_state, 
                config, 
                node_names=["rewrite_feedback"],  # rewriter 노드만 스트리밍
                stream_final_rewrite_only=True  # 마지막 리라이트에서만 스트리밍
            ):
                yield f"data: {json.dumps(message, ensure_ascii=False)}\n\n"
                
        except Exception as e:
            error_message = {"error": str(e), "success": False}
            yield f"data: {json.dumps(error_message, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(
        generate_stream(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "*",
        }
    )

if __name__ == "__main__":
    import uvicorn
    
    # Check required environment variables for Vertex AI
    required_vars = [
        "GOOGLE_CLOUD_PROJECT",
        "GOOGLE_CLOUD_LOCATION", 
        "GOOGLE_APPLICATION_CREDENTIALS"
    ]
    
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        logger.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        logger.error("Please check your .env file and ensure all Google Cloud variables are set")
        exit(1)
    
    # Run the server
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )