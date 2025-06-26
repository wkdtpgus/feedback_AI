import logging
import os
from typing import Optional, Dict, Any, List
from datetime import datetime

# LangChain 관련 임포트
from langchain_google_vertexai import ChatVertexAI

# 프로젝트 내부 임포트
from src.config.config import GEMINI_MODEL, GEMINI_TEMPERATURE, MAX_TOKENS
from src.utils.storage_utils import setup_save_directory, save_result
from src.utils.structure import FeedbackEvaluation
from src.prompts.scoring.gemini.gemini_prompts import generate_langchain_prompt

# 로거 설정
logger = logging.getLogger("gemini_scorer")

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
        if not self._setup_credentials():
            raise RuntimeError("Gemini 인증 설정 실패")

        # LangChain ChatVertexAI 초기화
        self.llm = ChatVertexAI(
            model_name=self.model_name,
            temperature=self.temperature,
            max_output_tokens=self.max_tokens,
            project=None,  # 환경변수에서 자동 가져옴
            location="us-central1"
        )
        
        # 구조화된 출력을 위한 체인 생성 (기존 FeedbackEvaluation 모델 사용)
        self.structured_llm = self.llm.with_structured_output(FeedbackEvaluation)
        
        logger.info(
            f"LangChain Gemini 모델 초기화 완료: {self.model_name}, "
            f"max_tokens={self.max_tokens}, temperature={self.temperature}"
        )

        # 저장 경로 설정
        if self.save_results:
            self.save_dir = setup_save_directory("gemini")
            logger.info(f"결과 저장 디렉토리 설정: {self.save_dir}")

    def _setup_credentials(self) -> bool:
        """Gemini 인증 설정"""
        try:
            # Google Application Credentials 확인
            if not os.getenv('GOOGLE_APPLICATION_CREDENTIALS'):
                logger.error("GOOGLE_APPLICATION_CREDENTIALS 환경변수가 설정되지 않았습니다.")
                return False
            
            # Google Cloud Project ID 확인
            if not os.getenv('GOOGLE_CLOUD_PROJECT'):
                logger.error("GOOGLE_CLOUD_PROJECT 환경변수가 설정되지 않았습니다.")
                return False
                
            logger.info("Gemini 인증 설정 완료")
            return True
            
        except Exception as e:
            logger.error(f"Gemini 인증 설정 실패: {e}")
            return False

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
            
            # 프롬프트 구성
            prompt = generate_langchain_prompt(feedback)
            
            # LangChain을 통한 구조화된 출력 호출
            logger.info("LangChain 구조화된 출력 API 호출")
            result = self.structured_llm.invoke(prompt)
            
            logger.info("LangChain API 호출 성공 - 구조화된 출력 수신")
            
            # 결과 저장 (storage_utils에서 자동으로 Claude 형식으로 변환됨)
            if self.save_results and result:
                save_result(result, "gemini", self.save_dir, self.model_name, feedback)
            
            return result
            
        except Exception as e:
            logger.error(f"LangChain Gemini 피드백 평가 오류: {e}")
            logger.error(f"오류 타입: {type(e)}")
            logger.error(f"오류 상세: {str(e)}")
            # 에러 응답을 반환하는 대신 None을 반환하여 앱에서 처리하도록 함
            return None

    def _create_error_response(self, feedback: str, error_message: str) -> FeedbackEvaluation:
        """에러 응답 생성"""
        logger.error(f"LangChain Gemini 평가 에러: {error_message}")
        
        # FeedbackEvaluation 구조로 빈 결과 생성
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
