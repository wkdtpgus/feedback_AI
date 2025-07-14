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

def test_full_feedback_workflow(optimizer: FeedbackOptimizer):
    """
    하나의 함수 내에서 스코어링부터 최적화까지 전체 워크플로우를 테스트합니다.
    실제 애플리케이션의 데이터 흐름을 명확하게 보여줍니다.
    """
    print("\n" + "="*60)
    print("🚀 전체 피드백 워크플로우 테스트 시작")
    print("="*60)

    # =================================================================
    # 1. 초기 피드백 정의 및 스코어링 (첫 번째 워크플로우)
    # =================================================================
    print("\n--- 1단계: score_feedback 호출 ---")
    # 최적화가 필요한 낮은 점수의 피드백 사용
    original_feedback = """
내가 한 것에 대해서 '전달'하는 능력은 매우 중요해요. 개인적으로는 '내가 수행한 것에 대한 알맞은 인정과 피드백을 받을 수 있다는 점'에서 중요하고, 팀적으로도 '상황과 이슈를 바로 파악하고 적절한 의견을 줄 수 있다는 점'에서 매우 중요해요. 모든 소통, 즉 협업의 시작점이기도 해요.

무언가를 그저 번지르르하게 만들기 위해서 이 능력을 키우는 것은 올바르지 못하지만, 팀의 속도와 정확성을 위해서는 필요해요.

저는 말솜씨가 없고, 말을 많이 더듬기도 해서 항상 이걸 어떻게 전달하는 것이 좋을지도 함께 고민해요. 그리고 내가 전달하기 쉽게 내용을 보기 좋게 정리하려 해요. 준희님도 '어떻게 잘 전달할 것인가'를 고민해보면 어떨까요? 사실, 텍스트를 보면 생각을 정리하는 역량은 아주 좋다고 생각해요. 그렇다면 구두로 전달할 때는 어떤 준비가 좀 더 있으면 좋을지 고민해보면 더 좋겠네요.
"""
    user_id = "kim_joon_hee"
    print(f"테스트용 피드백: \"{original_feedback}\"")
    print(f"사용자 ID: '{user_id}'")
    
    # 1단계 실행: 스코어링만 수행하고 결과 객체를 받음
    initial_scores_obj = optimizer.score_feedback(feedback=original_feedback)
    
    # --- 스코어링 결과 검증 ---
    print(f"초기 점수 계산 완료: {initial_scores_obj.final_score}")
    assert initial_scores_obj is not None, "초기 스코어링 결과가 None입니다."
    assert initial_scores_obj.feedback_text == original_feedback, "결과 객체에 원본 피드백이 없습니다."
    
    from src.utils.schema import FeedbackEvaluation, SimpleCategoryScore
    assert isinstance(initial_scores_obj, FeedbackEvaluation)
    assert isinstance(initial_scores_obj.final_score, int)
    assert len(initial_scores_obj.categories) > 0
    print(f"결과 객체 타입 검증 완료: {type(initial_scores_obj)}")


    # =================================================================
    # 2. 최적화 (두 번째 워크플로우)
    # =================================================================
    print("\n--- 2단계: optimize_feedback 호출 (1단계 결과 객체 직접 전달) ---")

    # 1단계의 결과 객체(initial_scores_obj)를 그대로 2단계 함수의 인자로 전달
    result = optimizer.optimize_feedback(
        user_id=user_id,
        initial_scores_obj=initial_scores_obj
    )

    # --- 최적화 결과 검증 ---
    print("\n" + "#" * 20 + " [ 최종 결과 ] " + "#" * 20)
    print(json.dumps({
        "status": result.get("status"),
        "iterations": result.get("iterations"),
        "original_feedback": result.get("original_feedback"),
        "optimized_feedback": result.get("optimized_feedback"),
        "original_score": result.get("original_score"),
        "optimized_score": result.get("optimized_score"),
    }, indent=4, ensure_ascii=False))
    print("#" * 55)

    assert result is not None
    assert "optimized_feedback" in result
    assert "comparison" in result

    # 점수가 낮은 피드백을 사용했으므로 항상 최적화가 일어나야 함
    if result.get("original_score") < optimizer.rewrite_threshold_score:
        assert result["status"] == "optimized", "점수가 낮음에도 최적화가 실행되지 않았습니다."
        assert result["original_feedback"] != result["optimized_feedback"]
        print("\n💡 최적화가 발생했습니다. (Status: 'optimized')")
    else:
        assert result["status"] == "not_optimized", "점수가 높은데도 최적화가 실행되었습니다."
        print("\n💡 점수가 기준보다 높아 최적화가 발생하지 않았습니다. (Status: 'not_optimized')")

    print("\n✅ 전체 피드백 워크플로우 테스트 통과!")


# 이 파일을 직접 실행할 때 테스트를 구동하기 위한 스크립트
if __name__ == "__main__":
    # pytest.main을 사용하여 현재 파일의 모든 테스트를 실행
    # -s 옵션은 print 출력을 활성화하고, -v는 상세한 정보를 보여줍니다.
    pytest.main(["-s", "-v", __file__]) 
        