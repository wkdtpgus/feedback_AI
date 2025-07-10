import os
import pytest
import sys
from dotenv import load_dotenv

# 프로젝트 루트를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 리팩토링된 FeedbackOptimizer 클래스를 직접 임포트
from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer
from src.utils.mock_db import MockDB

# 환경 변수 로드
load_dotenv()

# --- 테스트 설정 ---
# FeedbackOptimizer 인스턴스를 한 번만 생성하여 모든 테스트에서 재사용
# 이렇게 하면 모델, 스코어러 등의 초기화가 테스트마다 반복되지 않아 효율적입니다.
@pytest.fixture(scope="module")
def optimizer():
    print("\n🔧 FeedbackOptimizer 인스턴스 생성 (모든 테스트에서 공유)")
    return FeedbackOptimizer(save_scores=False) # 테스트 중에는 점수 파일 저장 비활성화

# --- 비동기 테스트 케이스 ---

async def test_basic_feedback_optimization(optimizer: FeedbackOptimizer):
    """기본적인 피드백 최적화 흐름을 테스트합니다. (핵심가치 OFF 사용자 기준)"""
    print("\n" + "="*60)
    print("🧪 기본 피드백 최적화 테스트 시작 (핵심가치 OFF 사용자)")
    print("="*60)

    poor_feedback = "오늘 좋은 의견들 많이 주셔서 고마워요. 어제 준희님의 의견이 계속 머리에서 맴돌아서 이걸 해결해야겠다 싶었는데, 여러분들 의견 들으니 무엇이 더 문제인지가 보인 것 같아요. 준희님은 자신의 의견에 보다 확신을 가지고 말해도 될 정도의 이해력과 문제해결력이 있다고 판단됩니다."
    # park_ji_hoon은 DB에 use_core_values=False로 설정되어 있음
    user_id = "kim_joon_hee"
    
    # 클래스의 run 메서드 호출 (인자 없음)
    result = optimizer.run(
        original_feedback=poor_feedback,
        user_id=user_id
    )

    print("\n==================================================")
    print("✨ 최종 최적화 결과 ✨\n")
    print(f"📜 원본 피드백:\n\n    {result['original']}\n")
    print(f"📜 개선된 피드백:\n{result['improved']}\n")
    print("==================================================")

    assert result is not None
    assert "improved" in result
    assert "comparison_result" in result
    assert len(result["improved"]) > len(poor_feedback)
    assert result["improved"] != poor_feedback
    
    # 비교 결과가 리스트 형태인지, 내부에 객체가 있는지 간단히 확인
    assert isinstance(result["comparison_result"], list)
    if result["improved"] != poor_feedback:
        assert len(result["comparison_result"]) > 1 

    print("\n✅ 기본 최적화 테스트 통과!")


# async def test_core_values_optimization(optimizer: FeedbackOptimizer):
#     """DB 설정에 따른 핵심가치 반영 여부를 테스트합니다."""
#     print("\n" + "="*60)
#     print("🔬 DB 설정 기반 핵심가치 반영 테스트 시작")
#     print("="*60)

#     poor_feedback = "솔직히 이번 분기 성과가 좀 아쉬운데, 다음에는 더 신경 써주세요."
    
#     # --- Case 1: 핵심가치 모드 ON 사용자 (kim_min_seo) ---
#     print("\n--- 🧪 CASE 1: 핵심가치 ON (kim_min_seo) ---")
#     user_id_on = "kim_min_seo"
#     mock_db = MockDB()
#     profile_on = mock_db.get_user_context(user_id_on).get("recipient_profile", {})
#     db_core_values = profile_on.get("core_values")
#     print(f"🎯 DB에 설정된 핵심가치: {db_core_values}")
    
#     result_on = optimizer.run(
#         original_feedback=poor_feedback,
#         user_id=user_id_on
#     )
    
#     print("\n📜 개선된 피드백 (핵심가치 ON):")
#     print(result_on["improved"])

#     assert "improved" in result_on and isinstance(result_on["improved"], str)
#     # 실제 개선 내용에 핵심가치가 반영되었는지 키워드로 간단히 확인 (더 정교한 검증 필요 시 로직 추가)
#     assert any(cv in result_on["improved"] for cv in db_core_values), "개선된 피드백에 핵심가치 단어가 포함되지 않았습니다."
#     print("\n👍 핵심가치 ON 모드가 DB 설정에 따라 정상적으로 실행되었습니다.")
    
#     # --- Case 2: 핵심가치 모드 OFF 사용자 (park_ji_hoon) ---
#     print("\n--- 🧪 CASE 2: 핵심가치 OFF (park_ji_hoon) ---")
#     user_id_off = "park_ji_hoon"
#     result_off = optimizer.run(
#         original_feedback=poor_feedback,
#         user_id=user_id_off
#     )

#     print("\n📜 개선된 피드백 (핵심가치 OFF):")
#     print(result_off["improved"])

#     assert "improved" in result_off and isinstance(result_off["improved"], str)
#     print("\n👍 핵심가치 OFF 모드가 DB 설정에 따라 정상적으로 실행되었습니다.")
    
#     print("\n" + "="*60)
#     print("✅ 모든 핵심가치 테스트가 성공적으로 완료되었습니다.")
#     print("="*60)

# 이 파일을 직접 실행할 때 테스트를 구동하기 위한 스크립트
if __name__ == "__main__":
    # pytest.main을 사용하여 현재 파일의 모든 테스트를 실행
    # -s 옵션은 print 출력을 활성화하고, -v는 상세한 정보를 보여줍니다.
    pytest.main(["-s", "-v", __file__]) 
        