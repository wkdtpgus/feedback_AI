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

# 스코어링 엔진 임포트 - 직접 임포트 방식으로 변경
from src.models.scoring_engine.gpt.gpt_scorer import GPTFeedbackScorer

def test_feedback_scoring(example_index=None):
    """피드백 스코어링 기능 테스트
    
    Args:
        example_index (int, optional): 테스트할 특정 예시의 인덱스 (0, 1, 2). None이면 모든 예시 테스트.
    """
    # 스코어링 엔진 초기화
    scorer = GPTFeedbackScorer()
    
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
        # 디버깅 로그만 출력
        print(f"\n[디버깅] 예시 {i} 평가 시작...")
        
        try:
            # 피드백 평가 수행
            result = scorer.score_feedback(feedback)
            
            # 디버깅 로그 출력
            if hasattr(scorer, 'last_confidence_metrics') and scorer.last_confidence_metrics:
                print(f"[디버깅] 평균 확신도: {scorer.last_confidence_metrics.get('average_token_confidence', 0):.4f}")
                
            # 결과 저장 경로 출력 (이 부분은 gpt_scorer.py의 _save_result 메서드에서 출력됨)
                
        except Exception as e:
            print(f"오류 발생: {e}")

# 테스트 실행
if __name__ == "__main__":
    test_feedback_scoring()
