import os
import json
import logging
import traceback
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import load_prompt
from langchain_core.output_parsers import JsonOutputParser
from dotenv import load_dotenv

# 임포트 경로 설정 후 임포트
from src.config.config import (
    CLAUDE_MODEL,
    CLAUDE_TEMPERATURE,
)
from src.utils.claude_storage_utils import (
    setup_claude_save_directory,
    save_claude_result,
)
from src.models.scoring_engine.claude.structure import (
    ClaudeFeedbackResult,
    ItemScore,
    CategoryScore,
)

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("claude_scorer")

# .env 파일 로드
load_dotenv()


class ClaudeFeedbackScorer:
    """
    Claude API를 사용하여 피드백 텍스트를 평가하는 클래스
    LangChain의 JsonOutputParser를 활용하여 응답 파싱을 자동화합니다.
    """

    def __init__(self, model_name=CLAUDE_MODEL, max_tokens=3000):
        """
        초기화 함수
        Args:
            model_name (str): 사용할 Claude 모델 이름
            max_tokens (int): 최대 토큰 수 (기본값: 3000)
        """

        # 모델 이름 저장
        self.model_name = model_name

        # Claude API 설정
        self.llm = ChatAnthropic(
            model_name=model_name, max_tokens=3000, temperature=CLAUDE_TEMPERATURE
        )
        logger.info(
            f"모델 초기화 완료: {model_name}, max_tokens=3000, temperature={CLAUDE_TEMPERATURE}"
        )

        # JSON 파서 설정
        self.parser = JsonOutputParser()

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

            # JSON 파서를 사용하여 파싱
            json_result = self.parser.parse(content_text)

            try:
                # JSON 결과를 Pydantic 모델로 변환
                feedback_scoring = []

                for category_data in json_result.get("feedback_scoring", []):
                    category_name = category_data.get("category", "")
                    items = []

                    for item_data in category_data.get("items", []):
                        item = ItemScore(
                            item=item_data.get("item", ""),
                            score=item_data.get("score", 0),
                            reason=item_data.get("reason", "")
                        )
                        items.append(item)

                    category = CategoryScore(
                        category=category_name,
                        items=items,
                        total_score=category_data.get("total_score", 0)
                    )
                    feedback_scoring.append(category)

                # 최종 결과 모델 생성
                result_model = ClaudeFeedbackResult(
                    feedback_scoring=feedback_scoring,
                    final_score=json_result.get("final_score", 0),
                    feedback_text=feedback_text
                )

                # 결과 저장
                result = {
                    "success": True,
                    "scores": result_model.model_dump(),
                    "error": None
                }

                return save_claude_result(self.save_dir, result_model.model_dump(), feedback_text, self.model_name)

            except Exception as parse_error:
                logger.warning(f"Pydantic 변환 실패, 기존 방식으로 시도: {parse_error}")

                # 기존 방식으로 결과 저장
                return save_claude_result(self.save_dir, json_result, feedback_text, self.model_name)

        except json.JSONDecodeError as json_error:
            error_msg = f"응답을 JSON으로 파싱할 수 없습니다: {str(json_error)}"
            logger.error(error_msg)
            logger.error(f"JSON 파싱 오류 상세 정보: {traceback.format_exc()}")
            return ClaudeResponse(success=False, error=error_msg).model_dump()

        except Exception as e:
            error_msg = f"피드백 평가 중 예상치 못한 오류 발생: {str(e)}"
            logger.error(error_msg)
            return {"success": False, "error": error_msg}
