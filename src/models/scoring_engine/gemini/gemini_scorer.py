import logging
import os
from typing import Optional, Dict, Any, List
from datetime import datetime

# LangChain 관련 임포트
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_vertexai import ChatVertexAI

# 프로젝트 내부 임포트
from src.config.config import GEMINI_MODEL, GEMINI_TEMPERATURE, MAX_TOKENS
from src.prompts.scoring.gemini.gemini_prompts import (
    SCORING_PROMPT_TEMPLATE,
    SYSTEM_INSTRUCTION,
)
from src.utils.storage_utils import setup_save_directory, save_result
from src.utils.structure import FeedbackEvaluation

# 로거 설정
logger = logging.getLogger("gemini_scorer")

# ===== 이전 방식 (직접 genai.Client 사용) - 주석 처리 =====
# import google.generativeai as genai
# from google.ai.generativelanguage import HttpOptions
# 
# # Genai 클라이언트 초기화 (Vertex AI 사용)
# client = genai.Client(http_options=HttpOptions(api_version="v1"))
# 
# # 이전 방식에서는 다음과 같이 직접 클라이언트를 사용했음:
# # response = client.models.generate_content(
# #     model="models/gemini-2.0-flash",
# #     contents=[{"parts": [{"text": prompt}]}],
# #     config={"temperature": 0.7, "max_output_tokens": 2048}
# # )
# ===== 현재 방식 (LangChain 사용) =====


class GeminiFeedbackScorer:
    """LangChain을 활용한 Gemini 피드백 스코어링 클래스"""
    
    def __init__(
        self,
        model_name: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        save_results: bool = True,
    ):
        # 모델 설정
        self.model_name = model_name or GEMINI_MODEL
        self.temperature = temperature if temperature is not None else GEMINI_TEMPERATURE
        self.max_tokens = max_tokens if max_tokens is not None else MAX_TOKENS
        self.save_results = save_results

        # 환경 설정
        project_id, credentials_path = self._setup_credentials()
        if not project_id:
            raise RuntimeError("Gemini 인증 설정 실패")

        # LangChain ChatVertexAI 초기화 - 프로젝트 ID 명시적 설정
        try:
            self.llm = ChatVertexAI(
                model_name=self.model_name,
                temperature=self.temperature,
                max_output_tokens=self.max_tokens,
                project=project_id,  # 환경변수에서 가져온 프로젝트 ID 명시적 설정
                location="us-central1"
            )

            # LangChain Expression Language (LCEL) 체인 구성
            prompt = ChatPromptTemplate.from_messages(
                [
                    ("system", SYSTEM_INSTRUCTION),
                    ("human", SCORING_PROMPT_TEMPLATE),
                ]
            )

            self.structured_llm_chain = prompt | self.llm.with_structured_output(
                FeedbackEvaluation
            )
            
            logger.info(
                f"LangChain Gemini 모델 초기화 완료: {self.model_name}, "
                f"project={project_id}, max_tokens={self.max_tokens}, temperature={self.temperature}"
            )
        except Exception as e:
            logger.error(f"ChatVertexAI 초기화 실패: {e}")
            raise RuntimeError(f"Gemini 모델 초기화 실패: {e}")

        # 저장 경로 설정
        if self.save_results:
            self.save_dir = setup_save_directory("gemini")
            logger.info(f"결과 저장 디렉토리 설정: {self.save_dir}")

    def _setup_credentials(self) -> tuple[Optional[str], Optional[str]]:
        """Gemini 인증 설정"""
        try:
            # Google Application Credentials 확인
            credentials_path = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
            if not credentials_path: 
                logger.error("환경변수가 설정되지 않았습니다.")
                return None, None
            
            # 자격 증명 파일 존재 확인 #로그 제거?
            if not os.path.exists(credentials_path):
                # 상대 경로인 경우 절대 경로로 변환 시도
                abs_path = os.path.abspath(credentials_path)
                if os.path.exists(abs_path):
                    credentials_path = abs_path
                    os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = abs_path
                    logger.info(f"자격 증명 파일 경로를 절대 경로로 업데이트: {abs_path}")
                else:
                    logger.error(f"자격 증명 파일을 찾을 수 없습니다: {credentials_path}")
                    return None, None
            
            # Google Cloud Project ID 확인
            project_id = os.getenv('GOOGLE_CLOUD_PROJECT')
            if not project_id:
                logger.error("환경변수가 설정되지 않았습니다.")
                return None, None
                
            logger.info(f"Gemini 인증 설정 완료 - Project: {project_id}, Credentials: {credentials_path}")
            return project_id, credentials_path
            
        except Exception as e:
            logger.error(f"Gemini 인증 설정 실패: {e}")
            return None, None

    def score_feedback(self, feedback: str) -> Optional[FeedbackEvaluation]:
        """
        피드백을 평가하고 스코어링 결과를 반환

        Args:
            feedback: 평가할 피드백 텍스트

        Returns:
            피드백 스코어링 결과 또는 None (에러 시)
        """
        try:
            logger.info("LangChain Gemini 피드백 평가 시작")
            
            # LangChain을 통한 구조화된 출력 호출
            logger.info("LangChain LCEL 체인 호출")
            result = self.structured_llm_chain.invoke({"feedback": feedback})
            
            logger.info("LangChain API 호출 성공 - 구조화된 출력 수신")
            
            # 결과 저장 (storage_utils에서 자동으로 Claude 형식으로 변환됨)
            if self.save_results and result:
                save_result(result, "gemini", self.save_dir, self.model_name, feedback)
            
            return result
            
        except Exception as e:
            logger.error(f"LangChain Gemini 피드백 평가 오류: {e}")
            return self._create_error_response(feedback, str(e))

    def _create_error_response(self, feedback: str, error_message: str) -> FeedbackEvaluation:
        """에러 응답 생성"""
        logger.error(f"LangChain Gemini 평가 에러: {error_message}")
        
        # FeedbackEvaluation 구조로 빈 결과 생성 >>>>>위로 올려버리기
        from src.utils.structure import BaseCategoryScore, BaseItemScore
        
        empty_categories = []
        category_names = [
            "Goal and Outcome Focus",
            "Tone and Manner", 
            "Specificity and Concreteness",
            "Clarity and Structure",
            "Recipient Adaptation",
            "Future Orientation and Actionability"
        ]
        
        for category_name in category_names:
            empty_categories.append(BaseCategoryScore(
                category=category_name,
                items=[],
                total_score=0
            ))
        
        return FeedbackEvaluation(
            final_score=0,
            categories=empty_categories
        )
