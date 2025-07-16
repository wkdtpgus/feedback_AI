import os
import pytest
import sys
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dotenv import load_dotenv
from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer

load_dotenv()

@pytest.fixture(scope="module")
def optimizer():
    print("\n🔧 FeedbackOptimizer 인스턴스 생성 (모든 테스트에서 공유)")
    return FeedbackOptimizer(debug_mode=True)

def test_scoring_workflow(optimizer: FeedbackOptimizer):
    """
    새로운 LangGraph 스코어링 워크플로우가 올바르게 작동하는지 테스트합니다.
    """
    print("\n" + "="*60)
    print("LangGraph 스코어링 워크플로우 테스트 시작")
    print("="*60)

    original_feedback = """세현님, 이번 주 기획회의 때 회의록 도입을 제안하고 직접 준비까지 해온 덕분에 회의가 정말 체계적으로 진행됐어요."""
    
    print(f"테스트용 피드백: \"{original_feedback}\"")

    # 스코어링 워크플로우 실행
    result = optimizer.score_feedback(feedback=original_feedback)
    
    # 결과 확인
    print(f"워크플로우 결과: {json.dumps(result, indent=2, ensure_ascii=False)}")
    print(f"최종 점수: {result.get('final_score')}")
    print(f"상태: {result.get('status')}")
    print(f"워크플로우 타입: {result.get('workflow_type')}")
    
    # 검증
    assert result is not None, "스코어링 결과가 None입니다."
    assert result.get("status") == "completed", "스코어링이 완료되지 않았습니다."
    assert result.get("workflow_type") == "scoring", "워크플로우 타입이 올바르지 않습니다."
    assert isinstance(result.get("final_score"), int), "최종 점수가 정수가 아닙니다."
    assert result.get("final_score") >= 0, "최종 점수가 음수입니다."
    assert result.get("feedback") == original_feedback, "피드백이 올바르게 저장되지 않았습니다."
    
    # 스코어 데이터 검증
    scores_data = result.get("scores", {})
    assert isinstance(scores_data, dict), "스코어 데이터가 딕셔너리가 아닙니다."
    
    print("\n✅ LangGraph 스코어링 워크플로우 테스트 통과!")

if __name__ == "__main__":
    pytest.main(["-s", "-v", __file__]) 