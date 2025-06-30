from typing import List 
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


# class BaseFeedbackResult(BaseModel):
#     """공통 결과 모델 (총점/원본 피드백)"""

#     total_score: int = Field(description="총점 (0-30)")
#     original_feedback: str = Field(description="원본 피드백 텍스트")


class FeedbackEvaluation(BaseModel):
    """LLM의 JSON 출력을 파싱하기 위한 Pydantic 중간 모델 (GPT 구조와 호환)"""

    final_score: int = Field(description="LLM이 계산한 최종 점수")
    categories: List[BaseCategoryScore] = Field(description="카테고리별 점수")

