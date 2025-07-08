#!/usr/bin/env python3
"""
피드백 최적화 시스템 빠른 테스트
"""

import sys
import os

# 프로젝트 루트를 Python 경로에 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.feedback_generator.langgraph_optimizer import optimize_feedback

def test_quick_optimization():
    """빠른 최적화 테스트"""
    print("🚀 피드백 최적화 시스템 빠른 테스트 시작...")
    
    # 낮은 품질의 피드백 (개선이 필요한 사례)
    sample_feedback = "좋습니다."
    
    # 수용자 프로필
    sample_profile = {
        "id": "test_user",
        "name": "김개발자",
        "role": "주니어 개발자",
        "team": "백엔드팀",
        "experience_years": 2
    }
    
    try:
        print("📝 테스트 피드백:", sample_feedback)
        print("👤 수용자 프로필:", sample_profile)
        print("\n" + "="*50)
        
        # 최적화 실행
        result = optimize_feedback(sample_feedback, sample_profile)
        
        print("\n" + "="*50)
        print("📊 최적화 결과:")
        print(f"🔄 반복 횟수: {result.get('iteration', 0)}")
        
        # 원본 점수
        original_score = result.get('scores', {}).get('final_score', 0)
        print(f"📈 원본 점수: {original_score}/30")
        
        # 개선된 점수 (있는 경우)
        if 'improved_scores' in result:
            improved_score = result['improved_scores'].get('final_score', 0)
            print(f"📈 개선된 점수: {improved_score}/30")
            improvement = improved_score - original_score
            print(f"🎯 점수 향상: +{improvement}점 ({improvement/original_score*100:.1f}% 향상)")
        
        # 재작성 여부
        needs_rewrite = result.get('needs_rewrite', False)
        print(f"✏️ 재작성 필요: {'예' if needs_rewrite else '아니오'}")
        
        # 개선된 피드백 (있는 경우)
        if 'improved' in result:
            print(f"\n💬 개선된 피드백:")
            print(f"'{result['improved']}'")
        
        print("\n✅ 테스트 완료!")
        return True
        
    except Exception as e:
        print(f"❌ 테스트 실패: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    test_quick_optimization() 