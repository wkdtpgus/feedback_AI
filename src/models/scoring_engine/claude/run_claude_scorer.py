"""
Claude API를 사용한 피드백 스코어링 실행 파일
"""

import argparse
import os
import json
import sys
from typing import Dict, Any, Optional, Union

# 프로젝트 루트 경로 추가
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../..'))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# 환경 변수 로딩
from dotenv import load_dotenv

# 절대 경로 임포트 사용
from src.config.config import CLAUDE_MODEL, CLAUDE_MODEL_TOKEN_LIMITS

# 같은 패키지 내에서 상대 경로 임포트 사용
from .claude_scorer import ClaudeFeedbackScorer


def main():
    """
    피드백 스코어링 실행 함수
    """
    parser = argparse.ArgumentParser(description="Claude API를 사용한 피드백 스코어링")
    parser.add_argument("--feedback", "-f", type=str, help="평가할 피드백 텍스트")
    parser.add_argument("--file", type=str, help="피드백이 포함된 파일 경로")
    parser.add_argument(
        "--model",
        type=str,
        default=CLAUDE_MODEL,
        help="사용할 Claude 모델",
    )
    parser.add_argument("--max-tokens", type=int, default=4000, help="최대 토큰 수")

    args = parser.parse_args()

    # 피드백 텍스트 가져오기
    feedback_text = ""
    if args.feedback:
        feedback_text = args.feedback
    elif args.file:
        try:
            with open(args.file, "r", encoding="utf-8") as f:
                feedback_text = f.read()
        except Exception as e:
            print(f"파일을 읽는 중 오류가 발생했습니다: {str(e)}")
            sys.exit(1)
    else:
        # 예시 피드백
        feedback_text = """
        결과물은 괜찮았지만 너무 늦었어. 다음에는 시간 관리를 더 잘 했으면 좋겠어.
        """
        print("피드백이 제공되지 않아 예시 피드백을 사용합니다.")

    # 스코어러 초기화
    scorer = ClaudeFeedbackScorer(model_name=args.model, max_tokens=args.max_tokens)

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
    else:
        print(f"\n오류 발생: {result['error']}")


if __name__ == "__main__":
    main()