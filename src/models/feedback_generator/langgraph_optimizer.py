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

from src.utils.schema import FeedbackOptimizationState, FeedbackEvaluation
from src.utils.mock_db import MockDB
from src.utils.debug_utils import Debugger

load_dotenv()

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("feedback_optimizer")


class GraphNodes(str, Enum):
    SCORE_FEEDBACK = "score_feedback"
    REWRITE_FEEDBACK = "rewrite_feedback"
    GENERATE_DIFF = "generate_diff"
    EXECUTE_SCORING = "execute_scoring"


class FeedbackOptimizer:

    def __init__(self, debug_mode: bool = False):
        self.db_conn = MockDB()
        self.debugger = Debugger(enabled=debug_mode)

        self.max_iterations = FEEDBACK_OPTIMIZER_MAX_ITERATIONS
        self.rewrite_threshold_score = FEEDBACK_OPTIMIZER_REWRITE_THRESHOLD_SCORE

        self.llm = ChatVertexAI(
            model_name=GEMINI_MODEL,
            temperature=GEMINI_TEMPERATURE,
            project=os.getenv("GOOGLE_CLOUD_PROJECT"),
            location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
            thinking_budget=0,
            streaming=True,  # 스트리밍 옵션 활성화
        )
        self.rewrite_chain = (
            ChatPromptTemplate.from_messages(
                [("system", SYSTEM_INSTRUCTION), ("human", HUMAN_TEMPLATE)]
            )
            | self.llm
            | StrOutputParser()
        )

        try:
            self.scorer = FeedbackScorer()
            logger.info("피드백 스코어러 초기화 완료.")
        except Exception as e:
            logger.error(f"스코어러 초기화 실패: {e}")
            self.scorer = None

        self.graph = self._create_graph()
        self.scoring_graph = self._create_scoring_graph()
        logger.info("피드백 최적화 LangGraph가 성공적으로 생성되었습니다.")
        logger.info("피드백 스코어링 LangGraph가 성공적으로 생성되었습니다.")

    def _prepare_initial_state(
        self, original_feedback: str, user_id: str
    ) -> Optional[FeedbackOptimizationState]:
        logger.info(f"모의 DB에서 '{user_id}'의 컨텍스트를 조회합니다.")
        try:
            user_context = self.db_conn.get_user_context(user_id)
            if not user_context:
                return None

            profile = user_context.get("recipient_profile", {})
            current_tasks = user_context.get("current_tasks", [])

            initial_state: FeedbackOptimizationState = {
                "original": original_feedback,
                "profile": profile,
                "current_tasks": current_tasks,
                "iteration": 0,
            }

            if profile.get("use_core_values"):
                core_values = profile.get("core_values")
                if core_values:
                    initial_state["core_values"] = core_values
                    logger.info(f"핵심가치 모드 ON (DB 설정): {core_values}")
                else:
                    logger.warning(
                        "DB에 핵심가치 사용이 ON으로 설정되었으나, 핵심가치 데이터가 없습니다."
                    )

            return initial_state
        except Exception as e:
            logger.error(f"'{user_id}'의 사용자 컨텍스트를 가져오는 중 오류 발생: {e}")
            return None

    # --- Scoring Workflow Node Methods ---
    def _execute_scoring(
        self, state: FeedbackOptimizationState
    ) -> FeedbackOptimizationState:
        """스코어링 실행과 결과 포맷팅을 한 번에 수행합니다."""
        logger.info("피드백 스코어링 및 결과 포맷팅 시작...")

        if not self.scorer:
            raise RuntimeError("스코어러가 초기화되지 않았습니다.")

        # 피드백 추출
        feedback = state.get("original") or state.get("feedback")
        if not feedback:
            raise ValueError("스코어링할 피드백이 없습니다.")

        # 스코어링 실행
        logger.info("피드백 스코어링 실행 중...")
        scores = self.scorer.score_feedback(feedback=feedback)

        # 최종 결과 포맷
        logger.info("스코어링 결과 포맷팅 중...")
        formatted_result = {
            "feedback": feedback,
            "scores": scores,  # 원본 FeedbackEvaluation 객체 보존
            "final_score": (
                scores.final_score if hasattr(scores, "final_score") else None
            ),
            "summary": getattr(scores, "summary", None),
            "status": "completed",
            "workflow_type": "scoring",
        }

        new_state = state.copy()
        new_state["result"] = formatted_result
        new_state["scores"] = scores  # 원본 객체 보존
        new_state["status"] = "completed"

        logger.info(f"✅ 스코어링 워크플로우 완료 - 최종 점수: {scores.final_score}")
        return new_state

    # --- Graph Node Methods ---
    def _score_feedback(
        self, state: FeedbackOptimizationState
    ) -> FeedbackOptimizationState:
        """피드백을 평가하고 점수를 상태에 추가합니다. 또한 점수를 분석하여 재작성 필요 여부를 결정합니다."""
        iteration = state.get("iteration", 0)
        # 마지막 반복을 제외하고 항상 요약을 생성하도록 조건을 수정
        with_summary = iteration < self.max_iterations

        log_msg = f"ScoreFeedback 노드 실행중 (iteration: {iteration}, with_summary: {with_summary})"
        logger.info(log_msg)

        # 첫 번째 반복에서는 원본을, 그 이후에는 개선된 피드백을 평가
        feedback_text = state.get("improved") if iteration > 0 else state["original"]

        if not self.scorer:
            raise RuntimeError("스코어러가 초기화되지 않았습니다.")

        logger.info(f"피드백 평가 (반복: {iteration})")
        # 반복 횟수에 따라 요약 포함 여부 결정
        scores = self.scorer.score_feedback(
            feedback=feedback_text, with_summary=with_summary
        )

        new_state = state.copy()

        if iteration == 0:
            # 초기 평가
            new_state["scores"] = scores
            new_state["best_feedback"] = feedback_text
            new_state["best_scores"] = scores
            logger.info(
                f"✅ 초기 평가 완료 - 총점: {scores.final_score}. 현재 최고 점수 피드백으로 등록."
            )
        else:
            # 재평가
            new_state["improved_scores"] = scores
            logger.info(f"재평가 완료 - 총점: {scores.final_score}")

            # 새로 평가된 점수가 현재 최고 점수보다 높은지 확인
            current_best_score = state.get("best_scores").final_score
            if scores.final_score > current_best_score:
                new_state["best_feedback"] = feedback_text
                new_state["best_scores"] = scores
                logger.info(
                    f"최고 점수 교체 - 새로운 최고 점수: {scores.final_score} (이전: {current_best_score})"
                )
            else:
                logger.info(
                    f"최고 점수 유지 - 현재 점수({scores.final_score})가 최고 점수({current_best_score})보다 높지 않습니다."
                )

        # --- _analyze_scores 로직 통합 시작 ---
        # 항상 가장 최근의 점수를 사용 (초기에는 scores, 재평가 후에는 improved_scores)
        current_scores = new_state.get("improved_scores") or new_state["scores"]
        final_score = current_scores.final_score
        improvement_summary = current_scores.summary

        needs_rewrite = (
            final_score < self.rewrite_threshold_score
            and iteration < self.max_iterations
        )

        new_state["needs_rewrite"] = needs_rewrite
        new_state["improvement_plan"] = improvement_summary if needs_rewrite else ""

        rewrite_status = "재작성 필요" if needs_rewrite else "재작성 불필요"
        logger.info(
            f"분석 완료 - {rewrite_status} (총점: {final_score}) [반복: {iteration}]"
        )
        # --- _analyze_scores 로직 통합 끝 ---

        # 디버깅 로그 통합
        self.debugger.log_node_activity(
            GraphNodes.SCORE_FEEDBACK.value,
            {
                "input_feedback": feedback_text,
                "output_scores": scores.model_dump(),
                "iteration": iteration,
                "with_summary": with_summary,
                "needs_rewrite": needs_rewrite,
                "improvement_plan": new_state["improvement_plan"],
            },
        )
        return new_state

    # _analyze_scores 메서드는 _score_feedback 메서드로 통합되었습니다.

    async def _rewrite_feedback_async(
        self, state: FeedbackOptimizationState
    ) -> AsyncIterator[FeedbackOptimizationState]:
        """비동기적으로 피드백을 재작성하고 스트리밍 결과를 yield합니다."""
        iteration = state.get("iteration", 0)
        logger.info(f"Rewrite 노드 실행중... (iteration: {iteration})")
        # 원본이 아닌, 현재까지의 최고점 피드백을 기반으로 재작성
        base_feedback = state["best_feedback"]
        improvement_plan = state["improvement_plan"]
        profile = state.get("profile", {})
        current_tasks = state.get("current_tasks", [])

        logger.info(
            f"다음 개선 계획을 바탕으로 재작성을 시작합니다 (기준 피드백 점수: {state['best_scores'].final_score}):\n{improvement_plan}"
        )

        # 프롬프트에 삽입할 핵심가치 섹션을 동적으로 생성
        core_values_section = ""
        core_values = state.get("core_values")
        if core_values:
            values_list = "\\n".join([f"- {val}" for val in core_values])
            core_values_section = f"""### Core Values to Reflect:
```
{values_list}
```"""

        # 프롬프트 준비
        prompt_args = {
            "feedback": base_feedback,
            "profile": json.dumps(profile, ensure_ascii=False, indent=2),
            "current_tasks": json.dumps(current_tasks, ensure_ascii=False, indent=2),
            "improvement_plan": improvement_plan,
            "core_values_section": core_values_section,
        }

        # 비동기 스트리밍 처리
        improved_feedback_chunks = []
        async for chunk in await self.rewrite_chain.astream(prompt_args):
            improved_feedback_chunks.append(chunk)
            
            # 현재까지의 누적 결과로 state를 업데이트하여 yield
            current_result = "".join(improved_feedback_chunks)
            new_state = state.copy()
            new_state["improved"] = current_result
            new_state["iteration"] = state.get("iteration", 0) + 1
            new_state["streaming_in_progress"] = True
            
            yield new_state
        
        # 스트리밍이 완료된 최종 결과
        final_improved_feedback = "".join(improved_feedback_chunks)
        
        final_state = state.copy()
        final_state["improved"] = final_improved_feedback
        final_state["iteration"] = state.get("iteration", 0) + 1
        final_state["streaming_in_progress"] = False
        logger.info("재작성 완료!")

        self.debugger.log_node_activity(
            GraphNodes.REWRITE_FEEDBACK.value,
            {
                "input_original": base_feedback,
                "input_improvement_plan": improvement_plan,
                "input_profile": profile,
                "input_current_tasks": current_tasks,
                "output_improved_feedback": final_improved_feedback,
                "iteration": iteration,
            },
        )
        
        yield final_state
        
    def _rewrite_feedback(
        self, state: FeedbackOptimizationState
    ) -> FeedbackOptimizationState:
        """동기적 버전의 피드백 재작성 메서드 - 기존 호환성 유지"""
        iteration = state.get("iteration", 0)
        logger.info(f"Rewrite 노드 실행중... (iteration: {iteration})")
        # 원본이 아닌, 현재까지의 최고점 피드백을 기반으로 재작성
        base_feedback = state["best_feedback"]
        improvement_plan = state["improvement_plan"]
        profile = state.get("profile", {})
        current_tasks = state.get("current_tasks", [])

        logger.info(
            f"다음 개선 계획을 바탕으로 재작성을 시작합니다 (기준 피드백 점수: {state['best_scores'].final_score}):\n{improvement_plan}"
        )

        # 프롬프트에 삽입할 핵심가치 섹션을 동적으로 생성
        core_values_section = ""
        core_values = state.get("core_values")
        if core_values:
            values_list = "\\n".join([f"- {val}" for val in core_values])
            core_values_section = f"""### Core Values to Reflect:
```
{values_list}
```"""

        improved_feedback = self.rewrite_chain.invoke(
            {
                "feedback": base_feedback,
                "profile": json.dumps(profile, ensure_ascii=False, indent=2),
                "current_tasks": json.dumps(
                    current_tasks, ensure_ascii=False, indent=2
                ),
                "improvement_plan": improvement_plan,
                "core_values_section": core_values_section,
            }
        )

        new_state = state.copy()
        new_state["improved"] = improved_feedback
        new_state["iteration"] = state.get("iteration", 0) + 1
        logger.info("재작성 완료!")

        self.debugger.log_node_activity(
            GraphNodes.REWRITE_FEEDBACK.value,
            {
                "input_original": base_feedback,
                "input_improvement_plan": improvement_plan,
                "input_profile": profile,
                "input_current_tasks": current_tasks,
                "output_improved_feedback": improved_feedback,
                "iteration": iteration,
            },
        )
        return new_state

    def _generate_diff(
        self, state: FeedbackOptimizationState
    ) -> FeedbackOptimizationState:
        """difflib를 사용하여 원본/개선 피드백의 차이점을 구조화된 리스트로 생성합니다."""
        iteration = state.get("iteration", 0)
        logger.info(f"GenerateDiff 노드 실행중... (iteration: {iteration})")
        original = state.get("original", "")
        # 마지막 버전이 아닌, 최고 점수의 피드백과 비교
        best_feedback = state.get("best_feedback", "")

        # 개선된 피드백이 없는 경우, 원본 전체를 'equal'로 반환
        if not best_feedback or original == best_feedback:
            comparison = [{"operation": "equal", "value": original}]
        else:
            # SequenceMatcher를 사용하여 문자 단위로 비교
            matcher = difflib.SequenceMatcher(None, original, best_feedback)
            diff_list = []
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

        new_state = state.copy()
        new_state["comparison_result"] = diff_list  # 'comparison_result' 키에 저장
        logger.info("✅ 원본과 개선본의 차이점 생성 완료")

        self.debugger.log_node_activity(
            GraphNodes.GENERATE_DIFF.value,
            {
                "original": original,
                "best_feedback": best_feedback,
                "diff_list": diff_list,
                "iteration": iteration,
            },
        )

        return new_state

    # --- Conditional Edge ---
    def _should_rewrite(self, state: FeedbackOptimizationState) -> str:
        """재작성 필요 여부를 판단하여 다음 노드를 결정합니다."""
        needs_rewrite = state.get("needs_rewrite", False)
        logger.info(f"분기 결정: 재작성 필요 여부 = {needs_rewrite}")
        return "rewrite" if needs_rewrite else "end"

    def _create_graph(self) -> StateGraph:
        """
        사전 평가된 점수를 바탕으로 최적화 그래프를 생성합니다.
        (optimize_feedback 워크플로우용)
        """
        workflow = StateGraph(FeedbackOptimizationState)

        # 노드 추가
        workflow.add_node(GraphNodes.SCORE_FEEDBACK, self._score_feedback)
        
        # 기본적으로는 동기식 재작성 함수 사용
        workflow.add_node(GraphNodes.REWRITE_FEEDBACK, self._rewrite_feedback)
        
        # 스트리밍이 필요한 경우 아래 비동기 노드를 사용
        # rewrite_async_node = ToolNode(self._rewrite_feedback_async)
        # workflow.add_node(GraphNodes.REWRITE_FEEDBACK, rewrite_async_node)
        
        workflow.add_node(GraphNodes.GENERATE_DIFF, self._generate_diff)

        # 엣지 연결 - 시작점을 REWRITE_FEEDBACK으로 직접 설정
        # 사용자가 명시적으로 최적화를 요청했으므로 항상 재작성을 시도
        workflow.add_edge(START, GraphNodes.REWRITE_FEEDBACK)

        # SCORE_FEEDBACK 노드에서 직접 분기
        workflow.add_conditional_edges(
            GraphNodes.SCORE_FEEDBACK,
            self._should_rewrite,
            {"rewrite": GraphNodes.REWRITE_FEEDBACK, "end": GraphNodes.GENERATE_DIFF},
        )
        # 재작성 후에는 다시 평가해야 하므로 루프는 동일하게 유지
        workflow.add_edge(GraphNodes.REWRITE_FEEDBACK, GraphNodes.SCORE_FEEDBACK)
        workflow.add_edge(GraphNodes.GENERATE_DIFF, END)

        return workflow.compile()

    def _create_scoring_graph(self) -> StateGraph:
        """
        피드백 스코어링을 위한 간단한 그래프를 생성합니다.
        단일 노드에서 스코어링을 수행하고 즉시 결과를 반환합니다.
        """
        scoring_workflow = StateGraph(FeedbackOptimizationState)

        # 단일 노드만 추가 - 스코어링과 결과 포맷팅을 함께 수행
        scoring_workflow.add_node(GraphNodes.EXECUTE_SCORING, self._execute_scoring)

        # 단순한 엣지 연결
        scoring_workflow.set_entry_point(GraphNodes.EXECUTE_SCORING)
        scoring_workflow.add_edge(GraphNodes.EXECUTE_SCORING, END)

        return scoring_workflow.compile()

    # --- Public Methods ---
    def optimize_feedback(
        self, user_id: str, scoring_result_state: FeedbackOptimizationState,
        stream: bool = False
    ) -> Union[Dict[str, Any], AsyncIterator[Dict[str, Any]]]:
        """
        스코어링 워크플로우 결과 상태(state)를 바탕으로 피드백 최적화를 수행합니다.
        (최적화 워크플로우)

        Args:
            user_id (str): 사용자 ID
            scoring_result_state (FeedbackOptimizationState): 스코어링 그래프 실행 결과 상태
        """
        logger.info("스코어링 워크플로우 결과를 사용하여 최적화 프로세스를 시작합니다.")

        # 워크플로우 상태에서 필요한 데이터 추출
        original_feedback = scoring_result_state.get("original")
        scores_obj = scoring_result_state.get("scores")

        if (
            not original_feedback
            or not scores_obj
            or not hasattr(scores_obj, "final_score")
        ):
            logger.error("스코어링 워크플로우 결과 상태가 올바르지 않습니다.")
            return {
                "error": "Invalid scoring workflow result state.",
                "status": "error",
            }

        final_score = scores_obj.final_score

        # 최적화 그래프를 실행하기 전에 점수 확인
        if final_score >= self.rewrite_threshold_score:
            logger.info(
                f"점수({final_score})가 기준점({self.rewrite_threshold_score}) 이상이므로 최적화를 실행하지 않습니다."
            )
            return {
                "original_feedback": original_feedback,
                "original_scores": scores_obj.model_dump(),
                "original_score": final_score,
                "optimized_feedback": original_feedback,
                "optimized_scores": scores_obj.model_dump(),
                "optimized_score": final_score,
                "comparison": [{"operation": "equal", "value": original_feedback}],
                "iterations": 0,
                "status": "not_optimized",
            }

        logger.info(f"점수({final_score})가 기준 미달이므로 최적화를 시작합니다.")

        # 스코어링 상태를 기반으로 최적화 초기 상태 준비
        initial_state = self._prepare_initial_state(original_feedback, user_id)
        if not initial_state:
            logger.error("초기 상태 준비에 실패하여 최적화를 중단합니다.")
            return {
                "error": "Failed to prepare initial state for optimization.",
                "status": "error",
            }

        # 스코어링 결과를 최적화 상태에 주입
        initial_state["scores"] = scores_obj
        initial_state["best_feedback"] = original_feedback
        initial_state["best_scores"] = scores_obj

        # 초기 상태에 needs_rewrite 값 설정 (사용자가 명시적으로 최적화를 요청했으므로 항상 True)
        # 이후 반복에서는 _score_feedback 메서드에서 점수에 따라 needs_rewrite 값을 결정
        initial_state["needs_rewrite"] = True
        initial_state["improvement_plan"] = scores_obj.summary
        logger.info(
            f"사용자 요청에 따라 피드백 최적화를 시작합니다. 현재 점수: {final_score}"
        )

        # 로그에 점수와 기준점 정보 추가
        if final_score >= self.rewrite_threshold_score:
            logger.info(
                f"참고: 초기 점수({final_score})는 이미 기준점({self.rewrite_threshold_score}) 이상입니다."
            )
        else:
            logger.info(
                f"참고: 초기 점수({final_score})는 기준점({self.rewrite_threshold_score}) 미만입니다."
            )

        # 최적화 전용 그래프 실행 (이미 수행된 스코어링 결과를 사용)
        if stream:
            # 비동기 스트리밍 모드에서는 _stream_optimization_results의 비동기 이터레이터를 직접 반환
            # 호출하는 쪽에서 async for 루프로 결과를 처리할 수 있게 함
            # 비동기 제너레이터 함수는 await 없이 직접 반환해야 함
            return self._stream_optimization_results(initial_state)
        else:
            final_state = self.graph.invoke(initial_state)

        # 최종 결과 반환
        original_scores_obj = final_state.get("scores")
        optimized_scores_obj = final_state.get("best_scores")

        result = {
            "original_feedback": final_state.get("original"),
            "original_scores": (
                original_scores_obj.model_dump() if original_scores_obj else None
            ),
            "original_score": (
                original_scores_obj.final_score if original_scores_obj else None
            ),
            "optimized_feedback": final_state.get("best_feedback"),
            "optimized_scores": (
                optimized_scores_obj.model_dump() if optimized_scores_obj else None
            ),
            "optimized_score": (
                optimized_scores_obj.final_score if optimized_scores_obj else None
            ),
            "comparison": final_state.get("comparison_result", []),
            "iterations": final_state.get("iteration"),
            "status": "optimized",
        }

        self.debugger.log_final_result(result)
        return result
        
    async def _stream_optimization_results(self, initial_state: FeedbackOptimizationState) -> AsyncIterator[Dict[str, Any]]:
        """피드백 최적화 과정을 스트리밍 방식으로 실행합니다.
        여러 번의 반복(iteration)을 통해 피드백을 점진적으로 개선하고,
        각 반복마다 중간 결과를 스트리밍합니다.
        """
        logger.info("스트리밍 모드로 피드백 최적화 시작")
        
        try:
            # 상태 초기화 및 복사
            state = initial_state.copy()
            iteration = 0
            max_iterations = self.max_iterations
            
            # 반복문을 통한 점진적 최적화 과정
            while iteration < max_iterations and state.get("needs_rewrite", True):
                iteration += 1
                state["iteration"] = iteration
                logger.info(f"[스트리밍] 반복 {iteration}/{max_iterations} 시작")
                
                # 리라이트 반복 번호 표시
                yield {
                    "status": "iteration_start",
                    "iteration": iteration,
                    "max_iterations": max_iterations,
                    "message": f"리라이트 반복 {iteration}/{max_iterations} 시작"
                }
                
                # 1. 비동기 스트리밍을 위한 리라이트 체인 생성
                rewrite_prompt = ChatPromptTemplate.from_messages(
                    [("system", SYSTEM_INSTRUCTION), ("human", HUMAN_TEMPLATE)]
                )
                
                # 2. 현재 반복에 필요한 프롬프트 준비
                base_feedback = state["best_feedback"] 
                improvement_plan = state.get("improvement_plan", "")
                profile = state.get("profile", {})
                current_tasks = state.get("current_tasks", [])
                
                core_values_section = ""
                core_values = state.get("core_values")
                if core_values:
                    values_list = "\n".join([f"- {val}" for val in core_values])
                    core_values_section = f"""### Core Values to Reflect:
```
{values_list}
```"""
                
                prompt_args = {
                    "feedback": base_feedback,
                    "profile": json.dumps(profile, ensure_ascii=False, indent=2),
                    "current_tasks": json.dumps(current_tasks, ensure_ascii=False, indent=2),
                    "improvement_plan": improvement_plan,
                    "core_values_section": core_values_section,
                }
                
                # 3. 스트리밍 리라이트 체인 사용
                improved_feedback_chunks = []
                
                # 4. 기존 rewrite_chain을 사용하여 스트리밍 처리
                async for chunk in self.rewrite_chain.astream(prompt_args):
                    if chunk:  # chunk가 비어있지 않은 경우에만 처리
                        improved_feedback_chunks.append(chunk)
                        
                        # 현재까지의 누적 결과
                        current_result = "".join(improved_feedback_chunks)
                        
                        # 스트리밍 중간 결과 반환
                        yield {
                            "status": "streaming",
                            "iteration": iteration,
                            "original_feedback": state["original"],
                            "optimized_feedback_chunk": chunk,
                            "optimized_feedback_current": current_result,
                            "progress": "in_progress",
                        }
                
                # 5. 현재 반복의 최종 결과 처리
                final_iter_feedback = "".join(improved_feedback_chunks)
                
                # 6. 개선된 피드백 저장
                state["improved"] = final_iter_feedback
                
                # 7. 반복 결과를 반환하고 피드백 점수 평가
                yield {
                    "status": "iteration_complete",
                    "iteration": iteration,
                    "improved_feedback": final_iter_feedback,
                    "progress": "iteration_completed",
                }
                
                # 8. 현재 점수와 기존 점수 비교
                # 점수를 평가하여 포인트가 더 높으면 최고 피드백 업데이트
                try:
                    # 스코어 평가를 위한 상태 생성 - 필요한 모든 필드 포함
                    score_state = state.copy()
                    score_state["improved"] = final_iter_feedback
                    score_state["iteration"] = iteration
                    
                    # 점수 평가 실행
                    score_result = self._score_feedback(score_state)
                    current_scores = score_result.get("improved_scores") or score_result.get("scores")
                    
                    if current_scores:
                        # 이전 최고 점수와 비교
                        best_scores = state.get("best_scores")
                        if best_scores and current_scores.final_score > best_scores.final_score:
                            state["best_feedback"] = final_iter_feedback
                            state["best_scores"] = current_scores
                            state["improvement_plan"] = current_scores.summary
                            
                            # 점수 개선 알림 추가
                            yield {
                                "status": "score_improved",
                                "iteration": iteration,
                                "previous_score": best_scores.final_score,
                                "new_score": current_scores.final_score,
                                "improved_feedback": final_iter_feedback,
                            }
                        elif not best_scores:  # 첫 번째 반복인 경우
                            # 초기 설정
                            state["best_feedback"] = final_iter_feedback
                            state["best_scores"] = current_scores
                            state["improvement_plan"] = current_scores.summary
                            
                        # 점수가 임계점 이상이면 반복 중단
                        if current_scores.final_score >= self.rewrite_threshold_score:
                            state["needs_rewrite"] = False
                            logger.info(f"[스트리밍] 점수 {current_scores.final_score}가 기준점 {self.rewrite_threshold_score} 이상으로 리라이트 중단")
                            
                            yield {
                                "status": "threshold_reached",
                                "iteration": iteration,
                                "score": current_scores.final_score,
                                "threshold": self.rewrite_threshold_score,
                                "message": f"점수 {current_scores.final_score:.2f}가 기준점 {self.rewrite_threshold_score} 이상에 도달"
                            }
                        else:
                            # 재작성 필요 여부 업데이트
                            state["needs_rewrite"] = True
                            state["improvement_plan"] = current_scores.summary if current_scores.summary else improvement_plan
                
                except Exception as score_err:
                    logger.error(f"[스트리밍] 점수 평가 중 오류 발생: {str(score_err)}")
            
            # 9. 최종 결과 반환
            best_feedback = state.get("best_feedback", "")
            best_scores = state.get("best_scores")
            
            # 최종 결과와 메타데이터 함께 반환
            yield {
                "status": "optimized",
                "original_feedback": state["original"],
                "optimized_feedback": best_feedback,
                "final_score": best_scores.final_score if best_scores else None,
                "iterations_completed": iteration,
                "progress": "completed",
            }
        except Exception as e:
            logger.error(f"스트리밍 최적화 중 오류 발생: {str(e)}")
            yield {
                "status": "error",
                "error": str(e),
                "original_feedback": initial_state.get("original", ""),
            }
