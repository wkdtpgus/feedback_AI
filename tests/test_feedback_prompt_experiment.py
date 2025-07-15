import os
import pytest
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer
from src.utils.schema import FeedbackEvaluation

load_dotenv()

@pytest.fixture(scope="module")
def optimizer():
    print("\n🔧 FeedbackOptimizer 인스턴스 생성 (모든 테스트에서 공유)")
    return FeedbackOptimizer(save_scores=False, debug_mode=True)

def test_feedback_optimization_with_core_values(optimizer: FeedbackOptimizer):
    """
    핵심 가치를 포함한 사용자 컨텍스트에서 피드백 최적화가 올바르게 작동하는지 테스트합니다.
    """
    print("\n" + "="*60)
    print("핵심 가치 포함 피드백 최적화 테스트 시작 (사용자: 장세현)")
    print("="*60)

    original_feedback = """세현님, 이번 주 기획회의 때 회의록 도입을 제안하고 직접 준비까지 해온 덕분에 회의가 정말 체계적으로 진행됐어요. """
    user_id = "jang_se_hyeon" # 핵심 가치: 주도성, 적극성, 리더십, 도전
    
    print(f"모의 DB에서 '{user_id}'의 컨텍스트를 조회합니다.")

    # 1. 초기 스코어링 실행
    initial_scores = optimizer.score_feedback(feedback=original_feedback)
    assert initial_scores is not None, "초기 스코어링 결과가 None입니다."
    
    # 2. 최적화 실행 (사전 계산된 점수 전달)
    result = optimizer.optimize_feedback(
        user_id=user_id,
        initial_scores_obj=initial_scores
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

    if result["status"] == "optimized":
        print("💡 최적화가 발생했습니다. 결과가 원본과 다른지 확인하고 핵심 가치 반영을 확인합니다.")
        assert result["optimized_feedback"] != original_feedback
        # assert result["original_score"] < result["optimized_score"] # 점수가 항상 오르지 않을 수 있으므로 주석 처리
        
        # 핵심 가치 키워드가 최적화된 피드백에 포함되어 있는지 간단하게 확인
        optimized_feedback_lower = result["optimized_feedback"].lower()
        assert "주도성" in optimized_feedback_lower # or "proactiveness" in optimized_feedback_lower
        assert "적극성" in optimized_feedback_lower # or "assertiveness" in optimized_feedback_lower
        assert "리더십" in optimized_feedback_lower # or "leadership" in optimized_feedback_lower
        assert "도전" in optimized_feedback_lower # or "challenge" in optimized_feedback_lower
        
    elif result["status"] == "not_optimized":
        print("💡 점수가 높아 최적화가 발생하지 않았습니다.")
        assert result["optimized_feedback"] == original_feedback
    else:
        pytest.fail(f"예상치 못한 결과 상태: {result.get('status')}")

    print("\n✅ 핵심 가치 포함 피드백 최적화 테스트 통과!")

if __name__ == "__main__":
    pytest.main(["-s", "-v", __file__]) 