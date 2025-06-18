"""
GPT 모델을 사용한 피드백 스코어링 엔진 (V2 - 완전 동적 스키마 주입)
이 모듈은 GPT 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진을 제공합니다.
"""
import os
import json
import re
import math
import traceback
from datetime import datetime
from typing import Dict, Any, List, Optional, Iterator

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate, PromptTemplate
from langchain_openai import ChatOpenAI

from src.models.scoring_engine.gpt.structure import FeedbackScoreResult, CriterionScore, SubCriterionDetail
from src.config.config import GPT_MODEL, GPT_TEMPERATURE # MAX_TOKENS is no longer used directly for model limits here
from src.prompts.scoring.gpt.gpt_prompts_eng_v6 import SYSTEM_INSTRUCTION, SCORING_PROMPT_TEMPLATE, CATEGORY_MAPPING
from src.utils.gpt_storage_utils import setup_gpt_save_directory, save_gpt_result
from src.utils.feedback_scoring_schema import FeedbackEvaluation, CategoryScore as CategoryScorePydantic, SubcriterionScore as SubcriterionScorePydantic # Pydantic 모델
from langchain_core.output_parsers import PydanticOutputParser # Updated import
from dataclasses import asdict

# CATEGORY_MAPPING from prompts can still be used for defining categories if needed elsewhere,
# but not for direct parsing key mapping in the scorer.

class GPTFeedbackScorerV2:
    """
    AI 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진 (V2)
    
    주요 기능:
    1. 피드백 텍스트 분석 및 점수 산출 (6개 카테고리, 30점 만점)
    2. 카테고리별 세부 항목(items) 평가 및 설명 제공
    3. 강점 및 개선점 분석
    """
    
    MODEL_TOKEN_LIMITS: Dict[str, int] = {
        "gpt-4o": 8192,  # Example: gpt-4o's context window is large, but consider output token limits.
        "gpt-4.1-mini": 4096, # Default model in config.py
        "gpt-4-turbo": 4096, # Example output limit for gpt-4 turbo
        "gpt-3.5-turbo": 4096, # Example limit for gpt-3.5-turbo
        # Add other models and their respective output token limits as needed
    }
    DEFAULT_MAX_TOKENS_FALLBACK = 2048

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
        self.max_tokens = max_tokens if max_tokens is not None else self.MODEL_TOKEN_LIMITS.get(self.model_name, self.DEFAULT_MAX_TOKENS_FALLBACK)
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

    def score_feedback(self, feedback: str) -> Optional[FeedbackScoreResult]:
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
                raw_evaluation_dict = parsed_evaluation.model_dump()
                raw_evaluation_dict['original_feedback'] = feedback  # 원본 피드백 추가
                raw_data_filename = f"feedback_evaluation_raw_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{self.model_name.replace('.', '_')}.json"
                raw_data_filepath = os.path.join(self.save_dir, raw_data_filename)
                try:
                    with open(raw_data_filepath, "w", encoding="utf-8") as f:
                        json.dump(raw_evaluation_dict, f, ensure_ascii=False, indent=2)
                    print(f"Raw evaluation data saved to: {raw_data_filepath}")
                except Exception as save_err:
                    print(f"Error saving raw evaluation data: {save_err}") 

            return self._create_score_result(parsed_evaluation, feedback)
        
        except Exception as e:
            print(f"피드백 스코어링 중 오류 발생: {e}")
            print(traceback.format_exc())
            if self.save_results:
                error_info = {
                    "feedback": feedback,
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                    "timestamp": datetime.now().isoformat()
                }
                save_gpt_result(error_info, self.save_dir, "feedback_evaluation_error")
            return self._create_error_result(feedback, str(e))

    def _evaluate_feedback(self, feedback: str) -> FeedbackEvaluation:
        """
        LangChain과 OpenAI를 사용하여 피드백 평가 수행 (Pydantic 모델 FeedbackEvaluation 사용)
        """
        try:
            # self.chain.invoke는 PydanticOutputParser에 의해 FeedbackEvaluation 객체를 반환합니다.
            response_pydantic: FeedbackEvaluation = self.chain.invoke({"feedback": feedback})
            return response_pydantic
        except Exception as e:
            print(f"LLM 평가 중 오류: {e}")
            print(traceback.format_exc()) # 상세 오류 로깅 추가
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
        """
        try:
            final_criterion_scores: Dict[str, CriterionScore] = {}

            for pydantic_cat_key, pydantic_cat_data in parsed_eval.categories.items():
                # pydantic_cat_key는 'objective_focus' 등 snake_case
                # pydantic_cat_data는 CategoryScorePydantic 객체
                
                sub_items_for_dataclass: Dict[str, SubCriterionDetail] = {}
                if pydantic_cat_data.items:
                    for pydantic_sub_key, pydantic_sub_data in pydantic_cat_data.items.items():
                        # pydantic_sub_key는 'result_centered_expression' 등 snake_case
                        # pydantic_sub_data는 SubcriterionScorePydantic 객체
                        sub_items_for_dataclass[pydantic_sub_key] = SubCriterionDetail(
                            score=pydantic_sub_data.score,
                            reason=pydantic_sub_data.reason
                        )
                
                final_criterion_scores[pydantic_cat_key] = CriterionScore(
                    score=pydantic_cat_data.score,
                    reason=pydantic_cat_data.reason,
                    items=sub_items_for_dataclass if sub_items_for_dataclass else None
                )
            
            # FeedbackScoreResult 필드명과 parsed_eval.categories의 키가 일치한다고 가정하고 직접 할당
            return FeedbackScoreResult(
                objective_focus=final_criterion_scores.get('objective_focus', CriterionScore(score=0, reason="N/A", items=None)),
                positive_tone=final_criterion_scores.get('tone_and_manner', # 프롬프트 v6는 tone_and_manner
                                                       final_criterion_scores.get('positive_tone', CriterionScore(score=0, reason="N/A", items=None))),
                future_orientation=final_criterion_scores.get('future_orientation_and_actionability', # 프롬프트 v6는 future_orientation_and_actionability
                                                           final_criterion_scores.get('future_orientation', CriterionScore(score=0, reason="N/A", items=None))),
                specificity=final_criterion_scores.get('specificity_content_context', # 프롬프트 v6는 specificity_content_context
                                                     final_criterion_scores.get('specificity', CriterionScore(score=0, reason="N/A", items=None))),
                clarity=final_criterion_scores.get('clarity_sentence_language_structure', # 프롬프트 v6는 clarity_sentence_language_structure
                                                 final_criterion_scores.get('clarity', CriterionScore(score=0, reason="N/A", items=None))),
                recipient_adaptation=final_criterion_scores.get('audience_appropriateness', # 프롬프트 v6는 audience_appropriateness
                                                             final_criterion_scores.get('recipient_adaptation', CriterionScore(score=0, reason="N/A", items=None))),
                total_score=parsed_eval.total_score,
                original_feedback=original_feedback,
                interpretation=parsed_eval.interpretation
            )
            
        except Exception as ex:
            print(f"결과 객체 생성 중 오류 발생 (_create_score_result): {ex}")
            print(traceback.format_exc())
            return self._create_error_result(original_feedback, str(ex))

# 사용 예시 (테스트용)
if __name__ == "__main__":
    # 테스트용 피드백
    test_feedback = "Your presentation was good, but you seemed nervous."
    
    # 스코어러 인스턴스 생성
    scorer = GPTFeedbackScorerV2()
    
    # 피드백 평가 실행
    result = scorer.score_feedback(test_feedback)

    # 결과 출력 (테스트용)
    print("\n스코어링 결과:")
    if result:
        print(f"  총점: {result.total_score}")
        print(f"  해석: {result.interpretation}")
        print("  카테고리별 점수:")

        # 모든 카테고리 점수 출력
        for field_name in result.__dataclass_fields__:
            if field_name not in ['total_score', 'interpretation', 'original_feedback']:
                category_score = getattr(result, field_name)
                if category_score:
                    display_name = field_name.replace('_', ' ').title()
                    print(f"    {display_name}: {category_score.score} - {category_score.reason}")
                    if category_score.items:
                        for item_key, item_val in category_score.items.items():
                            # item_val은 CriterionScore 객체이므로 속성으로 직접 접근합니다.
                            score = item_val.score
                            reason = item_val.reason
                            print(f"      - {item_key}: {score} ({reason})")
    else:
        print("스코어링 실패")

    # 상세 JSON 결과 확인
    if result:
        print("\nRaw JSON Output (from FeedbackScoreResult):")
        # FeedbackScoreResult는 dataclass이므로 asdict와 json.dumps를 사용해 출력합니다.
        print(json.dumps(asdict(result), indent=2, ensure_ascii=False))
