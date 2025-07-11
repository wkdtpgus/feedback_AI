import os
import pytest
import sys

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

def test_scoring_only(optimizer: FeedbackOptimizer):
    """score_feedback 메서드가 스코어링만 수행하고 올바른 결과를 반환하는지 테스트합니다."""
    print("\n" + "="*60)
    print("스코어링 전용 메서드 테스트 시작")
    print("="*60)
    
    feedback = """준희님, 이번 주 드디어 Gemini 연동 배포까지 성공적으로 마무리했네요! 정말 고생 많았어요. 하나의 사이클을 완벽하게 끝낸 중요한 경험이 되었을 거예요.

특히 요즘 회의에 적극적으로 참여하고, 피그마에 구체적인 의견을 남겨주는 모습에서 팀에 완전히 적응하고 자기 의견을 내는 데 편안함을 느끼는 것 같아 보기 좋았어요. 이런 주도적인 태도가 정말 인상 깊었습니다.

이제 '피드백 최적화'라는 새로운 파트를 시작하게 될 텐데요. 지금까지 주어진 업무를 묵묵하고 안정적으로 잘 수행해 주었다면, 이번 파트에서는 준희님이 조금 더 욕심을 내고 '도전'해 봤으면 좋겠어요. 제가 드리는 조언 외에도 '어떻게 하면 더 개선할 수 있을까?' 스스로 고민하며 새로운 아이디어를 마음껏 제안해 주세요. 개발적으로나 기획적으로 다양한 것들을 직접 알아보고 도입해보는 경험이 준희님을 더 크게 성장시킬 거라고 확신합니다.

남은 기간 동안 저와 다른 팀원분들과도 더 가까워지면서 즐겁게 일해요! 이번 주도 파이팅 넘치게 시작해 봅시다!"""
    scores = optimizer.score_feedback(feedback)
    
    print(f"\n피드백: \"{feedback}\"")
    print(f"반환된 점수 객체: {scores}")
    
    from src.utils.schema import FeedbackEvaluation, SimpleCategoryScore

    assert isinstance(scores, FeedbackEvaluation)
    assert isinstance(scores.final_score, int)
    assert isinstance(scores.categories, list)
    assert len(scores.categories) > 0
    
    first_category = scores.categories[0]
    assert isinstance(first_category, SimpleCategoryScore) # 둘 다 호환 가능
    assert "category" in first_category.model_fields
    assert "scores" in first_category.model_fields
    
    print("\n✅ 스코어링 전용 메서드 테스트 통과!")


def test_basic_feedback_optimization(optimizer: FeedbackOptimizer):
    """기본적인 피드백 최적화 흐름을 테스트합니다. (핵심가치 OFF 사용자 기준)"""
    print("\n" + "="*60)
    print("기본 피드백 최적화 테스트 시작 (핵심가치 OFF 사용자)")
    print("="*60)

    poor_feedback = "준희님, 회의 때 의견 좋았어요. 계속 그렇게 해주세요."
    # park_ji_hoon은 DB에 use_core_values=False로 설정되어 있음
    user_id = "kim_joon_hee"
    
    # 클래스의 run 메서드 호출 (인자 없음)
    result = optimizer.optimize_feedback(
        original_feedback=poor_feedback,
        user_id=user_id
    )

    print("\n==================================================")
    print("최종 최적화 결과 \n")
    print(f"원본 피드백:\n\n    {result['original_feedback']}\n")
    print(f"개선된 피드백:\n{result['optimized_feedback']}\n")
    print("==================================================")

    assert result is not None
    assert "optimized_feedback" in result
    assert "comparison" in result
    
    # 이 테스트 케이스는 입력 피드백의 품질에 따라 두 가지 경우를 모두 처리해야 합니다.
    # 1. 피드백이 이미 충분히 좋아 최적화가 발생하지 않은 경우
    # 2. 피드백이 개선되어 최적화가 발생한 경우
    
    if result["status"] == "not_optimized":
        # Case 1: 최적화 미발생 (결과가 원본과 동일)
        print("💡 최적화가 발생하지 않았습니다. 결과가 원본과 동일한지 확인합니다.")
        assert result["optimized_feedback"] == poor_feedback
        assert len(result["comparison"]) == 1
        assert result["comparison"][0]["operation"] == "equal"
    elif result["status"] == "optimized":
        # Case 2: 최적화 발생 (결과가 원본과 다름)
        print("💡 최적화가 발생했습니다. 결과가 원본과 다른지 확인합니다.")
        assert result["optimized_feedback"] != poor_feedback
        assert len(result["comparison"]) >= 1 # Diff 결과는 다양할 수 있음
    else:
        pytest.fail(f"예상치 못한 결과 상태: {result.get('status')}")


    print("\n✅ 기본 최적화 테스트 통과!")


# 이 파일을 직접 실행할 때 테스트를 구동하기 위한 스크립트
if __name__ == "__main__":
    # pytest.main을 사용하여 현재 파일의 모든 테스트를 실행
    # -s 옵션은 print 출력을 활성화하고, -v는 상세한 정보를 보여줍니다.
    pytest.main(["-s", "-v", __file__]) 
        