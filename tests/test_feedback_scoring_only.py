import pytest
from src.models.feedback_scorer.feedback_scorer import FeedbackScorer
from src.utils.schema import FeedbackEvaluation
from src.utils.mock_db import MockDB
from typing import Optional

@pytest.fixture(scope="module")
def mock_db_instance():
    """모든 테스트에서 공유할 MockDB 인스턴스를 제공합니다."""
    print("\n🔧 MockDB 인스턴스 생성 (모든 테스트에서 공유)")
    return MockDB()

@pytest.fixture(scope="module")
def feedback_scorer_instance(mock_db_instance: MockDB):
    """모든 테스트에서 공유할 FeedbackScorer 인스턴스를 제공합니다."""
    print("\n🔧 FeedbackScorer 인스턴스 생성 (모든 테스트에서 공유)")
    scorer = FeedbackScorer(save_results=False, use_context=True)
    return scorer

def test_feedback_scoring_output(feedback_scorer_instance: FeedbackScorer):
    """
    피드백 스코어링을 실행하고 그 결과를 터미널에 출력합니다.
    대상자 ID를 사용하여 모의 DB 정보를 반영합니다.
    """
    print("\n" + "="*60)
    print("🚀 피드백 스코어링 결과 출력 테스트 시작 (모의 DB 컨텍스트 반영)")
    print("="*60)

    sample_feedback = """
    세현님, 이번 주 기획회의 때 회의록 도입을 제안하고 직접 준비까지 해온 덕분에 회의가 정말 체계적으로 진행됐어요. 세현님이 만들어온 회의록 포맷이 실제 회의 상황에 꼭 맞아서 저도 무척 만족스러웠습니다. 주도적으로 좋은 의견을 내고 실행까지 하는 모습이 인상 깊었어요. 앞으로도 좋은 아이디어가 있다면 언제든 편하게 제안해주세요!
    """
    recipient_id = "jang_se_hyeon"

    print(f"\n--- 평가할 피드백 ---\n{sample_feedback}")
    print(f"--- 대상자 ID ---\n{recipient_id}")

    scores: Optional[FeedbackEvaluation] = feedback_scorer_instance.score_feedback(
        feedback=sample_feedback,
        recipient_id=recipient_id,
        db_conn=mock_db_instance, # mock_db_instance를 직접 전달
        with_summary=True
    )

    print("\n--- 스코어링 결과 ---")
    if scores:
        print(f"최종 점수: {scores.final_score}")
        print("카테고리별 점수 및 이유:")
        for category in scores.categories:
            print(f"  - 카테고리: {category.category}")
            print(f"    총점: {category.total_score}")
            for item in category.items:
                print(f"    항목: {item.item}, 점수: {item.score}, 코멘트: {item.comment}, 이유: {item.reason}")
        print(f"요약: {scores.summary}")
    else:
        print("스코어링 결과를 가져오지 못했습니다.")

    assert scores is not None
    assert isinstance(scores, FeedbackEvaluation)
    assert scores.final_score is not None
    assert scores.final_score >= 0
    print("✅ 스코어링 결과 출력 테스트 통과 (모의 DB 컨텍스트 반영)! ") 