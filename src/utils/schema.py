from typing import List, NotRequired, Any, Dict, Optional
from typing_extensions import TypedDict
from pydantic import BaseModel, Field


# --- Diff 결과 스키마 ---
class DiffResult(TypedDict):
    """텍스트 비교 결과를 나타내는 타입. operation은 'equal', 'insert', 'delete' 중 하나입니다."""
    operation: str
    value: str


# --- 피드백 평가 스키마 ---
class BaseItemScore(BaseModel):
    """피드백 항목별 점수 모델"""
    item: str = Field(description="평가 항목 이름")
    score: int = Field(description="항목 점수 (0 또는 1)")
    comment: str = Field(description="항목에 대한 코멘트")
    reason: str = Field(description="항목 점수 판단 기준에 대한 설명")


class CategoryScores(BaseModel):
    """카테고리별 총점 및 항목별 점수를 포함하는 모델"""
    category: str = Field(description="카테고리 이름")
    total_score: int = Field(description="카테고리별 총점")
    items: List[BaseItemScore] = Field(description="카테고리 내 세부 항목별 점수")


class FeedbackEvaluation(BaseModel):
    """LLM의 JSON 출력을 파싱하기 위한 Pydantic 중간 모델"""

    feedback_text: str = Field(description="평가 대상이 된 원본 피드백 텍스트")
    final_score: int = Field(description="LLM이 계산한 최종 점수")
    categories: List[CategoryScores] = Field(description="카테고리별 점수")
    summary: str = Field(description="피드백의 강점과 약점에 대한 종합적인 요약", default="")


class FeedbackOptimizationState(TypedDict):
    """피드백 최적화 워크플로우의 상태를 정의합니다."""
    # --- 입력 ---
    original: str                                 # 최적화할 피드백 원문
    profile: NotRequired[Dict[str, Any]]          # 수용자 정보 (직무/경력/팀 등)
    current_tasks: Optional[List[Dict[str, Any]]] # 현재 수행 중인 작업 목록
    core_values: NotRequired[List[str]]           # 피드백에 반영할 조직의 핵심가치 리스트
    
    # --- 평가 및 개선 계획 ---
    scores: NotRequired[FeedbackEvaluation]       # 현재 피드백 평가 결과
    improvement_plan: NotRequired[str]            # 개선 계획 요약 (스코어러가 생성)
    
    # --- 재작성 및 결과 추적 ---
    improved: NotRequired[str]                    # 개선된 피드백 문장
    improved_scores: NotRequired[FeedbackEvaluation]   # 개선된 피드백의 재평가 결과
    best_feedback: NotRequired[str]               # 현재까지 가장 점수가 높은 피드백
    best_scores: NotRequired[FeedbackEvaluation]  # 현재까지 가장 높은 점수
    
    # --- 제어 및 최종 결과 ---
    comparison_result: NotRequired[List[DiffResult]] # 원본과 최종본의 비교 결과
    needs_rewrite: NotRequired[bool]              # 재작성 필요 여부
    iteration: NotRequired[int]                   # 현재 반복 횟수
    status: NotRequired[str]                      # 워크플로우 현재 상태 (e.g., 'initialized', 'completed')
    result: NotRequired[Dict[str, Any]]           # 스코어링 워크플로우의 최종 결과
    workflow_type: NotRequired[str]               # 실행된 워크플로우 타입 (e.g., 'scoring')

