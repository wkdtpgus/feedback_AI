import os
import json
import logging
import difflib
from typing import TypedDict, List, Dict, Any, Optional

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_vertexai import ChatVertexAI
from langgraph.graph import END, StateGraph
from langchain_core.output_parsers import StrOutputParser

from src.config.config import GEMINI_MODEL, GEMINI_TEMPERATURE
from src.models.feedback_scorer.feedback_scorer import GeminiFeedbackScorer
from src.prompts.feedback_rewrite_prompts import REWRITE_FEEDBACK_PROMPT

from src.utils.schema import FeedbackOptimizationState
from src.utils.mock_db import MockDB
from src.utils.debug_utils import Debugger

load_dotenv()

# 로거 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class FeedbackOptimizer:
    """
    LangGraph를 사용하여 피드백을 반복적으로 평가하고 개선하는 클래스.
    """
    MAX_ITERATIONS = 2
    REWRITE_THRESHOLD_SCORE = 20

    def __init__(self, save_scores: bool = True, debug_mode: bool = False):
        """
        피드백 최적화기 초기화.
        필요한 모델, 스코어러, DB 연결 및 그래프를 설정합니다.
        """
        self.db_conn = MockDB()
        self.debugger = Debugger(debug_mode=debug_mode)
        
        # LLM 모델 초기화
        self.llm = ChatVertexAI(
            model_name=GEMINI_MODEL,
            temperature=GEMINI_TEMPERATURE,
            project=os.getenv("GOOGLE_CLOUD_PROJECT"),
            location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
        )
        
        # 스코어러 초기화
        try:
            self.scorer = GeminiFeedbackScorer(save_results=save_scores)
            logger.info("✅ Gemini 피드백 스코어러 초기화 완료.")
        except Exception as e:
            logger.error(f"⚠️ 스코어러 초기화 실패: {e}")
            self.scorer = None

        # 프롬프트 체인 설정 (문자열을 PromptTemplate으로 변환)
        self.rewrite_chain = ChatPromptTemplate.from_template(REWRITE_FEEDBACK_PROMPT) | self.llm | StrOutputParser()
        
        # 그래프 컴파일
        self.graph = self._create_graph()
        logger.info("🚀 피드백 최적화 LangGraph가 성공적으로 생성되었습니다!")

    def _score_feedback(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        logger.info("📊 ScoreFeedback 노드 실행중...")
        feedback_text = state["original"]
        
        if not self.scorer:
            raise RuntimeError("스코어러가 초기화되지 않았습니다.")
            
        scores = self.scorer.score_feedback(feedback=feedback_text)
        
        new_state = state.copy()
        new_state["scores"] = scores
        new_state["iteration"] = 0
        logger.info(f"✅ 평가 완료 - 총점: {scores.final_score}")
        
        self.debugger.log_node_activity(
            "1_score_feedback", 
            {"input_feedback": feedback_text, "output_scores": scores.model_dump()}
        )
        return new_state

    def _analyze_scores(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        logger.info("🔍 AnalyzeScores 노드 실행중...")
        current_scores = state.get("improved_scores") or state["scores"]
        iteration = state.get("iteration", 0)
        
        final_score = current_scores.final_score
        improvement_summary = current_scores.summary
        
        needs_rewrite = bool(improvement_summary) and final_score < self.REWRITE_THRESHOLD_SCORE and iteration < self.MAX_ITERATIONS
        
        new_state = state.copy()
        new_state["needs_rewrite"] = needs_rewrite
        new_state["improvement_plan"] = improvement_summary if needs_rewrite else ""
        
        rewrite_status = "재작성 필요" if needs_rewrite else "재작성 불필요"
        logger.info(f"✅ 분석 완료 - {rewrite_status} (총점: {final_score}) [반복: {iteration}]")
        
        if needs_rewrite:
            logger.info(f"📋 개선 계획 요약: {improvement_summary}")
            
        self.debugger.log_node_activity(
            "2_analyze_scores",
            {
                "input_scores": current_scores.model_dump(),
                "iteration": iteration,
                "output_needs_rewrite": needs_rewrite,
                "output_improvement_plan": improvement_summary if needs_rewrite else ""
            }
        )
        return new_state

    def _rewrite_feedback(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        logger.info("✏️ Rewrite 노드 실행중...")
        original = state["original"]
        improvement_plan = state["improvement_plan"]
        profile = state["profile"]
        
        if not improvement_plan:
            logger.warning("개선 계획이 비어있어 원본 피드백을 그대로 반환합니다.")
            new_state = state.copy()
            new_state["improved"] = original
            return new_state

        core_values_text = ""
        if state.get("core_values"):
            core_values_text = "\\n- " + "\\n- ".join(state["core_values"])

        improved_feedback = self.rewrite_chain.invoke({
            "feedback": original,
            "profile": json.dumps(profile, ensure_ascii=False),
            "improvement_plan": improvement_plan,
            "core_values": core_values_text
        })
        
        new_state = state.copy()
        new_state["improved"] = improved_feedback
        new_state["iteration"] = state.get("iteration", 0) + 1
        logger.info("✅ 재작성 완료!")

        self.debugger.log_node_activity(
            "3_rewrite_feedback",
            {
                "input_original": original,
                "input_improvement_plan": improvement_plan,
                "input_core_values": state.get("core_values"),
                "output_improved_feedback": improved_feedback
            }
        )
        return new_state

    def _rescore_feedback(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        logger.info("🔁 ReScore 노드 실행중...")
        improved_feedback = state["improved"]
        
        if not self.scorer:
            raise RuntimeError("스코어러가 초기화되지 않았습니다.")
            
        scores = self.scorer.score_feedback(feedback=improved_feedback)
        
        new_state = state.copy()
        new_state["improved_scores"] = scores
        logger.info(f"✅ 재평가 완료 - 총점: {scores.final_score}")

        self.debugger.log_node_activity(
            "4_rescore_feedback",
            {"input_feedback": improved_feedback, "output_scores": scores.model_dump()}
        )
        return new_state

    def _compare_highlight(self, state: FeedbackOptimizationState) -> FeedbackOptimizationState:
        """difflib를 사용하여 원본/개선 피드백의 차이점을 구조화된 리스트로 생성합니다."""
        logger.info("🔄 CompareHighlight 노드 실행중...")
        original = state.get("original", "")
        improved = state.get("improved", "")

        # 개선된 피드백이 없는 경우, 원본 전체를 'equal'로 반환
        if not improved or original == improved:
            comparison = [{"operation": "equal", "value": original}]
        else:
            # SequenceMatcher를 사용하여 문자 단위로 비교
            matcher = difflib.SequenceMatcher(None, original, improved)
            diff_list = []
            for tag, i1, i2, j1, j2 in matcher.get_opcodes():
                if tag == 'replace':
                    diff_list.append({'operation': 'delete', 'value': original[i1:i2]})
                    diff_list.append({'operation': 'insert', 'value': improved[j1:j2]})
                elif tag == 'delete':
                    diff_list.append({'operation': 'delete', 'value': original[i1:i2]})
                elif tag == 'insert':
                    diff_list.append({'operation': 'insert', 'value': improved[j1:j2]})
                elif tag == 'equal':
                    diff_list.append({'operation': 'equal', 'value': original[i1:i2]})
            comparison = diff_list

        new_state = state.copy()
        new_state["comparison_result"] = comparison
        logger.info("✅ 비교 결과 생성 완료 (JSON 형식)")

        self.debugger.log_node_activity(
            "5_compare_highlight",
            {
                "input_original": original,
                "input_improved": improved,
                "output_comparison": comparison
            }
        )
        return new_state

    def _should_rewrite(self, state: FeedbackOptimizationState) -> str:
        needs_rewrite = state.get("needs_rewrite", False)
        return "rewrite_feedback" if needs_rewrite else "compare_highlight"

    def _create_graph(self) -> StateGraph:
        graph_builder = StateGraph(FeedbackOptimizationState)
        
        graph_builder.add_node("score_feedback", self._score_feedback)
        graph_builder.add_node("analyze_scores", self._analyze_scores)
        graph_builder.add_node("rewrite_feedback", self._rewrite_feedback)
        graph_builder.add_node("rescore_feedback", self._rescore_feedback)
        graph_builder.add_node("compare_highlight", self._compare_highlight)
        
        graph_builder.set_entry_point("score_feedback")
        graph_builder.add_edge("score_feedback", "analyze_scores")
        graph_builder.add_conditional_edges(
            "analyze_scores", self._should_rewrite, {
                "rewrite_feedback": "rewrite_feedback",
                "compare_highlight": "compare_highlight"
            }
        )
        graph_builder.add_edge("rewrite_feedback", "rescore_feedback")
        graph_builder.add_edge("rescore_feedback", "analyze_scores")
        graph_builder.add_edge("compare_highlight", END)
        
        return graph_builder.compile()

    def run(self, original_feedback: str, recipient_id: str, core_values: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        피드백 최적화 그래프를 실행합니다.
        
        Args:
            original_feedback: 원본 피드백 텍스트
            recipient_id: 수용자 ID
            core_values: (선택) 피드백에 반영할 조직의 핵심 가치 리스트
            
        Returns:
            최적화 결과가 담긴 딕셔너리
        """
        logger.info(f"🎯 피드백 최적화 프로세스 시작 (수신자: {recipient_id})")
        
        profile = self.db_conn.get_user_context(recipient_id)
        if not profile:
            error_msg = f"수용자 ID '{recipient_id}'에 대한 프로필을 찾을 수 없습니다."
            logger.error(error_msg)
            return {"error": error_msg}
            
        initial_state: FeedbackOptimizationState = {
            "original": original_feedback,
            "profile": profile,
            "iteration": 0
        }

        if core_values:
            initial_state["core_values"] = core_values
            logger.info(f"✅ 핵심가치 모드 ON: {core_values}")
        
        try:
            final_state = self.graph.invoke(initial_state)
            logger.info("✨ 피드백 최적화가 완료되었습니다!")
            return {
                "original": final_state.get("original"),
                "improved": final_state.get("improved"),
                "comparison_result": final_state.get("comparison_result", [])
            }
        except Exception as e:
            logger.error(f"그래프 실행 중 예외 발생: {e}", exc_info=True)
            return {"error": f"An unexpected error occurred during optimization: {e}"}

if __name__ == "__main__":
    # 사용 예시: FeedbackOptimizer 인스턴스를 생성하고 run 메서드 호출
    # 디버깅이 필요할 경우, optimizer = FeedbackOptimizer(debug_mode=True) 와 같이 인스턴스를 생성하여 사용하세요.
    optimizer = FeedbackOptimizer()
    
    sample_feedback = "프로젝트 마감이 늦어져서 팀에 문제가 되었습니다. 다음에는 더 신경써서 일정을 지켜주세요."
    sample_recipient_id = "kim_min_seo"
    
    logger.info("="*20 + " 기본 최적화 테스트 " + "="*20)
    result = optimizer.run(sample_feedback, sample_recipient_id)
    print("📄 결과:", json.dumps(result, ensure_ascii=False, indent=2))
    
    logger.info("="*20 + " 핵심가치 최적화 테스트 " + "="*20)
    core_values_example = ["성장", "소통", "투명성"]
    result_with_cv = optimizer.run(sample_feedback, sample_recipient_id, core_values=core_values_example)
    print("📄 핵심가치 반영 결과:", json.dumps(result_with_cv, ensure_ascii=False, indent=2)) 