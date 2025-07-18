"""
스트리밍 LangGraph 최적화기

LangGraph를 사용하여 피드백 최적화 과정을 스트리밍 방식으로 구현한 모듈입니다.
이 모듈은 기존의 FeedbackOptimizer를 확장하여 실시간 스트리밍을 지원합니다.
"""

import os
import json
import logging
import difflib
import asyncio
from enum import Enum
from typing import TypedDict, List, Dict, Any, Optional, AsyncIterator, Union

from dotenv import load_dotenv
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_google_vertexai import ChatVertexAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from src.config.config import (
    GEMINI_MODEL,
    GEMINI_TEMPERATURE,
    FEEDBACK_OPTIMIZER_MAX_ITERATIONS,
    FEEDBACK_OPTIMIZER_REWRITE_THRESHOLD_SCORE,
)
from src.models.feedback_scorer.feedback_scorer import FeedbackScorer
from src.prompts.feedback_rewrite_prompts import SYSTEM_INSTRUCTION, HUMAN_TEMPLATE
from src.models.feedback_generator.langgraph_optimizer import (
    FeedbackOptimizer, 
    GraphNodes,
    FeedbackOptimizationState,
)
from src.utils.schema import FeedbackEvaluation
from src.utils.mock_db import MockDB
from src.utils.debug_utils import Debugger

load_dotenv()

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("streaming_feedback_optimizer")


class StreamingFeedbackOptimizer(FeedbackOptimizer):
    """
    LangGraph 기반 스트리밍을 지원하는 피드백 최적화기
    
    FeedbackOptimizer 클래스를 확장하여 LangGraph의 스트리밍 기능을 활용한
    비동기 스트리밍 피드백 최적화 워크플로우를 제공합니다.
    """
    
    def __init__(self, llm=None, scoring_engine=None, max_iterations=None, rewrite_threshold_score=None, debug_mode: bool = False):
        """
        스트리밍 피드백 최적화기를 초기화합니다.
        
        Args:
            llm: 언어 모델 (기본값: Gemini)
            scoring_engine: 피드백 점수 평가 엔진 (기본값: FeedbackScorer)
            max_iterations: 최대 반복 횟수 (기본값: 설정 파일 값)
            rewrite_threshold_score: 재작성 중단 점수 임계점 (기본값: 설정 파일 값)
            debug_mode: 디버그 모드 활성화 여부
        """
        # 기본 클래스 초기화
        super().__init__(debug_mode=debug_mode)
        
        # 커스텀 설정이 있으면 덮어쓰기
        if llm:
            self.llm = llm
            # 리라이트 체인 재생성
            self.rewrite_chain = (
                ChatPromptTemplate.from_messages(
                    [("system", SYSTEM_INSTRUCTION), ("human", HUMAN_TEMPLATE)]
                )
                | self.llm
                | StrOutputParser()
            )
            
        if scoring_engine:
            self.scorer = scoring_engine
            
        if max_iterations:
            self.max_iterations = max_iterations
            
        if rewrite_threshold_score:
            self.rewrite_threshold_score = rewrite_threshold_score
        
        # 스트리밍 그래프는 따로 생성
        self.streaming_graph = self._create_streaming_graph()
        logger.info("스트리밍 피드백 최적화 LangGraph가 성공적으로 생성되었습니다.")
    
    def optimize_feedback(
        self, 
        scoring_result_state: Dict[str, Any], 
        stream: bool = False
    ) -> Union[Dict[str, Any], AsyncIterator[Dict[str, Any]]]:
        """
        피드백을 최적화하고 결과를 반환합니다.
        
        Args:
            scoring_result_state: 피드백 평가 결과 상태
            stream: 스트리밍 모드 활성화 여부
            
        Returns:
            스트리밍 모드가 True면 AsyncIterator, 아니면 최적화 결과 Dict 반환
        """
        # 기본 동작은 기존 클래스와 동일
        if not stream:
            return super().optimize_feedback(scoring_result_state, stream=False)
        
        # 스트리밍 모드: _stream_optimization_results 대신 streaming_graph 사용
        return self._stream_optimization_results(scoring_result_state)

    async def _stream_optimization_results(
        self, initial_state: FeedbackOptimizationState
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        피드백 최적화 과정을 스트리밍 방식으로 실행합니다.
        여러 번의 반복(iteration)을 통해 피드백을 점진적으로 개선하고,
        각 반복마다 중간 결과를 스트리밍합니다.
        
        Args:
            initial_state: 초기 최적화 상태
            
        Yields:
            스트리밍 상태 업데이트 이벤트
        """
        # 상태 초기화 및 준비
        original_feedback = initial_state.get("original", "")
        profile = initial_state.get("profile", {})
        current_tasks = initial_state.get("current_tasks", [])
        core_values = initial_state.get("core_values", [])
        scores = initial_state.get("original_scores")
        
        # 상태 복사 및 초기화
        state = initial_state.copy()
        state["best_feedback"] = original_feedback
        state["best_scores"] = scores
        state["iteration"] = 0
        max_iterations = self.max_iterations
        
        # 이미 충분한 점수인 경우 즉시 완료
        if scores and scores.final_score >= self.rewrite_threshold_score:
            state["needs_rewrite"] = False
            yield {
                "status": "optimized",
                "original_feedback": original_feedback,
                "optimized_feedback": original_feedback,
                "final_score": scores.final_score,
                "iterations_completed": 0,
                "progress": "completed",
                "message": "이미 충분한 점수로 최적화가 필요하지 않습니다."
            }
            return
        
        # LangGraph를 사용한 스트리밍 실행
        try:
            # 그래프 실행 및 결과 스트리밍
            async for chunk in self.streaming_graph.astream(state):
                # 스트리밍 이벤트 전달
                if "status" in chunk:
                    yield chunk
        except Exception as e:
            logger.error(f"스트리밍 그래프 실행 중 오류: {str(e)}")
            yield {
                "status": "error",
                "error": str(e),
                "original_feedback": original_feedback
            }
    
    def _create_streaming_graph(self) -> StateGraph:
        """
        스트리밍을 지원하는 LangGraph 워크플로우를 생성합니다.
        기존 _create_graph와 동일한 노드 구성을 유지하되, 비동기 스트리밍을 지원합니다.
        
        Returns:
            컴파일된 StateGraph 객체
        """
        workflow = StateGraph(FeedbackOptimizationState)
        
        # --- 비동기 노드 구현 ---
        
        # 스코어 피드백 노드
        async def score_feedback_streaming(state: FeedbackOptimizationState) -> AsyncIterator[Dict[str, Any]]:
            """피드백 평가 노드 - 기존 _score_feedback과 동일한 로직, 스트리밍 이벤트 추가"""
            state = state.copy()
            iteration = state.get("iteration", 0)
            improved_feedback = state.get("improved", state.get("best_feedback", state.get("original", "")))
            
            try:
                # 1. 피드백 점수 평가
                score_result = self._score_feedback({
                    "feedback": improved_feedback,
                    "original": state.get("original", ""),
                    "user_id": state.get("user_id", "")
                })
                
                current_scores = score_result  # score_result는 이미 FeedbackEvaluation 객체임
                if current_scores:
                    # 2. 이전 최고 점수와 비교
                    best_scores = state.get("best_scores")
                    
                    # 3. 첫 번째 반복이거나 점수가 향상된 경우 최고 기록 업데이트
                    if not best_scores or current_scores.final_score > best_scores.final_score:
                        state["best_feedback"] = improved_feedback
                        state["best_scores"] = current_scores
                        state["improvement_plan"] = current_scores.summary
                        
                        # 점수 개선 알림 (첫 번째가 아닌 경우)
                        if best_scores:
                            yield {
                                "status": "score_improved",
                                "iteration": iteration,
                                "previous_score": best_scores.final_score,
                                "new_score": current_scores.final_score,
                                "improved_feedback": improved_feedback,
                            }
                    
                    # 4. 임계점 도달 여부 확인
                    if current_scores.final_score >= self.rewrite_threshold_score:
                        state["needs_rewrite"] = False
                        
                        # 임계점 도달 알림
                        yield {
                            "status": "threshold_reached",
                            "iteration": iteration,
                            "score": current_scores.final_score,
                            "threshold": self.rewrite_threshold_score,
                            "message": f"점수 {current_scores.final_score:.2f}가 기준점 {self.rewrite_threshold_score} 이상에 도달"
                        }
                    else:
                        state["needs_rewrite"] = True
                else:
                    state["needs_rewrite"] = True
                    
            except Exception as e:
                logger.error(f"[스트리밍] 점수 평가 중 오류: {str(e)}")
                yield {
                    "status": "error", 
                    "error": f"점수 평가 오류: {str(e)}"
                }
            
            # 비동기 생성기에서는 값이 있는 return을 사용할 수 없음
            yield {
                "status": "score_state_update",
                "iteration": iteration,
                "needs_rewrite": state.get("needs_rewrite", True)
            }
            return
            
        # 피드백 재작성 노드
        async def rewrite_feedback_streaming(state: FeedbackOptimizationState) -> AsyncIterator[Dict[str, Any]]:
            """피드백 재작성 노드 - 기존 _rewrite_feedback_async와 동일한 로직, 스트리밍 이벤트 추가"""
            # 현재 상태 복사
            state = state.copy()
            state["iteration"] = state.get("iteration", 0) + 1
            iteration = state["iteration"]
            
            # 반복 시작 알림
            yield {
                "status": "iteration_start",
                "iteration": iteration,
                "max_iterations": self.max_iterations,
                "message": f"리라이트 반복 {iteration}/{self.max_iterations} 시작"
            }
            
            # 1. 프롬프트 준비
            rewrite_prompt = ChatPromptTemplate.from_messages(
                [("system", SYSTEM_INSTRUCTION), ("human", HUMAN_TEMPLATE)]
            )
            
            # 2. 프롬프트 인자 준비
            base_feedback = state.get("best_feedback", state.get("original", ""))
            improvement_plan = state.get("improvement_plan", "")
            profile = state.get("profile", {})
            current_tasks = state.get("current_tasks", [])
            
            # 핵심 가치 섹션 구성
            core_values_section = ""
            core_values = state.get("core_values")
            if core_values:
                values_list = "\n".join([f"- {val}" for val in core_values])
                core_values_section = f"""### Core Values to Reflect:
{values_list}
"""
            
            prompt_args = {
                "feedback": base_feedback,
                "profile": json.dumps(profile, ensure_ascii=False, indent=2),
                "current_tasks": json.dumps(current_tasks, ensure_ascii=False, indent=2),
                "improvement_plan": improvement_plan,
                "core_values_section": core_values_section,
            }
            
            # 3. 메시지 생성 및 스트리밍 처리
            messages = await rewrite_prompt.aformat_messages(**prompt_args)
            improved_feedback_chunks = []
            
            try:
                # 4. LLM에 스트리밍 요청
                stream = self.llm.astream(messages)
                async for chunk in stream:
                    if hasattr(chunk, 'content') and chunk.content:
                        text_chunk = chunk.content
                        improved_feedback_chunks.append(text_chunk)
                        
                        # 현재까지의 누적 결과
                        current_result = "".join(improved_feedback_chunks)
                        
                        # 스트리밍 중간 결과 전달
                        yield {
                            "status": "streaming",
                            "iteration": iteration,
                            "optimized_feedback_chunk": text_chunk,
                            "optimized_feedback_current": current_result,
                            "progress": "in_progress",
                        }
                
                # 5. 최종 결과 저장
                final_iter_feedback = "".join(improved_feedback_chunks)
                state["improved"] = final_iter_feedback
                
                # 6. 반복 완료 알림
                yield {
                    "status": "iteration_complete",
                    "iteration": iteration,
                    "improved_feedback": final_iter_feedback,
                    "progress": "iteration_completed",
                }
                
            except Exception as e:
                logger.error(f"[스트리밍] 피드백 재작성 중 오류: {str(e)}")
                yield {
                    "status": "error", 
                    "error": f"피드백 재작성 오류: {str(e)}"
                }
                
            # 비동기 생성기에서는 값이 있는 return을 사용할 수 없음
            yield {
                "status": "rewrite_state_update",
                "iteration": iteration,
                "improved_feedback": final_iter_feedback
            }
            return
            
        # 차이점 생성 노드
        async def generate_diff_streaming(state: FeedbackOptimizationState) -> AsyncIterator[Dict[str, Any]]:
            """차이점 생성 노드 - 기존 _generate_diff와 동일한 로직, 스트리밍 이벤트 추가"""
            state = state.copy()
            
            # 원본과 개선본 가져오기
            original = state.get("original", "")
            best_feedback = state.get("best_feedback", "")
            iteration = state.get("iteration", 0)
            
            # difflib을 사용하여 차이점 생성
            diff_list = []
            
            # 개선된 피드백이 없는 경우, 원본 전체를 'equal'로 반환
            if not best_feedback or original == best_feedback:
                comparison = [{"operation": "equal", "value": original}]
            else:
                # SequenceMatcher를 사용하여 문자 단위로 비교
                matcher = difflib.SequenceMatcher(None, original, best_feedback)
                for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                    if tag == "replace":
                        diff_list.append({"operation": "delete", "value": original[i1:i2]})
                        diff_list.append(
                            {"operation": "insert", "value": best_feedback[j1:j2]}
                        )
                    elif tag == "delete":
                        diff_list.append({"operation": "delete", "value": original[i1:i2]})
                    elif tag == "insert":
                        diff_list.append(
                            {"operation": "insert", "value": best_feedback[j1:j2]}
                        )
                    elif tag == "equal":
                        diff_list.append({"operation": "equal", "value": original[i1:i2]})

            state["comparison_result"] = diff_list
            
            # 최종 결과 스트리밍
            best_scores = state.get("best_scores")
            yield {
                "status": "optimized",
                "optimized_feedback": best_feedback,
                "final_score": best_scores.final_score if best_scores else None,
                "iterations_completed": iteration,
                "comparison_result": diff_list,
                "progress": "completed",
            }
            
            # 비동기 생성기에서는 값이 있는 return을 사용할 수 없음
            yield {
                "status": "diff_state_update",
                "comparison_result": diff_list
            }
            return
        
        # 노드 추가 (스트리밍 지원 버전) - 함수를 리스트로 전달
        score_node = ToolNode([score_feedback_streaming])
        rewrite_node = ToolNode([rewrite_feedback_streaming])
        diff_node = ToolNode([generate_diff_streaming])
        
        # 노드를 기존 GraphNodes와 동일한 이름으로 추가
        workflow.add_node(GraphNodes.SCORE_FEEDBACK, score_node)
        workflow.add_node(GraphNodes.REWRITE_FEEDBACK, rewrite_node)
        workflow.add_node(GraphNodes.GENERATE_DIFF, diff_node)
        
        # 시작점은 REWRITE_FEEDBACK (기존 로직과 동일)
        workflow.add_edge(START, GraphNodes.REWRITE_FEEDBACK)
        
        # REWRITE_FEEDBACK -> SCORE_FEEDBACK -> 조건부 분기
        workflow.add_edge(GraphNodes.REWRITE_FEEDBACK, GraphNodes.SCORE_FEEDBACK)
        
        # SCORE_FEEDBACK에서 재작성 필요 여부에 따라 분기
        workflow.add_conditional_edges(
            GraphNodes.SCORE_FEEDBACK,
            lambda state, result: "rewrite" if state.get("needs_rewrite", True) and state.get("iteration", 0) < self.max_iterations else "end",
            {
                "rewrite": GraphNodes.REWRITE_FEEDBACK,  # 재작성 필요
                "end": GraphNodes.GENERATE_DIFF,  # 종료 및 결과 생성
            },
        )
        
        # GENERATE_DIFF -> END
        workflow.add_edge(GraphNodes.GENERATE_DIFF, END)
        
        # 그래프 컴파일 및 반환
        return workflow.compile()