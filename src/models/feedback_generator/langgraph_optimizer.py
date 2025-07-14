import os
import json
import logging
import difflib
from enum import Enum
from typing import TypedDict, List, Dict, Any, Optional

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_vertexai import ChatVertexAI
from langgraph.graph import END, StateGraph
from langchain_core.output_parsers import StrOutputParser

from src.config.config import (
    GEMINI_MODEL, 
    GEMINI_TEMPERATURE,
    FEEDBACK_OPTIMIZER_MAX_ITERATIONS,
    FEEDBACK_OPTIMIZER_REWRITE_THRESHOLD_SCORE
)
from src.models.feedback_scorer.feedback_scorer import FeedbackScorer
from src.prompts.feedback_rewrite_prompts import SYSTEM_INSTRUCTION, HUMAN_TEMPLATE

from src.utils.schema import FeedbackOptimizationState, FeedbackEvaluation
from src.utils.mock_db import MockDB
from src.utils.debug_utils import Debugger

load_dotenv()

# 로거 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class GraphNodes(str, Enum):
    """그래프 노드의 이름을 정의하는 Enum 클래스."""
    SCORE_FEEDBACK = "score_feedback"
    ANALYZE_SCORES = "analyze_scores"
    REWRITE_FEEDBACK = "rewrite_feedback"
    GENERATE_DIFF = "generate_diff"


class FeedbackOptimizer:

    def __init__(self, save_scores: bool = False, debug_mode: bool = False):
        # 공통 서비스
        self.db_conn = MockDB()
        self.debugger = Debugger(enabled=debug_mode)
        
        # 설정값
        self.max_iterations = FEEDBACK_OPTIMIZER_MAX_ITERATIONS
        self.rewrite_threshold_score = FEEDBACK_OPTIMIZER_REWRITE_THRESHOLD_SCORE
        
        # LangChain 컴포넌트
        self.llm = ChatVertexAI(
            model_name=GEMINI_MODEL,
            temperature=GEMINI_TEMPERATURE,
            project=os.getenv("GOOGLE_CLOUD_PROJECT"),
            location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
        )
        self.rewrite_chain = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_INSTRUCTION),
            ("human", HUMAN_TEMPLATE)
        ]) | self.llm | StrOutputParser()

        # 스코어러 (초기화 실패 가능성 처리)
        try:
            self.scorer = FeedbackScorer()
            logger.info("피드백 스코어러 초기화 완료.")
        except Exception as e:
            logger.error(f"스코어러 초기화 실패: {e}")
            self.scorer = None
            
        self.graph = self._create_graph()
        logger.info("피드백 최적화 LangGraph가 성공적으로 생성되었습니다")

    def _prepare_initial_state(self, original_feedback: str, user_id: str) -> Optional[FeedbackOptimizationState]:
        """초기 상태를 준비합니다. 사용자 정보를 DB에서 가져와 컨텍스트를 구성합니다."""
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
                "iteration": 0
            }

            # DB 설정에 따라 핵심가치 반영
            if profile.get("use_core_values"):
                core_values = profile.get("core_values")
                if core_values:
                    initial_state["core_values"] = core_values
                    logger.info(f"핵심가치 모드 ON (DB 설정): {core_values}")
                else:
                    logger.warning("DB에 핵심가치 사용이 ON으로 설정되었으나, 핵심가치 데이터가 없습니다.")
            
            return initial_state
        except Exception as e:
            logger.error(f"'{user_id}'의 사용자 컨텍스트를 가져오는 중 오류 발생: {e}")
            return None

    # --- Graph Node Methods ---
    def _score_feedback(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        """피드백을 평가하고 점수를 상태에 추가합니다."""
        iteration = state.get("iteration", 0)
        # 마지막 반복을 제외하고 항상 요약을 생성하도록 조건을 수정합니다.
        with_summary = iteration < self.max_iterations

        # 초기 실행 시(iteration 0) 사전 계산된 점수가 있으면, 이 단계를 건너뜁니다.
        if iteration == 0 and "scores" in state:
            logger.info(f"사전 계산된 점수가 있어 스코어링을 건너뜁니다 (iteration: {iteration}).")
            return state

        log_msg = f"ScoreFeedback 노드 실행중 (iteration: {iteration}, with_summary: {with_summary})"
        logger.info(log_msg)
        
        # 첫 번째 반복에서는 원본을, 그 이후에는 개선된 피드백을 평가
        feedback_text = state.get("improved") if iteration > 0 else state["original"]
        
        if not self.scorer:
            raise RuntimeError("스코어러가 초기화되지 않았습니다.")
            
        logger.info(f"피드백 평가 (반복: {iteration})")
        # 반복 횟수에 따라 요약 포함 여부 결정
        scores = self.scorer.score_feedback(feedback=feedback_text, with_summary=with_summary)
        
        new_state = state.copy()

        if iteration == 0:
            # 초기 평가
            new_state["scores"] = scores
            new_state["best_feedback"] = feedback_text
            new_state["best_scores"] = scores
            logger.info(f"✅ 초기 평가 완료 - 총점: {scores.final_score}. 현재 최고 점수 피드백으로 등록.")
        else:
            # 재평가
            new_state["improved_scores"] = scores
            logger.info(f"재평가 완료 - 총점: {scores.final_score}")

            # 새로 평가된 점수가 현재 최고 점수보다 높은지 확인
            current_best_score = state.get("best_scores").final_score
            if scores.final_score > current_best_score:
                new_state["best_feedback"] = feedback_text
                new_state["best_scores"] = scores
                logger.info(f"최고 점수 교체 - 새로운 최고 점수: {scores.final_score} (이전: {current_best_score})")
            else:
                logger.info(f"최고 점수 유지 - 현재 점수({scores.final_score})가 최고 점수({current_best_score})보다 높지 않습니다.")

        self.debugger.log_node_activity(
            GraphNodes.SCORE_FEEDBACK.value, 
            {"input_feedback": feedback_text, "output_scores": scores.model_dump(), "iteration": iteration, "with_summary": with_summary}
        )
        return new_state

    def _analyze_scores(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        iteration = state.get("iteration", 0)
        logger.info(f"AnalyzeScores 노드 실행중... (iteration: {iteration})")
        
        # 항상 가장 최근의 점수를 사용 (초기에는 scores, 재평가 후에는 improved_scores)
        current_scores = state.get("improved_scores") or state["scores"]
        
        final_score = current_scores.final_score
        improvement_summary = current_scores.summary
        
        needs_rewrite = final_score < self.rewrite_threshold_score and iteration < self.max_iterations
        
        new_state = state.copy()
        new_state["needs_rewrite"] = needs_rewrite
        new_state["improvement_plan"] = improvement_summary if needs_rewrite else ""
        
        rewrite_status = "재작성 필요" if needs_rewrite else "재작성 불필요"
        logger.info(f"분석 완료 - {rewrite_status} (총점: {final_score}) [반복: {iteration}]")
            
        self.debugger.log_node_activity(
            GraphNodes.ANALYZE_SCORES.value,
            {
                "input_scores": current_scores.model_dump(),
                "iteration": iteration,
                "output_needs_rewrite": needs_rewrite,
                "output_improvement_plan": improvement_summary if needs_rewrite else ""
            }
        )
        return new_state

    def _rewrite_feedback(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        iteration = state.get("iteration", 0)
        logger.info(f"Rewrite 노드 실행중... (iteration: {iteration})")
        # 원본이 아닌, 현재까지의 최고점 피드백을 기반으로 재작성
        base_feedback = state["best_feedback"] 
        improvement_plan = state["improvement_plan"]
        profile = state.get("profile", {})
        current_tasks = state.get("current_tasks", [])

        logger.info(f"다음 개선 계획을 바탕으로 재작성을 시작합니다 (기준 피드백 점수: {state['best_scores'].final_score}):\n{improvement_plan}")

        # 프롬프트에 삽입할 핵심가치 섹션을 동적으로 생성
        core_values_section = ""
        core_values = state.get("core_values")
        if core_values:
            values_list = "\\n".join([f"- {val}" for val in core_values])
            core_values_section = f"""### Core Values to Reflect:
```
{values_list}
```"""

        improved_feedback = self.rewrite_chain.invoke({
            "feedback": base_feedback,
            "profile": json.dumps(profile, ensure_ascii=False, indent=2),
            "current_tasks": json.dumps(current_tasks, ensure_ascii=False, indent=2),
            "improvement_plan": improvement_plan,
            "core_values_section": core_values_section
        })
        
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
                "iteration": iteration
            }
        )
        return new_state

    def _generate_diff(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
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
                if tag == 'replace':
                    diff_list.append({'operation': 'delete', 'value': original[i1:i2]})
                    diff_list.append({'operation': 'insert', 'value': best_feedback[j1:j2]})
                elif tag == 'delete':
                    diff_list.append({'operation': 'delete', 'value': original[i1:i2]})
                elif tag == 'insert':
                    diff_list.append({'operation': 'insert', 'value': best_feedback[j1:j2]})
                elif tag == 'equal':
                    diff_list.append({'operation': 'equal', 'value': original[i1:i2]})
        
        new_state = state.copy()
        new_state["comparison_result"] = diff_list # 'comparison_result' 키에 저장
        logger.info("✅ 원본과 개선본의 차이점 생성 완료")
        
        self.debugger.log_node_activity(
            GraphNodes.GENERATE_DIFF.value, 
            {"original": original, "best_feedback": best_feedback, "diff_list": diff_list, "iteration": iteration}
        )
        
        return new_state

    # --- Conditional Edge ---
    def _should_rewrite(self, state: FeedbackOptimizationState) -> str:
        """재작성 필요 여부를 판단하여 다음 노드를 결정합니다."""
        needs_rewrite = state.get("needs_rewrite", False)
        logger.info(f"분기 결정: 재작성 필요 여부 = {needs_rewrite}")
        return "rewrite" if needs_rewrite else "end"

    def _create_graph(self) -> StateGraph:
        """피드백 최적화를 위한 LangGraph 그래프를 생성합니다."""
        workflow = StateGraph(FeedbackOptimizationState)

        # 노드 추가
        workflow.add_node(GraphNodes.SCORE_FEEDBACK, self._score_feedback)
        workflow.add_node(GraphNodes.ANALYZE_SCORES, self._analyze_scores)
        workflow.add_node(GraphNodes.REWRITE_FEEDBACK, self._rewrite_feedback)
        workflow.add_node(GraphNodes.GENERATE_DIFF, self._generate_diff)

        # 엣지 연결
        workflow.set_entry_point(GraphNodes.SCORE_FEEDBACK)
        workflow.add_edge(GraphNodes.SCORE_FEEDBACK, GraphNodes.ANALYZE_SCORES)
        
        workflow.add_conditional_edges(
            GraphNodes.ANALYZE_SCORES,
            self._should_rewrite,
            {
                "rewrite": GraphNodes.REWRITE_FEEDBACK,
                "end": GraphNodes.GENERATE_DIFF
            }
        )
        # 재작성 후, 다시 평가 노드로 연결하여 루프 생성
        workflow.add_edge(GraphNodes.REWRITE_FEEDBACK, GraphNodes.SCORE_FEEDBACK)
        workflow.add_edge(GraphNodes.GENERATE_DIFF, END)
        
        return workflow.compile()

    # --- Public Methods ---
    
    def score_feedback(self, feedback: str) -> FeedbackEvaluation:
        """
        주어진 피드백에 대한 점수와 요약을 계산하여 반환합니다.
        이 메서드는 최적화 그래프를 실행하지 않습니다.
        """
        logger.info(f"피드백 스코어링 요청...")
        if not self.scorer:
            raise RuntimeError("스코어러가 초기화되지 않았습니다.")
        
        scores = self.scorer.score_feedback(feedback=feedback)
        logger.info(f"스코어링 완료 - 최종 점수: {scores.final_score}")
        return scores

    def optimize_feedback(self, original_feedback: str, user_id: str, initial_scores: Optional[FeedbackEvaluation] = None) -> Dict[str, Any]:
        """
        피드백 점수를 확인하고, 기준점 미만일 경우에만 최적화를 수행합니다.
        사전에 계산된 점수가 있으면 재사용합니다.
        """
        logger.info(f"피드백 최적화 프로세스 시작 (사용자: {user_id})")

        # --- 1. 최적화 필요성 사전 검사 ---
        # initial_scores가 제공되지 않은 경우에만 새로 스코어링을 실행합니다.
        if initial_scores is None:
            logger.info("사전 계산된 점수가 없어 새로 스코어링을 실행합니다.")
            initial_scores = self.score_feedback(original_feedback)
        else:
            logger.info("사전 계산된 점수를 재사용합니다.")
        
        if initial_scores.final_score >= self.rewrite_threshold_score:
            logger.info(f"점수({initial_scores.final_score})가 기준점({self.rewrite_threshold_score}) 이상이므로 최적화를 실행하지 않습니다.")
            return {
                "original_feedback": original_feedback,
                "original_scores": initial_scores.model_dump(),
                "optimized_feedback": original_feedback,
                "optimized_scores": initial_scores.model_dump(),
                "comparison": [{"operation": "equal", "value": original_feedback}],
                "iterations": 0,
                "status": "not_optimized"
            }

        # --- 2. 최적화 그래프 실행 ---
        logger.info(f"점수({initial_scores.final_score})가 기준 미달이므로 최적화를 시작합니다.")
        
        initial_state = self._prepare_initial_state(original_feedback, user_id)
        if not initial_state:
            logger.error("초기 상태 준비에 실패하여 최적화를 중단합니다.")
            return {
                "error": "Failed to prepare initial state. Check user_id.",
                "original_feedback": original_feedback,
                "optimized_feedback": original_feedback,
                "comparison": [{"operation": "equal", "value": original_feedback}],
                "status": "error"
            }
        
        # 사전 계산된 점수를 상태에 주입합니다.
        initial_state["scores"] = initial_scores
        initial_state["best_feedback"] = original_feedback
        initial_state["best_scores"] = initial_scores
            
        final_state = self.graph.invoke(initial_state)

        # --- 3. 최종 결과 반환 ---
        original_scores_obj = final_state.get("scores")
        optimized_scores_obj = final_state.get("best_scores")

        result = {
            "original_feedback": final_state.get("original"),
            "original_scores": original_scores_obj.model_dump() if original_scores_obj else None,
            "original_score": original_scores_obj.final_score if original_scores_obj else None,
            "optimized_feedback": final_state.get("best_feedback"),
            "optimized_scores": optimized_scores_obj.model_dump() if optimized_scores_obj else None,
            "optimized_score": optimized_scores_obj.final_score if optimized_scores_obj else None,
            "comparison": final_state.get("comparison_result", []),
            "iterations": final_state.get("iteration"),
            "status": "optimized"
        }
        
        self.debugger.log_final_result(result)
        return result 