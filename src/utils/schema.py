from typing import List, NotRequired, Any, Dict
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
import logging

# 로거 설정
logger = logging.getLogger("structure")


class BaseItemScore(BaseModel):
    """(공통) 세부 항목 점수 모델"""

    item: str = Field(description="항목 이름")
    score: int = Field(description="0 또는 1 점수")
    # 이유 설명 부분 제거 필요
    reason: str = Field(description="점수에 대한 설명")


class BaseCategoryScore(BaseModel):
    """(공통) 카테고리 점수 모델"""

    category: str = Field(description="카테고리 이름")
    items: List[BaseItemScore] = Field(description="항목별 점수 리스트")
    total_score: int = Field(description="카테고리 총점")

class FeedbackEvaluation(BaseModel):
    """LLM의 JSON 출력을 파싱하기 위한 Pydantic 중간 모델 (GPT 구조와 호환)"""

    final_score: int = Field(description="LLM이 계산한 최종 점수")
    categories: List[BaseCategoryScore] = Field(description="카테고리별 점수")

class FeedbackGenerationState(TypedDict):
    """
    피드백 생성 및 개선 과정을 위한 상태를 정의하는 TypedDict입니다.
    그래프 실행 시점에 반드시 제공되어야 하는 필수 필드와,
    그래프 실행 과정에서 생성되는 선택적 필드로 구성됩니다.
    """
    # --- 필수 입력 필드 ---
    feedback_topic: str
    recipient_id: str
    initial_feedback: str

    # --- 선택적/과정 필드 ---
    recipient_context: NotRequired[str]
    critique: NotRequired[Any]
    final_feedback: NotRequired[str]
    generation_logs: NotRequired[List[str]]
    db_conn: NotRequired[Any]

class FeedbackOptimizationState(TypedDict, total=False):
    """
    피드백 최적화 프로세스를 위한 상태 관리
    LangGraph 기반 피드백 개선 워크플로우에서 사용됩니다.
    """
    # 필수 입력 필드
    original: str  # 입력 피드백 원문
    profile: Dict[str, Any]  # 수용자 정보 (직무/경력/팀 등)
    
    # 프로세스 중 생성되는 필드들
    scores: Dict[str, Any]  # 최초 평가 결과 (30점 만점)
    improvement_plan: List[Dict[str, str]]  # 낮은 카테고리 목록 + 개선 사유
    plan_txt: str  # LLM에 전달할 개선 전략 텍스트
    improved: str  # 개선된 피드백 문장
    improved_scores: Dict[str, Any]  # 재평가 결과
    diff_html: str  # Before/After 비교 시각화용 HTML
    needs_rewrite: bool  # 재작성 필요 여부 판단
    iteration: int  # 반복 횟수 카운터 (최대 2회)

