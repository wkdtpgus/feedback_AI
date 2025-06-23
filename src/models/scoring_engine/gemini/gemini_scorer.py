"""
Gemini 모델을 사용한 피드백 스코어링 엔진
이 모듈은 Google Gemini 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진을 제공합니다.
"""

import os
import json
import traceback
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Iterator

from dotenv import load_dotenv
from google import genai
from google.genai.types import HttpOptions
import sys
import os

# 프로젝트 루트 디렉토리를 파이썬 경로에 추가
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../"))
sys.path.insert(0, project_root)

from langchain_core.output_parsers import JsonOutputParser, PydanticOutputParser
from langchain_core.prompts import (
    ChatPromptTemplate,
    SystemMessagePromptTemplate,
    HumanMessagePromptTemplate,
)

from src.utils.structure import BaseCategoryScore, BaseItemScore, FeedbackEvaluation, GeminiFeedbackResult, convert_gemini_to_unified
from src.utils.storage_utils import setup_save_directory, save_result
from src.prompts.scoring.gemini.gemini_prompts import (
    SYSTEM_INSTRUCTION,
    SCORING_PROMPT_TEMPLATE,
)
from src.config.config import GEMINI_MODEL, GEMINI_TEMPERATURE, MAX_TOKENS

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("gemini_scorer")

# 환경변수 로드
load_dotenv()


class GeminiFeedbackScorer:
    """
    Google Gemini 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진

    주요 기능:
    1. 피드백 텍스트 분석 및 점수 산출
    2. 카테고리별 세부 항목(items) 평가 및 설명 제공
    3. 강점 및 개선점 분석
    """

    # 기본 모델 설정
    DEFAULT_MODEL = GEMINI_MODEL
    DEFAULT_TEMPERATURE = GEMINI_TEMPERATURE
    DEFAULT_MAX_TOKENS = MAX_TOKENS

    def __init__(
        self,
        model_name: Optional[str] = None,
        temperature: Optional[float] = None,
        system_instruction: Optional[str] = None,
        prompt_template: Optional[str] = None,
        max_tokens: Optional[int] = None,
        save_results: bool = True,
    ):
        """
        GeminiFeedbackScorer 초기화

        Args:
            model_name: 사용할 모델 이름(기본값: gemini-pro)
            temperature: 응답 다양성 조정 파라미터 (기본값: 0.0)
            system_instruction: 시스템 인스트럭션
            prompt_template: 프롬프트 템플릿
            max_tokens: 최대 토큰 수 (기본값: 2000)
            save_results: 결과를 파일로 저장할지 여부 (기본값: True)
        """
        self.model_name = model_name or self.DEFAULT_MODEL
        self.temperature = (
            temperature if temperature is not None else self.DEFAULT_TEMPERATURE
        )
        self.system_instruction = system_instruction or SYSTEM_INSTRUCTION
        self.prompt_template_str = prompt_template or SCORING_PROMPT_TEMPLATE
        self.max_tokens = (
            max_tokens if max_tokens is not None else self.DEFAULT_MAX_TOKENS
        )
        self.save_results = save_results

        # 서비스 계정 설정 및 환경 변수 검증
        self._setup_credentials()

        if self.save_results:
            self.save_dir = setup_save_directory("gemini")

        # Gemini 클라이언트 초기화
        self.client = self._initialize_client()

        # PydanticOutputParser 초기화 (FeedbackEvaluation 모델 사용)
        self.parser = PydanticOutputParser(pydantic_object=FeedbackEvaluation)

        # TODO: LangChain과 Gemini 통합 설정 (추후 구현)

    def _setup_credentials(self):
        """서비스 계정 설정 및 환경 변수 검증"""
        service_account_json = os.getenv("SERVICE_ACCOUNT_JSON")

        if service_account_json:
            if not os.path.isfile(service_account_json):
                raise FileNotFoundError(
                    f"Service account JSON not found: {service_account_json}"
                )
            # Activate Application Default Credentials
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = service_account_json
            try:
                with open(service_account_json, "r", encoding="utf-8") as f:
                    sa_info = json.load(f)
                    os.environ["GOOGLE_CLOUD_PROJECT"] = sa_info.get("project_id", "")
            except Exception as exc:
                logger.warning(f"Failed to parse service account JSON: {exc}")

        # Fallback to explicit env vars set in .env or shell
        os.environ["GOOGLE_CLOUD_PROJECT"] = os.getenv(
            "GOOGLE_CLOUD_PROJECT", os.environ.get("GOOGLE_CLOUD_PROJECT", "")
        )

        # Vertex AI 관련 환경 변수 설정
        os.environ.setdefault(
            "GOOGLE_GENAI_USE_VERTEXAI", os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "True")
        )
        os.environ.setdefault(
            "GOOGLE_CLOUD_LOCATION", os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
        )

        # Mandatory validation
        if not os.environ.get("GOOGLE_CLOUD_PROJECT"):
            raise EnvironmentError(
                "GOOGLE_CLOUD_PROJECT is not set. "
                "Set it via .env or via SERVICE_ACCOUNT_JSON."
            )

    def _initialize_client(self):
        """
        Google Gemini 클라이언트 초기화
        
        Returns:
            genai.Client: 초기화된 Gemini 클라이언트 객체
        """
        try:
            # 서비스 계정 JSON 처리
            service_account_json = os.getenv("SERVICE_ACCOUNT_JSON")
            if service_account_json:
                if not os.path.isfile(service_account_json):
                    raise FileNotFoundError(
                        f"Service account JSON not found: {service_account_json}"
                    )
                # 서비스 계정 자격 증명 활성화
                os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = service_account_json
                try:
                    with open(service_account_json, "r", encoding="utf-8") as f:
                        sa_info = json.load(f)
                        os.environ["GOOGLE_CLOUD_PROJECT"] = sa_info.get("project_id", "")
                except Exception as exc:
                    logger.warning(f"Failed to parse service account JSON: {exc}")

            # 환경변수 설정
            os.environ["GOOGLE_CLOUD_PROJECT"] = os.getenv(
                "GOOGLE_CLOUD_PROJECT", os.environ.get("GOOGLE_CLOUD_PROJECT", "")
            )

            # 필수 환경변수 검증
            if not os.environ.get("GOOGLE_CLOUD_PROJECT"):
                raise EnvironmentError(
                    "GOOGLE_CLOUD_PROJECT is not set. "
                    "Set it via .env or via SERVICE_ACCOUNT_JSON."
                )

            # 기타 선택적 환경변수 설정
            os.environ.setdefault(
                "GOOGLE_GENAI_USE_VERTEXAI", os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "True")
            )
            os.environ.setdefault(
                "GOOGLE_CLOUD_LOCATION", os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
            )

            # 클라이언트 초기화
            client = genai.Client(http_options=HttpOptions(api_version="v1"))
            logger.info("Google Gemini 클라이언트 초기화 성공")
            return client
        except Exception as e:
            logger.error(f"Google Gemini 클라이언트 초기화 실패: {e}")
            raise RuntimeError(f"Gemini 클라이언트 초기화 실패: {e}")

    def score_feedback(self, feedback: str) -> Optional[GeminiFeedbackResult]:
        """
        피드백 텍스트를 평가하고 점수와 분석 결과 반환
        Args:
            feedback: 평가할 피드백 텍스트

        Returns:
            GeminiFeedbackResult 객체 또는 오류 발생 시 None
        """
        try:
            logger.info(f"피드백 평가 시작 (모델: {self.model_name})")

            # 1. 프롬프트 구성
            from langchain_core.prompts import PromptTemplate

            # 프롬프트 템플릿에 포맷 지시자 추가
            format_instructions = self.parser.get_format_instructions()
            prompt_template = PromptTemplate(
                template=SCORING_PROMPT_TEMPLATE,
                input_variables=["feedback"],
                partial_variables={"format_instructions": format_instructions},
            )

            # 프롬프트 생성
            prompt = prompt_template.format(feedback=feedback)
            system_prompt = SYSTEM_INSTRUCTION

            # 2. Gemini 모델 호출 (Vertex AI 기반 방식)
            combined_prompt = f"{system_prompt}\n\n{prompt}\n\n피드백: {feedback}"

            # Vertex AI의 generate_content는 매개변수가 제한적임
            # 가장 기본적인 형태로 호출
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=combined_prompt,
            )

            # 3. 응답 파싱 (JSON 형식 예상)
            if not response.text:
                logger.error("Gemini 모델이 빈 응답을 반환했습니다.")
                return None

            # 응답에서 JSON 추출 시도
            try:
                # 응답에서 JSON 부분만 추출
                json_str = response.text
                if "```json" in json_str:
                    json_str = json_str.split("```json")[1].split("```")[0].strip()
                elif "```" in json_str:
                    json_str = json_str.split("```")[1].split("```")[0].strip()

                # JSON 파싱
                parsed_response = json.loads(json_str)

                # 4. 결과 객체 생성 - 사용자가 원하는 형식으로 변환
                categories = []
                final_score = 0
                
                # 카테고리 데이터 추출 및 변환
                for category_data in parsed_response.get("categories", []):
                    category_name = category_data.get("category", "")
                    items_dict = {}
                    
                    # 항목별 데이터 추출 및 변환
                    for item_data in category_data.get("items", []):
                        item_name = item_data.get("item", "")
                        item_score = item_data.get("score", 0)
                        item_reason = item_data.get("reason", "")
                        
                        # 항목 이름을 파스칼 케이스로 변환 (Result-Centered Expression -> Result-Centered Expression)
                        pascal_name = "".join([part.capitalize() for part in item_name.split()])
                        
                        items_dict[pascal_name] = {
                            "name": pascal_name,
                            "score": item_score,
                            "reason": item_reason
                        }
                    
                    # 카테고리 총점 계산
                    category_total = category_data.get("total_score", 0)
                    final_score += category_total
                    
                    # 카테고리 객체 생성
                    category_obj = {
                        "category": category_name,
                        "items": items_dict,
                        "total_score": category_total
                    }
                    
                    categories.append(category_obj)
                
                # 최종 결과 객체 생성
                raw_result = {
                    "success": True,
                    "result": {
                        "feedback_scoring": categories,
                        "final_score": final_score
                    },
                    "final_score": final_score,
                    "feedback_text": feedback
                }
                
                # 통합 구조로 변환 (기존 시스템과의 호환성을 위해)
                result = convert_gemini_to_unified({
                    "original_feedback": feedback,
                    "total_score": final_score,
                    "feedback_scoring": {
                        "categories": parsed_response.get("categories", [])
                    }
                })

                # 5. 결과 저장
                if self.save_results:
                    save_result(result, "gemini", self.save_dir)

                return result

            except json.JSONDecodeError as e:
                logger.error(f"JSON 파싱 오류: {e}")
                logger.error(f"\n원래 응답: {response.text}")
                return None

        except Exception as e:
            logger.error(f"피드백 스코어링 중 오류 발생: {e}")
            logger.error(traceback.format_exc())  # 상세 오류 로깅
            return None

    def test_model(self) -> bool:
        """
        Gemini 모델 테스트 실행
        Returns:
            bool: 테스트 성공 여부
        """
        try:
            logger.info(f"{self.model_name} 모델 테스트를 시작합니다.")
            test_prompt = "안녕하세요. 간단한 테스트 메시지입니다."

            # Vertex AI 기반 호출 방식으로 수정
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=test_prompt,
            )

            if response.text:
                logger.info(f"{self.model_name} 테스트 성공: {response.text[:100]}...")
                return True
            else:
                logger.error(f"{self.model_name} 테스트 실패: 빈 응답 반환")
                return False

        except Exception as e:
            logger.error(f"{self.model_name} 테스트 실패: {e}")
            return False


def test_gemini_model():
    """Gemini 모델 테스트 함수"""
    # 테스트할 모델 목록
    models_to_test = ["gemini-2.5-pro", "gemini-2.5-flash"]

    for model_name in models_to_test:
        try:
            logger.info(f"{model_name} 모델 테스트를 시작합니다.")
            # 직접 클라이언트를 사용하여 테스트
            test_prompt = "안녕하세요. 간단한 테스트 메시지입니다."
            response = genai.Client(http_options=HttpOptions(api_version="v1")).models.generate_content(
                model=model_name,
                contents=test_prompt,
            )
            
            if response.text:
                logger.info(f"{model_name} 테스트 성공: {response.text[:100]}...")
                return True
            else:
                logger.error(f"{model_name} 테스트 실패: 빈 응답 반환")
        except Exception as e:
            logger.error(f"{model_name} 테스트 실패: {e}")
            continue

    return False


def test_feedback_scoring():
    """피드백 평가 기능 테스트"""
    # 샘플 피드백 텍스트
    sample_feedback = """
    결과물은 괜찮았지만 너무 늦었어. 다음에는 시간 관리를 더 잘 했으면 좋겠어.
    """
    
    try:
        # Gemini 스코러 초기화
        logger.info("피드백 평가 테스트를 시작합니다.")
        scorer = GeminiFeedbackScorer(model_name="gemini-2.5-pro")
        
        # 피드백 평가 실행
        result = scorer.score_feedback(sample_feedback)
        
        if result:
            logger.info(f"피드백 평가 결과 (총점): {result.total_score}")
            logger.info("카테고리별 점수:")
            category_scores = result.get_category_scores()
            for category, score in category_scores.items():
                logger.info(f"- {category}: {score}")
                explanation = result.get_category_explanations().get(category, "")
                logger.info(f"  요약: {explanation[:50]}...")
            
            return True
        else:
            logger.error("피드백 평가 실패: 결과가 None입니다.")
            return False
            
    except Exception as e:
        logger.error(f"피드백 평가 테스트 중 오류 발생: {e}")
        logger.error(traceback.format_exc())
        return False


if __name__ == "__main__":
    """테스트 실행"""
    logger.info("Gemini 모델 테스트를 실행합니다.")
    
    # 기본 모델 테스트
    model_success = test_gemini_model()
    
    if model_success:
        logger.info("모델 테스트 완료!")
        
        # 피드백 평가 테스트
        feedback_success = test_feedback_scoring()
        
        if feedback_success:
            logger.info("피드백 평가 테스트 완료!")
        else:
            logger.error("피드백 평가 테스트 실패")
    else:
        logger.error("모델 테스트 실패")
