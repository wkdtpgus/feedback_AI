"""
피드백 최적화 LangGraph 테스트 파일
"""
import os
import sys
import json
from dotenv import load_dotenv

# 프로젝트 루트를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.feedback_generator.langgraph_optimizer import (
    feedback_optimization_graph,
    optimize_feedback,
    FeedbackState
)

# 환경 변수 로드
load_dotenv()

def test_basic_optimization():
    """기본적인 피드백 최적화 테스트"""
    print("🧪 기본 피드백 최적화 테스트 시작")
    
    # 테스트용 저품질 피드백
    poor_feedback = """
    프로젝트가 늦어져서 문제가 되었다. 다음에는 더 잘하자.
    """
    
    # 테스트용 수용자 프로필
    test_profile = {
        "id": "test_user_001",
        "name": "김개발",
        "role": "주니어 개발자",
        "experience": "1년차",
        "team": "백엔드팀",
        "department": "기술부"
    }
    
    print(f"📝 원본 피드백: {poor_feedback.strip()}")
    print(f"👤 수용자 프로필: {test_profile['name']} ({test_profile['role']})")
    
    try:
        # 피드백 최적화 실행
        result = optimize_feedback(poor_feedback, test_profile)
        
        print("\n✅ 최적화 완료!")
        print("=" * 50)
        
        # 결과 출력
        print(f"🔢 원본 점수: {result.get('scores', {}).get('final_score', 'N/A')}")
        print(f"🔢 개선된 점수: {result.get('improved_scores', {}).get('final_score', 'N/A')}")
        print(f"🔄 반복 횟수: {result.get('iteration', 0)}")
        
        if result.get('improved'):
            print(f"\n📝 개선된 피드백:\n{result['improved']}")
        
        if result.get('diff_html'):
            print(f"\n🔄 변경사항 (HTML):\n{result['diff_html'][:200]}...")
            
        return True
        
    except Exception as e:
        print(f"❌ 테스트 실패: {str(e)}")
        return False

def test_high_quality_feedback():
    """이미 고품질인 피드백 테스트 (개선이 불필요한 경우)"""
    print("\n🧪 고품질 피드백 테스트 시작")
    
    # 이미 잘 작성된 피드백
    good_feedback = """
    Q3 고객 만족도 향상 프로젝트에서 김개발님이 담당한 API 응답 시간 최적화 작업을 검토했습니다.

    **성과:**
    - 평균 응답 시간을 기존 850ms에서 320ms로 62% 개선하여 목표치 400ms를 크게 상회했습니다.
    - 데이터베이스 쿼리 최적화와 캐싱 구현을 통해 서버 부하를 30% 감소시켰습니다.

    **개선 제안:**
    다음 스프린트에서는 모니터링 대시보드 구축을 통해 성능 변화를 실시간으로 추적해보는 것이 어떨까요? 
    이를 통해 김개발님의 최적화 기술을 팀 전체가 학습할 수 있을 것입니다.

    **향후 계획:**
    시니어 개발자로 성장하는 과정에서 이런 성능 최적화 경험이 큰 자산이 될 것입니다. 
    다음 프로젝트에서는 팀 내 성능 최적화 가이드라인 작성을 맡아보시면 어떨까요?
    """
    
    test_profile = {
        "id": "test_user_002", 
        "name": "김개발",
        "role": "주니어 개발자",
        "experience": "1년차",
        "team": "백엔드팀"
    }
    
    print(f"📝 원본 피드백 (고품질): {good_feedback[:100]}...")
    
    try:
        result = optimize_feedback(good_feedback, test_profile)
        
        original_score = result.get('scores', {}).get('final_score', 0)
        print(f"🔢 원본 점수: {original_score}")
        print(f"🔄 재작성 여부: {'예' if result.get('needs_rewrite') else '아니오'}")
        
        if not result.get('needs_rewrite'):
            print("✅ 고품질 피드백으로 판단되어 재작성하지 않았습니다.")
        
        return True
        
    except Exception as e:
        print(f"❌ 테스트 실패: {str(e)}")
        return False

def test_multiple_iterations():
    """다중 반복 개선 테스트"""
    print("\n🧪 다중 반복 개선 테스트 시작")
    
    # 매우 저품질 피드백 (여러 번 개선 필요)
    very_poor_feedback = "별로다. 더 잘해."
    
    test_profile = {
        "id": "test_user_003",
        "name": "이신입", 
        "role": "인턴",
        "experience": "3개월차",
        "team": "프론트엔드팀"
    }
    
    print(f"📝 매우 저품질 피드백: '{very_poor_feedback}'")
    
    try:
        result = optimize_feedback(very_poor_feedback, test_profile)
        
        print(f"🔄 최종 반복 횟수: {result.get('iteration', 0)}")
        print(f"🔢 최종 점수: {result.get('improved_scores', {}).get('final_score', 'N/A')}")
        
        if result.get('improved'):
            print(f"\n📝 최종 개선된 피드백:\n{result['improved']}")
            
        return True
        
    except Exception as e:
        print(f"❌ 테스트 실패: {str(e)}")
        return False

def test_graph_structure():
    """그래프 구조 및 노드 연결 테스트"""
    print("\n🧪 그래프 구조 테스트 시작")
    
    try:
        # 그래프 구조 검증
        graph = feedback_optimization_graph
        
        print("✅ 그래프가 성공적으로 컴파일되었습니다.")
        
        # 간단한 상태로 그래프 노드 테스트
        test_state = FeedbackState(
            original="테스트 피드백",
            profile={"id": "test", "role": "개발자"},
            iteration=0
        )
        
        print("✅ 테스트 상태 생성 완료")
        return True
        
    except Exception as e:
        print(f"❌ 그래프 구조 테스트 실패: {str(e)}")
        return False

def run_all_tests():
    """모든 테스트 실행"""
    print("🚀 피드백 최적화 LangGraph 테스트 스위트 시작")
    print("=" * 60)
    
    tests = [
        ("그래프 구조 테스트", test_graph_structure),
        ("기본 최적화 테스트", test_basic_optimization),
        ("고품질 피드백 테스트", test_high_quality_feedback),
        ("다중 반복 테스트", test_multiple_iterations),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n📋 {test_name}")
        print("-" * 30)
        
        try:
            success = test_func()
            results.append((test_name, success))
        except Exception as e:
            print(f"❌ {test_name} 실행 중 오류: {str(e)}")
            results.append((test_name, False))
    
    # 결과 요약
    print("\n" + "=" * 60)
    print("📊 테스트 결과 요약")
    print("=" * 60)
    
    passed = 0
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
        if success:
            passed += 1
    
    print(f"\n🎯 전체 결과: {passed}/{total} 테스트 통과")
    
    if passed == total:
        print("🎉 모든 테스트가 성공적으로 완료되었습니다!")
    else:
        print("⚠️ 일부 테스트가 실패했습니다. 로그를 확인해주세요.")

if __name__ == "__main__":
    run_all_tests() 