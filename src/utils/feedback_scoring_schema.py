"""
피드백 스코어링 공통 데이터 모델
이 모듈은 GPT와 Claude 모델이 공통으로 사용하는 피드백 스코어링 데이터 모델을 정의합니다.
"""
from typing import List
from pydantic import BaseModel, Field

class ItemScore(BaseModel):
    """세부 항목 평가 모델"""
    item: str = Field(description="세부 항목 이름")
    score: int = Field(description="점수 (0-1)")
    reason: str = Field(description="점수 근거")

class FeedbackCategory(BaseModel):
    """카테고리별 평가 모델"""
    category: str = Field(description="카테고리 이름")
    total_score: int = Field(description="카테고리 총점 (0-5)")
    items: List[ItemScore] = Field(description="세부 항목별 점수 및 근거")

class FeedbackEvaluation(BaseModel):
    """
    GPT 모델이 반환해야 하는 전체 피드백 평가 JSON 구조.
    Claude 모델의 출력 형식과 통일됨.
    """
    final_score: int = Field(description="총점 (0-30)", alias="final_score")
    categories: List[FeedbackCategory] = Field(description="카테고리별 점수 및 설명 목록")
    interpretation: str = Field(description="종합 평가 의견")
