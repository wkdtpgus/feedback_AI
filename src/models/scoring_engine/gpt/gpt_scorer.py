"""
GPT 모델을 사용한 피드백 스코어링 엔진 (V2 - 완전 동적 스키마 주입)
이 모듈은 GPT 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진을 제공합니다.
"""
import os
import json
import re
import math
import traceback
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Iterator

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate, PromptTemplate
from langchain_openai import ChatOpenAI

from src.utils.structure import GPTFeedbackResult, BaseCategoryScore, BaseItemScore
from src.config.config import GPT_MODEL, GPT_TEMPERATURE, MAX_TOKENS
from src.prompts.scoring.gpt.gpt_prompts_eng import SYSTEM_INSTRUCTION, SCORING_PROMPT_TEMPLATE
from src.utils.storage_utils import setup_save_directory, save_gpt_result
from src.utils.structure import FeedbackEvaluation # Pydantic 모델
from langchain_core.output_parsers import PydanticOutputParser # Updated import
from dataclasses import asdict

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("gpt_scorer")

class GPTFeedbackScorer:
    """
    AI 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진
    
    주요 기능:
    1. 피드백 텍스트 분석 및 점수 산출 (6개 카테고리, 30점 만점)
    2. 카테고리별 세부 항목(items) 평가 및 설명 제공
    3. 강점 및 개선점 분석
    """
    
    def __init__(self, 
                 model_name: Optional[str] = None, 
                 temperature: Optional[float] = None,
                 system_instruction: Optional[str] = None,
                 prompt_template: Optional[str] = None,
                 max_tokens: Optional[int] = None,
                 save_results: bool = True):
        """
        FeedbackScorer 초기화
        
        Args:
            model_name: 사용할 모델 이름(기본값: config에서 정의된 GPT_MODEL)
            temperature: 응답 다양성 조정 파라미터 (기본값: config.GPT_TEMPERATURE)
            system_instruction: 시스템 인스트럭션 (기본값: v6 프롬프트 사용)
            prompt_template: 프롬프트 템플릿 (기본값: v6 프롬프트 사용)
            max_tokens: 최대 토큰 수 (기본값: 모델별 기본 제한 사용)
            save_results: 결과를 파일로 저장할지 여부 (기본값: True)
        """
        self.model_name = model_name or GPT_MODEL
        self.temperature = temperature if temperature is not None else GPT_TEMPERATURE
        self.system_instruction = system_instruction or SYSTEM_INSTRUCTION
        self.prompt_template_str = prompt_template or SCORING_PROMPT_TEMPLATE
        self.max_tokens = max_tokens if max_tokens is not None else MAX_TOKENS
        self.save_results = save_results

        if self.save_results:
            self.save_dir = setup_save_directory("gpt")

        # PydanticOutputParser 초기화 (FeedbackEvaluation 모델 사용)
        self.parser = PydanticOutputParser(pydantic_object=FeedbackEvaluation)

        self.llm = ChatOpenAI(
            model_name=self.model_name, 
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            model_kwargs={'response_format': {"type": "json_object"}} # Ensure JSON output
        )
        
        self.prompt = ChatPromptTemplate(
            messages=[
                SystemMessagePromptTemplate.from_template(self.system_instruction),
                HumanMessagePromptTemplate.from_template(self.prompt_template_str)
            ],
            input_variables=["feedback"],
            partial_variables={"format_instructions": self.parser.get_format_instructions()}
        )
        self.chain = self.prompt | self.llm | self.parser

    def score_feedback(self, feedback: str) -> Optional[GPTFeedbackResult]:
        """
        피드백 텍스트를 평가하고 점수와 분석 결과 반환
        Args:
            feedback: 평가할 피드백 텍스트
        
        Returns:
            GPTFeedbackResult 객체 또는 오류 발생 시 None
        """
        try:
            # 1. LangChain을 사용하여 피드백 평가
            parsed_evaluation = self._evaluate_feedback(feedback)
            
            # 2. 최종 결과 객체 생성
            result = self._create_score_result(parsed_evaluation, feedback)

            # 3. 결과 저장 (설정된 경우)
            if self.save_results:
                save_gpt_result(result, self.save_dir)

            return result
        
        except Exception as e:
            logger.error(f"피드백 스코어링 중 오류 발생: {e}")
            logger.error(traceback.format_exc())
            
            # 4. 에러 결과 생성 및 저장
            error_result = self._create_error_result(feedback, str(e))
            if self.save_results:
                save_gpt_result(error_result, self.save_dir)

            return error_result

    def _evaluate_feedback(self, feedback: str) -> FeedbackEvaluation:
        """
        LangChain과 OpenAI를 사용하여 피드백 평가 수행 (Pydantic 모델 FeedbackEvaluation 사용)
        """
        try:
            # self.chain.invoke는 PydanticOutputParser에 의해 FeedbackEvaluation 객체를 반환합니다.
            response_pydantic: FeedbackEvaluation = self.chain.invoke({"feedback": feedback})
            return response_pydantic
        except Exception as e:
            logger.error(f"LLM 평가 중 오류: {e}")
            logger.error(traceback.format_exc()) # 상세 오류 로깅 추가
            raise # 예외를 다시 발생시켜 score_feedback에서 처리

    def _create_error_result(self, original_feedback: str, error_message: str) -> GPTFeedbackResult:
        """오류 발생 시 기본 FeedbackScoreResult 객체를 생성합니다."""
        default_category = BaseCategoryScore(
            category="Error",
            items=[],
            total_score=0
        )
        
        return GPTFeedbackResult(
            objective_focus=default_category,
            positive_tone=default_category,
            future_orientation=default_category,
            specificity=default_category,
            clarity=default_category,
            recipient_adaptation=default_category,
            total_score=0,
            original_feedback=original_feedback
        )

    def _create_score_result(self, parsed_eval: FeedbackEvaluation, original_feedback: str) -> GPTFeedbackResult:
        """
        파싱된 FeedbackEvaluation Pydantic 객체에서 FeedbackScoreResult 데이터클래스 객체를 생성합니다.
        총점은 LLM의 값을 신뢰하지 않고, 카테고리별 점수를 합산하여 재계산합니다.
        """
        try:
            category_name_to_field = {
                "Goal and Outcome Focus": "objective_focus",
                "Tone and Manner": "positive_tone",
                "Specificity and Concreteness": "specificity",
                "Clarity and Structure": "clarity",
                "Recipient Adaptation": "recipient_adaptation",
                "Future Orientation and Actionability": "future_orientation",
            }

            category_scores: Dict[str, BaseCategoryScore] = {}

            for pydantic_category in parsed_eval.categories:
                items_list = [
                    BaseItemScore(item=item.item, score=item.score, reason=item.reason)
                    for item in pydantic_category.items
                ] if pydantic_category.items else []

                category_recalculated_score = sum(item.score for item in items_list)

                category_score = BaseCategoryScore(
                    category=pydantic_category.category,
                    items=items_list,
                    total_score=category_recalculated_score
                )

                field_name = category_name_to_field.get(pydantic_category.category)
                if field_name:
                    category_scores[field_name] = category_score
                else:
                    logger.warning(f"Unrecognized category name '{pydantic_category.category}' from LLM.")

            recalculated_total_score = sum(cs.total_score for cs in category_scores.values())

            default_category = BaseCategoryScore(category="Missing", items=[], total_score=0)

            return GPTFeedbackResult(
                objective_focus=category_scores.get("objective_focus", default_category),
                positive_tone=category_scores.get("positive_tone", default_category),
                future_orientation=category_scores.get("future_orientation", default_category),
                specificity=category_scores.get("specificity", default_category),
                clarity=category_scores.get("clarity", default_category),
                recipient_adaptation=category_scores.get("recipient_adaptation", default_category),
                total_score=recalculated_total_score,
                original_feedback=original_feedback
            )

        except Exception as ex:
            logger.error(f"결과 객체 생성 중 오류 발생 (_create_score_result): {ex}")
            logger.error(traceback.format_exc())
            return self._create_error_result(original_feedback, str(ex))
