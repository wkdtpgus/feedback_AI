"""
피드백 스코어링 데이터 모델
이 모듈은 피드백 스코어링 결과를 저장하기 위한 데이터 모델을 정의.
"""
from typing import Dict, List, Optional
from dataclasses import dataclass

@dataclass
class CriterionScore:
    """6개 카테고리에 대한 개별 기준 점수"""
    score: int  # 0-5 점수
    explanation: str  # 점수에 대한 설명
    subcriteria_scores: Dict[str, Dict[str, any]] = None  # 세부 항목별 점수 및 설명

@dataclass
class FeedbackScoreResult:
    """피드백 스코어링 결과"""
    # 기본 기준 점수
    objective_focus: CriterionScore  # 목표 및 결과 중심성
    positive_tone: CriterionScore  # 표현의 톤과 자세
    future_orientation: CriterionScore  # 미래 지향성 및 실행 가능성
    specificity: CriterionScore  # 구체성: 내용, 맥락 측면
    clarity: CriterionScore  # 명확성: 문장/언어 표현 구조
    recipient_adaptation: CriterionScore  # 수용자 맞춤성
    
    # 종합 정보
    total_score: int  # 0-30 종합 점수
    strengths: List[str]  # 강점 목록
    improvement_areas: List[str]  # 개선 영역 목록
    
    # 원본 피드백
    original_feedback: str
    
    #메서드
    def get_category_scores(self) -> Dict[str, int]:
        """모든 카테고리별 <점수>를 딕셔너리로 반환"""
        return {
            "objective_focus": self.objective_focus.score,
            "positive_tone": self.positive_tone.score,
            "future_orientation": self.future_orientation.score,
            "specificity": self.specificity.score,
            "clarity": self.clarity.score,
            "recipient_adaptation": self.recipient_adaptation.score
        }
    
    def get_category_explanations(self) -> Dict[str, str]:
        """모든 카테고리별 <설명>을 딕셔너리로 반환"""
        return {
            "objective_focus": self.objective_focus.explanation,
            "positive_tone": self.positive_tone.explanation,
            "future_orientation": self.future_orientation.explanation,
            "specificity": self.specificity.explanation,
            "clarity": self.clarity.explanation,
            "recipient_adaptation": self.recipient_adaptation.explanation
        }
    
    def get_subcriteria_scores(self, category_key: str) -> Dict[str, Dict[str, any]]:
        """특정 카테고리의 세부 항목별 점수와 설명을 반환"""
        if category_key == "objective_focus" and self.objective_focus.subcriteria_scores:
            # 디버그 출력 제거
            return self.objective_focus.subcriteria_scores
        elif category_key == "positive_tone" and self.positive_tone.subcriteria_scores:
            # 디버그 출력 제거
            return self.positive_tone.subcriteria_scores
        elif category_key == "future_orientation" and self.future_orientation.subcriteria_scores:
            # 디버그 출력 제거
            return self.future_orientation.subcriteria_scores
        elif category_key == "specificity" and self.specificity.subcriteria_scores:
            # 디버그 출력 제거
            return self.specificity.subcriteria_scores
        elif category_key == "clarity" and self.clarity.subcriteria_scores:
            # 디버그 출력 제거
            return self.clarity.subcriteria_scores
        elif category_key == "recipient_adaptation" and self.recipient_adaptation.subcriteria_scores:
            # 디버그 출력 제거
            return self.recipient_adaptation.subcriteria_scores
        return {}
    
    def get_score_summary(self) -> str:
        """점수 요약 문자열 반환"""
        category_scores = self.get_category_scores()
        
        summary = f"총점: {self.total_score}/30\n\n"
        summary += "카테고리별 점수:\n"
        
        # 카테고리 이름과 점수만 간략히 표시
        category_names = {
            "objective_focus": "목표 및 결과 중심성",
            "positive_tone": "표현의 톤과 자세",
            "future_orientation": "미래 지향성 및 실행 가능성",
            "specificity": "구체성: 내용, 맥락 측면",
            "clarity": "명확성: 문장/언어 표현 구조",
            "recipient_adaptation": "수용자 맞춤성"
        }
        
        for key, name in category_names.items():
            category_score = category_scores[key]
            summary += f"- {name}: {category_score}/5\n"
        
        # 강점과 개선 영역
        summary += "\n강점:\n"
        for strength in self.strengths:
            summary += f"- {strength}\n"
        
        summary += "\n개선 영역:\n"
        for area in self.improvement_areas:
            summary += f"- {area}\n"
        
        return summary
