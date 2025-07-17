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
준희님, 이번 주 드디어 Gemini 연동 배포까지 성공적으로 마무리했네요! 정말 고생 많았어요. 하나의 사이클을 완벽하게 끝낸 중요한 경험이 되었을 거예요.

특히 요즘 회의에 적극적으로 참여하고, 피그마에 구체적인 의견을 남겨주는 모습에서 팀에 완전히 적응하고 자기 의견을 내는 데 편안함을 느끼는 것 같아 보기 좋았어요. 이런 주도적인 태도가 정말 인상 깊었습니다.

이제 '피드백 최적화'라는 새로운 파트를 시작하게 될 텐데요. 지금까지 주어진 업무를 묵묵하고 안정적으로 잘 수행해 주었다면, 이번 파트에서는 준희님이 조금 더 욕심을 내고 '도전'해 봤으면 좋겠어요. 제가 드리는 조언 외에도 '어떻게 하면 더 개선할 수 있을까?' 스스로 고민하며 새로운 아이디어를 마음껏 제안해 주세요. 개발적으로나 기획적으로 다양한 것들을 직접 알아보고 도입해보는 경험이 준희님을 더 크게 성장시킬 거라고 확신합니다.

남은 기간 동안 저와 다른 팀원분들과도 더 가까워지면서 즐겁게 일해요! 이번 주도 파이팅 넘치게 시작해 봅시다!


    """

    # 2. MockDB에서 user_id를 사용하여 current_tasks 데이터 가져오기
    test_user_id = "kim_joon_hee" # 테스트할 사용자 ID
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