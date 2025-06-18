"""
피드백 스코어링 공통 데이터 모델
이 모듈은 GPT와 Claude 모델이 공통으로 사용하는 피드백 스코어링 데이터 모델을 정의합니다.
"""
from typing import Dict, List, Any
from pydantic import BaseModel, Field


class SubcriterionScore(BaseModel):
    """세부 항목 점수 및 설명"""
    score: int = Field(description="세부 항목 점수 (0 또는 1)")
    reason: str = Field(description="세부 항목 평가 설명")


class CategoryScore(BaseModel):
    """카테고리 점수 및 설명"""
    score: int = Field(description="카테고리 점수 (0-5)")
    reason: str = Field(description="카테고리 평가 설명")
    items: Dict[str, SubcriterionScore] = Field(description="세부 항목별 점수 및 설명")


class FeedbackEvaluation(BaseModel):
    """피드백 평가 결과"""
    total_score: int = Field(description="총점 (0-30)")
    categories: Dict[str, CategoryScore] = Field(description="카테고리별 점수 및 설명")
    interpretation: str = Field(description="종합 평가 의견")

