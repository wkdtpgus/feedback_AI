import os
import json
import logging
import sys
from datetime import datetime

# LangChain 관련 임포트
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import load_prompt
from langchain_core.output_parsers import JsonOutputParser

# 환경 변수 관련
from dotenv import load_dotenv

# 절대 경로 임포트 사용
from src.config.config import (
    CLAUDE_MODEL,
    CLAUDE_TEMPERATURE,
    CLAUDE_MODEL_TOKEN_LIMITS,
)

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

    # CLAUDE_MODEL_TOKEN_LIMITS는 config.py에서 import 함
    # 클래스 내부에서 사용하기 위해 클래스 변수로 다시 할당
    TOKEN_LIMITS = CLAUDE_MODEL_TOKEN_LIMITS

    def __init__(self, model_name=CLAUDE_MODEL, max_tokens=None):
        """
        초기화 함수

        Args:
            model_name (str): 사용할 Claude 모델 이름
            max_tokens (int): 최대 토큰 수 (None인 경우 모델 기본값 사용)
        """
        # 환경 변수 로드
        load_dotenv()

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
        self._setup_save_directory()

    def _setup_save_directory(self):
        """
        결과 저장을 위한 디렉토리를 설정하고 생성합니다.
        """
        # 상대 경로를 사용하여 저장 경로 설정
        self.save_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../../../data/feedback_scores")
        )

        # 로그용 디렉토리도 설정 (기존 코드와 호환성 유지)
        self.log_dir = os.path.abspath(
            os.path.join(
                os.path.dirname(__file__), "../../../../data/feedback_scores_log"
            )
        )

        # 디렉토리가 없으면 생성
        os.makedirs(self.save_dir, exist_ok=True)
        os.makedirs(self.log_dir, exist_ok=True)
        print(f"결과 저장 경로: {self.save_dir}")
        print(f"로그 저장 경로: {self.log_dir}")

    def score_feedback(self, feedback_text):
        """
        피드백 텍스트를 분석하여 점수를 매깁니다.
        LangChain의 JsonOutputParser를 사용하여 응답을 자동으로 파싱합니다.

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
        except Exception as e:
            logger.error(f"프롬프트 템플릿 로드 실패: {e}")
            raise

        try:
            # 빈 피드백 체크
            if not feedback_text or not feedback_text.strip():
                return {"success": False, "error": "피드백이 비어 있습니다."}

            # 피드백 길이 체크
            if len(feedback_text) < 10:
                return {"success": False, "error": "피드백이 너무 짧습니다."}

            # 프롬프트 포맷팅 및 LLM 체인 구성
            formatted_prompt = self.prompt_template.format(feedback=feedback_text)

            try:
                # LLM 호출
                response = self.llm.invoke(formatted_prompt)
                content_text = response.content

                # JsonOutputParser를 사용하여 직접 파싱
                self.parser = JsonOutputParser()
                result = self.parser.parse(content_text)

                # 결과 저장
                return self._save_result(result, feedback_text)

            except json.JSONDecodeError as json_error:
                error_msg = f"응답을 JSON으로 파싱할 수 없습니다: {str(json_error)}"
                logger.error(error_msg)
                return {
                    "success": False,
                    "error": error_msg
                }

            except Exception as e:
                error_msg = f"피드백 평가 처리 중 오류 발생: {str(e)}"
                logger.error(error_msg)
                return {
                    "success": False,
                    "error": error_msg
                }

        except Exception as e:
            # 기타 오류
            error_msg = f"피드백 평가 중 오류 발생: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg
            }

    def _save_result(self, result, feedback_text):
        """
        평가 결과를 JSON 파일로 저장합니다.

        Args:
            result (dict): 평가 결과
            feedback_text (str): 원본 피드백 텍스트

        Returns:
            dict: 저장 결과 정보
        """
        try:
            # 타임스탬프 생성
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # 저장할 데이터 구성
            data = {"timestamp": timestamp, "feedback": feedback_text, "scores": result}

            # 파일명 생성
            filename = f"feedback_score_{timestamp}.json"
            file_path = os.path.join(self.save_dir, filename)

            # JSON 파일로 저장
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            # 성공 결과 반환 - 웹 인터페이스와의 호환성을 위해 scores 키를 최상위에도 추가
            return {
                "success": True,
                "file_path": file_path,
                "scores": result,
                "feedback_scoring": result.get("feedback_scoring", []),
                "final_score": result.get("final_score", 0),
            }

        except Exception as e:
            # 저장 중 오류 발생
            error_msg = f"결과 저장 중 오류 발생: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg
            }


