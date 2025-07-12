import os
import pytest
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
from unittest.mock import patch
from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer

load_dotenv()

# --- 테스트 설정 ---
# FeedbackOptimizer 인스턴스를 한 번만 생성하여 모든 테스트에서 재사용
# 이렇게 하면 모델, 스코어러 등의 초기화가 테스트마다 반복되지 않아 효율적입니다.
@pytest.fixture(scope="module")
def optimizer():
    print("\n🔧 FeedbackOptimizer 인스턴스 생성 (모든 테스트에서 공유)")
    return FeedbackOptimizer(save_scores=False, debug_mode=True) # 테스트 중에는 점수 파일 저장 및 디버그 모드 활성화

# --- 동기 테스트 케이스 ---

# def test_scoring_only(optimizer: FeedbackOptimizer):
#     """score_feedback 메서드가 스코어링만 수행하고 올바른 결과를 반환하는지 테스트합니다."""
#     print("\n" + "="*60)
#     print("스코어링 전용 메서드 테스트 시작")
#     print("="*60)
    
#     feedback = """준희님, 이번 주 드디어 Gemini 연동 배포까지 성공적으로 마무리했네요! 정말 고생 많았어요. 하나의 사이클을 완벽하게 끝낸 중요한 경험이 되었을 거예요.

# 특히 요즘 회의에 적극적으로 참여하고, 피그마에 구체적인 의견을 남겨주는 모습에서 팀에 완전히 적응하고 자기 의견을 내는 데 편안함을 느끼는 것 같아 보기 좋았어요. 이런 주도적인 태도가 정말 인상 깊었습니다.

# 이제 '피드백 최적화'라는 새로운 파트를 시작하게 될 텐데요. 지금까지 주어진 업무를 묵묵하고 안정적으로 잘 수행해 주었다면, 이번 파트에서는 준희님이 조금 더 욕심을 내고 '도전'해 봤으면 좋겠어요. 제가 드리는 조언 외에도 '어떻게 하면 더 개선할 수 있을까?' 스스로 고민하며 새로운 아이디어를 마음껏 제안해 주세요. 개발적으로나 기획적으로 다양한 것들을 직접 알아보고 도입해보는 경험이 준희님을 더 크게 성장시킬 거라고 확신합니다.

# 남은 기간 동안 저와 다른 팀원분들과도 더 가까워지면서 즐겁게 일해요! 이번 주도 파이팅 넘치게 시작해 봅시다!"""
#     scores = optimizer.score_feedback(feedback)
    
#     print(f"\n피드백: \"{feedback}\"")
#     print(f"반환된 점수 객체: {scores}")
    
#     from src.utils.schema import FeedbackEvaluation, SimpleCategoryScore

#     assert isinstance(scores, FeedbackEvaluation)
#     assert isinstance(scores.final_score, int)
#     assert isinstance(scores.categories, list)
#     assert len(scores.categories) > 0
    
#     first_category = scores.categories[0]
#     assert isinstance(first_category, SimpleCategoryScore) # 둘 다 호환 가능
#     assert "category" in first_category.model_fields
#     assert "scores" in first_category.model_fields
    
#     print("\n✅ 스코어링 전용 메서드 테스트 통과!")


def test_basic_feedback_optimization(optimizer: FeedbackOptimizer):
    """
    가장 기본적인 피드백 최적화 흐름을 테스트합니다.
    (스코어링 -> 분석 -> 재작성 -> 재스코어링 -> 분석 -> 종료)
    """
    print("\n" + "="*60)
    print("기본 피드백 최적화 테스트 시작 (핵심가치 OFF 사용자)")
    print("="*60)

    # 1. 초기 피드백 정의
    original_feedback = """내가 한 것에 대해서 '전달'하는 능력은 매우 중요해요. 개인적으로는 '내가 수행한 것에 대한 알맞은 인정과 피드백을 받을 수 있다는 점'에서 중요하고, 팀적으로도 '상황과 이슈를 바로 파악하고 적절한 의견을 줄 수 있다는 점'에서 매우 중요해요. 모든 소통, 즉 협업의 시작점이기도 해요.

무언가를 그저 번지르르하게 만들기 위해서 이 능력을 키우는 것은 올바르지 못하지만, 팀의 속도와 정확성을 위해서는 필요해요.

저는 말솜씨가 없고, 말을 많이 더듬기도 해서 항상 이걸 어떻게 전달하는 것이 좋을지도 함께 고민해요. 그리고 내가 전달하기 쉽게 내용을 보기 좋게 정리하려 해요. 준희님도 '어떻게 잘 전달할 것인가'를 고민해보면 어떨까요? 사실, 텍스트를 보면 생각을 정리하는 역량은 아주 좋다고 생각해요. 그렇다면 구두로 전달할 때는 어떤 준비가 좀 더 있으면 좋을지 고민해보면 더 좋겠네요."""
    user_id = "kim_joon_hee"
    print(f"모의 DB에서 '{user_id}'의 컨텍스트를 조회합니다.")

    # 2. 먼저 스코어링만 실행
    initial_scores = optimizer.score_feedback(feedback=original_feedback)
    assert initial_scores is not None, "초기 스코어링 결과가 None입니다."
    
    # 3. 최적화 실행 (사전 계산된 점수 전달)
    result = optimizer.optimize_feedback(
        original_feedback=original_feedback,
        user_id=user_id,
        initial_scores=initial_scores
    )

    print("\n" + "#" * 20 + " [ 최종 결과 ] " + "#" * 20)
    print(json.dumps({
        "status": result.get("status"),
        "iterations": result.get("iterations"),
        "original_feedback": result.get("original_feedback"),
        "optimized_feedback": result.get("optimized_feedback"),
        "original_score": result.get("original_score"),
        "optimized_score": result.get("optimized_score"),
        "comparison": result.get("comparison")
    }, indent=4, ensure_ascii=False))
    print("\n" + "#" * 20 + " [ 최종 결과 ] " + "#" * 20)

    assert result is not None
    assert "optimized_feedback" in result
    assert "comparison" in result

    # 이 테스트 케이스는 입력 피드백의 품질에 따라 두 가지 경우를 모두 처리해야 합니다.
    # 1. 피드백이 이미 충분히 좋아 최적화가 발생하지 않은 경우
    # 2. 피드백이 개선되어 최적화가 발생한 경우

    if result["status"] == "not_optimized":
        # Case 1: 최적화 미발생 (결과가 원본과 동일)
        print("💡 최적화가 발생하지 않았습니다. 결과가 원본과 동일한지 확인합니다.")
        assert result["optimized_feedback"] == original_feedback
        assert len(result["comparison"]) == 1
        assert result["comparison"][0]["operation"] == "equal"
    elif result["status"] == "optimized":
        # Case 2: 최적화 발생 (결과가 원본과 다름)
        print("💡 최적화가 발생했습니다. 결과가 원본과 다른지 확인합니다.")
        assert result["optimized_feedback"] != original_feedback
        assert len(result["comparison"]) >= 1 # Diff 결과는 다양할 수 있음
    else:
        pytest.fail(f"예상치 못한 결과 상태: {result.get('status')}")

    # 최적화가 일어났는지 확인
    # 점수가 낮은 피드백을 사용했으므로 항상 최적화가 일어나야 함
    if result.get("original_score") < optimizer.rewrite_threshold_score:
        assert result["status"] == "optimized"
        assert result["original_feedback"] != result["optimized_feedback"]
        assert result["original_score"] < result["optimized_score"]
        print("\n💡 최적화가 발생했습니다. 결과가 원본과 다른지 확인합니다.")
    else:
        assert result["status"] == "not_optimized"
        print("\n💡 점수가 높아 최적화가 발생하지 않았습니다.")


    print("\n✅ 기본 최적화 테스트 통과!")


# 이 파일을 직접 실행할 때 테스트를 구동하기 위한 스크립트
if __name__ == "__main__":
    # pytest.main을 사용하여 현재 파일의 모든 테스트를 실행
    # -s 옵션은 print 출력을 활성화하고, -v는 상세한 정보를 보여줍니다.
    pytest.main(["-s", "-v", __file__]) 
        