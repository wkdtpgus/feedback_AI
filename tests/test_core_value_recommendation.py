import os
import sys
import json

# 프로젝트 루트를 Python 경로에 추가하여 모듈을 올바르게 임포트할 수 있도록 합니다.
# 이 스크립트가 tests/ 디렉토리에 있으므로, 한 단계 위로 올라가야 프로젝트 루트입니다.
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.models.feedback_generator.core_value_recommender import recommend_core_values_for_recipient
from src.utils.mock_db import MockDB # MockDB 임포트

def run_test():
    print("핵심 가치 추천 기능 테스트 시작...")

    # 1. 테스트용 피드백 원문 데이터 준비 (이전과 동일)
    sample_feedback_text = """
    세현님, 이번 주 기획회의 때 회의록 도입을 제안하고 직접 준비까지 해온 덕분에 회의가 정말 체계적으로 진행됐어요. 세현님이 만들어온 회의록 포맷이 실제 회의 상황에 꼭 맞아서 저도 무척 만족스러웠습니다. 주도적으로 좋은 의견을 내고 실행까지 하는 모습이 인상 깊었어요. 앞으로도 좋은 아이디어가 있다면 언제든 편하게 제안해주세요!
    스코어링 파트도 잘 마무리되었네요. 이제 새로 시작할 '피드백 최적화' 부분에서도 개발적으로 어려운 점이 있다면 망설이지 말고 언제든지 물어보세요. 제가 드린 가이드 외에도 스스로 여러 가지를 찾아보고, '더 좋은 방법은 없을까?' 기획적으로 고민하거나 개발적으로 새롭게 도전하면서 많이 배우고 성장하는 기회로 삼았으면 좋겠습니다.
    다음 주도 함께 화이팅!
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
    run_test() 