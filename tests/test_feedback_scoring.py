"""
피드백 스코어링 시스템 테스트
이 모듈은 피드백 스코어링 시스템의 기능을 테스트합니다.

실행 방법:
    프로젝트 루트 디렉토리에서: python -m tests.test_feedback_scoring
"""
import json
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# 스코어링 엔진 임포트 - 프로젝트 구조에 따라 임포트
from src.models.scoring_engine.gpt import feedback_scorer

def test_feedback_scoring(example_index=None):
    """피드백 스코어링 기능 테스트
    
    Args:
        example_index (int, optional): 테스트할 특정 예시의 인덱스 (0, 1, 2). None이면 모든 예시 테스트.
    """
    # 스코어링 엔진 초기화
    scorer = feedback_scorer.FeedbackScorer()
    
    # 테스트할 피드백 예시
    feedback_examples = [
        "결과물은 괜찮았지만 너무 늦었어. 다음에는 시간 관리를 더 잘 했으면 좋겠어.",
        "이번 프로젝트에서 당신의 기술적 기여는 인상적이었습니다. 하지만 팀 미팅에 자주 늦게 참석하는 것이 문제였습니다. 앞으로는 시간 관리에 더 신경 써주세요.",
        "코드 품질이 좋았고 문서화도 잘 되어 있었습니다. 다음 프로젝트에서는 팀원들과의 소통을 더 자주 해주시면 좋겠습니다."
    ]
    
    # 특정 예시만 테스트하거나 모든 예시 테스트
    if example_index is not None and 0 <= example_index < len(feedback_examples):
        examples_to_test = [(example_index + 1, feedback_examples[example_index])]
    else:
        examples_to_test = enumerate(feedback_examples, 1)
    
    # 각 피드백 예시에 대해 평가 수행
    for i, feedback in examples_to_test:
        print(f"\n{'='*80}")
        print(f"[예시 {i}] 피드백: {feedback}")
        print(f"{'='*80}")
        
        try:
            # 피드백 평가 수행
            result = scorer.score_feedback(feedback)
            
            # 기본 결과 요약 출력
            print("\n📊 점수 요약:")
            print(result.get_score_summary())
            
            # 카테고리별 점수 출력 제거
            
            # 확신도 메트릭 출력 추가
            if hasattr(scorer, 'last_confidence_metrics') and scorer.last_confidence_metrics:
                print("\n📊 확신도 메트릭 (Confidence Metrics):")
                print(f"  평균 토큰 확신도: {scorer.last_confidence_metrics.get('average_token_confidence', 0):.4f}")
                print(f"  최소 토큰 확신도: {scorer.last_confidence_metrics.get('min_token_confidence', 0):.4f}")
                print(f"  불확실 토큰 비율: {scorer.last_confidence_metrics.get('uncertain_tokens_ratio', 0):.4f}")
                
                # 최소 확신도 토큰 출력
                if 'lowest_confidence_token' in scorer.last_confidence_metrics and scorer.last_confidence_metrics['lowest_confidence_token']:
                    lowest_token = scorer.last_confidence_metrics['lowest_confidence_token']
                    print(f"\n  최소 확신도 토큰: '{lowest_token['token']}' (확신도: {lowest_token['prob']:.4f})")
                    
                    if 'top_alternatives' in lowest_token and lowest_token['top_alternatives']:
                        print("    대체 후보 토큰:")
                        for i, alt in enumerate(lowest_token['top_alternatives'][:3]):
                            print(f"      {i+1}. '{alt['token']}' (확신도: {alt['prob']:.4f})")
                
                # 불확실한 토큰 목록 출력 (상위 10개)
                if 'uncertain_tokens' in scorer.last_confidence_metrics and scorer.last_confidence_metrics['uncertain_tokens']:
                    uncertain_tokens = scorer.last_confidence_metrics['uncertain_tokens']
                    print(f"\n  불확실한 토큰 목록 (상위 10개, 총 {len(uncertain_tokens)}개):")
                    for i, token_info in enumerate(uncertain_tokens[:10]):
                        print(f"    {i+1}. '{token_info['token']}' (확신도: {token_info['prob']:.4f})")
                        
                        if 'top_alternatives' in token_info and token_info['top_alternatives']:
                            top_alt = token_info['top_alternatives'][0] if token_info['top_alternatives'] else None
                            if top_alt:
                                print(f"       주요 대체 후보: '{top_alt['token']}' (확신도: {top_alt['prob']:.4f})")
                                
                # 카테고리별 확신도 출력
                if 'category_confidence' in scorer.last_confidence_metrics:
                    print("\n  카테고리별 확신도:")
                    for category, confidence in scorer.last_confidence_metrics['category_confidence'].items():
                        print(f"    - {category}: {confidence:.4f}")
                
        except Exception as e:
            print(f"오류 발생: {e}")

# 테스트 실행
if __name__ == "__main__":
    test_feedback_scoring()
