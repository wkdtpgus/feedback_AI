import os
import json
import logging
import difflib
from typing import TypedDict, List, Dict, Any
from dotenv import load_dotenv

# Langchain 및 Langgraph 관련 임포트
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_vertexai import ChatVertexAI
from langgraph.graph import END, StateGraph
from langchain_core.output_parsers import StrOutputParser

# 프로젝트 내부 모듈 임포트
from src.models.feedback_scorer.feedback_scorer import GeminiFeedbackScorer
from src.prompts.feedback_generator_prompts import (
    IMPROVEMENT_PLAN_PROMPT,
    REWRITE_FEEDBACK_PROMPT,
    ANALYZE_SCORES_PROMPT,
    COMPARE_HIGHLIGHT_PROMPT
)

# .env 파일에서 환경 변수 로드
load_dotenv()

# 스키마에서 FeedbackOptimizationState 임포트
from src.utils.schema import FeedbackOptimizationState

# 타입 별칭 설정 (기존 코드와의 호환성을 위해)
FeedbackState = FeedbackOptimizationState

# ===== 로깅 설정 =====
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("feedback_optimizer")

# ===== LLM 모델 및 스코어러 설정 =====
llm = ChatVertexAI(
    model_name="gemini-2.5-flash", 
    temperature=0.0,  # 최적화용이므로 창의성보다 일관성을 중시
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
    scorer = GeminiFeedbackScorer(save_results=False)  # 최적화 과정에서는 결과 저장 비활성화
    
    logger.info("✅ 피드백 스코어러 초기화 완료")
except Exception as e:
    logger.warning(f"⚠️ 스코어러 초기화 실패: {e}")
    scorer = None

# ===== 스코어링 헬퍼 함수 =====
def score_feedback_safely(feedback_text: str) -> dict:
    """
    안전하고 효율적인 피드백 스코어링 함수
    
    Args:
        feedback_text: 평가할 피드백 텍스트
        
    Returns:
        스코어링 결과 딕셔너리
    """
    if not scorer:
        logger.warning("⚠️ 스코어러가 초기화되지 않았습니다.")
        # 기본 점수 반환
        from src.utils.schema import BaseCategoryScore
        empty_categories = [
            BaseCategoryScore(category=name, items=[], total_score=0)
            for name in [
                "Goal and Outcome Focus", "Tone and Manner", "Specificity and Concreteness",
                "Clarity and Structure", "Recipient Adaptation", "Future Orientation and Actionability"
            ]
        ]
        return {
            "final_score": 0,
            "categories": [cat.__dict__ for cat in empty_categories]
        }
    
    try:
        # 기존 스코어러의 견고한 스코어링 시스템 활용 (단순 피드백 텍스트만 사용)
        evaluation = scorer.score_feedback(feedback=feedback_text)
        
        if evaluation:
            # Pydantic 모델을 딕셔너리로 안전하게 변환
            return evaluation.model_dump() if hasattr(evaluation, 'model_dump') else evaluation.__dict__
        else:
            logger.warning("⚠️ 스코어링 결과가 None입니다.")
            return {"final_score": 0, "categories": []}
            
    except Exception as e:
        logger.error(f"⚠️ 스코어링 중 오류 발생: {e}")
        return {"final_score": 0, "categories": []}

# ===== 프롬프트 체인 설정 =====
analyze_chain = ChatPromptTemplate.from_template(ANALYZE_SCORES_PROMPT) | analysis_llm | StrOutputParser()
plan_chain = ChatPromptTemplate.from_template(IMPROVEMENT_PLAN_PROMPT) | llm | StrOutputParser()
rewrite_chain = ChatPromptTemplate.from_template(REWRITE_FEEDBACK_PROMPT) | llm | StrOutputParser()
compare_chain = ChatPromptTemplate.from_template(COMPARE_HIGHLIGHT_PROMPT) | llm | StrOutputParser()

# ===== 그래프 노드 정의 =====

def score_feedback(state: FeedbackState) -> FeedbackState:
    """피드백을 평가하여 점수를 매기는 노드 (Gemini-Flash 사용)"""
    logger.info("📊 ScoreFeedback 노드 실행중...")
    
    original_feedback = state["original"]
    
    # 피드백 평가 실행 (기본 스코어러 사용)
    scores_dict = score_feedback_safely(original_feedback)
    
    new_state = state.copy()
    new_state["scores"] = scores_dict
    new_state["iteration"] = state.get("iteration", 0)
    
    logger.info(f"✅ 평가 완료 - 총점: {scores_dict.get('final_score', 'N/A')}")
    return new_state

def analyze_scores(state: FeedbackState) -> FeedbackState:
    """점수를 분석하여 개선 필요 여부를 판단하는 노드"""
    logger.info("🔍 AnalyzeScores 노드 실행중...")
    
    try:
        # 입력 검증
        if "scores" not in state and "improved_scores" not in state:
            logger.error("점수 데이터가 state에 없습니다.")
            new_state = state.copy()
            new_state["needs_rewrite"] = False
            new_state["improvement_plan"] = []
            return new_state
        
        # 최신 점수 사용 (개선된 점수가 있으면 개선된 점수, 없으면 원본 점수)
        current_scores = state.get("improved_scores") if state.get("improved_scores") else state["scores"]
        iteration = state.get("iteration", 0)
        
        # 점수 분석 실행
        logger.info("LLM을 통한 점수 분석 시작...")
        analysis_result = analyze_chain.invoke({
            "scores": json.dumps(current_scores, ensure_ascii=False, indent=2),
            "iteration": iteration
        })
        
        # JSON 파싱 시도 (더 견고한 파싱)
        analysis_data = None
        try:
            analysis_data = json.loads(analysis_result)
            logger.info("JSON 파싱 성공")
        except json.JSONDecodeError as json_error:
            logger.warning(f"JSON 파싱 실패: {json_error}")
            # 텍스트에서 키워드 추출 시도
            final_score = current_scores.get("final_score", 0)
            needs_rewrite = final_score < 20 and iteration < 2
            analysis_data = {
                "needs_rewrite": needs_rewrite,
                "total_score": final_score,
                "low_score_categories": [],
                "low_score_items": [],
                "recommendation": f"텍스트 분석 기반 판단: {'재작성 필요' if needs_rewrite else '재작성 불필요'}"
            }
            logger.info(f"Fallback 분석 완료: {analysis_data['recommendation']}")
        
        # 필수 필드 검증 및 기본값 설정
        analysis_data.setdefault("needs_rewrite", False)
        analysis_data.setdefault("low_score_items", [])
        analysis_data.setdefault("total_score", current_scores.get("final_score", 0))
        
        new_state = state.copy()
        new_state["needs_rewrite"] = analysis_data["needs_rewrite"]
        new_state["improvement_plan"] = analysis_data["low_score_items"]
        
        rewrite_status = "재작성 필요" if new_state["needs_rewrite"] else "재작성 불필요"
        logger.info(f"✅ 분석 완료 - {rewrite_status} (총점: {analysis_data['total_score']}) [반복: {iteration}]")
        
        return new_state
        
    except Exception as e:
        logger.error(f"AnalyzeScores 노드에서 예외 발생: {e}")
        # 안전한 fallback 상태 반환
        new_state = state.copy()
        new_state["needs_rewrite"] = False
        new_state["improvement_plan"] = []
        logger.warning("에러로 인해 재작성 불필요로 설정합니다.")
        return new_state

def make_plan(state: FeedbackState) -> FeedbackState:
    """개선 계획을 수립하는 노드"""
    logger.info("📋 MakePlan 노드 실행중...")
    
    try:
        # 필수 필드 검증
        required_fields = ["original", "scores", "profile", "improvement_plan"]
        missing_fields = [field for field in required_fields if field not in state]
        if missing_fields:
            logger.error(f"필수 필드가 누락되었습니다: {missing_fields}")
            new_state = state.copy()
            new_state["plan_txt"] = "개선 계획 생성 실패: 필요한 데이터가 부족합니다."
            return new_state
        
        original = state["original"]
        scores = state["scores"]
        profile = state["profile"]
        improvement_plan = state["improvement_plan"]
        
        # 개선 계획이 비어있는 경우 처리
        if not improvement_plan:
            logger.warning("개선 계획 목록이 비어있습니다.")
            new_state = state.copy()
            new_state["plan_txt"] = "현재 피드백의 품질이 충분하여 특별한 개선 사항이 없습니다."
            return new_state
        
        # 낮은 점수 항목들을 텍스트로 변환
        low_score_items_str = ""
        for item in improvement_plan:
            category = item.get('category', '알 수 없음')
            item_name = item.get('item', '알 수 없음')
            reason = item.get('reason', '개선 필요')
            low_score_items_str += f"- {category}/{item_name}: {reason}\n"
        
        logger.info(f"개선이 필요한 항목 수: {len(improvement_plan)}")
        
        # 개선 계획 생성
        plan_text = plan_chain.invoke({
            "original_feedback": original,
            "scores": json.dumps(scores, ensure_ascii=False, indent=2),
            "profile": json.dumps(profile, ensure_ascii=False, indent=2),
            "low_score_items": low_score_items_str
        })
        
        # 계획 텍스트 검증
        if not plan_text or len(plan_text.strip()) < 10:
            logger.warning("생성된 계획이 너무 짧습니다.")
            plan_text = f"다음 영역의 개선이 필요합니다:\n{low_score_items_str}"
        
        new_state = state.copy()
        new_state["plan_txt"] = plan_text
        
        logger.info("✅ 개선 계획 수립 완료")
        return new_state
        
    except Exception as e:
        logger.error(f"MakePlan 노드에서 예외 발생: {e}")
        # 기본 개선 계획 제공
        new_state = state.copy()
        new_state["plan_txt"] = "예상치 못한 오류로 인해 기본 개선 전략을 적용합니다: 구체성, 명확성, 향후 지향성을 강화하세요."
        return new_state

def rewrite_feedback(state: FeedbackState) -> FeedbackState:
    """피드백을 재작성하는 노드"""
    logger.info("✏️ Rewrite 노드 실행중...")
    
    try:
        # 필수 필드 검증
        if "original" not in state or "plan_txt" not in state or "profile" not in state:
            logger.error("재작성에 필요한 필수 데이터가 누락되었습니다.")
            new_state = state.copy()
            new_state["improved"] = state.get("original", "재작성 실패")
            return new_state
        
        original = state["original"]
        plan_txt = state["plan_txt"]
        profile = state["profile"]
        
        # 입력 데이터 검증
        if not original.strip():
            logger.error("원본 피드백이 비어있습니다.")
            new_state = state.copy()
            new_state["improved"] = "피드백 내용이 없어 재작성할 수 없습니다."
            return new_state
        
        logger.info(f"원본 피드백 길이: {len(original)} 문자")
        logger.info(f"개선 계획 길이: {len(plan_txt)} 문자")
        
        # 피드백 재작성
        improved_feedback = rewrite_chain.invoke({
            "original_feedback": original,
            "improvement_plan": plan_txt,
            "profile": json.dumps(profile, ensure_ascii=False, indent=2)
        })
        
        # 재작성 결과 검증
        if not improved_feedback or len(improved_feedback.strip()) < 10:
            logger.warning("재작성된 피드백이 너무 짧습니다. 원본을 사용합니다.")
            improved_feedback = original
        elif improved_feedback.strip() == original.strip():
            logger.info("재작성 결과가 원본과 동일합니다.")
        
        new_state = state.copy()
        new_state["improved"] = improved_feedback
        
        logger.info("✅ 피드백 재작성 완료")
        return new_state
        
    except Exception as e:
        logger.error(f"Rewrite 노드에서 예외 발생: {e}")
        # 원본 피드백을 개선된 버전으로 사용
        new_state = state.copy()
        new_state["improved"] = state.get("original", "재작성 중 오류 발생")
        return new_state

def rescore_feedback(state: FeedbackState) -> FeedbackState:
    """재작성된 피드백을 재평가하는 노드"""
    logger.info("📊 ReScore 노드 실행중...")
    
    improved_feedback = state["improved"]
    
    # 개선된 피드백 재평가
    improved_scores_dict = score_feedback_safely(improved_feedback)
    
    new_state = state.copy()
    new_state["improved_scores"] = improved_scores_dict
    new_state["iteration"] = state.get("iteration", 0) + 1
    
    logger.info(f"✅ 재평가 완료 - 개선된 총점: {improved_scores_dict.get('final_score', 'N/A')}")
    return new_state

def compare_highlight(state: FeedbackState) -> FeedbackState:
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
def should_rewrite(state: FeedbackState) -> str:
    """재작성이 필요한지 판단하는 라우팅 함수"""
    needs_rewrite = state.get("needs_rewrite", False)
    iteration = state.get("iteration", 0)
    
    if needs_rewrite and iteration < 2:
        return "make_plan"
    else:
        return "compare_highlight"

# ===== 그래프 구성 =====
def create_optimization_graph():
    """피드백 최적화 그래프를 생성하는 함수"""
    
    graph_builder = StateGraph(FeedbackState)
    
    # 노드 추가
    graph_builder.add_node("score_feedback", score_feedback)
    graph_builder.add_node("analyze_scores", analyze_scores)
    graph_builder.add_node("make_plan", make_plan)
    graph_builder.add_node("rewrite_feedback", rewrite_feedback)
    graph_builder.add_node("rescore_feedback", rescore_feedback)
    graph_builder.add_node("compare_highlight", compare_highlight)
    
    # 그래프 플로우 정의
    graph_builder.set_entry_point("score_feedback")
    graph_builder.add_edge("score_feedback", "analyze_scores")
    
    # 조건부 라우팅: 재작성 필요 여부에 따라 분기
    graph_builder.add_conditional_edges(
        "analyze_scores",
        should_rewrite,
        {
            "make_plan": "make_plan",
            "compare_highlight": "compare_highlight"
        }
    )
    
    # 재작성 플로우
    graph_builder.add_edge("make_plan", "rewrite_feedback")
    graph_builder.add_edge("rewrite_feedback", "rescore_feedback")
    graph_builder.add_edge("rescore_feedback", "analyze_scores")  # 다시 분석으로 돌아가서 반복 여부 확인
    
    # 최종 단계
    graph_builder.add_edge("compare_highlight", END)
    
    return graph_builder.compile()

# 그래프 컴파일
feedback_optimization_graph = create_optimization_graph()

logger.info("🚀 피드백 최적화 LangGraph가 성공적으로 생성되었습니다!")

# ===== 사용 예시 함수 =====
def optimize_feedback(original_feedback: str, recipient_profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    피드백 최적화를 실행하는 메인 함수
    
    Args:
        original_feedback: 원본 피드백 텍스트
        recipient_profile: 수용자 프로필 정보
        
    Returns:
        최적화 결과가 포함된 딕셔너리
    """
    initial_state = FeedbackState(
        original=original_feedback,
        profile=recipient_profile,
        iteration=0
    )
    
    logger.info("🎯 피드백 최적화 프로세스를 시작합니다...")
    result = feedback_optimization_graph.invoke(initial_state)
    
    logger.info("✨ 피드백 최적화가 완료되었습니다!")
    return result

if __name__ == "__main__":
    # 테스트용 예시
    sample_feedback = """
    프로젝트 마감이 늦어져서 팀에 문제가 되었습니다. 
    다음에는 더 신경써서 일정을 지켜주세요.
    """
    
    sample_profile = {
        "id": "user123",
        "name": "김개발",
        "role": "주니어 개발자",
        "experience": "1년차",
        "team": "백엔드팀"
    }
    
    logger.info("🧪 테스트 실행 중...")
    # result = optimize_feedback(sample_feedback, sample_profile)
    # print("📄 결과:", json.dumps(result, ensure_ascii=False, indent=2)) 