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

    # 원본 및 개선된 피드백
    original_feedback: str
    improved_feedback: Optional[str] = None

    # 메서드
    def get_category_scores(self) -> Dict[str, int]:
        """모든 카테고리별 <점수>를 딕셔너리로 반환"""
        return {
            "objective_focus": self.objective_focus.score,
            "positive_tone": self.positive_tone.score,
            "future_orientation": self.future_orientation.score,
            "specificity": self.specificity.score,
            "clarity": self.clarity.score,
            "recipient_adaptation": self.recipient_adaptation.score,
        }

    def get_category_explanations(self) -> Dict[str, str]:
        """모든 카테고리별 <설명>을 딕셔너리로 반환"""
        return {
            "objective_focus": self.objective_focus.explanation,
            "positive_tone": self.positive_tone.explanation,
            "future_orientation": self.future_orientation.explanation,
            "specificity": self.specificity.explanation,
            "clarity": self.clarity.explanation,
            "recipient_adaptation": self.recipient_adaptation.explanation,
        }

    def get_subcriteria_scores(self, category_key: str) -> Dict[str, Dict[str, any]]:
        """특정 카테고리의 세부 항목별 점수와 설명을 반환"""
        if (
            category_key == "objective_focus"
            and self.objective_focus.subcriteria_scores
        ):
            print(
                "objective_focus.subcriteria_scores: ",
                self.objective_focus.subcriteria_scores,
            )
            return self.objective_focus.subcriteria_scores
        elif category_key == "positive_tone" and self.positive_tone.subcriteria_scores:
            print(
                "positive_tone.subcriteria_scores: ",
                self.positive_tone.subcriteria_scores,
            )
            return self.positive_tone.subcriteria_scores
        elif (
            category_key == "future_orientation"
            and self.future_orientation.subcriteria_scores
        ):
            print(
                "future_orientation.subcriteria_scores: ",
                self.future_orientation.subcriteria_scores,
            )
            return self.future_orientation.subcriteria_scores
        elif category_key == "specificity" and self.specificity.subcriteria_scores:
            print(
                "specificity.subcriteria_scores: ", self.specificity.subcriteria_scores
            )
            return self.specificity.subcriteria_scores
        elif category_key == "clarity" and self.clarity.subcriteria_scores:
            print("clarity.subcriteria_scores: ", self.clarity.subcriteria_scores)
            return self.clarity.subcriteria_scores
        elif (
            category_key == "recipient_adaptation"
            and self.recipient_adaptation.subcriteria_scores
        ):
            print(
                "recipient_adaptation.subcriteria_scores: ",
                self.recipient_adaptation.subcriteria_scores,
            )
            return self.recipient_adaptation.subcriteria_scores
        return {}

    def get_score_summary(self) -> str:
        """점수 요약 문자열 반환"""
        category_scores = self.get_category_scores()

        summary = f"총점: {self.total_score}/30\n\n"
        summary += "카테고리별 점수:\n"

        # 카테고리 이름과 설명
        category_names = {
            "objective_focus": "목표 및 결과 중심성",
            "positive_tone": "표현의 톤과 자세",
            "future_orientation": "미래 지향성 및 실행 가능성",
            "specificity": "구체성: 내용, 맥락 측면",
            "clarity": "명확성: 문장/언어 표현 구조",
            "recipient_adaptation": "수용자 맞춤성",
        }

        for key, name in category_names.items():
            category_score = category_scores[key]
            summary += f"- {name}: {category_score}/5\n"

            # 세부 항목별 점수 표시
            # key는 현재 평가 항목(ex: "clarity")
            subcriteria = self.get_subcriteria_scores(key)
            print("subcriteria: ", subcriteria)

            if subcriteria:
                # 부분 점수인 경우(0<점수<5) 어떤 항목이 충족/미충족인지 명확히 표시
                if 0 < category_score < 5:
                    summary += f"  ※ {category_score}개 항목 충족, {5-category_score}개 항목 미충족\n"

                summary += "  세부 항목 점수:\n"  # 세부항목이 존재할 경우 추가

                # 미충족(0점) 항목 먼저 표시하기 위해 점수별로 정렬
                sorted_subcriteria = sorted(
                    subcriteria.items(), key=lambda x: x[1].get("score", 0)
                )

                for (
                    sub_key,
                    sub_data,
                ) in (
                    sorted_subcriteria
                ):  # 각 세부항목(sub_key)과 그에 대한 점수/설명(sub_data) 반복
                    sub_name = sub_data.get(
                        "name", sub_key
                    )  # name: 사람이 읽기 쉬운 이름이 있으면 쓰고, 없으면 sub_key를 그대로 씀
                    sub_score = sub_data.get(
                        "score", "?"
                    )  # score: 점수가 없으면 ? 표시

                    # 점수에 따른 표시 방식 변경
                    if sub_score == 0:
                        summary += f"    - ❌ {sub_name}: {sub_score}점 - 미충족 - {sub_data.get('explanation', '')}\n"
                    elif sub_score == 1:
                        summary += f"    - ✅ {sub_name}: {sub_score}점 - 충족 - {sub_data.get('explanation', '')}\n"
                    else:
                        summary += f"    - {sub_name}: {sub_score}점 - {sub_data.get('explanation', '')}\n"

        summary += "\n강점:\n"
        for strength in self.strengths:
            summary += f"- {strength}\n"

        summary += "\n개선 영역:\n"
        for area in self.improvement_areas:
            summary += f"- {area}\n"

        if self.improved_feedback:
            summary += f"\n개선된 피드백 제안:\n{self.improved_feedback}\n"

        return summary
