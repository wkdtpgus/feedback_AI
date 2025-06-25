"""
Gemini 피드백 스코어링 테스트 스크립트
LangChain 구조화된 출력을 통한 JSON 강제성 테스트
"""

import argparse
import logging
import sys
import os

# 프로젝트 루트를 Python 경로에 추가
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models.scoring_engine.gemini.gemini_scorer import GeminiFeedbackScorer

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_gemini")


def test_gemini_feedback_scoring(
    feedback_text: str,
    model_name: str = None,
    max_tokens: int = None,
    temperature: float = None,
    save_results: bool = True,
):
    """
    Gemini 피드백 스코어링 테스트 (LangChain 구조화된 출력 사용)

    Args:
        feedback_text: 평가할 피드백 텍스트
        model_name: 사용할 모델 이름
        max_tokens: 최대 토큰 수
        temperature: 온도 설정
        save_results: 결과 저장 여부
    """
    logger.info("Gemini 피드백 평가 테스트를 시작합니다.")

    try:
        # Gemini 스코어러 초기화
        scorer = GeminiFeedbackScorer(
            model_name=model_name,
            temperature=temperature,
            max_tokens=max_tokens,
            save_results=save_results,
        )

        # 설정 정보 출력
        logger.info(f"사용 모델: {scorer.model_name}")
        logger.info(f"최대 토큰: {scorer.max_tokens}")
        logger.info(f"온도: {scorer.temperature}")
        logger.info(f"평가할 피드백:\n{feedback_text}")

        # 피드백 평가 실행
        result = scorer.score_feedback(feedback_text)

        if result:
            # 결과 출력
            print("=" * 50)
            print("📊 Gemini 피드백 평가 결과 (LangChain 구조화된 출력)")
            print("=" * 50)
            print(f"총점: {result.final_score}/30")
            print("\n📈 카테고리별 점수:")
            
            # 카테고리별 점수 출력
            for category in result.categories:
                print(f"- {category.category}: {category.total_score}/5")
            
            print(f"\n📝 원본 피드백: {feedback_text}")
            
            # 구조화된 출력의 장점 표시
            print("\n🎯 LangChain 구조화된 출력의 장점:")
            print("✅ JSON 파싱 오류 없음")
            print("✅ Pydantic 모델을 통한 타입 안전성")
            print("✅ 자동 검증 및 변환")
            print("✅ 100% 일관된 출력 형식")
            
            logger.info("✅ Gemini 피드백 평가 테스트 성공!")
            return True
        else:
            logger.error("❌ 피드백 평가에서 결과를 받지 못했습니다.")
            return False

    except Exception as e:
        logger.error(f"❌ 테스트 중 오류 발생: {e}")
        return False

def main():
    """메인 함수"""
    parser = argparse.ArgumentParser(description="Gemini 피드백 스코어링 테스트")
    
    parser.add_argument(
        "--feedback", 
        type=str, 
        help="평가할 피드백 텍스트"
    )
    parser.add_argument(
        "--file", 
        type=str, 
        help="피드백이 저장된 파일 경로"
    )
    parser.add_argument(
        "--model", 
        type=str, 
        default=None,
        help="사용할 모델 이름 (기본값: gemini-2.5-flash)"
    )
    parser.add_argument(
        "--max-tokens", 
        type=int, 
        default=None,
        help="최대 토큰 수 (기본값: 5000)"
    )
    parser.add_argument(
        "--temperature", 
        type=float, 
        default=None,
        help="온도 설정 (기본값: 0.0)"
    )
    parser.add_argument(
        "--no-save", 
        action="store_true",
        help="결과를 파일로 저장하지 않음"
    )
    parser.add_argument(
        "--test-connection", 
        action="store_true",
        help="모델 연결만 테스트"
    )

    args = parser.parse_args()
    # 피드백 텍스트 준비
    feedback_text = None
    
    if args.feedback:
        feedback_text = args.feedback
    elif args.file:
        try:
            with open(args.file, 'r', encoding='utf-8') as f:
                feedback_text = f.read().strip()
        except Exception as e:
            logger.error(f"파일 읽기 오류: {e}")
            return False
    else:
        # 기본 테스트 피드백
        feedback_text = """
        7년차 디자이너로써 성과 개선 요청과 관련하여 최근 신규 기능 개발 관련 프로젝트 기여도는 매우 높게 평가됩니다. 
        특히 UI 개선 제안 역량이 업무 효율성에 기여한 바가 큽니다. 
        하지만 문서화 습관 부분은 종종 병목 요소로 작용할 수 있어요. 개선을 위한 작은 실천부터 시작해보면 어떨까요?
        """

    # 테스트 실행
    return test_gemini_feedback_scoring(
        feedback_text=feedback_text,
        model_name=args.model,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        save_results=not args.no_save,
    )


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 