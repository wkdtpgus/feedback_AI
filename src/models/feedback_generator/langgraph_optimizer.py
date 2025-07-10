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
from src.models.feedback_scorer.feedback_scorer import GeminiFeedbackScorer
from src.prompts.feedback_rewrite_prompts import SYSTEM_INSTRUCTION, HUMAN_TEMPLATE

from src.utils.schema import FeedbackOptimizationState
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
    RESCORE_FEEDBACK = "rescore_feedback"
    GENERATE_DIFF = "generate_diff"


class FeedbackOptimizer:

    def __init__(self, save_scores: bool = True, debug_mode: bool = False):
        # 공통 서비스
        self.db_conn = MockDB()
        self.debugger = Debugger(debug_mode=debug_mode)
        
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
            self.scorer = GeminiFeedbackScorer(save_results=save_scores)
            logger.info("Gemini 피드백 스코어러 초기화 완료.")
        except Exception as e:
            logger.error(f"스코어러 초기화 실패: {e}")
            self.scorer = None
            
        self.graph = self._create_graph()
        logger.info("피드백 최적화 LangGraph가 성공적으로 생성되었습니다")

    def _prepare_initial_state(self, original_feedback: str, user_id: str) -> Optional[FeedbackOptimizationState]:
        """그래프 실행을 위한 초기 상태를 준비합니다."""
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

    # --- Graph Node Methods ---
    def _score_feedback(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        logger.info("ScoreFeedback 노드 실행중...")
        feedback_text = state["original"]
        
        if not self.scorer:
            raise RuntimeError("스코어러가 초기화되지 않았습니다.")
            
        scores = self.scorer.score_feedback(feedback=feedback_text)
        
        new_state = state.copy()
        new_state["scores"] = scores
        new_state["iteration"] = 0
        new_state["best_feedback"] = feedback_text
        new_state["best_scores"] = scores
        logger.info(f"✅ 평가 완료 - 총점: {scores.final_score}. 현재 최고 점수 피드백으로 등록.")
        
        self.debugger.log_node_activity(
            GraphNodes.SCORE_FEEDBACK.value, 
            {"input_feedback": feedback_text, "output_scores": scores.model_dump()}
        )
        return new_state

    def _analyze_scores(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        logger.info("AnalyzeScores 노드 실행중...")
        current_scores = state.get("improved_scores") or state["scores"]
        iteration = state.get("iteration", 0)
        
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
        logger.info("Rewrite 노드 실행중...")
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
                "output_improved_feedback": improved_feedback
            }
        )
        return new_state

    def _rescore_feedback(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        logger.info("ReScore 노드 실행중...")
        improved_feedback = state["improved"]
        
        if not self.scorer:
            raise RuntimeError("스코어러가 초기화되지 않았습니다.")
            
        scores = self.scorer.score_feedback(feedback=improved_feedback)
        
        new_state = state.copy()
        new_state["improved_scores"] = scores
        logger.info(f"재평가 완료 - 총점: {scores.final_score}")

        #새로 평가된 점수가 현재 최고 점수보다 높은지 확인
        current_best_score = state.get("best_scores").final_score
        if scores.final_score > current_best_score:
            new_state["best_feedback"] = improved_feedback
            new_state["best_scores"] = scores
            logger.info(f"최고 점수 교체 - 새로운 최고 점수: {scores.final_score} (이전: {current_best_score})")
        else:
            logger.info(f"최고 점수 유지 -현재 점수({scores.final_score})가 최고 점수({current_best_score})보다 높지 않습니다.")

        self.debugger.log_node_activity(
            GraphNodes.RESCORE_FEEDBACK.value,
            {"input_feedback": improved_feedback, "output_scores": scores.model_dump()}
        )
        return new_state

    def _generate_diff(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        """difflib를 사용하여 원본/개선 피드백의 차이점을 구조화된 리스트로 생성합니다."""
        logger.info("GenerateDiff 노드 실행중...")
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
            comparison = diff_list

        new_state = state.copy()
        new_state["comparison_result"] = comparison
        logger.info("비교 결과 생성 완료 (JSON 형식)")

        self.debugger.log_node_activity(
            "5_generate_diff",
            {
                "input_original": original,
                "input_improved": best_feedback,
                "output_comparison": comparison
            }
        )
        return new_state

    # --- Graph Definition ---
    def _should_rewrite(self, state: FeedbackOptimizationState) -> str:
        """재작성 필요 여부에 따라 다음 노드를 결정합니다."""
        needs_rewrite = state.get("needs_rewrite", False)
        return GraphNodes.REWRITE_FEEDBACK.value if needs_rewrite else GraphNodes.GENERATE_DIFF.value

    def _create_graph(self) -> StateGraph:
        """LangGraph 그래프를 생성하고 컴파일합니다."""
        graph_builder = StateGraph(FeedbackOptimizationState)
        
        # 노드 추가
        graph_builder.add_node(GraphNodes.SCORE_FEEDBACK, self._score_feedback)
        graph_builder.add_node(GraphNodes.ANALYZE_SCORES, self._analyze_scores)
        graph_builder.add_node(GraphNodes.REWRITE_FEEDBACK, self._rewrite_feedback)
        graph_builder.add_node(GraphNodes.RESCORE_FEEDBACK, self._rescore_feedback)
        graph_builder.add_node(GraphNodes.GENERATE_DIFF, self._generate_diff)
        
        # 엣지 연결
        graph_builder.set_entry_point(GraphNodes.SCORE_FEEDBACK)
        graph_builder.add_edge(GraphNodes.SCORE_FEEDBACK, GraphNodes.ANALYZE_SCORES)
        graph_builder.add_conditional_edges(
            GraphNodes.ANALYZE_SCORES, self._should_rewrite, {
                GraphNodes.REWRITE_FEEDBACK: GraphNodes.REWRITE_FEEDBACK,
                GraphNodes.GENERATE_DIFF: GraphNodes.GENERATE_DIFF
            }
        )
        graph_builder.add_edge(GraphNodes.REWRITE_FEEDBACK, GraphNodes.RESCORE_FEEDBACK)
        graph_builder.add_edge(GraphNodes.RESCORE_FEEDBACK, GraphNodes.ANALYZE_SCORES)
        graph_builder.add_edge(GraphNodes.GENERATE_DIFF, END)
        
        return graph_builder.compile()

    # --- Public Method ---
    def run(self, original_feedback: str, user_id: str) -> Dict[str, Any]:
        logger.info(f"피드백 최적화 프로세스 시작 (사용자: {user_id})")
        
        initial_state = self._prepare_initial_state(original_feedback, user_id)
        if not initial_state:
            error_msg = f"사용자 ID '{user_id}'에 대한 프로필을 찾을 수 없습니다."
            logger.error(error_msg)
            return {"error": error_msg}

        try:
            final_state = self.graph.invoke(initial_state)
            logger.info("피드백 최적화가 완료되었습니다!")
            return {
                "original": final_state.get("original"),
                "improved": final_state.get("best_feedback"), # 최고 점수 반환
                "comparison_result": final_state.get("comparison_result", [])
            }
        except Exception as e:
            logger.error(f"그래프 실행 중 예외 발생: {e}", exc_info=True)
            return {"error": f"An unexpected error occurred during optimization: {e}"} 