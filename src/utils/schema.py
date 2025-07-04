from typing import List, NotRequired, Any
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

