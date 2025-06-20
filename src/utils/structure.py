"""
피드백 스코어링 통합 구조 모듈 (Unified Feedback Scorer)

이 모듈은 Claude와 GPT 모델의 피드백 스코어링 결과를 위한 통합 데이터 구조를 제공합니다.
기존 분리된 구조를 통합하여 코드 중복을 제거하고 유지보수성을 향상시킵니다.

두 모델(Claude, GPT)의 결과 구조를 통합하고 호환성 레이어를 제공합니다.
"""

from typing import Dict, List, Optional, Union, Any
from pydantic import BaseModel, Field
from abc import ABC


# --- 기본 데이터 모델 (공통) ---

class BaseItemScore(BaseModel):
    """(공통) 세부 항목 점수 모델"""
    item: str = Field(description="항목 이름")
    score: int = Field(description="0 또는 1 점수")
    reason: str = Field(description="점수에 대한 설명")

class BaseCategoryScore(BaseModel):
    """(공통) 카테고리 점수 모델"""
    category: str = Field(description="카테고리 이름")
    items: List[BaseItemScore] = Field(description="항목별 점수 리스트")
    total_score: int = Field(description="카테고리 총점")

class FeedbackEvaluation(BaseModel):
    """LLM의 JSON 출력을 파싱하기 위한 Pydantic 중간 모델"""
    categories: List[BaseCategoryScore] = Field(description="카테고리별 점수")
    final_score: int = Field(description="LLM이 계산한 최종 점수")


# --- 최종 결과 데이터 모델 ---

class BaseFeedbackResult(BaseModel, ABC):
    """피드백 결과의 공통 기반 모델 (추상 클래스)"""
    total_score: int = Field(description="총점 (0-30)")
    original_feedback: str = Field(description="원본 피드백 텍스트")


class GPTFeedbackResult(BaseFeedbackResult):
    """GPT 모델의 피드백 스코어링 결과 (명시적 속성 기반 구조)"""
    objective_focus: BaseCategoryScore
    positive_tone: BaseCategoryScore
    future_orientation: BaseCategoryScore
    specificity: BaseCategoryScore
    clarity: BaseCategoryScore
    recipient_adaptation: BaseCategoryScore

    def get_category_scores(self) -> Dict[str, int]:
        """모든 카테고리별 점수를 딕셔너리로 반환"""
        return {
            "objective_focus": self.objective_focus.total_score,
            "positive_tone": self.positive_tone.total_score,
            "future_orientation": self.future_orientation.total_score,
            "specificity": self.specificity.total_score,
            "clarity": self.clarity.total_score,
            "recipient_adaptation": self.recipient_adaptation.total_score
        }
    
    def get_score_summary(self) -> str:
        """점수 요약 문자열 반환"""
        summary = f"총점: {self.total_score}/30\n\n"
        summary += "카테고리별 점수:\n"
        
        # 카테고리 이름과 점수 매핑
        category_names = {
            "objective_focus": "목표 및 결과 중심성",
            "positive_tone": "표현의 톤과 자세",
            "future_orientation": "미래 지향성 및 실행 가능성",
            "specificity": "구체성: 내용, 맥락 측면",
            "clarity": "명확성: 문장/언어 표현 구조",
            "recipient_adaptation": "수용자 맞춤성"
        }
        
        category_scores = self.get_category_scores()
        for key, name in category_names.items():
            category_score = category_scores[key]
            summary += f"- {name}: {category_score}/5\n"
        
        return summary
    
    def get_category_explanations(self) -> Dict[str, str]:
        """모든 카테고리별 설명을 딕셔너리로 반환"""
        return {
            "objective_focus": self.objective_focus.category,
            "positive_tone": self.positive_tone.category,
            "future_orientation": self.future_orientation.category,
            "specificity": self.specificity.category,
            "clarity": self.clarity.category,
            "recipient_adaptation": self.recipient_adaptation.category
        }


class ClaudeFeedbackResult(BaseFeedbackResult):
    """Claude 모델의 피드백 스코어링 결과 (리스트 기반 구조)"""
    categories: List[BaseCategoryScore] = Field(description="카테고리별 점수")
    success: bool = Field(default=True, description="분석 성공 여부")
    error: Optional[str] = Field(default=None, description="오류 메시지")
    final_score: Optional[int] = Field(default=None, description="최종 점수 (total_score와 동일, 호환성 유지용)")
    
    def __init__(self, **data):
        super().__init__(**data)
        # total_score와 final_score 동기화
        if self.final_score is None and hasattr(self, 'total_score'):
            self.final_score = self.total_score
        elif self.total_score is None and hasattr(self, 'final_score') and self.final_score is not None:
            self.total_score = self.final_score
    
    def get_category_by_name(self, category_name: str) -> Optional[BaseCategoryScore]:
        """카테고리 이름으로 카테고리 점수 객체 찾기"""
        for category in self.categories:
            if category.category == category_name:
                return category
        return None
    
    def get_category_scores(self) -> Dict[str, int]:
        """모든 카테고리별 점수를 딕셔너리로 반환"""
        return {category.category: category.total_score for category in self.categories}
    
    def get_item_scores(self, category_name: str) -> Dict[str, int]:
        """특정 카테고리의 항목별 점수를 딕셔너리로 반환"""
        category = self.get_category_by_name(category_name)
        if category:
            return {item.item: item.score for item in category.items}
        return {}
    
    def get_item_reasons(self, category_name: str) -> Dict[str, str]:
        """특정 카테고리의 항목별 이유를 딕셔너리로 반환"""
        category = self.get_category_by_name(category_name)
        if category:
            return {item.item: item.reason for item in category.items}
        return {}
    
    def get_score_summary(self) -> str:
        """점수 요약 문자열 반환"""
        summary = f"총점: {self.total_score}/30\n\n"
        summary += "카테고리별 점수:\n"
        
        for category in self.categories:
            summary += f"- {category.category}: {category.total_score}/5\n"
        
        return summary


# --- 호환성 변환 함수 ---

def convert_gpt_to_unified(gpt_result: Any) -> GPTFeedbackResult:
    """기존 GPT 결과 객체를 통합 구조의 GPTFeedbackResult로 변환"""
    # 기존 GPT 결과가 dataclass 기반이므로 필요한 변환 수행
    # 각 카테고리별로 BaseCategoryScore 객체 생성
    
    def create_category_score(criterion, name):
        # 기존 items를 BaseItemScore 리스트로 변환
        items_list = []
        
        # criterion.items가 있는지 확인
        if hasattr(criterion, 'items') and criterion.items is not None:
            # 딕셔너리인 경우 (기존 구조)
            if isinstance(criterion.items, dict):
                for item_name, item_data in criterion.items.items():
                    items_list.append(BaseItemScore(
                        item=item_name,
                        score=item_data.score,
                        reason=item_data.reason
                    ))
            # 리스트인 경우 (새 구조)
            elif isinstance(criterion.items, list):
                for item in criterion.items:
                    # 각 항목이 BaseItemScore 또는 유사한 구조인지 확인
                    if hasattr(item, 'item') and hasattr(item, 'score') and hasattr(item, 'reason'):
                        items_list.append(BaseItemScore(
                            item=item.item,
                            score=item.score,
                            reason=item.reason
                        ))
        
        # 점수 계산 방식 확인
        category_score = criterion.score if hasattr(criterion, 'score') else \
                         criterion.total_score if hasattr(criterion, 'total_score') else 0
        
        return BaseCategoryScore(
            category=name,
            total_score=category_score,
            items=items_list
        )
    
    # 통합 구조의 GPTFeedbackResult 객체 생성
    return GPTFeedbackResult(
        objective_focus=create_category_score(gpt_result.objective_focus, "목표 및 결과 중심성"),
        positive_tone=create_category_score(gpt_result.positive_tone, "표현의 톤과 자세"),
        future_orientation=create_category_score(gpt_result.future_orientation, "미래 지향성 및 실행 가능성"),
        specificity=create_category_score(gpt_result.specificity, "구체성: 내용, 맥락 측면"),
        clarity=create_category_score(gpt_result.clarity, "명확성: 문장/언어 표현 구조"),
        recipient_adaptation=create_category_score(gpt_result.recipient_adaptation, "수용자 맞춤성"),
        total_score=gpt_result.total_score,
        original_feedback=gpt_result.original_feedback
    )


def convert_claude_to_unified(claude_result: Any) -> ClaudeFeedbackResult:
    """기존 Claude 결과 객체를 통합 구조의 ClaudeFeedbackResult로 변환"""
    # 각 카테고리를 BaseCategoryScore로 변환
    categories = []
    
    for category in claude_result.categories:
        # 각 항목을 BaseItemScore로 변환
        items = []
        for item in category.items:
            items.append(BaseItemScore(
                item=item.item,
                score=item.score,
                reason=item.reason or ""
            ))
        
        categories.append(BaseCategoryScore(
            category=category.category,
            total_score=category.total_score,
            items=items
        ))
    
    # 통합 구조의 ClaudeFeedbackResult 객체 생성
    return ClaudeFeedbackResult(
        categories=categories,
        total_score=claude_result.final_score,
        original_feedback=claude_result.original_feedback or "",
        success=claude_result.success,
        error=claude_result.error
    )