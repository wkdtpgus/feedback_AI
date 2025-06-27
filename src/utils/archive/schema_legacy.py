from typing import List, Dict, Optional
from pydantic import BaseModel, Field

from src.utils.schema import BaseCategoryScore  # type: ignore

# Note: BaseCategoryScore is defined in the active utils.structure module.

# ---------------------------------------------------------------------------
# Legacy feedback result models for GPT & Claude (Deprecated)
# ---------------------------------------------------------------------------


class BaseFeedbackResult(BaseModel):
    """Deprecated 공통 결과 모델 (총점/원본 피드백)"""

    total_score: int = Field(description="총점 (0-30)")
    original_feedback: str = Field(description="원본 피드백 텍스트")


class GPTFeedbackResult(BaseFeedbackResult):
    """GPT 모델 피드백 결과 (보존용)"""

    objective_focus: BaseCategoryScore
    positive_tone: BaseCategoryScore
    future_orientation: BaseCategoryScore
    specificity: BaseCategoryScore
    clarity: BaseCategoryScore
    recipient_adaptation: BaseCategoryScore


class ClaudeFeedbackResult(BaseFeedbackResult):
    """Claude 모델 피드백 결과 (보존용)"""

    categories: List[BaseCategoryScore] = Field(description="카테고리별 점수")
    success: bool = Field(default=True, description="분석 성공 여부")
    error: Optional[str] = Field(default=None, description="오류 메시지")
    final_score: Optional[int] = Field(
        default=None, description="최종 점수 (total_score와 동일, 호환성 유지용)"
    )
