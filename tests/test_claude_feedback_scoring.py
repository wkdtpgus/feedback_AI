"""
Claude API를 사용한 피드백 스코어링 테스트

이 모듈은 Claude API를 사용한 피드백 스코어링 시스템의 기능을 테스트합니다.

실행 방법:
    프로젝트 루트 디렉토리에서: python -m tests.test_claude_feedback_scoring
"""

import argparse
import os
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# 임포트
from src.config.config import CLAUDE_MODEL
from src.models.scoring_engine.claude.claude_scorer import ClaudeFeedbackScorer


def test_claude_feedback_scoring(feedback_text=None, model_name=CLAUDE_MODEL, max_tokens=3000, file_path=None):
    """
    Claude API를 사용한 피드백 스코어링 테스트 함수
    
    Args:
        feedback_text (str, optional): 평가할 피드백 텍스트
        model_name (str, optional): 사용할 Claude 모델
        max_tokens (int, optional): 최대 토큰 수
        file_path (str, optional): 피드백이 포함된 파일 경로
    """
    # 피드백 텍스트 가져오기
    if feedback_text is None:
        if file_path:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    feedback_text = f.read()
            except Exception as e:
                print(f"파일을 읽는 중 오류가 발생했습니다: {str(e)}")
                return
        else:
            # 예시 피드백
            feedback_text = """
            결과물은 괜찮았지만 너무 늦었어. 다음에는 시간 관리를 더 잘 했으면 좋겠어.
            """
            print("피드백이 제공되지 않아 예시 피드백을 사용합니다.")

    # 스코어러 초기화
    scorer = ClaudeFeedbackScorer(model_name=model_name, max_tokens=max_tokens)

    # 피드백 평가
    print("\n피드백 평가 중...\n")
    result = scorer.score_feedback(feedback_text)

    # 결과 출력
    if result["success"]:
        print("\n===== 피드백 평가 결과 =====")
        # 절대 경로로 파일 경로 출력
        absolute_path = os.path.abspath(result["file_path"])
        print(f"결과가 다음 파일에 저장되었습니다: {absolute_path}")
        # 파일이 존재하는지 확인
        if os.path.exists(absolute_path):
            print(f"파일 확인 완료: {os.path.getsize(absolute_path)} 바이트")
        else:
            print("경고: 파일이 생성되지 않았습니다.")
        
        return result
    else:
        print(f"\n오류 발생: {result['error']}")
        return result


def main():
    """
    명령줄에서 실행할 때 사용하는 메인 함수
    """
    parser = argparse.ArgumentParser(description="Claude API를 사용한 피드백 스코어링 테스트")
    parser.add_argument("--feedback", "-f", type=str, help="평가할 피드백 텍스트")
    parser.add_argument("--file", type=str, help="피드백이 포함된 파일 경로")
    parser.add_argument(
        "--model",
        type=str,
        default=CLAUDE_MODEL,
        help="사용할 Claude 모델",
    )
    parser.add_argument("--max-tokens", type=int, default=3000, help="최대 토큰 수")

    args = parser.parse_args()
    
    # 테스트 함수 호출
    test_claude_feedback_scoring(
        feedback_text=args.feedback,
        model_name=args.model,
        max_tokens=args.max_tokens,
        file_path=args.file
    )


if __name__ == "__main__":
    main()
