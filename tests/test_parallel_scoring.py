"""
GPT와 Gemini 병렬 피드백 스코어링
두 모델을 동시에 실행하여 100개의 피드백을 평가하고 결과를 저장합니다.

실행 방법:
    프로젝트 루트 디렉토리에서: python -m tests.test_parallel_scoring
"""

import sys
import os
from pathlib import Path
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional

# 프로젝트 루트 디렉토리를 Python 경로에 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
import pandas as pd

# 환경 변수 로드
load_dotenv()

# 스코어링 엔진 임포트
from src.models.archive.feedback_scorer.gpt.gpt_scorer import GPTFeedbackScorer
from src.models.archive.feedback_scorer.claude.claude_scorer import ClaudeFeedbackScorer
from src.models.feedback_scorer.feedback_scorer import GeminiFeedbackScorer

from tests.feedback_examples import get_100_feedback_examples


class ParallelFeedbackScorer:
    """GPT, Gemini, Claude를 병렬로 실행하는 피드백 스코어링 클래스"""

    def __init__(self):
        self.gpt_scorer = None
        self.gemini_scorer = None
        self.claude_scorer = None
        self.initialize_scorers()

    def initialize_scorers(self):
        """스코어링 엔진들을 초기화합니다."""
        print("스코어링 엔진 초기화 중...")

        # GPT 스코어링 엔진 초기화
        try:
            self.gpt_scorer = GPTFeedbackScorer(save_results=False)
            print("✅ GPT 스코어링 엔진 초기화 완료")
        except Exception as e:
            print(f"❌ GPT 스코어링 엔진 초기화 실패: {e}")
            print("- OPENAI_API_KEY 환경 변수를 확인해주세요")

        # Gemini 스코어링 엔진 초기화
        try:
            self.gemini_scorer = GeminiFeedbackScorer()
            print("✅ Gemini 스코어링 엔진 초기화 완료")
        except Exception as e:
            print(f"❌ Gemini 스코어링 엔진 초기화 실패: {e}")
            print("- Google Cloud 환경 변수를 확인해주세요")
            print("  GOOGLE_CLOUD_PROJECT, GOOGLE_APPLICATION_CREDENTIALS")

        # Claude 스코어링 엔진 초기화
        try:
            self.claude_scorer = ClaudeFeedbackScorer(save_results=False)
            print("✅ Claude 스코어링 엔진 초기화 완료")
        except Exception as e:
            print(f"❌ Claude 스코어링 엔진 초기화 실패: {e}")
            print("- ANTHROPIC_API_KEY 환경 변수를 확인해주세요")

    def score_feedback_gpt(self, feedback: str, index: int) -> Dict[str, Any]:
        """GPT로 피드백을 스코어링합니다."""
        try:
            if self.gpt_scorer is None:
                raise Exception("GPT 스코어링 엔진이 초기화되지 않았습니다")

            result = self.gpt_scorer.score_feedback(feedback)

            if result is None:
                raise Exception("GPT 평가 결과가 None입니다")

            # 카테고리별 세부 항목 정보 추출
            categories_detail = {}

            # 각 카테고리의 세부 항목들 추출
            for category_name, category_obj in [
                ("objective_focus", result.objective_focus),
                ("positive_tone", result.positive_tone),
                ("specificity", result.specificity),
                ("clarity", result.clarity),
                ("recipient_adaptation", result.recipient_adaptation),
                ("future_orientation", result.future_orientation),
            ]:
                if category_obj and hasattr(category_obj, "items"):
                    items_detail = []
                    for item in category_obj.items:
                        items_detail.append(
                            {
                                "item": item.item,
                                "score": item.score,
                                "reason": item.reason,
                            }
                        )
                    categories_detail[category_name] = {
                        "category_name": category_obj.category,
                        "total_score": category_obj.total_score,
                        "items": items_detail,
                    }
                else:
                    categories_detail[category_name] = {
                        "category_name": category_name,
                        "total_score": 0,
                        "items": [],
                    }

            return {
                "feedback_index": index,
                "feedback_text": feedback,
                "total_score": result.total_score,
                "objective_focus": (
                    result.objective_focus.total_score if result.objective_focus else 0
                ),
                "positive_tone": (
                    result.positive_tone.total_score if result.positive_tone else 0
                ),
                "specificity": (
                    result.specificity.total_score if result.specificity else 0
                ),
                "clarity": result.clarity.total_score if result.clarity else 0,
                "recipient_adaptation": (
                    result.recipient_adaptation.total_score
                    if result.recipient_adaptation
                    else 0
                ),
                "future_orientation": (
                    result.future_orientation.total_score
                    if result.future_orientation
                    else 0
                ),
                "categories_detail": categories_detail,  # 세부 항목 정보 추가
                "strengths": result.strengths if hasattr(result, "strengths") else "",
                "improvements": (
                    result.improvements if hasattr(result, "improvements") else ""
                ),
                "error": "",
                "model": "GPT",
            }
        except Exception as e:
            return {
                "feedback_index": index,
                "feedback_text": feedback,
                "total_score": 0,
                "objective_focus": 0,
                "positive_tone": 0,
                "specificity": 0,
                "clarity": 0,
                "recipient_adaptation": 0,
                "future_orientation": 0,
                "categories_detail": {},
                "strengths": "",
                "improvements": "",
                "error": str(e),
                "model": "GPT",
            }

    def score_feedback_gemini(self, feedback: str, index: int) -> Dict[str, Any]:
        """Gemini로 피드백을 스코어링합니다."""
        try:
            if self.gemini_scorer is None:
                raise Exception("Gemini 스코어링 엔진이 초기화되지 않았습니다")

            result = self.gemini_scorer.score_feedback(feedback)

            if result is None:
                raise Exception("Gemini 평가 결과가 None입니다")

            # Gemini 결과에서 카테고리별 세부 항목 정보 추출
            categories_detail = {}

            # Gemini는 categories 리스트 구조를 사용
            if hasattr(result, "categories") and result.categories:
                for category in result.categories:
                    # 카테고리 이름을 표준 키로 매핑
                    category_name_lower = category.category.lower()

                    if (
                        "goal" in category_name_lower
                        and "outcome" in category_name_lower
                    ):
                        category_key = "objective_focus"
                    elif (
                        "tone" in category_name_lower
                        and "manner" in category_name_lower
                    ):
                        category_key = "positive_tone"
                    elif (
                        "specificity" in category_name_lower
                        and "concreteness" in category_name_lower
                    ):
                        category_key = "specificity"
                    elif (
                        "clarity" in category_name_lower
                        and "structure" in category_name_lower
                    ):
                        category_key = "clarity"
                    elif (
                        "recipient" in category_name_lower
                        and "adaptation" in category_name_lower
                    ):
                        category_key = "recipient_adaptation"
                    elif (
                        "future" in category_name_lower
                        and "actionability" in category_name_lower
                    ):
                        category_key = "future_orientation"
                    else:
                        # 매핑되지 않는 경우 원본 이름 사용
                        category_key = (
                            category.category.lower()
                            .replace(" ", "_")
                            .replace("and", "")
                            .replace("__", "_")
                            .strip("_")
                        )

                    items_detail = []
                    if hasattr(category, "items") and category.items:
                        for item in category.items:
                            items_detail.append(
                                {
                                    "item": item.item,
                                    "score": item.score,
                                    "reason": item.reason,
                                }
                            )

                    categories_detail[category_key] = {
                        "category_name": category.category,
                        "total_score": category.total_score,
                        "items": items_detail,
                    }

            # 카테고리별 점수 추출 (기본값 0)
            category_scores = {}
            for category in (
                result.categories
                if hasattr(result, "categories") and result.categories
                else []
            ):
                category_name = category.category.lower()

                if "goal" in category_name and "outcome" in category_name:
                    category_scores["objective_focus"] = category.total_score
                elif "tone" in category_name and "manner" in category_name:
                    category_scores["positive_tone"] = category.total_score
                elif "specificity" in category_name and "concreteness" in category_name:
                    category_scores["specificity"] = category.total_score
                elif "clarity" in category_name and "structure" in category_name:
                    category_scores["clarity"] = category.total_score
                elif "recipient" in category_name and "adaptation" in category_name:
                    category_scores["recipient_adaptation"] = category.total_score
                elif "future" in category_name and "actionability" in category_name:
                    category_scores["future_orientation"] = category.total_score

            return {
                "feedback_index": index,
                "feedback_text": feedback,
                "total_score": getattr(
                    result, "final_score", getattr(result, "total_score", 0)
                ),
                "objective_focus": category_scores.get("objective_focus", 0),
                "positive_tone": category_scores.get("positive_tone", 0),
                "specificity": category_scores.get("specificity", 0),
                "clarity": category_scores.get("clarity", 0),
                "recipient_adaptation": category_scores.get("recipient_adaptation", 0),
                "future_orientation": category_scores.get("future_orientation", 0),
                "categories_detail": categories_detail,  # 세부 항목 정보 추가
                "strengths": result.strengths if hasattr(result, "strengths") else "",
                "improvements": (
                    result.improvements if hasattr(result, "improvements") else ""
                ),
                "error": "",
                "model": "Gemini",
            }
        except Exception as e:
            return {
                "feedback_index": index,
                "feedback_text": feedback,
                "total_score": 0,
                "objective_focus": 0,
                "positive_tone": 0,
                "specificity": 0,
                "clarity": 0,
                "recipient_adaptation": 0,
                "future_orientation": 0,
                "categories_detail": {},
                "strengths": "",
                "improvements": "",
                "error": str(e),
                "model": "Gemini",
            }

    def score_feedback_claude(self, feedback: str, index: int) -> Dict[str, Any]:
        """Claude로 피드백을 스코어링합니다."""
        try:
            if self.claude_scorer is None:
                raise Exception("Claude 스코어링 엔진이 초기화되지 않았습니다")

            result = self.claude_scorer.score_feedback(feedback)

            if result is None:
                raise Exception("Claude 평가 결과가 None입니다")

            # Claude 결과에서 카테고리별 세부 항목 정보 추출
            categories_detail = {}

            # Claude는 categories 리스트 구조를 사용 (Gemini와 유사)
            if hasattr(result, "categories") and result.categories:
                for category in result.categories:
                    # 카테고리 이름을 표준 키로 매핑
                    category_name_lower = category.category.lower()

                    if (
                        "goal" in category_name_lower
                        and "outcome" in category_name_lower
                    ):
                        category_key = "objective_focus"
                    elif (
                        "tone" in category_name_lower
                        and "manner" in category_name_lower
                    ):
                        category_key = "positive_tone"
                    elif (
                        "specificity" in category_name_lower
                        and "concreteness" in category_name_lower
                    ):
                        category_key = "specificity"
                    elif (
                        "clarity" in category_name_lower
                        and "structure" in category_name_lower
                    ):
                        category_key = "clarity"
                    elif (
                        "recipient" in category_name_lower
                        and "adaptation" in category_name_lower
                    ):
                        category_key = "recipient_adaptation"
                    elif "future" in category_name_lower and (
                        "actionability" in category_name_lower
                        or "orientation" in category_name_lower
                    ):
                        category_key = "future_orientation"
                    else:
                        # 매핑되지 않는 경우 원본 이름 사용
                        category_key = (
                            category.category.lower()
                            .replace(" ", "_")
                            .replace("and", "")
                            .replace("__", "_")
                            .strip("_")
                        )

                    items_detail = []
                    if hasattr(category, "items") and category.items:
                        for item in category.items:
                            items_detail.append(
                                {
                                    "item": item.item,
                                    "score": item.score,
                                    "reason": item.reason,
                                }
                            )

                    categories_detail[category_key] = {
                        "category_name": category.category,
                        "total_score": category.total_score,
                        "items": items_detail,
                    }

            # 카테고리별 점수 추출 (기본값 0)
            category_scores = {}
            for category in (
                result.categories
                if hasattr(result, "categories") and result.categories
                else []
            ):
                category_name = category.category.lower()

                if "goal" in category_name and "outcome" in category_name:
                    category_scores["objective_focus"] = category.total_score
                elif "tone" in category_name and "manner" in category_name:
                    category_scores["positive_tone"] = category.total_score
                elif "specificity" in category_name and "concreteness" in category_name:
                    category_scores["specificity"] = category.total_score
                elif "clarity" in category_name and "structure" in category_name:
                    category_scores["clarity"] = category.total_score
                elif "recipient" in category_name and "adaptation" in category_name:
                    category_scores["recipient_adaptation"] = category.total_score
                elif "future" in category_name and (
                    "actionability" in category_name or "orientation" in category_name
                ):
                    category_scores["future_orientation"] = category.total_score

            return {
                "feedback_index": index,
                "feedback_text": feedback,
                "total_score": getattr(
                    result, "final_score", getattr(result, "total_score", 0)
                ),
                "objective_focus": category_scores.get("objective_focus", 0),
                "positive_tone": category_scores.get("positive_tone", 0),
                "specificity": category_scores.get("specificity", 0),
                "clarity": category_scores.get("clarity", 0),
                "recipient_adaptation": category_scores.get("recipient_adaptation", 0),
                "future_orientation": category_scores.get("future_orientation", 0),
                "categories_detail": categories_detail,  # 세부 항목 정보 추가
                "strengths": result.strengths if hasattr(result, "strengths") else "",
                "improvements": (
                    result.improvements if hasattr(result, "improvements") else ""
                ),
                "error": "",
                "model": "Claude",
            }
        except Exception as e:
            return {
                "feedback_index": index,
                "feedback_text": feedback,
                "total_score": 0,
                "objective_focus": 0,
                "positive_tone": 0,
                "specificity": 0,
                "clarity": 0,
                "recipient_adaptation": 0,
                "future_orientation": 0,
                "categories_detail": {},
                "strengths": "",
                "improvements": "",
                "error": str(e),
                "model": "Claude",
            }

    def run_parallel_scoring(
        self, max_workers: int = 4
    ) -> Tuple[List[Dict], List[Dict], List[Dict]]:
        """병렬로 피드백 스코어링을 실행합니다."""
        print(f"\n🚀 병렬 피드백 스코어링 시작 (최대 {max_workers}개 스레드)")

        # 피드백 예시 가져오기
        feedback_examples = get_100_feedback_examples()
        print(
            f"총 {len(feedback_examples)}개의 피드백을 GPT, Gemini, Claude로 동시 평가합니다."
        )

        gpt_results = []
        gemini_results = []
        claude_results = []

        start_time = time.time()

        # ThreadPoolExecutor를 사용하여 병렬 처리
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # GPT와 Gemini 작업을 모두 제출
            future_to_info = {}

            for i, feedback in enumerate(feedback_examples, 1):
                # GPT 작업 제출
                if self.gpt_scorer:
                    gpt_future = executor.submit(self.score_feedback_gpt, feedback, i)
                    future_to_info[gpt_future] = ("GPT", i, feedback)

                # Gemini 작업 제출
                if self.gemini_scorer:
                    gemini_future = executor.submit(
                        self.score_feedback_gemini, feedback, i
                    )
                    future_to_info[gemini_future] = ("Gemini", i, feedback)

                # Claude 작업 제출
                if self.claude_scorer:
                    claude_future = executor.submit(
                        self.score_feedback_claude, feedback, i
                    )
                    future_to_info[claude_future] = ("Claude", i, feedback)

            # 결과 수집
            completed_count = 0
            total_tasks = len(future_to_info)

            for future in as_completed(future_to_info):
                model, index, feedback = future_to_info[future]
                completed_count += 1

                try:
                    result = future.result()
                    if model == "GPT":
                        gpt_results.append(result)
                    elif model == "Gemini":
                        gemini_results.append(result)
                    else:  # Claude
                        claude_results.append(result)

                    print(
                        f"[{completed_count}/{total_tasks}] {model} 완료 - 피드백 #{index} (점수: {result['total_score']})"
                    )

                except Exception as e:
                    print(f"❌ {model} 피드백 #{index} 처리 오류: {e}")

                    error_result = {
                        "feedback_index": index,
                        "feedback_text": feedback,
                        "total_score": 0,
                        "objective_focus": 0,
                        "positive_tone": 0,
                        "specificity": 0,
                        "clarity": 0,
                        "recipient_adaptation": 0,
                        "future_orientation": 0,
                        "categories_detail": {},
                        "strengths": "",
                        "improvements": "",
                        "error": str(e),
                        "model": model,
                    }

                    if model == "GPT":
                        gpt_results.append(error_result)
                    elif model == "Gemini":
                        gemini_results.append(error_result)
                    else:  # Claude
                        claude_results.append(error_result)

        end_time = time.time()
        total_time = end_time - start_time

        print(f"\n⏱️ 병렬 처리 완료! 총 소요 시간: {total_time:.2f}초")
        print(f"📊 GPT 결과: {len(gpt_results)}개")
        print(f"📊 Gemini 결과: {len(gemini_results)}개")
        print(f"📊 Claude 결과: {len(claude_results)}개")

        # 결과를 인덱스 순으로 정렬
        gpt_results.sort(key=lambda x: x["feedback_index"])
        gemini_results.sort(key=lambda x: x["feedback_index"])
        claude_results.sort(key=lambda x: x["feedback_index"])

        return gpt_results, gemini_results, claude_results

    def save_results(
        self,
        gpt_results: List[Dict],
        gemini_results: List[Dict],
        claude_results: List[Dict],
    ) -> Tuple[str, str]:
        """결과를 파일로 저장합니다."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 데이터 디렉토리 생성
        os.makedirs("data", exist_ok=True)

        # 스타일링 변수 정의
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(
            start_color="4472C4", end_color="4472C4", fill_type="solid"
        )
        center_alignment = Alignment(horizontal="center", vertical="center")
        border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin"),
        )

        # 통합 Excel 저장
        excel_file = f"data/parallel_scoring_results_{timestamp}.xlsx"

        with pd.ExcelWriter(excel_file, engine="openpyxl") as writer:
            # 1. 통합 비교 시트 (메인 시트)
            if gpt_results or gemini_results or claude_results:
                comparison_data = []

                # 피드백 개수 결정 (셋 중 최대값)
                max_feedback_count = max(
                    len(gpt_results) if gpt_results else 0,
                    len(gemini_results) if gemini_results else 0,
                    len(claude_results) if claude_results else 0,
                )

                # 각 피드백별로 GPT, Gemini, Claude 결과를 카테고리/세부항목별로 비교
                for i in range(max_feedback_count):
                    gpt_result = gpt_results[i] if i < len(gpt_results) else None
                    gemini_result = (
                        gemini_results[i] if i < len(gemini_results) else None
                    )
                    claude_result = (
                        claude_results[i] if i < len(claude_results) else None
                    )

                    feedback_num = (gpt_result or gemini_result or claude_result)[
                        "feedback_index"
                    ]
                    feedback_text = (gpt_result or gemini_result or claude_result)[
                        "feedback_text"
                    ][:100] + "..."

                    # 카테고리별로 데이터 수집
                    categories_to_process = set()
                    if gpt_result and "categories_detail" in gpt_result:
                        categories_to_process.update(
                            gpt_result["categories_detail"].keys()
                        )
                    if gemini_result and "categories_detail" in gemini_result:
                        categories_to_process.update(
                            gemini_result["categories_detail"].keys()
                        )
                    if claude_result and "categories_detail" in claude_result:
                        categories_to_process.update(
                            claude_result["categories_detail"].keys()
                        )

                    for category_key in categories_to_process:
                        # GPT 카테고리 데이터
                        gpt_category = (
                            gpt_result["categories_detail"].get(category_key, {})
                            if gpt_result and "categories_detail" in gpt_result
                            else {}
                        )
                        gpt_category_name = gpt_category.get(
                            "category_name", category_key
                        )
                        gpt_category_score = gpt_category.get("total_score", 0)

                        # Gemini 카테고리 데이터
                        gemini_category = (
                            gemini_result["categories_detail"].get(category_key, {})
                            if gemini_result and "categories_detail" in gemini_result
                            else {}
                        )
                        gemini_category_name = gemini_category.get(
                            "category_name", category_key
                        )
                        gemini_category_score = gemini_category.get("total_score", 0)

                        # Claude 카테고리 데이터
                        claude_category = (
                            claude_result["categories_detail"].get(category_key, {})
                            if claude_result and "categories_detail" in claude_result
                            else {}
                        )
                        claude_category_name = claude_category.get(
                            "category_name", category_key
                        )
                        claude_category_score = claude_category.get("total_score", 0)

                        # 세부 항목들 처리
                        gpt_items = gpt_category.get("items", [])
                        gemini_items = gemini_category.get("items", [])
                        claude_items = claude_category.get("items", [])

                        max_items = max(
                            len(gpt_items), len(gemini_items), len(claude_items)
                        )

                        if max_items == 0:
                            # 세부 항목이 없는 경우
                            comparison_data.append(
                                {
                                    "피드백 번호": feedback_num,
                                    "피드백 내용": feedback_text,
                                    "카테고리": gpt_category_name
                                    or gemini_category_name
                                    or claude_category_name,
                                    "세부 항목": "세부 항목 없음",
                                    "GPT 점수": gpt_category_score,
                                    "Gemini 점수": gemini_category_score,
                                    "Claude 점수": claude_category_score,
                                    "GPT 평가 이유": "세부 항목 데이터 없음",
                                    "Gemini 평가 이유": "세부 항목 데이터 없음",
                                    "Claude 평가 이유": "세부 항목 데이터 없음",
                                }
                            )
                        else:
                            # 세부 항목별로 비교
                            for j in range(max_items):
                                gpt_item = gpt_items[j] if j < len(gpt_items) else {}
                                gemini_item = (
                                    gemini_items[j] if j < len(gemini_items) else {}
                                )
                                claude_item = (
                                    claude_items[j] if j < len(claude_items) else {}
                                )

                                comparison_data.append(
                                    {
                                        "피드백 번호": feedback_num,
                                        "피드백 내용": (
                                            feedback_text if j == 0 else ""
                                        ),  # 첫 번째 행에만 표시
                                        "카테고리": (
                                            (
                                                gpt_category_name
                                                or gemini_category_name
                                                or claude_category_name
                                            )
                                            if j == 0
                                            else ""
                                        ),  # 첫 번째 행에만 표시
                                        "세부 항목": gpt_item.get("item", "")
                                        or gemini_item.get("item", "")
                                        or claude_item.get("item", ""),
                                        "GPT 점수": gpt_item.get("score", 0),
                                        "Gemini 점수": gemini_item.get("score", 0),
                                        "Claude 점수": claude_item.get("score", 0),
                                        "GPT 평가 이유": gpt_item.get("reason", ""),
                                        "Gemini 평가 이유": gemini_item.get(
                                            "reason", ""
                                        ),
                                        "Claude 평가 이유": claude_item.get(
                                            "reason", ""
                                        ),
                                    }
                                )

                if comparison_data:
                    comparison_df = pd.DataFrame(comparison_data)
                    comparison_df.to_excel(writer, sheet_name="통합 비교", index=False)

                    # 통합 비교 시트 스타일링
                    worksheet = writer.sheets["통합 비교"]

                    # 헤더 스타일 적용
                    for col in range(1, len(comparison_df.columns) + 1):
                        cell = worksheet.cell(row=1, column=col)
                        cell.font = header_font
                        cell.fill = header_fill
                        cell.alignment = center_alignment
                        cell.border = border

                    # 데이터 행 스타일 적용
                    for row in range(2, len(comparison_data) + 2):
                        for col in range(1, len(comparison_df.columns) + 1):
                            cell = worksheet.cell(row=row, column=col)
                            cell.border = border
                            # 숫자 컬럼들은 가운데 정렬
                            if col in [
                                1,
                                5,
                                6,
                                7,
                            ]:  # 피드백번호, GPT점수, Gemini점수, Claude점수
                                cell.alignment = center_alignment

                    # 컬럼 너비 조정
                    worksheet.column_dimensions["A"].width = 12  # 피드백 번호
                    worksheet.column_dimensions["B"].width = 35  # 피드백 내용
                    worksheet.column_dimensions["C"].width = 20  # 카테고리
                    worksheet.column_dimensions["D"].width = 25  # 세부 항목
                    worksheet.column_dimensions["E"].width = 10  # GPT 점수
                    worksheet.column_dimensions["F"].width = 12  # Gemini 점수
                    worksheet.column_dimensions["G"].width = 12  # Claude 점수
                    worksheet.column_dimensions["H"].width = 35  # GPT 평가 이유
                    worksheet.column_dimensions["I"].width = 35  # Gemini 평가 이유
                    worksheet.column_dimensions["J"].width = 35  # Claude 평가 이유

            # 2. GPT 전용 탭
            if gpt_results:
                gpt_detailed_data = []

                for result in gpt_results:
                    feedback_num = result["feedback_index"]
                    feedback_text = result["feedback_text"][:100] + "..."

                    if "categories_detail" in result and result["categories_detail"]:
                        for category_key, category_data in result[
                            "categories_detail"
                        ].items():
                            category_name = category_data.get(
                                "category_name", category_key
                            )
                            category_score = category_data.get("total_score", 0)

                            if "items" in category_data and category_data["items"]:
                                for item_data in category_data["items"]:
                                    gpt_detailed_data.append(
                                        {
                                            "피드백 번호": feedback_num,
                                            "피드백 내용": feedback_text,
                                            "카테고리": category_name,
                                            "세부 항목": item_data.get("item", ""),
                                            "GPT 점수": item_data.get("score", 0),
                                            "GPT 평가 이유": item_data.get(
                                                "reason", ""
                                            ),
                                        }
                                    )
                            else:
                                gpt_detailed_data.append(
                                    {
                                        "피드백 번호": feedback_num,
                                        "피드백 내용": feedback_text,
                                        "카테고리": category_name,
                                        "세부 항목": "세부 항목 없음",
                                        "GPT 점수": category_score,
                                        "GPT 평가 이유": "세부 항목 데이터가 없습니다.",
                                    }
                                )

                if gpt_detailed_data:
                    gpt_df = pd.DataFrame(gpt_detailed_data)
                    gpt_df.to_excel(writer, sheet_name="GPT 상세 결과", index=False)

                    # GPT 시트 스타일링
                    worksheet = writer.sheets["GPT 상세 결과"]

                    # 헤더 스타일 적용
                    for col in range(1, len(gpt_df.columns) + 1):
                        cell = worksheet.cell(row=1, column=col)
                        cell.font = header_font
                        cell.fill = header_fill
                        cell.alignment = center_alignment
                        cell.border = border

                    # 데이터 행 스타일 적용
                    for row in range(2, len(gpt_detailed_data) + 2):
                        for col in range(1, len(gpt_df.columns) + 1):
                            cell = worksheet.cell(row=row, column=col)
                            cell.border = border
                            if col in [1, 5]:  # 피드백번호, GPT점수
                                cell.alignment = center_alignment

                    # 컬럼 너비 조정
                    worksheet.column_dimensions["A"].width = 12  # 피드백 번호
                    worksheet.column_dimensions["B"].width = 35  # 피드백 내용
                    worksheet.column_dimensions["C"].width = 20  # 카테고리
                    worksheet.column_dimensions["D"].width = 25  # 세부 항목
                    worksheet.column_dimensions["E"].width = 10  # GPT 점수
                    worksheet.column_dimensions["F"].width = 50  # GPT 평가 이유

            # 3. Gemini 전용 탭
            if gemini_results:
                gemini_detailed_data = []

                for result in gemini_results:
                    feedback_num = result["feedback_index"]
                    feedback_text = result["feedback_text"][:100] + "..."

                    if "categories_detail" in result and result["categories_detail"]:
                        for category_key, category_data in result[
                            "categories_detail"
                        ].items():
                            category_name = category_data.get(
                                "category_name", category_key
                            )
                            category_score = category_data.get("total_score", 0)

                            if "items" in category_data and category_data["items"]:
                                for item_data in category_data["items"]:
                                    gemini_detailed_data.append(
                                        {
                                            "피드백 번호": feedback_num,
                                            "피드백 내용": feedback_text,
                                            "카테고리": category_name,
                                            "세부 항목": item_data.get("item", ""),
                                            "Gemini 점수": item_data.get("score", 0),
                                            "Gemini 평가 이유": item_data.get(
                                                "reason", ""
                                            ),
                                        }
                                    )
                            else:
                                gemini_detailed_data.append(
                                    {
                                        "피드백 번호": feedback_num,
                                        "피드백 내용": feedback_text,
                                        "카테고리": category_name,
                                        "세부 항목": "세부 항목 없음",
                                        "Gemini 점수": category_score,
                                        "Gemini 평가 이유": "세부 항목 데이터가 없습니다.",
                                    }
                                )

                if gemini_detailed_data:
                    gemini_df = pd.DataFrame(gemini_detailed_data)
                    gemini_df.to_excel(
                        writer, sheet_name="Gemini 상세 결과", index=False
                    )

                    # Gemini 시트 스타일링
                    worksheet = writer.sheets["Gemini 상세 결과"]

                    # 헤더 스타일 적용
                    for col in range(1, len(gemini_df.columns) + 1):
                        cell = worksheet.cell(row=1, column=col)
                        cell.font = header_font
                        cell.fill = header_fill
                        cell.alignment = center_alignment
                        cell.border = border

                    # 데이터 행 스타일 적용
                    for row in range(2, len(gemini_detailed_data) + 2):
                        for col in range(1, len(gemini_df.columns) + 1):
                            cell = worksheet.cell(row=row, column=col)
                            cell.border = border
                            if col in [1, 5]:  # 피드백번호, Gemini점수
                                cell.alignment = center_alignment

                    # 컬럼 너비 조정
                    worksheet.column_dimensions["A"].width = 12  # 피드백 번호
                    worksheet.column_dimensions["B"].width = 35  # 피드백 내용
                    worksheet.column_dimensions["C"].width = 20  # 카테고리
                    worksheet.column_dimensions["D"].width = 25  # 세부 항목
                    worksheet.column_dimensions["E"].width = 12  # Gemini 점수
                    worksheet.column_dimensions["F"].width = 50  # Gemini 평가 이유

            # 4. Claude 전용 탭
            if claude_results:
                claude_detailed_data = []

                for result in claude_results:
                    feedback_num = result["feedback_index"]
                    feedback_text = result["feedback_text"][:100] + "..."

                    if "categories_detail" in result and result["categories_detail"]:
                        for category_key, category_data in result[
                            "categories_detail"
                        ].items():
                            category_name = category_data.get(
                                "category_name", category_key
                            )
                            category_score = category_data.get("total_score", 0)

                            if "items" in category_data and category_data["items"]:
                                for item_data in category_data["items"]:
                                    claude_detailed_data.append(
                                        {
                                            "피드백 번호": feedback_num,
                                            "피드백 내용": feedback_text,
                                            "카테고리": category_name,
                                            "세부 항목": item_data.get("item", ""),
                                            "Claude 점수": item_data.get("score", 0),
                                            "Claude 평가 이유": item_data.get(
                                                "reason", ""
                                            ),
                                        }
                                    )
                            else:
                                claude_detailed_data.append(
                                    {
                                        "피드백 번호": feedback_num,
                                        "피드백 내용": feedback_text,
                                        "카테고리": category_name,
                                        "세부 항목": "세부 항목 없음",
                                        "Claude 점수": category_score,
                                        "Claude 평가 이유": "세부 항목 데이터가 없습니다.",
                                    }
                                )

                if claude_detailed_data:
                    claude_df = pd.DataFrame(claude_detailed_data)
                    claude_df.to_excel(
                        writer, sheet_name="Claude 상세 결과", index=False
                    )

                    # Claude 시트 스타일링
                    worksheet = writer.sheets["Claude 상세 결과"]

                    # 헤더 스타일 적용
                    for col in range(1, len(claude_df.columns) + 1):
                        cell = worksheet.cell(row=1, column=col)
                        cell.font = header_font
                        cell.fill = header_fill
                        cell.alignment = center_alignment
                        cell.border = border

                    # 데이터 행 스타일 적용
                    for row in range(2, len(claude_detailed_data) + 2):
                        for col in range(1, len(claude_df.columns) + 1):
                            cell = worksheet.cell(row=row, column=col)
                            cell.border = border
                            if col in [1, 5]:  # 피드백번호, Claude점수
                                cell.alignment = center_alignment

                    # 컬럼 너비 조정
                    worksheet.column_dimensions["A"].width = 12  # 피드백 번호
                    worksheet.column_dimensions["B"].width = 35  # 피드백 내용
                    worksheet.column_dimensions["C"].width = 20  # 카테고리
                    worksheet.column_dimensions["D"].width = 25  # 세부 항목
                    worksheet.column_dimensions["E"].width = 12  # Claude 점수
                    worksheet.column_dimensions["F"].width = 50  # Claude 평가 이유

        print(f"📊 엑셀 파일 저장: {excel_file}")

        # CSV도 간단하게 저장
        if gpt_results or gemini_results or claude_results:
            combined_results = []
            if gpt_results:
                # categories_detail을 제외한 기본 정보만 저장 (크기 문제 방지)
                for result in gpt_results:
                    basic_result = {
                        k: v for k, v in result.items() if k != "categories_detail"
                    }
                    combined_results.append(basic_result)
            if gemini_results:
                for result in gemini_results:
                    basic_result = {
                        k: v for k, v in result.items() if k != "categories_detail"
                    }
                    combined_results.append(basic_result)
            if claude_results:
                for result in claude_results:
                    basic_result = {
                        k: v for k, v in result.items() if k != "categories_detail"
                    }
                    combined_results.append(basic_result)

            combined_df = pd.DataFrame(combined_results)
            combined_csv = f"data/parallel_combined_results_{timestamp}.csv"
            combined_df.to_csv(combined_csv, index=False, encoding="utf-8-sig")
            return combined_csv, excel_file

        return "", excel_file


def run_parallel_feedback_scoring(max_workers: int = 4) -> Tuple[str, str]:
    """병렬 피드백 스코어링을 실행하는 메인 함수"""
    print("=" * 60)
    print("GPT, Gemini, Claude 병렬 피드백 스코어링 시작")
    print("=" * 60)

    # 스코어링 실행
    scorer = ParallelFeedbackScorer()

    # 초기화 확인
    if not scorer.gpt_scorer and not scorer.gemini_scorer and not scorer.claude_scorer:
        print("❌ 모든 스코어링 엔진 초기화에 실패했습니다.")
        print("환경 변수를 확인해주세요.")
        return "", ""

    if not scorer.gpt_scorer:
        print("⚠️ GPT 스코어링 엔진이 비활성화됩니다.")

    if not scorer.gemini_scorer:
        print("⚠️ Gemini 스코어링 엔진이 비활성화됩니다.")

    if not scorer.claude_scorer:
        print("⚠️ Claude 스코어링 엔진이 비활성화됩니다.")

    # 병렬 스코어링 실행
    gpt_results, gemini_results, claude_results = scorer.run_parallel_scoring(
        max_workers
    )

    # 결과 저장
    csv_file, excel_file = scorer.save_results(
        gpt_results, gemini_results, claude_results
    )

    # 결과 요약 출력
    print("\n" + "=" * 60)
    print("📋 병렬 스코어링 결과 요약")
    print("=" * 60)

    if gpt_results:
        gpt_successful = len([r for r in gpt_results if not r["error"]])
        gpt_avg_score = (
            sum(r["total_score"] for r in gpt_results) / len(gpt_results)
            if gpt_results
            else 0
        )
        print(f"🤖 GPT 결과:")
        print(f"   - 총 평가: {len(gpt_results)}개")
        print(f"   - 성공: {gpt_successful}개")
        print(f"   - 실패: {len(gpt_results) - gpt_successful}개")
        print(f"   - 평균 점수: {gpt_avg_score:.2f}")

    if gemini_results:
        gemini_successful = len([r for r in gemini_results if not r["error"]])
        gemini_avg_score = (
            sum(r["total_score"] for r in gemini_results) / len(gemini_results)
            if gemini_results
            else 0
        )
        print(f"🔮 Gemini 결과:")
        print(f"   - 총 평가: {len(gemini_results)}개")
        print(f"   - 성공: {gemini_successful}개")
        print(f"   - 실패: {len(gemini_results) - gemini_successful}개")
        print(f"   - 평균 점수: {gemini_avg_score:.2f}")

    if claude_results:
        claude_successful = len([r for r in claude_results if not r["error"]])
        claude_avg_score = (
            sum(r["total_score"] for r in claude_results) / len(claude_results)
            if claude_results
            else 0
        )
        print(f"🎭 Claude 결과:")
        print(f"   - 총 평가: {len(claude_results)}개")
        print(f"   - 성공: {claude_successful}개")
        print(f"   - 실패: {len(claude_results) - claude_successful}개")
        print(f"   - 평균 점수: {claude_avg_score:.2f}")

    if csv_file and excel_file:
        print(f"\n📁 결과 파일:")
        print(f"   - CSV: {csv_file}")
        print(f"   - Excel: {excel_file}")

    return csv_file, excel_file


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="GPT, Gemini, Claude 병렬 피드백 스코어링"
    )
    parser.add_argument(
        "--workers", type=int, default=4, help="최대 워커 스레드 수 (기본값: 4)"
    )

    args = parser.parse_args()

    try:
        csv_file, excel_file = run_parallel_feedback_scoring(max_workers=args.workers)

        if csv_file and excel_file:
            print("\n✅ 병렬 스코어링이 성공적으로 완료되었습니다!")
        else:
            print("\n❌ 병렬 스코어링 중 오류가 발생했습니다.")

    except KeyboardInterrupt:
        print("\n⚠️ 사용자에 의해 중단되었습니다.")
    except Exception as e:
        print(f"\n❌ 예상치 못한 오류 발생: {e}")
        import traceback

        traceback.print_exc()
