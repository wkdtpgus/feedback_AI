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
from src.models.feedback_scorer.feedback_scorer import GeminiFeedbackScorer
from src.prompts.feedback_generator_prompts import (
    # IMPROVEMENT_PLAN_PROMPT,  # make_plan 노드 제거로 인해 사용되지 않음
    REWRITE_FEEDBACK_PROMPT,
    ANALYZE_SCORES_PROMPT,
    COMPARE_HIGHLIGHT_PROMPT
)
from src.utils.schema import FeedbackOptimizationState, FeedbackEvaluation
from src.utils.mock_db import MockDB

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("feedback_optimizer")

mock_db_conn = MockDB()

llm = ChatVertexAI(
    model_name="gemini-2.5-flash", 
    temperature=0.0,  
    project=os.getenv("GOOGLE_CLOUD_PROJECT"),
    location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
)

# 분석용 LLM (더 정확한 분석을 위해 낮은 temperature)
analysis_llm = ChatVertexAI(
    model_name="gemini-2.5-flash",
    temperature=0.0,
    project=os.getenv("GOOGLE_CLOUD_PROJECT"),
    location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
)

# ===== 글로벌 스코어러 및 DB 연결 설정 =====
# 스코어러 인스턴스를 한 번만 생성하여 재사용 (성능 최적화)
try:
    # 기본 GeminiFeedbackScorer 사용 (컨텍스트 불필요)
    scorer = GeminiFeedbackScorer(save_results=True)  # 최적화 과정에서 결과 저장 활성화
    logger.info("✅ 피드백 스코어러 초기화 완료")
except Exception as e:
    logger.warning(f"⚠️ 스코어러 초기화 실패: {e}")
    scorer = None

# ===== 스코어링 헬퍼 함수 =====
def score_feedback_safely(feedback_text: str) -> FeedbackEvaluation:
    """
    안전하고 효율적인 피드백 스코어링 함수
    
    Args:
        feedback_text: 평가할 피드백 텍스트
        
    Returns:
        FeedbackEvaluation Pydantic 모델 인스턴스
    """
    if not scorer:
        logger.warning("⚠️ 스코어러가 초기화되지 않았습니다.")
        # 기본 점수 반환 (스키마에 맞게)
        from src.utils.schema import BaseCategoryScore, FeedbackEvaluation
        empty_categories = [
            BaseCategoryScore(category=name, items=[], total_score=0)
            for name in [
                "Goal and Outcome Focus", "Tone and Manner", "Specificity and Concreteness",
                "Clarity and Structure", "Recipient Adaptation", "Future Orientation and Actionability"
            ]
        ]
        return FeedbackEvaluation(
            final_score=0, 
            categories=empty_categories,
            summary="스코어러가 초기화되지 않아 평가를 수행할 수 없습니다."
        )
    
    try:
        # 기존 스코어러의 견고한 스코어링 시스템 활용
        evaluation = scorer.score_feedback(feedback=feedback_text)
        
        if evaluation:
            return evaluation  # Pydantic 모델 객체 직접 반환
        else:
            logger.warning("⚠️ 스코어링 결과가 None입니다.")
            # _create_error_response와 유사한 구조로 반환
            return scorer._create_error_response(feedback_text, "스코어링 결과가 None입니다.")
            
    except Exception as e:
        logger.error(f"⚠️ 스코어링 중 오류 발생: {e}")
        return scorer._create_error_response(feedback_text, str(e))

# ===== 프롬프트 체인 설정 =====
analyze_chain = ChatPromptTemplate.from_template(ANALYZE_SCORES_PROMPT) | analysis_llm | StrOutputParser()
# plan_chain 제거 - make_plan 노드 제거로 인해 더 이상 사용되지 않음
rewrite_chain = ChatPromptTemplate.from_template(REWRITE_FEEDBACK_PROMPT) | llm | StrOutputParser()
compare_chain = ChatPromptTemplate.from_template(COMPARE_HIGHLIGHT_PROMPT) | llm | StrOutputParser()

# ===== 그래프 노드 정의 =====

def score_feedback(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
    """피드백을 평가하여 점수를 매기는 노드 (Gemini-Flash 사용)"""
    logger.info("📊 ScoreFeedback 노드 실행중...")
    
    original_feedback = state["original"]
    
    # 피드백 평가 실행 (기본 스코어러 사용)
    scores = score_feedback_safely(original_feedback)
    
    new_state = state.copy()
    new_state["scores"] = scores
    new_state["iteration"] = state.get("iteration", 0)
    
    logger.info(f"✅ 평가 완료 - 총점: {scores.final_score}")
    return new_state

def analyze_scores(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
    """점수를 분석하여 개선 필요 여부를 판단하고 개선 계획 요약을 전달하는 노드"""
    logger.info("🔍 AnalyzeScores 노드 실행중...")
    
    try:
        # 입력 검증
        if "scores" not in state and "improved_scores" not in state:
            logger.error("점수 데이터가 state에 없습니다.")
            new_state = state.copy()
            new_state["needs_rewrite"] = False
            new_state["improvement_plan"] = ""
            return new_state
        
        # 최신 점수 사용
        current_scores = state.get("improved_scores") or state["scores"]
        iteration = state.get("iteration", 0)
        
        final_score = current_scores.final_score
        improvement_summary = current_scores.summary
        
        # 재작성 필요 여부 결정 (요약 내용이 있고, 점수가 낮고, 반복 횟수가 2 미만)
        needs_rewrite = bool(improvement_summary) and final_score < 20 and iteration < 2
        
        new_state = state.copy()
        new_state["needs_rewrite"] = needs_rewrite
        new_state["improvement_plan"] = improvement_summary if needs_rewrite else ""
        
        rewrite_status = "재작성 필요" if needs_rewrite else "재작성 불필요"
        logger.info(f"✅ 분석 완료 - {rewrite_status} (총점: {final_score}) [반복: {iteration}]")
        
        if needs_rewrite:
            logger.info("📋 개선 계획 요약:")
            logger.info(f"  {improvement_summary}")
        
        return new_state
        
    except Exception as e:
        logger.error(f"AnalyzeScores 노드에서 예외 발생: {e}")
        # 안전한 fallback 상태 반환
        new_state = state.copy()
        new_state["needs_rewrite"] = False
        new_state["improvement_plan"] = ""
        logger.warning("에러로 인해 재작성 불필요로 설정합니다.")
        return new_state


def rewrite_feedback(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
    """피드백을 재작성하는 노드 (개선 계획 요약을 활용)"""
    logger.info("✏️ Rewrite 노드 실행중...")
    
    try:
        # 필수 필드 검증
        if "original" not in state or "improvement_plan" not in state or "profile" not in state:
            logger.error("재작성에 필요한 필수 데이터가 누락되었습니다.")
            new_state = state.copy()
            new_state["improved"] = state.get("original", "재작성 실패")
            return new_state
        
        original = state["original"]
        improvement_plan_summary = state["improvement_plan"] # 이제 문자열
        profile = state["profile"]
        
        # 입력 데이터 검증
        if not original.strip():
            logger.error("원본 피드백이 비어있습니다.")
            new_state = state.copy()
            new_state["improved"] = ""
            return new_state
            
        if not improvement_plan_summary:
            logger.warning("개선 계획이 비어있어 원본 피드백을 그대로 반환합니다.")
            new_state = state.copy()
            new_state["improved"] = original
            return new_state

        logger.info("피드백 재작성 체인 호출...")

        # 개선 계획 요약을 직접 프롬프트에 전달
        core_values_text = ""
        if state.get("core_values"):
            core_values_text = "\\n- " + "\\n- ".join(state["core_values"])

        improved_feedback = rewrite_chain.invoke({
            "feedback": original,
            "profile": json.dumps(profile, ensure_ascii=False),
            "improvement_plan": improvement_plan_summary,
            "core_values": core_values_text
        })
        
        new_state = state.copy()
        new_state["improved"] = improved_feedback
        new_state["iteration"] = state.get("iteration", 0) + 1
        
        logger.info("✅ 재작성 완료!")
        return new_state

    except Exception as e:
        logger.error(f"Rewrite 노드에서 예외 발생: {e}")
        new_state = state.copy()
        new_state["improved"] = state.get("original", "재작성 중 오류 발생")
        return new_state


def rescore_feedback(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
    """개선된 피드백을 다시 평가하는 노드"""
    logger.info("🔁 ReScore 노드 실행중...")
    
    improved_feedback = state["improved"]
    
    # 개선된 피드백 평가 실행
    scores = score_feedback_safely(improved_feedback)
    
    new_state = state.copy()
    new_state["improved_scores"] = scores
    
    logger.info(f"✅ 재평가 완료 - 총점: {scores.final_score}")
    return new_state

def compare_highlight(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
    """Before/After 피드백을 비교하여 시각화하는 노드"""
    logger.info("🔄 CompareHighlight 노드 실행중...")
    
    original = state["original"]
    improved = state.get("improved")  # 개선된 피드백이 없을 수 있음
    
    # 개선된 피드백이 없는 경우 (재작성이 불필요했던 경우)
    if not improved:
        diff_html = f'<div style="padding: 10px; background-color: #e8f5e8; border-left: 4px solid #28a745;"><strong>피드백 품질이 이미 높아 개선이 불필요합니다.</strong><br><br>{original}</div>'
        new_state = state.copy()
        new_state["diff_html"] = diff_html
        logger.info("✅ 비교 시각화 완료 (개선 불필요)")
        return new_state
    
    # 개선된 피드백이 있는 경우 비교 수행
    try:
        # HTML 비교 결과 생성
        diff_html = compare_chain.invoke({
            "original_feedback": original,
            "improved_feedback": improved
        })
        
        # 간단한 difflib을 사용한 백업 비교 (LLM 결과가 실패할 경우)
        if not diff_html or len(diff_html.strip()) < 10:
            diff = list(difflib.unified_diff(
                original.splitlines(keepends=True),
                improved.splitlines(keepends=True),
                fromfile='원본',
                tofile='개선됨',
                lineterm=''
            ))
            diff_html = '<pre>' + '\n'.join(diff) + '</pre>'
    except Exception as e:
        logger.error(f"⚠️ 비교 생성 중 오류: {e}")
        diff_html = f'<div><h3>원본:</h3><p>{original}</p><h3>개선됨:</h3><p>{improved}</p></div>'
    
    new_state = state.copy()
    new_state["diff_html"] = diff_html
    
    logger.info("✅ 비교 시각화 완료")
    return new_state

# ===== 조건부 라우팅 함수 =====
def should_rewrite(state: FeedbackOptimizationState) -> str:
    """재작성이 필요한지 판단하는 라우팅 함수 (make_plan 노드 제거)"""
    needs_rewrite = state.get("needs_rewrite", False)
    iteration = state.get("iteration", 0)
    
    if needs_rewrite and iteration < 2:
        return "rewrite_feedback"  # 바로 rewrite_feedback으로 연결
    else:
        return "compare_highlight"

# ===== 그래프 구성 =====
def create_optimization_graph():
    """피드백 최적화 그래프를 생성하는 함수 (make_plan 노드 제거)"""
    
    graph_builder = StateGraph(FeedbackOptimizationState)
    
    # 노드 추가 (make_plan 노드 제거)
    graph_builder.add_node("score_feedback", score_feedback)
    graph_builder.add_node("analyze_scores", analyze_scores)
    graph_builder.add_node("rewrite_feedback", rewrite_feedback)
    graph_builder.add_node("rescore_feedback", rescore_feedback)
    graph_builder.add_node("compare_highlight", compare_highlight)
    
    # 그래프 플로우 정의
    graph_builder.set_entry_point("score_feedback")
    graph_builder.add_edge("score_feedback", "analyze_scores")
    
    # 조건부 라우팅: 재작성 필요 여부에 따라 분기 (make_plan 제거)
    graph_builder.add_conditional_edges(
        "analyze_scores",
        should_rewrite,
        {
            "rewrite_feedback": "rewrite_feedback",  # 바로 rewrite_feedback으로 연결
            "compare_highlight": "compare_highlight"
        }
    )
    
    # 재작성 플로우 (make_plan 단계 제거)
    graph_builder.add_edge("rewrite_feedback", "rescore_feedback")
    graph_builder.add_edge("rescore_feedback", "analyze_scores")  # 다시 분석으로 돌아가서 반복 여부 확인
    
    # 최종 단계
    graph_builder.add_edge("compare_highlight", END)
    
    return graph_builder.compile()

# 그래프 컴파일
feedback_optimization_graph = create_optimization_graph()

logger.info("🚀 피드백 최적화 LangGraph가 성공적으로 생성되었습니다!")

# ===== 사용 예시 함수 =====
def optimize_feedback(
    original_feedback: str, 
    recipient_id: str,
    core_values: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    피드백 최적화를 실행하는 메인 함수
    
    Args:
        original_feedback: 원본 피드백 텍스트
        recipient_id: 수용자 ID
        core_values: (선택) 피드백에 반영할 조직의 핵심 가치 리스트
        
    Returns:
        최적화 결과가 담긴 딕셔너리
    """
    logger.info("🎯 피드백 최적화 프로세스를 시작합니다...")
    
    # MockDB에서 컨텍스트 조회
    logger.info(f"'{recipient_id}'에 대한 컨텍스트 조회 중...")
    profile = mock_db_conn.get_user_context(recipient_id)
    if not profile:
        logger.error(f"수용자 ID '{recipient_id}'에 대한 프로필을 찾을 수 없습니다.")
        return {"error": "Recipient profile not found."}
        
    # 초기 상태 구성
    initial_state: FeedbackOptimizationState = {
        "original": original_feedback,
        "profile": profile,
        "iteration": 0
    }

    # 핵심가치 모드 ON인 경우, state에 추가
    if core_values:
        initial_state["core_values"] = core_values
        logger.info(f"✅ 핵심가치 모드 ON: {core_values}")
    
    # 그래프 실행
    final_state = feedback_optimization_graph.invoke(initial_state)
    
    logger.info("✨ 피드백 최적화가 완료되었습니다!")
    return {
        "original": final_state["original"],
        "improved": final_state["improved"],
        "diff_html": final_state.get("diff_html", "")
    }

if __name__ == "__main__":
    # 테스트용 예시
    sample_feedback = """
    프로젝트 마감이 늦어져서 팀에 문제가 되었습니다. 
    다음에는 더 신경써서 일정을 지켜주세요.
    """
    
    sample_recipient_id = "kim_min_seo"
    
    logger.info("🧪 테스트 실행 중...")
    result = optimize_feedback(sample_feedback, sample_recipient_id)
    print("📄 결과:", json.dumps(result, ensure_ascii=False, indent=2)) 