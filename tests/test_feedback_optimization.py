"""
피드백 최적화 LangGraph 테스트 파일 - 기본 테스트만 실행
"""
import os
import sys
import json
import traceback
from dotenv import load_dotenv

# 프로젝트 루트를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.feedback_generator.langgraph_optimizer import (
    feedback_optimization_graph,
    optimize_feedback
)
from src.utils.schema import FeedbackOptimizationState

# 환경 변수 로드
load_dotenv()

def test_basic_optimization():
    """기본적인 피드백 최적화 테스트"""
    print("🧪 기본 피드백 최적화 테스트 시작")
    
    # 테스트용 저품질 피드백
    poor_feedback = """
    프로젝트가 늦어져서 문제가 되었다. 다음에는 더 잘하자.
    """
    
    # 테스트용 수용자 ID
    recipient_id = "kim_min_seo" #user_id로 변경하는게 좋음 
    
    print(f"📝 원본 피드백: {poor_feedback.strip()}")
    print(f"👤 수용자 ID: {recipient_id}")
    
    try:
        # 피드백 최적화 실행
        result = optimize_feedback(poor_feedback, recipient_id)
        
        print("\n✅ 최적화 완료!")
        
        # 최종 결과 출력
        print("\n" + "="*50)
        print("✨ 최종 최적화 결과 ✨")
        print("\n📜 원본 피드백:")
        print(result["original"])
        
        print("\n📜 개선된 피드백:")
        print(result["improved"])
        print("="*50)
        
        # 간단한 확인: 개선된 피드백이 원본과 다른지 확인
        assert result["improved"] != result["original"]
        return True

    except Exception as e:
        print(f"❌ 테스트 실행 중 오류: {str(e)}")
        traceback.print_exc()
        return False

def test_core_values_optimization():
    """핵심가치 모드 ON/OFF에 따른 피드백 최적화 테스트"""
    print("\n" + "="*60)
    print("🔬 핵심가치 반영 테스트 시작")
    print("="*60)

    poor_feedback = "솔직히 이번 분기 성과가 좀 아쉬운데, 다음에는 더 신경 써주세요."
    recipient_id = "kim_min_seo"

    # MockDB에서 컨텍스트와 핵심가치 가져오기
    from src.utils.mock_db import MockDB
    mock_db = MockDB()
    recipient_context = mock_db.get_user_context(recipient_id)
    core_values_on = recipient_context.get("recipient_profile", {}).get("core_values", [])
    
    # --- Case 1: 핵심가치 모드 ON ---
    print("\n--- 🧪 CASE 1: 핵심가치 모드 ON ---")
    print(f"🎯 반영할 핵심가치: {core_values_on}")
    try:
        result_on = optimize_feedback(poor_feedback, recipient_id, core_values=core_values_on)
        print("✅ 최적화 완료!")
        print("\n📜 개선된 피드백 (핵심가치 ON):")
        print(result_on["improved"])

        # 질적 평가는 자동화가 어려우므로, 키워드 검사 대신 기능의 정상 실행 여부만 확인
        assert "improved" in result_on and isinstance(result_on["improved"], str)
        print("\n👍 핵심가치 ON 모드가 정상적으로 실행되고, 개선된 피드백이 생성되었습니다. (철학적 반영 여부는 수동 확인)")

    except Exception as e:
        print(f"❌ 핵심가치 ON 테스트 실패: {e}")
        traceback.print_exc()
        return False # 테스트 실패 시 중단

    # --- Case 2: 핵심가치 모드 OFF ---
    print("\n--- 🧪 CASE 2: 핵심가치 모드 OFF ---")
    try:
        result_off = optimize_feedback(poor_feedback, recipient_id, core_values=None)
        print("✅ 최적화 완료!")
        print("\n📜 개선된 피드백 (핵심가치 OFF):")
        print(result_off["improved"])

        # 질적 평가는 자동화가 어려우므로, 키워드 검사 대신 기능의 정상 실행 여부만 확인
        assert "improved" in result_off and isinstance(result_off["improved"], str)
        print("\n👍 핵심가치 OFF 모드가 정상적으로 실행되고, 개선된 피드백이 생성되었습니다.")
        
    except Exception as e:
        print(f"❌ 핵심가치 OFF 테스트 실패: {e}")
        traceback.print_exc()
        return False
        
    print("\n" + "="*60)
    print("🔬 핵심가치 반영 테스트 종료")
    print("="*60)
    return True

def run_all_tests():
    """모든 테스트를 순차적으로 실행"""
    print("🚀 피드백 최적화 전체 테스트 시작")
    print("=" * 60)
    
    basic_success = test_basic_optimization()
    
    if basic_success:
        core_values_success = test_core_values_optimization()
        if core_values_success:
            print("\n🎉 모든 테스트를 성공적으로 완료했습니다! 🎉")
        else:
            print("\n❌ 핵심가치 테스트에 실패했습니다.")
    else:
        print("\n❌ 기본 최적화 테스트에 실패했습니다.")

if __name__ == "__main__":
    # 모든 테스트 실행
    run_all_tests() 
        