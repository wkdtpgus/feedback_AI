"""
src/feedback_generator/graph.py 에 정의된 LangGraph 앱을
터미널에서 직접 실행하고 결과를 확인하기 위한 스크립트입니다.
"""

import os
from pprint import pprint
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

# 실행할 LangGraph 객체와 모의 DB 데이터를 임포트합니다.
from src.feedback_generator.graph import compiled_graph
from src.utils.mock_db import MOCK_CONTEXT_DB
from tests.feedback_examples import FEEDBACK_EXAMPLE

def display_results(final_state):
    """최종 실행 결과를 보기 좋게 포맷하여 출력합니다."""
    print("\n\n==================================================")
    print("📊 피드백 최적화 결과")
    print("==================================================")

    # 1. 초기 피드백 출력
    print("\n📝 [초기 피드백 원본]")
    print("--------------------------------------------------")
    print(final_state.get('original', 'N/A').strip())

    # 2. 비평 내용 상세 출력
    print("\n\n🔬 [상세 비평 및 점수]")
    print("--------------------------------------------------")
    critique = final_state.get('critique')
    if critique:
        print(f"🏆 총점: {critique.final_score} / 25\n")
        for category in critique.categories:
            print(f"  - {category.category} (점수: {category.total_score} / 5)")
            for item in category.items:
                score_icon = "✅" if item.score == 1 else "❌"
                print(f"    {score_icon} [{item.item}]: {item.reason}")
            print()
    else:
        print("비평 내용이 없습니다.")

    # 3. 최종 개선된 피드백 출력
    print("\n\n✨ [최종 개선된 피드백]")
    print("--------------------------------------------------")
    print(final_state.get('final_feedback', 'N/A').strip())
    print("\n==================================================")

def main():
    """
    피드백 생성기 그래프를 실행하고 최종 결과를 출력합니다.
    mock_db에서 입력 데이터를 동적으로 불러옵니다.
    """
    # --- mock_db에서 테스트 데이터 동적 로드 ---
    recipient_id_to_test = "kim_min_seo"
    user_context = MOCK_CONTEXT_DB.get(recipient_id_to_test)
    
    if not user_context:
        print(f"Error: '{recipient_id_to_test}'에 대한 컨텍스트를 mock_db에서 찾을 수 없습니다.")
        return

    # mock_db에서 피드백 주제(프로젝트 이름) 추출
    # current_tasks가 리스트이고, 그 안에 project_name이 있다고 가정합니다.
    try:
        feedback_topic = user_context["current_tasks"][0]["project_name"]
    except (KeyError, IndexError):
        feedback_topic = "N/A"

    # 그래프에 전달할 초기 입력 데이터
    inputs = {
        "feedback_topic": feedback_topic,
        "recipient_id": recipient_id_to_test,
        "original": FEEDBACK_EXAMPLE,  # initial_feedback → original
        "generation_logs": [],
    }
    print("==================================================")
    print("피드백 생성기 그래프를 실행합니다...")
    print(f"입력값 (mock_db에서 로드됨): {inputs}")
    print("==================================================")

    # 그래프를 실행하고 최종 상태를 가져옵니다.
    final_state = compiled_graph.invoke(inputs)

    # 보기 좋게 포맷된 결과 출력
    display_results(final_state)

if __name__ == "__main__":
    main() 