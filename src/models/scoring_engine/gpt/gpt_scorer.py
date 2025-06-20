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

from src.models.scoring_engine.gpt.structure import FeedbackScoreResult, CriterionScore, SubCriterionDetail
from src.utils.structure import GPTFeedbackResult, convert_gpt_to_unified
from src.config.config import GPT_MODEL, GPT_TEMPERATURE, MAX_TOKENS
from src.prompts.scoring.gpt.gpt_prompts_eng import SYSTEM_INSTRUCTION, SCORING_PROMPT_TEMPLATE
from src.utils.gpt_storage_utils import setup_gpt_save_directory, save_gpt_result
from src.utils.feedback_scoring_schema import FeedbackEvaluation, FeedbackCategory, ItemScore # Pydantic 모델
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
            self.save_dir = setup_gpt_save_directory()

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
            FeedbackScoreResult 객체 또는 오류 발생 시 None
        """
        try:
            parsed_evaluation: FeedbackEvaluation = self._evaluate_feedback(feedback)
            
            if self.save_results and parsed_evaluation:
                # 점수 재계산: LLM의 계산 오류를 바로잡아 저장 파일에 정확한 값을 기록
                recalculated_final_score = 0
                for category in parsed_evaluation.categories:
                    # 카테고리 내 아이템 점수 합산
                    category_recalculated_score = sum(item.score for item in category.items) if category.items else 0
                    category.total_score = category_recalculated_score  # 카테고리 점수 업데이트
                    recalculated_final_score += category_recalculated_score
                
                parsed_evaluation.final_score = recalculated_final_score # 최종 점수 업데이트

                # 재계산된 평가 결과를 파일에 저장
                raw_evaluation_dict = parsed_evaluation.model_dump()
                raw_evaluation_dict['original_feedback'] = feedback  # 원본 피드백 추가
                raw_data_filename = f"feedback_evaluation_raw_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{self.model_name.replace('.', '_')}.json"
                raw_data_filepath = os.path.join(self.save_dir, raw_data_filename)
                try:
                    with open(raw_data_filepath, "w", encoding="utf-8") as f:
                        json.dump(raw_evaluation_dict, f, ensure_ascii=False, indent=2)
                    logger.info(f"Raw evaluation data saved to: {raw_data_filepath}")
                except Exception as save_err:
                    logger.error(f"Error saving raw evaluation data: {save_err}")

            result = self._create_score_result(parsed_evaluation, feedback)
            # 기존 FeedbackScoreResult를 통합 구조의 GPTFeedbackResult로 변환
            return convert_gpt_to_unified(result)
        
        except Exception as e:
            logger.error(f"피드백 스코어링 중 오류 발생: {e}")
            logger.error(traceback.format_exc())
            if self.save_results:
                error_info = {
                    "feedback": feedback,
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                    "timestamp": datetime.now().isoformat()
                }
                save_gpt_result(error_info, self.save_dir, "feedback_evaluation_error")
            error_result = self._create_error_result(feedback, str(e))
            # 에러 결과도 통합 구조로 변환
            return convert_gpt_to_unified(error_result)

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

    def _create_error_result(self, original_feedback: str, error_message: str) -> FeedbackScoreResult:
        """오류 발생 시 기본 FeedbackScoreResult 객체를 생성합니다."""
        default_criterion = CriterionScore(score=0, reason=f"Error: {error_message}", items={})
        # structure.py에 interpretation 필드가 추가되었으므로 여기도 반영
        return FeedbackScoreResult(
            objective_focus=default_criterion,
            positive_tone=default_criterion,
            future_orientation=default_criterion,
            specificity=default_criterion,
            clarity=default_criterion,
            recipient_adaptation=default_criterion,
            total_score=0,
            original_feedback=original_feedback,
            interpretation=f"An error occurred during scoring: {error_message}"
        )

    def _create_score_result(self, parsed_eval: FeedbackEvaluation, original_feedback: str) -> FeedbackScoreResult:
        """
        파싱된 FeedbackEvaluation Pydantic 객체에서 FeedbackScoreResult 데이터클래스 객체를 생성합니다.
        총점은 LLM의 값을 신뢰하지 않고, 카테고리별 점수를 합산하여 재계산합니다.
        """
        try:
            # Pydantic 모델의 카테고리 이름을 내부 필드 이름으로 변환하는 간단한 매핑
            category_name_to_field = {
                "Goal and Outcome Focus": "objective_focus",
                "Tone and Manner": "positive_tone",
                "Specificity and Concreteness": "specificity",
                "Clarity and Structure": "clarity",
                "Recipient Adaptation": "recipient_adaptation",
                "Future Orientation and Actionability": "future_orientation",
            }

            criterion_scores: Dict[str, CriterionScore] = {}

            for pydantic_category in parsed_eval.categories:
                sub_items_dict = {
                    item.item: SubCriterionDetail(score=item.score, reason=item.reason)
                    for item in pydantic_category.items
                } if pydantic_category.items else {}

                # 각 카테고리의 점수를 하위 항목 점수의 합으로 재계산
                category_recalculated_score = sum(item.score for item in pydantic_category.items) if pydantic_category.items else 0

                criterion = CriterionScore(
                    score=category_recalculated_score,  # 재계산된 카테고리 총점 사용
                    reason="", # 카테고리 레벨의 reason은 LLM 출력에 없으므로 빈 문자열 유지
                    items=sub_items_dict
                )

                field_name = category_name_to_field.get(pydantic_category.category)
                if field_name:
                    criterion_scores[field_name] = criterion
                else:
                    logger.warning(f"Unrecognized category name '{pydantic_category.category}' from LLM.")

            # 총점 재계산
            recalculated_total_score = sum(cs.score for cs in criterion_scores.values())

            # 누락된 카테고리에 대비해 .get()으로 안전하게 값을 가져와 결과 객체 생성
            return FeedbackScoreResult(
                objective_focus=criterion_scores.get("objective_focus", CriterionScore(score=0, reason="Missing", items={})),
                positive_tone=criterion_scores.get("positive_tone", CriterionScore(score=0, reason="Missing", items={})),
                future_orientation=criterion_scores.get("future_orientation", CriterionScore(score=0, reason="Missing", items={})),
                specificity=criterion_scores.get("specificity", CriterionScore(score=0, reason="Missing", items={})),
                clarity=criterion_scores.get("clarity", CriterionScore(score=0, reason="Missing", items={})),
                recipient_adaptation=criterion_scores.get("recipient_adaptation", CriterionScore(score=0, reason="Missing", items={})),
                total_score=recalculated_total_score,
                original_feedback=original_feedback
            )

        except Exception as ex:
            logger.error(f"결과 객체 생성 중 오류 발생 (_create_score_result): {ex}")
            logger.error(traceback.format_exc())
            return self._create_error_result(original_feedback, str(ex))
