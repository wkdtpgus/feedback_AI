import os
import sys
import json

# 프로젝트 루트를 Python 경로에 추가하여 모듈을 올바르게 임포트할 수 있도록 합니다.
# 이 스크립트가 tests/ 디렉토리에 있으므로, 한 단계 위로 올라가야 프로젝트 루트입니다.
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.models.feedback_generator.core_value_recommender import recommend_core_values_for_recipient
from src.utils.mock_db import MockDB # MockDB 임포트

def test_recommendation_flow():
    print("핵심 가치 추천 기능 테스트 시작...")

    # 1. 테스트용 피드백 원문 데이터 준비 (이전과 동일)
    sample_feedback_text = """
세현님, 이번 주도 정말 고생 많으셨습니다!
피그마로 만들어주신 다양한 자료 덕분에 회의가 항상 원활하게 진행되고 많은 도움이 되고 있어요. 정말 감사드립니다.
세현님은 기획적인 역량이 뛰어나서 기획 파트를 함께 고민하고 조율하는 데 큰 도움이 됩니다. 그런 세현님이기에 한 가지 더 제안하고 싶은 부분이 있어요. 기획 내용이 확정되고 나면, '이것을 개발적으로 어떻게 구현하면 가장 효과적일까?' 하는 관점에서 개발 플로우까지 함께 그려보는 연습을 해보면 좋을 것 같아요. 세현님의 강점인 기획력을 바탕으로 개발적인 부분까지 미리 고려한다면, 최종 결과물의 완성도를 훨씬 높일 수 있을 겁니다.
    """

    # 2. MockDB에서 user_id를 사용하여 current_tasks 데이터 가져오기
    test_user_id = "jang_se_hyeon" # 테스트할 사용자 ID
    db_conn = MockDB()
    user_context = db_conn.get_user_context(test_user_id)
    sample_current_tasks = user_context.get("current_tasks", [])
    
    if not sample_current_tasks:
        print(f"경고: 사용자 '{test_user_id}'의 current_tasks 데이터를 가져오지 못했습니다. 테스트를 계속합니다.")

    # 3. 함수 호출
    recommended_values_classified = recommend_core_values_for_recipient(
        feedback_text=sample_feedback_text,
        current_tasks=sample_current_tasks
    )

    # 4. 결과 출력
    print(f"\n피드백 원문: {sample_feedback_text}")
    print(f"대상자 ID: {test_user_id}")
    print(f"현재 작업 (mock_db에서 불러옴): {json.dumps(sample_current_tasks, ensure_ascii=False, indent=2)}")
    print(f"\n분류된 핵심 가치:")
    print(f"  긍정적 핵심 가치: {recommended_values_classified.get('positive', [])}")
    print(f"  부정적 핵심 가치: {recommended_values_classified.get('negative', [])}")

    print("\n테스트 완료.")

if __name__ == "__main__":
    test_recommendation_flow() 