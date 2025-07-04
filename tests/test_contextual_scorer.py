import unittest
from unittest.mock import patch
import os
import sys
from dotenv import load_dotenv

# --- 경로 설정 ---
# 이 스크립트를 직접 실행할 때 'src' 모듈을 찾을 수 있도록 프로젝트 루트를 Python 경로에 추가합니다.
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# .env 파일의 절대 경로를 명시적으로 지정하여 로드합니다.
dotenv_path = os.path.join(project_root, '.env')
load_dotenv(dotenv_path=dotenv_path)
# --- 경로 설정 끝 ---

from src.models.feedback_scorer.feedback_scorer import ContextualGeminiFeedbackScorer
from tests.context_data_examples import get_mock_context
from tests.feedback_examples import FEEDBACK_EXAMPLE_CONTEXTUAL
from src.utils.schema import FeedbackEvaluation
from src.utils.label_translation import translate_category, translate_item

# 이 테스트는 실제 API를 호출하므로, CI 환경 등에서 실행되지 않도록 마킹할 수 있습니다.
# 예: @unittest.skipIf(os.getenv("CI") == "true", "Skipping API call tests in CI environment")
class TestContextualScoring(unittest.TestCase):
    """
    ContextualGeminiFeedbackScorer가 테스트용 목업 데이터를 사용하여
    피드백을 올바르게 평가하는지 검증하는 테스트 클래스입니다.
    """

    def setUp(self):
        """테스트 실행 전에 API 키가 설정되었는지 확인합니다."""
        # 사용자의 인증 방식에 맞게 GOOGLE_APPLICATION_CREDENTIALS를 확인하도록 수정
        if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
            self.skipTest("GOOGLE_APPLICATION_CREDENTIALS 환경변수가 설정되지 않아 테스트를 건너뜁니다.")
        
        self.scorer = ContextualGeminiFeedbackScorer()

    # unittest.mock.patch 데코레이터를 사용하여 _get_context_from_db 메서드를
    # tests.context_data_examples.get_mock_context 함수로 동적으로 교체합니다.
    @patch('src.models.feedback_scorer.feedback_scorer.ContextualGeminiFeedbackScorer._get_context_from_db', new=get_mock_context)
    def test_score_feedback_with_mocked_context(self):
        """
        [성공 케이스] ContextualGeminiFeedbackScorer가 목업 컨텍스트를 사용하여
        피드백을 성공적으로 평가하는지 테스트합니다.
        """
        # Arrange: 테스트에 사용할 피드백 텍스트와 수신자 ID를 설정합니다.
        feedback_text = FEEDBACK_EXAMPLE_CONTEXTUAL
        recipient_id = "park_ji_hoon"  # tests/context_data_examples.py에 정의된 ID

        # Act: 피드백 평가를 실행합니다.
        # scorer.score_feedback 내부에서 _get_context_from_db가 호출되면,
        # 실제 DB 로직 대신 get_mock_context("park_ji_hoon")가 실행됩니다.
        print(f"\n'{recipient_id}'의 컨텍스트 데이터를 사용하여 피드백 평가를 시작합니다...")
        evaluation_result = self.scorer.score_feedback(
            feedback=feedback_text, 
            recipient_id=recipient_id
        )

        # Assert: 결과가 정상적으로 반환되고, 기본적인 검증을 통과하는지 확인합니다.
        self.assertIsNotNone(evaluation_result, "평가 결과는 None이 아니어야 합니다.")
        assert evaluation_result is not None

        self.assertIsInstance(evaluation_result, FeedbackEvaluation)
        self.assertIsInstance(evaluation_result.final_score, (int, float))
        self.assertGreater(evaluation_result.final_score, 0)
        
        # Recipient Adaptation 카테고리 점수가 있는지 확인 (컨텍스트가 잘 반영되었는지 간접 확인)
        recipient_adaptation_score = next(
            (cat.total_score for cat in evaluation_result.categories if cat.category == "Recipient Adaptation"),
            None
        )
        self.assertIsNotNone(recipient_adaptation_score)
        # 타입 체커가 recipient_adaptation_score가 None이 될 수 있다고 추론하므로,
        # None이 아님을 확인한 후에 점수를 비교합니다.
        if recipient_adaptation_score is not None:
            self.assertGreater(recipient_adaptation_score, 0, "컨텍스트가 반영되었다면 Recipient Adaptation 점수가 0보다 커야 합니다.")

        # --- 상세 결과 출력 부분 ---
        print(f"\n\n{'='*25} 상세 평가 결과 {'='*25}")
        print(f"✅ 최종 점수: {evaluation_result.final_score} / 30\n")

        for category in evaluation_result.categories:
            category_name_kr = translate_category(category.category)
            print(f"--- {category_name_kr} (총점: {category.total_score}/5) ---")
            for item in category.items:
                item_name_kr = translate_item(item.item)
                print(f"  - 항목: {item_name_kr}")
                print(f"    점수: {item.score} / 1")
                print(f"    이유: {item.reason}")
            print("-" * (50 + len(category_name_kr))) # 구분선 길이 조절
        
        print(f"\n{'='*60}\n")


if __name__ == '__main__':
    # 이 파일을 직접 실행할 경우, unittest 프레임워크를 통해 테스트를 실행합니다.
    # 이렇게 하면 'python tests/test_contextual_scorer.py' 명령어로 실행이 가능해집니다.
    unittest.main() 