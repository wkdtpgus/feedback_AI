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


def test_claude_feedback_scoring(
    feedback_text=None, model_name=CLAUDE_MODEL, max_tokens=3000, file_path=None
):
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
            feedback_text = """프로젝트 결과물의 품질은 전반적으로 양호했으나, 제출 기한을 3일 초과하여 일정 관리에 문제가 있었습니다. 특히 중간 보고서에서 언급한 데이터 분석 부분은 잘 작성되었으나, 최종 결론 도출 과정이 다소 미흡했습니다. 다음 프로젝트에서는 주간 진행 상황을 팀에 공유하고, 시간 관리 계획을 구체적으로 수립하여 기한 내에 완료할 수 있도록 개선이 필요합니다. 향후 유사한 프로젝트를 진행할 때 참고할 수 있도록 이번 경험을 문서화해 두면 좋겠습니다."""
            print("피드백이 제공되지 않아 예시 피드백을 사용합니다.")

    # 스코어러 초기화
    scorer = ClaudeFeedbackScorer(model_name=model_name, max_tokens=max_tokens)

    # 피드백 평가
    print("\n피드백 평가 중...\n")
    result = scorer.score_feedback(feedback_text)

    # 결과 출력
    # Pydantic 모델에서는 속성 접근 방식 사용
    # 성공 여부는 feedback_scoring이 비어있지 않은지로 판단
    if hasattr(result, 'feedback_scoring') and result.feedback_scoring:
        print("\n===== 피드백 평가 결과 =====")
        # 저장 디렉토리 경로 출력
        save_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../data/feedback_scores")
        )
        print(f"결과가 다음 디렉토리에 저장되었습니다: {save_dir}")

        # 가장 최근 파일 찾기
        try:
            files = [
                f
                for f in os.listdir(save_dir)
                if f.startswith("feedback_score_") and f.endswith(".json")
            ]
            if files:
                latest_file = max(
                    files, key=lambda x: os.path.getmtime(os.path.join(save_dir, x))
                )
                absolute_path = os.path.join(save_dir, latest_file)
                print(f"최신 결과 파일: {absolute_path}")
                print(f"파일 확인 완료: {os.path.getsize(absolute_path)} 바이트")
            else:
                print("경고: 결과 파일을 찾을 수 없습니다.")
        except Exception as e:
            print(f"파일 확인 중 오류 발생: {str(e)}")

        return result
    else:
        # 오류 메시지 출력 - feedback_text를 표시하여 사용자가 오류 상황을 이해하도록 도움
        error_msg = "API 응답 처리 중 오류 발생"
        print(f"\n오류 발생: {error_msg}")
        print(f"\n피드백 텍스트: {result.feedback_text if hasattr(result, 'feedback_text') else ''}")
        return result


def main():
    """
    명령줄에서 실행할 때 사용하는 메인 함수
    """
    parser = argparse.ArgumentParser(
        description="Claude API를 사용한 피드백 스코어링 테스트"
    )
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
        file_path=args.file,
    )


if __name__ == "__main__":
    main()
