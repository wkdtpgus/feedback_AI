"""
피드백 최적화 LangGraph 테스트 파일 - 기본 테스트만 실행
"""
import os
import sys
import json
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
    recipient_id = "kim_min_seo"
    
    print(f"📝 원본 피드백: {poor_feedback.strip()}")
    print(f"👤 수용자 ID: {recipient_id}")
    
    try:
        # 피드백 최적화 실행
        result = optimize_feedback(poor_feedback, recipient_id)
        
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
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 피드백 최적화 기본 테스트 시작")
    print("=" * 60)
    
    success = test_basic_optimization()
    
    if success:
        print("\n✅ 기본 최적화 테스트 완료!")
    else:
        print("\n❌ 기본 최적화 테스트 실패") 
        