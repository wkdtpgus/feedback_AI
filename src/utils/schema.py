from typing import List, NotRequired, Any, Dict, Optional
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
import logging

# 로거 설정
logger = logging.getLogger("structure")


# --- Diff 결과 스키마 ---
class DiffResult(TypedDict):
    """텍스트 비교 결과를 나타내는 타입. operation은 'equal', 'insert', 'delete' 중 하나입니다."""
    operation: str
    value: str


# --- 피드백 평가 스키마 ---
class BaseItemScore(BaseModel):
    """(공통) 세부 항목 점수 모델"""

    item: str = Field(description="항목 이름")
    score: int = Field(description="0 또는 1 점수")


class BaseCategoryScore(BaseModel):
    """(공통) 카테고리 점수 모델"""

    category: str = Field(description="카테고리 이름")
    items: List[BaseItemScore] = Field(description="항목별 점수 리스트")
    total_score: int = Field(description="카테고리 총점")

class FeedbackEvaluation(BaseModel):
    """LLM의 JSON 출력을 파싱하기 위한 Pydantic 중간 모델 (GPT 구조와 호환)"""

    final_score: int = Field(description="LLM이 계산한 최종 점수")
    categories: List[BaseCategoryScore] = Field(description="카테고리별 점수")
    summary: str = Field(description="피드백의 강점과 약점에 대한 종합적인 요약", default="")


class FeedbackOptimizationState(TypedDict):
    """
    통합 피드백 처리 상태 (생성 + 최적화)
    
    FeedbackGenerationState와 기존 FeedbackOptimizationState를 통합하여
    두 워크플로우 모두에서 사용할 수 있도록 설계되었습니다.
    
    사용 예시:
    
    # 피드백 생성용
    state: FeedbackOptimizationState = {
        "original": "초기 피드백 내용",
        "feedback_topic": "성과 피드백", 
        "recipient_id": "user123"
    }
    
    # 피드백 최적화용
    state: FeedbackOptimizationState = {
        "original": "기존 피드백 내용",
        "profile": {"role": "개발자", "experience": "3년차"}
    }
    """
    # --- 필수 입력 필드 (공통) ---
    original: str  # 입력 피드백 원문 (initial_feedback와 동일)
    
    # --- 선택적 입력 필드 (워크플로우별 필요) ---
    # 피드백 생성용 필드들
    feedback_topic: NotRequired[str]  # 피드백 주제
    recipient_id: NotRequired[str]    # 수신자 ID
    
    # 피드백 최적화용 필드들  
    profile: NotRequired[Dict[str, Any]]  # 수용자 정보 (직무/경력/팀 등)
    current_tasks: Optional[List[Dict[str, Any]]] # 현재 수행 중인 작업 목록
    core_values: NotRequired[List[str]]   # 피드백에 반영할 조직의 핵심가치 리스트
    
    # --- 공통 처리 과정 필드들 ---
    recipient_context: NotRequired[str]         # 수신자 컨텍스트 정보
    critique: NotRequired[Any]                  # 피드백 비평/평가 결과
    final_feedback: NotRequired[str]            # 최종 생성된 피드백
    generation_logs: NotRequired[List[str]]     # 생성 과정 로그
    db_conn: NotRequired[Any]                   # DB 연결 객체
    
    # --- 최적화 전용 필드들 ---
    scores: NotRequired[FeedbackEvaluation]                # 최초 평가 결과 (30점 만점)
    improvement_plan: NotRequired[str]                     # 개선 계획 요약 (스코어러가 생성)
    improved: NotRequired[str]                             # 개선된 피드백 문장 (final_feedback과 유사)
    improved_scores: NotRequired[FeedbackEvaluation]       # 재평가 결과
    
    # 최고 점수 피드백과 점수를 추적하기 위한 필드
    best_feedback: NotRequired[str]
    best_scores: NotRequired[FeedbackEvaluation]

    # diff_html: NotRequired[str]  # HTML 생성 방식 제거
    comparison_result: NotRequired[List[DiffResult]] # 구조화된 비교 결과로 대체
    needs_rewrite: NotRequired[bool]                       # 재작성 필요 여부 판단
    iteration: NotRequired[int]                            # 반복 횟수 카운터 (최대 2회)

