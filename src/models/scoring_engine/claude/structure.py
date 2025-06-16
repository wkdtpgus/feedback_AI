"""
Claude 피드백 스코어링 데이터 모델
이 모듈은 Claude 피드백 스코어링 결과를 저장하기 위한 데이터 모델을 정의합니다.
Pydantic을 사용하여 데이터 검증 및 파싱을 수행합니다.
"""
from typing import List, Dict, Optional
from pydantic import BaseModel, Field


class ItemScore(BaseModel):
    """개별 항목 점수"""
    item: str = Field(description="항목 이름")
    score: int = Field(description="0 또는 1 점수")
    reason: Optional[str] = Field(default=None, description="점수에 대한 설명")


class CategoryScore(BaseModel):
    """카테고리 점수"""
    category: str = Field(description="카테고리 이름")
    items: List[ItemScore] = Field(description="항목별 점수")
    total_score: int = Field(description="카테고리 총점")


class ClaudeFeedbackResult(BaseModel):
    """Claude 피드백 스코어링 결과"""
    feedback_scoring: List[CategoryScore] = Field(description="카테고리별 점수")
    final_score: int = Field(description="최종 점수")
    feedback_text: Optional[str] = Field(default="", description="원본 피드백 텍스트")
    
    def get_category_by_name(self, category_name: str) -> Optional[CategoryScore]:
        """카테고리 이름으로 카테고리 점수 객체 찾기"""
        for category in self.feedback_scoring:
            if category.category == category_name:
                return category
        return None
    
    def get_category_scores(self) -> Dict[str, int]:
        """모든 카테고리별 점수를 딕셔너리로 반환"""
        return {category.category: category.total_score for category in self.feedback_scoring}
    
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
            return {item.item: item.reason or "" for item in category.items}
        return {}
    
    def get_score_summary(self) -> str:
        """점수 요약 문자열 반환"""
        summary = f"총점: {self.final_score}/30\n\n"
        summary += "카테고리별 점수:\n"
        
        # 카테고리 이름과 한글 번역 매핑
        category_translation = {
            "Goal and Outcome Focus": "목표 및 결과 중심성",
            "Goal and Outcome Orientation": "목표 및 결과 중심성",
            "Tone and Attitude of Expression": "표현의 톤과 자세",
            "Specificity: Content and Context": "구체성: 내용 및 맥락",
            "Clarity: Sentence/Language Structure": "명확성: 문장/언어 구조",
            "Recipient Customization": "수용자 맞춤성",
            "Future Orientation and Feasibility": "미래 지향성 및 실행 가능성",
        }
        
        for category in self.feedback_scoring:
            # 카테고리 이름 한글로 번역
            category_name = category_translation.get(category.category, category.category)
            summary += f"- {category_name}: {category.total_score}/5\n"
        
        return summary


class ClaudeResponse(BaseModel):
    """Claude API 응답 결과 모델"""
    success: bool = Field(description="성공 여부")
    scores: Optional[ClaudeFeedbackResult] = Field(default=None, description="점수 결과")
    error: Optional[str] = Field(default=None, description="오류 메시지")
    file_path: Optional[str] = Field(default=None, description="결과 파일 경로")
