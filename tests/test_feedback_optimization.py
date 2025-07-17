import os
import pytest
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv
from unittest.mock import patch
from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer

load_dotenv()


# --- 테스트 설정 ---
# FeedbackOptimizer 인스턴스를 한 번만 생성하여 모든 테스트에서 재사용
@pytest.fixture(scope="module")
def optimizer():
    print("\n🔧 FeedbackOptimizer 인스턴스 생성 (모든 테스트에서 공유)")
    return FeedbackOptimizer(debug_mode=True)  # 테스트 중에는 디버그 모드 활성화


# --- 동기 테스트 케이스 ---


def test_full_feedback_workflow(optimizer: FeedbackOptimizer):
    """
    하나의 함수 내에서 스코어링부터 최적화까지 전체 워크플로우를 테스트합니다.
    실제 애플리케이션의 데이터 흐름을 명확하게 보여줍니다.
    """
    print("\n" + "=" * 60)
    print("🚀 전체 피드백 워크플로우 테스트 시작")
    print("=" * 60)

    # =================================================================
    # 1. 초기 피드백 정의 및 스코어링 (첫 번째 워크플로우)
    # =================================================================
    print("\n--- 1단계: 스코어링 워크플로우 직접 호출 ---")
    # 최적화가 필요한 낮은 점수의 피드백 사용
    original_feedback = """
    준희님, 이번 주 드디어 Gemini 연동 배포까지 성공적으로 마무리했네요! 정말 고생 많았어요. 하나의 사이클을 완벽하게 끝낸 중요한 경험이 되었을 거예요.

특히 요즘 회의에 적극적으로 참여하고, 피그마에 구체적인 의견을 남겨주는 모습에서 팀에 완전히 적응하고 자기 의견을 내는 데 편안함을 느끼는 것 같아 보기 좋았어요. 이런 주도적인 태도가 정말 인상 깊었습니다.

이제 '피드백 최적화'라는 새로운 파트를 시작하게 될 텐데요. 지금까지 주어진 업무를 묵묵하고 안정적으로 잘 수행해 주었다면, 이번 파트에서는 준희님이 조금 더 욕심을 내고 '도전'해 봤으면 좋겠어요. 제가 드리는 조언 외에도 '어떻게 하면 더 개선할 수 있을까?' 스스로 고민하며 새로운 아이디어를 마음껏 제안해 주세요. 개발적으로나 기획적으로 다양한 것들을 직접 알아보고 도입해보는 경험이 준희님을 더 크게 성장시킬 거라고 확신합니다.

남은 기간 동안 저와 다른 팀원분들과도 더 가까워지면서 즐겁게 일해요! 이번 주도 파이팅 넘치게 시작해 봅시다!
"""
    user_id = "kim_joon_hee"
    print(f'테스트용 피드백: "{original_feedback}"')
    print(f"사용자 ID: '{user_id}'")

    # 1단계 실행: 스코어링 워크플로우 직접 호출
    initial_state = {
        "original": original_feedback,
        "feedback": original_feedback,
        "iteration": 0,
        "status": "initialized",
    }
    scoring_result_state = optimizer.scoring_graph.invoke(initial_state)

    # 결과 검증
    assert scoring_result_state is not None
    assert isinstance(scoring_result_state, dict)
    assert scoring_result_state.get("status") == "completed"
    scores_obj = scoring_result_state.get("scores")
    assert scores_obj is not None
    assert hasattr(scores_obj, "final_score")

    initial_score = scores_obj.final_score
    print(f"✅ 1단계 완료: 초기 점수 = {initial_score}")
    assert (
        initial_score is not None and initial_score < optimizer.rewrite_threshold_score
    ), f"테스트를 위해 초기 점수({initial_score})가 재작성 기준점({optimizer.rewrite_threshold_score})보다 낮아야 합니다."

    # =================================================================
    # 2. 점수가 기준 미달일 경우 최적화 (두 번째 워크플로우)
    # =================================================================
    print("\n--- 2단계: optimize_feedback 호출 ---")
    optimization_result = optimizer.optimize_feedback(
        user_id=user_id, scoring_result_state=scoring_result_state
    )

    print("\n" + "#" * 20 + " [ 최적화 결과 ] " + "#" * 20)
    print(
        json.dumps(
            {
                "status": optimization_result.get("status"),
                "iterations": optimization_result.get("iterations"),
                "original_feedback": optimization_result.get("original_feedback"),
                "optimized_feedback": optimization_result.get("optimized_feedback"),
                "original_score": optimization_result.get("original_score"),
                "optimized_score": optimization_result.get("optimized_score"),
            },
            indent=4,
            ensure_ascii=False,
        )
    )
    print("#" * 55)

    # 최적화 결과 검증
    assert optimization_result is not None, "최적화 결과가 None입니다."
    assert "status" in optimization_result, "결과에 status가 없습니다."

    if optimization_result.get("status") == "optimized":
        print("💡 최적화가 발생했습니다!")
        assert (
            optimization_result["original_feedback"]
            != optimization_result["optimized_feedback"]
        ), "최적화되었으나 피드백이 동일합니다."
        assert "iterations" in optimization_result, "반복 횟수 정보가 없습니다."
        print(f"반복 횟수: {optimization_result.get('iterations')}")

    elif optimization_result.get("status") == "not_optimized":
        print("💡 점수가 기준보다 높아 최적화가 발생하지 않았습니다.")
        assert (
            optimization_result["original_feedback"]
            == optimization_result["optimized_feedback"]
        ), "최적화하지 않았으나 피드백이 다릅니다."

    elif optimization_result.get("status") == "error":
        pytest.fail(f"⚠️ 최적화 중 오류 발생: {optimization_result.get('error')}")

    else:
        pytest.fail(f"⚠️ 예상치 못한 상태: {optimization_result.get('status')}")

    print("\n✅ 전체 피드백 워크플로우 테스트 통과!")


# 이 파일을 직접 실행할 때 테스트를 구동하기 위한 스크립트
if __name__ == "__main__":
    # pytest.main을 사용하여 현재 파일의 모든 테스트를 실행
    # -s 옵션은 print 출력을 활성화하고, -v는 상세한 정보를 보여줍니다.
    pytest.main(["-s", "-v", __file__])
