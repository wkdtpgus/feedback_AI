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
    회의록 제안해줘서 너무 고마워요 :) 회의 시간 내의 집중력과 미스커뮤니케이션 대한 이야기를 1on1에서 다른 분들과 나누었는데, 세현님의 제안이 그 영역을 다루는 것 같아 좋네요. 
    우리가 더 일을 효율적으로, 효과적으로 할 수 있는 방안에 대한 의견 제시는 앞으로도 생각나면 언제든 부탁드려요! 
    부담 많았을텐데 준비하시느라, 또 공유하시느라 고생 많았어요.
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