import os
import json
import logging
import sys
from datetime import datetime
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import load_prompt
from langchain_core.output_parsers import JsonOutputParser
from dotenv import load_dotenv

from src.config.config import (
    CLAUDE_MODEL,
    CLAUDE_TEMPERATURE,
    CLAUDE_MODEL_TOKEN_LIMITS,
)
from src.utils.claude_storage_utils import setup_claude_save_directory, save_claude_result

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("claude_scorer")

# .env 파일 로드
load_dotenv()

# 프로젝트 루트 기준 절대 경로로 프롬프트 파일 로드
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

class ClaudeFeedbackScorer:
    """
    Claude API를 사용하여 피드백 텍스트를 평가하는 클래스
    LangChain의 JsonOutputParser를 활용하여 응답 파싱을 자동화합니다.
    """

    TOKEN_LIMITS = CLAUDE_MODEL_TOKEN_LIMITS

    def __init__(self, model_name=CLAUDE_MODEL, max_tokens=None):
        """
        초기화 함수
        Args:
            model_name (str): 사용할 Claude 모델 이름
            max_tokens (int): 최대 토큰 수 (None인 경우 모델 기본값 사용)
        """

        # 모델 이름 저장
        self.model_name = model_name
        
        # 모델에 맞는 최대 토큰 설정
        if max_tokens is None:
            max_tokens = self.TOKEN_LIMITS.get(model_name, 4000)
        else:
            # 사용자 지정 토큰이 모델 제한을 초과하는 경우 조정
            model_limit = self.TOKEN_LIMITS.get(model_name, 4000)
            if max_tokens > model_limit:
                logger.warning(
                    f"지정한 max_tokens({max_tokens})가 {model_name}의 제한({model_limit})을 초과하여 {model_limit}으로 조정됩니다."
                )
                max_tokens = model_limit

        # Claude API 설정
        self.llm = ChatAnthropic(
            model_name=model_name, max_tokens=max_tokens, temperature=CLAUDE_TEMPERATURE
        )
        logger.info(
            f"모델 초기화 완료: {model_name}, max_tokens={max_tokens}, temperature={CLAUDE_TEMPERATURE}"
        )

        # 저장 경로 설정 및 생성
        self.save_dir = setup_claude_save_directory()

    def score_feedback(self, feedback_text):
        """
        피드백 텍스트를 분석하여 점수를 계산
        Args:
            feedback_text (str): 평가할 피드백 텍스트
        Returns:
            dict: 피드백 점수 및 분석 결과
        """

        # 1. 템플릿 로드
        try:
            # 프롬프트 템플릿 로드
            self.prompt_template = load_prompt(
                "src/prompts/scoring/claude/claude_prompts.yaml"
            )
            logger.info("프롬프트 템플릿을 성공적으로 로드했습니다.")
        except (FileNotFoundError, IOError) as e:
            logger.error(f"프롬프트 템플릿 파일을 찾을 수 없거나 읽을 수 없습니다: {e}")
            raise
        except ValueError as e:
            logger.error(f"프롬프트 템플릿 형식이 잘못되었습니다: {e}")
            raise

        # 빈 피드백 체크
        if not feedback_text or not feedback_text.strip():
            return {"success": False, "error": "피드백이 비어 있습니다."}

        # 피드백 길이 체크
        if len(feedback_text) < 10:
            return {"success": False, "error": "피드백이 너무 짧습니다."}

        try:
            # 프롬프트 포맷팅 및 LLM 체인 구성
            formatted_prompt = self.prompt_template.format(feedback=feedback_text)
            
            # LLM 호출
            response = self.llm.invoke(formatted_prompt)
            content_text = response.content

            # JsonOutputParser를 사용하여 직접 파싱
            self.parser = JsonOutputParser()
            result = self.parser.parse(content_text)

            # 결과 저장
            return save_claude_result(self.save_dir, result, feedback_text, self.model_name)

        except json.JSONDecodeError as json_error:
            error_msg = f"응답을 JSON으로 파싱할 수 없습니다: {str(json_error)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg
            }
            
        except Exception as e:
            error_msg = f"피드백 평가 중 예상치 못한 오류 발생: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg
            }




