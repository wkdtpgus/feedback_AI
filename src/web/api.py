from fastapi import FastAPI
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel, Field
from typing import Dict, Any, List, AsyncIterator
import json

from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer
from src.utils.schema import FeedbackRequest, ScoreResponse, OptimizationResponse

# --- Pydantic 모델 정의 --- (schema.py에서 임포트하므로 삭제)


app = FastAPI(
    title="Feedback Optimization API",
    description="피드백을 평가하고 최적화하는 API입니다.",
    version="0.1.0",
)

# FeedbackOptimizer 인스턴스를 애플리케이션 시작 시 한 번만 생성 (선택적)
# optimizer = FeedbackOptimizer() 

@app.get("/")
async def read_root():
    """
    API 서버의 상태를 확인하는 기본 엔드포인트입니다.
    """
    return {"message": "Welcome to the Feedback Optimization API"}

async def stream_json_generator(iterator: AsyncIterator[Dict[str, Any]]):
    """스트리밍 응답을 위한 비동기 제너레이터"""
    async for item in iterator:
        # FeedbackEvaluation 객체가 있다면 직렬화
        if 'scores' in item and hasattr(item['scores'], 'model_dump'):
            item['scores'] = item['scores'].model_dump()
        if 'best_scores' in item and hasattr(item['best_scores'], 'model_dump'):
            item['best_scores'] = item['best_scores'].model_dump()
        yield json.dumps(item, ensure_ascii=False) + "\n"

@app.get("/streaming-test", include_in_schema=False)
async def get_streaming_test_page():
    """스트리밍 테스트를 위한 HTML 페이지를 반환합니다."""
    return FileResponse("src/web/streaming_test.html")

@app.post("/score", response_model=ScoreResponse, summary="피드백 점수 평가")
async def score_feedback(request: FeedbackRequest):
    """
    주어진 피드백 텍스트를 평가하고 점수와 분석 결과를 반환합니다.
    """
    optimizer = FeedbackOptimizer() # 매 요청마다 새로 생성하거나, 앱 시작시 생성
    
    scoring_initial_state = {
        "original": request.feedback,
        "feedback": request.feedback,
    }
    
    # 스코어링 워크플로우 직접 실행
    # FeedbackOptimizer의 scoring_graph는 FeedbackOptimizationState를 받으므로,
    # 테스트에서처럼 필요한 필드를 채워줍니다.
    # _prepare_initial_state를 직접 호출하는 것은 비공개 메서드이므로 지양합니다.
    user_context = optimizer.db_conn.get_user_context(request.user_id)
    if user_context:
        scoring_initial_state.update({
            "profile": user_context.get("recipient_profile", {}),
            "current_tasks": user_context.get("current_tasks", []),
            "core_values": user_context.get("recipient_profile", {}).get("core_values", []),
        })
        
    result_state = optimizer.scoring_graph.invoke(scoring_initial_state)

    # 최종 응답으로 result 딕셔너리만 추출
    final_result = result_state.get("result", {})

    # FeedbackEvaluation 객체를 dict로 변환하여 JSON 직렬화가 가능하도록 함
    if final_result and 'scores' in final_result:
        scores_obj = final_result['scores']
        if hasattr(scores_obj, 'model_dump'):
             final_result['scores'] = scores_obj.model_dump()
        
    return final_result 

@app.post("/optimize", summary="피드백 최적화")
async def optimize_feedback(request: FeedbackRequest, stream: bool = False):
    """
    주어진 피드백을 평가하고, 점수가 기준 미만일 경우 최적화를 수행합니다.
    `stream: true`로 설정하면 최적화 과정을 스트리밍으로 반환합니다.
    """
    optimizer = FeedbackOptimizer()
    
    # 1. 스코어링 워크플로우를 먼저 실행
    scoring_initial_state = { "original": request.feedback }
    user_context = optimizer.db_conn.get_user_context(request.user_id)
    if user_context:
        scoring_initial_state.update({
            "profile": user_context.get("recipient_profile", {}),
            "current_tasks": user_context.get("current_tasks", []),
            "core_values": user_context.get("recipient_profile", {}).get("core_values", []),
        })
    
    scoring_result_state = optimizer.scoring_graph.invoke(scoring_initial_state)

    if scoring_result_state.get("status") != "completed":
        return {"error": "Scoring failed, cannot proceed to optimization."}

    # 2. 스코어링 결과를 바탕으로 최적화 워크플로우 실행
    optimization_result_or_stream = optimizer.optimize_feedback(
        user_id=request.user_id,
        scoring_result_state=scoring_result_state,
        stream=stream
    )

    if stream:
        # 스트리밍 응답 반환
        return StreamingResponse(
            stream_json_generator(optimization_result_or_stream),
            media_type="application/x-ndjson"
        )
    else:
        # 최종 결과 반환 (non-streaming)
        return optimization_result_or_stream 