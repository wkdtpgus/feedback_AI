import os
import json
import logging
import difflib
from typing import TypedDict, List, Dict, Any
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
from src.utils.schema import FeedbackOptimizationState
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
# plan_chain 제거 - make_plan 노드 제거로 인해 더 이상 사용되지 않음
rewrite_chain = ChatPromptTemplate.from_template(REWRITE_FEEDBACK_PROMPT) | llm | StrOutputParser()
compare_chain = ChatPromptTemplate.from_template(COMPARE_HIGHLIGHT_PROMPT) | llm | StrOutputParser()

# ===== 그래프 노드 정의 =====

def score_feedback(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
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

def analyze_scores(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
    """점수를 분석하여 개선 필요 여부를 판단하고 구체적인 개선 계획을 생성하는 노드"""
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
        
        # 직접 스코어 분석으로 개선 계획 생성
        final_score = current_scores.get("final_score", 0)
        categories = current_scores.get("categories", [])
        
        # 낮은 점수 항목들을 직접 추출
        low_score_items = []
        
        for category in categories:
            category_name = category.get("category", "Unknown")
            category_total = category.get("total_score", 0)
            items = category.get("items", [])
            
            # 카테고리 총점이 3점 이하이거나 개별 항목이 0점인 경우 개선 필요
            for item in items:
                item_name = item.get("item", "Unknown")
                item_score = item.get("score", 0)
                item_reason = item.get("reason", "")
                
                # 0점 항목은 우선 개선 필요
                if item_score == 0:
                    low_score_items.append({
                        "category": category_name,
                        "item": item_name,
                        "current_score": item_score,
                        "reason": f"현재 0점: {item_reason}",
                        "improvement_direction": _get_improvement_direction(category_name, item_name)
                    })
            
            # 카테고리 총점이 낮은 경우 추가 분석
            if category_total <= 3 and len(items) > 0:
                # 이미 0점 항목으로 추가되지 않은 1점 항목들도 개선 대상으로 포함
                for item in items:
                    item_name = item.get("item", "Unknown")
                    item_score = item.get("score", 0)
                    item_reason = item.get("reason", "")
                    
                    # 1점 항목이고 아직 추가되지 않았다면 추가
                    if item_score == 1 and not any(
                        existing["category"] == category_name and existing["item"] == item_name 
                        for existing in low_score_items
                    ):
                        low_score_items.append({
                            "category": category_name,
                            "item": item_name,
                            "current_score": item_score,
                            "reason": f"카테고리 점수 낮음 ({category_total}/5): {item_reason}",
                            "improvement_direction": _get_improvement_direction(category_name, item_name)
                        })
        
        # 재작성 필요 여부 결정
        needs_rewrite = final_score < 20 and iteration < 2 and len(low_score_items) > 0
        
        new_state = state.copy()
        new_state["needs_rewrite"] = needs_rewrite
        new_state["improvement_plan"] = low_score_items
        
        rewrite_status = "재작성 필요" if needs_rewrite else "재작성 불필요"
        logger.info(f"✅ 분석 완료 - {rewrite_status} (총점: {final_score}) [반복: {iteration}] [개선항목: {len(low_score_items)}]")
        
        # 개선 항목 로깅
        if low_score_items:
            logger.info("📋 개선이 필요한 항목들:")
            for item in low_score_items[:3]:  # 처음 3개만 로깅
                logger.info(f"  - {item['category']}/{item['item']}: {item['current_score']}점")
        
        return new_state
        
    except Exception as e:
        logger.error(f"AnalyzeScores 노드에서 예외 발생: {e}")
        # 안전한 fallback 상태 반환
        new_state = state.copy()
        new_state["needs_rewrite"] = False
        new_state["improvement_plan"] = []
        logger.warning("에러로 인해 재작성 불필요로 설정합니다.")
        return new_state


def _get_improvement_direction(category_name: str, item_name: str) -> str:
    """카테고리와 항목에 따른 구체적인 개선 방향을 제공합니다."""
    improvement_map = {
        # Goal and Outcome Focus
        ("Goal and Outcome Focus", "Result-Centered Expression"): "구체적인 성과 수치와 결과를 포함하여 성과 중심으로 표현하세요.",
        ("Goal and Outcome Focus", "Goal Connection"): "피드백 내용을 명확한 목표나 KPI와 연결하여 설명하세요.",
        ("Goal and Outcome Focus", "Linking Action and Result to Performance Data"): "행동과 결과를 구체적인 성능 데이터로 뒷받침하세요.",
        ("Goal and Outcome Focus", "Behavior-Oriented Language"): "개인 특성보다는 관찰 가능한 행동에 초점을 맞춰 표현하세요.",
        ("Goal and Outcome Focus", "Actionable Guidance"): "실행 가능한 구체적인 개선 방안을 제시하세요.",
        
        # Tone and Manner  
        ("Tone and Manner", "Respectful Language"): "존중하고 전문적인 언어를 사용하며 비난을 피하세요.",
        ("Tone and Manner", "Encouragement/Recognition"): "긍정적인 측면을 인정하고 격려하는 표현을 포함하세요.",
        ("Tone and Manner", "Cooperative Tone"): "협력적이고 대화를 유도하는 어조를 사용하세요.",
        ("Tone and Manner", "Easy to Accept Feedback"): "수용하기 쉬운 형태로 피드백을 구성하세요.",
        ("Tone and Manner", "Fostering Self-Reflection (Nuance)"): "자기 성찰을 유도하는 질문이나 표현을 포함하세요.",
        
        # Specificity and Concreteness
        ("Specificity and Concreteness", "Concrete Examples"): "구체적인 예시와 상황을 포함하여 설명하세요.",
        ("Specificity and Concreteness", "Improvement Point Specification"): "개선이 필요한 점을 명확하고 구체적으로 제시하세요.",
        ("Specificity and Concreteness", "Using Specific Figures/Standards"): "구체적인 수치나 기준을 사용하여 객관성을 높이세요.",
        ("Specificity and Concreteness", "Business Stage Classification"): "업무 단계나 프로젝트 맥락을 고려한 피드백을 제공하세요.",
        ("Specificity and Concreteness", "Avoiding Vague Statements"): "모호한 표현을 피하고 명확한 언어를 사용하세요.",
        
        # Clarity and Structure
        ("Clarity and Structure", "Easy Language Use"): "이해하기 쉬운 명확한 언어를 사용하세요.",
        ("Clarity and Structure", "Logical Flow"): "논리적이고 체계적인 구조로 피드백을 구성하세요.",
        ("Clarity and Structure", "No Overlapping Expression"): "중복되는 표현을 피하고 간결하게 작성하세요.",
        ("Clarity and Structure", "Double Negation Avoidance"): "이중 부정을 피하고 직접적인 표현을 사용하세요.",
        ("Clarity and Structure", "Easy-to-Read Lengthy"): "읽기 쉽도록 적절한 길이와 구조를 유지하세요.",
        
        # Recipient Adaptation
        ("Recipient Adaptation", "Recipient's Role Consideration"): "수신자의 역할과 책임을 고려한 맞춤형 피드백을 제공하세요.",
        ("Recipient Adaptation", "Recipient's Experience Level"): "수신자의 경험 수준에 맞는 언어와 내용을 사용하세요.",
        ("Recipient Adaptation", "Resource Situation Consideration"): "수신자의 자원 상황(시간, 인력, 예산)을 고려하세요.",
        ("Recipient Adaptation", "Task Context Reflection"): "현재 수행 중인 업무 맥락을 반영하세요.",
        ("Recipient Adaptation", "Feedback History Reference"): "과거 피드백 이력을 참고하여 연속성을 유지하세요.",
        
        # Future Orientation and Actionability
        ("Future Orientation and Actionability", "Expression of Expectation"): "미래에 대한 긍정적인 기대를 표현하세요.",
        ("Future Orientation and Actionability", "Presentation of Improvement Ideas"): "구체적이고 실행 가능한 개선 아이디어를 제시하세요.",
        ("Future Orientation and Actionability", "Possibility of Execution"): "실제로 실행 가능한 현실적인 제안을 하세요.",
        ("Future Orientation and Actionability", "Long-term Growth Perspective"): "장기적인 성장 관점에서 피드백을 제공하세요.",
        ("Future Orientation and Actionability", "Strategic Self-Development"): "자기 주도적 성장을 위한 전략적 방향을 제시하세요."
    }
    
    return improvement_map.get((category_name, item_name), f"{item_name} 항목의 점수를 개선하기 위한 구체적인 조치가 필요합니다.")


def rewrite_feedback(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
    """피드백을 재작성하는 노드 (개선 계획을 활용한 직접 개선)"""
    logger.info("✏️ Rewrite 노드 실행중...")
    
    try:
        # 필수 필드 검증
        if "original" not in state or "improvement_plan" not in state or "profile" not in state:
            logger.error("재작성에 필요한 필수 데이터가 누락되었습니다.")
            new_state = state.copy()
            new_state["improved"] = state.get("original", "재작성 실패")
            return new_state
        
        original = state["original"]
        improvement_plan = state["improvement_plan"]
        profile = state["profile"]
        
        # 입력 데이터 검증
        if not original.strip():
            logger.error("원본 피드백이 비어있습니다.")
            new_state = state.copy()
            new_state["improved"] = "피드백 내용이 없어 재작성할 수 없습니다."
            return new_state
        
        # 개선 계획이 비어있는 경우 처리
        if not improvement_plan:
            logger.info("개선 계획이 비어있어 원본 피드백을 유지합니다.")
            new_state = state.copy()
            new_state["improved"] = original
            return new_state
        
        # 새로운 구조의 개선 계획을 텍스트로 변환
        improvement_details = []
        
        logger.info(f"📋 총 {len(improvement_plan)}개의 개선 항목 처리 중...")
        
        for item in improvement_plan:
            category = item.get('category', '알 수 없음')
            item_name = item.get('item', '알 수 없음')
            current_score = item.get('current_score', 0)
            reason = item.get('reason', '개선 필요')
            improvement_direction = item.get('improvement_direction', '구체적인 개선 방향 필요')
            
            improvement_text = f"""
카테고리: {category}
항목: {item_name}
현재 점수: {current_score}점
문제점: {reason}
개선 방향: {improvement_direction}
"""
            improvement_details.append(improvement_text.strip())
            
            logger.info(f"  - {category}/{item_name}: {current_score}점 → 개선 방향 설정됨")
        
        improvement_plan_text = "\n\n".join(improvement_details)
        
        logger.info(f"원본 피드백 길이: {len(original)} 문자")
        logger.info(f"개선이 필요한 항목 수: {len(improvement_plan)}")
        
        # 피드백 재작성 (구체적인 개선 방향 포함)
        improved_feedback = rewrite_chain.invoke({
            "original_feedback": original,
            "improvement_plan": improvement_plan_text,
            "profile": json.dumps(profile, ensure_ascii=False, indent=2)
        })
        
        # 재작성 결과 검증
        if not improved_feedback or len(improved_feedback.strip()) < 10:
            logger.warning("재작성된 피드백이 너무 짧습니다. 원본을 사용합니다.")
            improved_feedback = original
        elif improved_feedback.strip() == original.strip():
            logger.info("재작성 결과가 원본과 동일합니다.")
        else:
            logger.info(f"✅ 피드백 재작성 완료 - 길이: {len(improved_feedback)} 문자")
        
        new_state = state.copy()
        new_state["improved"] = improved_feedback
        
        logger.info("✅ 피드백 재작성 완료 (스코어 기반 직접 개선 계획 적용)")
        return new_state
        
    except Exception as e:
        logger.error(f"Rewrite 노드에서 예외 발생: {e}")
        # 원본 피드백을 개선된 버전으로 사용
        new_state = state.copy()
        new_state["improved"] = state.get("original", "재작성 중 오류 발생")
        return new_state

def rescore_feedback(state: FeedbackOptimizationState) -> FeedbackOptimizationState:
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
def optimize_feedback(original_feedback: str, recipient_id: str) -> Dict[str, Any]:
    """
    피드백 최적화를 실행하는 메인 함수
    
    Args:
        original_feedback: 원본 피드백 텍스트
        recipient_id: 수용자 ID
        
    Returns:
        최적화 결과가 포함된 딕셔너리
    """
    logger.info(f"'{recipient_id}'에 대한 컨텍스트 조회 중...")
    context = mock_db_conn.get_user_context(recipient_id)
    if not context:
        logger.warning(f"'{recipient_id}'에 대한 컨텍스트를 찾을 수 없습니다. 빈 컨텍스트로 진행합니다.")

    initial_state: FeedbackOptimizationState = {
        "original": original_feedback,
        "profile": context,
        "iteration": 0
    }
    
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
    
    sample_recipient_id = "kim_min_seo"
    
    logger.info("🧪 테스트 실행 중...")
    result = optimize_feedback(sample_feedback, sample_recipient_id)
    print("📄 결과:", json.dumps(result, ensure_ascii=False, indent=2)) 