import logging
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage
from dotenv import load_dotenv

# 설정 및 유틸리티 임포트
from src.config.config import CLAUDE_MODEL, CLAUDE_TEMPERATURE
from src.utils.claude_storage_utils import (
    setup_claude_save_directory,
    save_claude_result,
    create_claude_error_response
)
from src.models.scoring_engine.claude.structure import ClaudeFeedbackResult
from src.prompts.scoring.claude.claude_prompts import SYSTEM_INSTRUCTION

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("claude_scorer")

# .env 파일 로드
load_dotenv()


class ClaudeFeedbackScorer:

    def __init__(self, model_name=CLAUDE_MODEL, max_tokens=3000, save_results=True):
        # 모델 이름 저장
        self.model_name = model_name
        self.save_results = save_results

        # Claude API 설정
        self.llm = ChatAnthropic(
            model_name=model_name, max_tokens=max_tokens, temperature=CLAUDE_TEMPERATURE
        )
        logger.info(
            f"모델 초기화 완료: {model_name}, max_tokens={max_tokens}, temperature={CLAUDE_TEMPERATURE}"
        )

        # structured_output 사용하여 Pydantic 모델로 출력 형식 지정
        self.structured_llm = self.llm.with_structured_output(ClaudeFeedbackResult)
        logger.info("structured_output 초기화 완료")

        # 저장 경로 설정
        if self.save_results:
            self.save_dir = setup_claude_save_directory()
            logger.info(f"결과 저장 디렉토리 설정: {self.save_dir}")

    def score_feedback(self, feedback_text: str) -> ClaudeFeedbackResult:

        try:
            # 피드백 전처리
            # 리스트인 경우 문자열로 변환
            if isinstance(feedback_text, list):
                feedback_text = "\n".join(feedback_text)

            # 공백 제거 및 길이 검사
            processed_feedback = feedback_text.strip()
            if not processed_feedback or len(processed_feedback) < 10:
                raise ValueError(
                    "피드백 텍스트가 비어있거나 너무 짧습니다 (최소 10자 이상)."
                )

            # 프롬프트 메시지 생성 및 Claude API 호출
            try:
                # 피드백을 포함한 메시지 생성
                formatted_messages = [
                    SystemMessage(content=SYSTEM_INSTRUCTION),
                    HumanMessage(content=f"{processed_feedback}"),
                ]

                # 간단한 로깅 (개발 또는 디버깅 모드에서만 활성화)
                if logger.getEffectiveLevel() <= logging.DEBUG:
                    logger.debug(
                        f"Claude API에 전달되는 피드백 길이: {len(processed_feedback)} 문자"
                    )
                    for i, msg in enumerate(formatted_messages):
                        logger.debug(f"Claude API 메시지 {i+1}: {msg.type}")

                # Claude API 호출
                result_schema = self.structured_llm.invoke(formatted_messages)
            except Exception as e:
                logger.error(f"Claude API 호출 중 오류 발생: {e}")
                raise

            # 디버그용 로깅
            logger.info(f"Claude API 구조화 결과: {result_schema}")

            # 구조화된 결과에 피드백 텍스트 추가
            result_schema.feedback_text = processed_feedback
            result = result_schema

            # 결과 저장 (설정된 경우)
            if self.save_results:
                save_claude_result(result, self.save_dir, self.model_name)

            return result

        except Exception as e:
            logger.error(f"피드백 평가 오류: {e}")
            return create_claude_error_response(processed_feedback, str(e))
