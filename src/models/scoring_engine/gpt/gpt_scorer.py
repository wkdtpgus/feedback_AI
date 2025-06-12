"""
GPT 모델을 사용한 피드백 스코어링 엔진
이 모듈은 GPT 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진을 제공합니다.
"""
import os
import json
import re
import math
import traceback
from datetime import datetime
from typing import Dict, Any, List, Optional

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from src.models.scoring_engine.gpt.structure import FeedbackScoreResult, CriterionScore
from src.config.config import GPT_MODEL, GPT_TEMPERATURE, GPT_MODEL_TOKEN_LIMITS
from src.prompts.scoring.gpt.gpt_prompts_eng_v4 import SYSTEM_INSTRUCTION, SCORING_PROMPT_TEMPLATE, CATEGORY_MAPPING

# 카테고리 매핑에서 필요한 상수 추출
CATEGORY_KEYS = list(CATEGORY_MAPPING["category_display_names"].keys())
CATEGORY_DISPLAY_NAMES = CATEGORY_MAPPING["category_display_names"]

# 영어 카테고리 이름과 키 매핑 정보
ENGLISH_TO_KEY_MAPPING = {k: v for k, v in CATEGORY_MAPPING.items() if k not in ["category_display_names", "subcriteria"]}

# 서브크라이테리아 정보 추출
SUBCRITERIA_KEYS = {}
SUBCRITERIA_DISPLAY_NAMES = {}

for category_key, subcriteria_dict in CATEGORY_MAPPING["subcriteria"].items():
    SUBCRITERIA_KEYS[category_key] = list(subcriteria_dict.keys())
    for sub_key, sub_name in subcriteria_dict.items():
        full_key = f"{category_key}.{sub_key}"
        SUBCRITERIA_DISPLAY_NAMES[full_key] = sub_name


class GPTFeedbackScorer:
    """
    AI 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진
    
    주요 기능:
    1. 피드백 텍스트 분석 및 점수 산출 (6개 카테고리, 30점 만점)
    2. 카테고리별 세부 항목(subcriteria) 평가 및 설명 제공
    3. 강점 및 개선점 분석
    """
    
    class SubcriterionScore(BaseModel):
        score: int = Field(description="세부 항목 점수 (0 또는 1)")
        explanation: str = Field(description="세부 항목 평가 설명")
    
    class CategoryScore(BaseModel):
        score: int = Field(description="카테고리 점수 (0-5)")
        explanation: str = Field(description="카테고리 평가 설명")
        subcriteria: Dict[str, 'GPTFeedbackScorer.SubcriterionScore'] = Field(description="세부 항목별 점수 및 설명")
    
    class FeedbackEvaluation(BaseModel):
        total_score: int = Field(description="총점 (0-30)")
        categories: Dict[str, 'GPTFeedbackScorer.CategoryScore'] = Field(description="카테고리별 점수 및 설명")
        strengths: List[str] = Field(description="피드백의 강점 목록")
        improvement_areas: List[str] = Field(description="피드백의 개선 영역 목록")
    
    # GPT 모델별 최대 토큰 제한
    MODEL_TOKEN_LIMITS = GPT_MODEL_TOKEN_LIMITS

    def __init__(self, 
                 model_name = None, 
                 temperature = None,
                 system_instruction = None,
                 prompt_template = None,
                 max_tokens = None,
                 save_results = True):
        """
        FeedbackScorer 초기화
        
        Args:
            model_name: 사용할 모델 이름(기본값: config에서 정의된 GPT_MODEL)
            temperature: 응답 다양성 조정 파라미터 (기본값: config.GPT_TEMPERATURE)
            system_instruction: 시스템 인스트럭션 (기본값: None)
            prompt_template: 프롬프트 템플릿 (기본값: None)
            max_tokens: 최대 토큰 수 (기본값: 모델별 기본 제한 사용)
            save_results: 결과를 파일로 저장할지 여부 (기본값: True)
        """
        # 모델 설정
        self.model_name = model_name if model_name is not None else GPT_MODEL
        self.temperature = temperature if temperature is not None else GPT_TEMPERATURE
        self.system_instruction = system_instruction if system_instruction is not None else SYSTEM_INSTRUCTION
        self.prompt_template = prompt_template if prompt_template is not None else SCORING_PROMPT_TEMPLATE
        self.save_results = save_results
        
        # API 키는 LangChain이 자동으로 환경 변수에서 가져오므로 별도 설정 불필요
        self.api_key = None
            
        # 모델에 맞는 최대 토큰 설정
        self.max_tokens = max_tokens
        if self.max_tokens is None:
            self.max_tokens = self.MODEL_TOKEN_LIMITS.get(self.model_name, 4000)
        else:
            # 사용자 지정 토큰이 모델 제한을 초과하는 경우 조정
            model_limit = self.MODEL_TOKEN_LIMITS.get(self.model_name, 4000)
            if self.max_tokens > model_limit:
                print(f"경고: 지정한 max_tokens({self.max_tokens})가 {self.model_name}의 제한({model_limit})을 초과하여 {model_limit}으로 조정됩니다.")
                self.max_tokens = model_limit
                
        # LangChain LLM 초기화
        self.llm = ChatOpenAI(
            model=self.model_name,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            api_key=self.api_key, #langchain apikey 없어서 오류발생?
            model_kwargs={"response_format": {"type": "json_object"}}
        )
                
        # 결과 저장 디렉토리 설정
        if self.save_results:
            self._setup_save_directory()
    
    def _map_category_name_to_key(self, category_name: str) -> str:
        """
        영어 카테고리 이름을 내부 키로 매핑
        
        Args:
            category_name: 카테고리 이름 (영어 또는 한국어)
            
        Returns:
            str: 매핑된 내부 키 (매핑 실패 시 None)
        """
        # 영어 카테고리 이름과 키 매핑 시도
        for eng_name, key in ENGLISH_TO_KEY_MAPPING.items():
            if eng_name.lower() == category_name.lower() or \
               eng_name.lower() in category_name.lower() or \
               category_name.lower() in eng_name.lower():
                return key
        
        # 한국어 카테고리 이름과 키 매핑 시도
        for key, display_name in CATEGORY_DISPLAY_NAMES.items():
            if display_name.lower() == category_name.lower() or \
               display_name.lower() in category_name.lower() or \
               category_name.lower() in display_name.lower():
                return key
        
        return None
    

    def _setup_save_directory(self):
        """
        결과 저장을 위한 디렉토리를 설정하고 생성합니다.
        """
        # 상대 경로를 사용하여 저장 경로 설정
        self.save_dir = os.path.abspath(os.path.join(
            os.path.dirname(__file__), 
            "../../../../src/data/feedback_scores/gpt"
        ))
        
        # 디렉토리가 없으면 생성
        os.makedirs(self.save_dir, exist_ok=True)
        print(f"결과 저장 경로: {self.save_dir}")
    
    def _save_result(self, result, feedback_text):
        """
        평가 결과를 JSON 파일로 저장합니다.

        Args:
            result (FeedbackScoreResult): 평가 결과 객체
            feedback_text (str): 원본 피드백 텍스트

        Returns:
            dict: 저장 결과 정보
        """
        try:
            # 타임스탬프 생성
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # 저장할 데이터 구성
            data = {
                "timestamp": timestamp,
                "feedback": feedback_text,
                "model": self.model_name,
                "scores": {
                    "total_score": result.total_score,
                    "categories": {}
                },
                "strengths": result.strengths,
                "improvement_areas": result.improvement_areas
            }
            
            # 카테고리별 점수 및 설명 추가
            for category_key in CATEGORY_KEYS:
                category_score = getattr(result, category_key)
                data["scores"]["categories"][category_key] = {
                    "score": category_score.score,
                    "explanation": category_score.explanation,
                    "subcriteria": {}
                }
                
                # 서브크라이테리아 점수 추가
                if category_score.subcriteria_scores:
                    for sub_key, sub_data in category_score.subcriteria_scores.items():
                        data["scores"]["categories"][category_key]["subcriteria"][sub_key] = {
                            "score": sub_data["score"],
                            "explanation": sub_data["explanation"]
                        }

            # 파일명 생성
            filename = f"gpt_feedback_score_{timestamp}.json"
            file_path = os.path.join(self.save_dir, filename)

            # JSON 파일로 저장
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            print(f"결과가 저장되었습니다: {file_path}")
            # 성공 결과 반환
            return {"success": True, "file_path": file_path, "scores": data["scores"]}

        except Exception as e:
            print(f"결과 저장 중 오류 발생: {str(e)}")
            print(traceback.format_exc())
            # 저장 중 오류 발생
            return {"success": False, "error": str(e)}
    
    def score_feedback(self, feedback: str) -> FeedbackScoreResult:
        """
        피드백 텍스트를 평가하고 점수와 분석 결과 반환
        
        Args:
            feedback: 평가할 피드백 텍스트
            
        Returns:
            FeedbackScoreResult: 평가 결과 객체
        """
        try:
            # 피드백 평가 수행
            result_json = self._evaluate_feedback(feedback)
            
            # 결과 객체 생성
            result = self._create_score_result(result_json, feedback)
            
            # 결과 저장 (설정된 경우)
            if self.save_results:
                self._save_result(result, feedback)
                
            return result
            
        except Exception as e:
            print(f"피드백 평가 중 오류 발생: {e}")
            print(traceback.format_exc())
            return self._create_error_result(feedback, str(e))
    

    def _evaluate_feedback(self, feedback: str) -> Dict[str, Any]:
        """
        LangChain과 OpenAI를 사용하여 피드백 평가 수행
        
        Args:
            feedback: 평가할 피드백 텍스트

        Returns:
            Dict[str, Any]: 평가 결과 JSON
        """
        try:
            # JSON 출력 파서 설정
            parser = JsonOutputParser(pydantic_object=self.FeedbackEvaluation)
            
            # 프롬프트 템플릿 설정
            prompt = ChatPromptTemplate.from_messages([
                ("system", self.system_instruction),
                ("user", self.prompt_template.replace('{feedback}', feedback)),
                ("system", "\n\n{format_instructions}")
            ])
            
            # 파서 포맷 지침 추가
            prompt_with_parser = prompt.partial(format_instructions=parser.get_format_instructions())
            
            # 프롬프트 렌더링
            messages = prompt_with_parser.invoke({})
            
            # self.llm을 사용하여 응답 생성
            response = self.llm.invoke(messages)
            
            # 파서를 통해 결과 구조화
            result_json = parser.invoke(response.content)
            print(f"LangChain 응답: {str(result_json)[:200]}...")  # 디버깅용 출력 (응답 앞부분만)
            
            # 이전 버전 호환성: category_scores가 있는 경우 categories로 변환
            if hasattr(result_json, 'category_scores') and not hasattr(result_json, 'categories'):
                result_json.categories = result_json.category_scores
            
            # 딕셔너리로 변환하여 반환
            return result_json.dict() if hasattr(result_json, 'dict') else result_json
            
        except Exception as ex:
            print(f"피드백 평가 중 오류 발생: {ex}")
            print(traceback.format_exc())
            # 빈 결과 반환 (기본 구조만 포함)
            return {
                "total_score": 0,
                "categories": {},
                "strengths": ["평가 중 오류가 발생했습니다."],
                "improvement_areas": ["평가 중 오류가 발생했습니다."]
            }
    
    def _create_error_result(self, original_feedback: str, error_message: str) -> FeedbackScoreResult:
        """
        오류 발생 시 기본 결과 객체 생성
        
        Args:
            original_feedback: 원본 피드백 텍스트
            error_message: 오류 메시지
            
        Returns:
            FeedbackScoreResult: 오류 정보가 포함된 결과 객체
        """
        # 빈 기준 점수 생성
        empty_score = CriterionScore(score=0, explanation=f"오류: {error_message}", subcriteria_scores={})
        
        # 결과 객체 생성
        return FeedbackScoreResult(
            objective_focus=empty_score,
            positive_tone=empty_score,
            future_orientation=empty_score,
            specificity=empty_score,
            clarity=empty_score,
            recipient_adaptation=empty_score,
            total_score=0,
            strengths=[],
            improvement_areas=[f"오류: {error_message}"],
            original_feedback=original_feedback
        )
    
    def _create_score_result(self, result_json: Dict[str, Any], original_feedback: str) -> FeedbackScoreResult:
        """
        API 응답 JSON에서 FeedbackScoreResult 객체 생성
        
        Args:
            result_json: API 응답 JSON
            original_feedback: 원본 피드백 텍스트
            
        Returns:
            FeedbackScoreResult: 평가 결과 객체
        """
        try:
            # 카테고리 정보 추출
            categories = result_json.get("categories", {})
            
            # 기본 카테고리 점수 초기화
            category_scores = {
                "objective_focus": CriterionScore(score=0, explanation="", subcriteria_scores={}),
                "positive_tone": CriterionScore(score=0, explanation="", subcriteria_scores={}),
                "future_orientation": CriterionScore(score=0, explanation="", subcriteria_scores={}),
                "specificity": CriterionScore(score=0, explanation="", subcriteria_scores={}),
                "clarity": CriterionScore(score=0, explanation="", subcriteria_scores={}),
                "recipient_adaptation": CriterionScore(score=0, explanation="", subcriteria_scores={})
            }
            
            # 총점 가져오기 (없으면 0)
            total_score = result_json.get("total_score", 0)
            
            # 카테고리 매핑 (API 응답의 카테고리 이름을 내부 키로 변환)
            category_name_to_key = {
                "Objective Focus": "objective_focus",
                "Positive Tone": "positive_tone",
                "Tone and Attitude": "positive_tone",  # 추가: 'Tone and Attitude'도 'positive_tone'으로 매핑
                "Future Orientation": "future_orientation",
                "Specificity": "specificity",
                "Clarity": "clarity",
                "Recipient Adaptation": "recipient_adaptation"
            }
            
            # categories가 딕셔너리인 경우 (LangChain JsonOutputParser 형식)
            if isinstance(categories, dict):
                for category_name, category_data in categories.items():
                    # 카테고리 이름을 내부 키로 변환
                    category_key = category_name_to_key.get(category_name)
                    if not category_key:
                        # 직접 매핑이 안 되면 유사한 이름 찾기
                        for key, name in category_name_to_key.items():
                            if key.lower() in category_name.lower() or category_name.lower() in key.lower():
                                category_key = name
                                break
                    
                    # 카테고리 키가 유효한지 확인
                    if not category_key or category_key not in category_scores:
                        print(f"알 수 없는 카테고리: {category_name}")
                        continue
                    
                    # 점수와 설명 추출
                    score = category_data.get("score", 0)
                    explanation = category_data.get("explanation", "")
                    
                    # 점수 범위 제한 (0-5)
                    score = max(0, min(5, score))
                    
                    # subcriteria 처리 - 세부 항목 점수 추출
                    subcriteria_scores_for_category = {}
                    subcriteria = category_data.get("subcriteria", {})
                    
                    # subcriteria가 딕셔너리인 경우
                    if isinstance(subcriteria, dict):
                        sub_explanations = []
                        for sub_key, sub_data in subcriteria.items():
                            sub_score = sub_data.get("score", 0)
                            sub_explanation = sub_data.get("explanation", "")
                            
                            # 점수 범위 제한 (0-1)
                            sub_score = max(0, min(1, sub_score))
                            
                            # 서브크라이테리아 점수 저장
                            subcriteria_scores_for_category[sub_key] = {
                                "score": sub_score,
                                "explanation": sub_explanation
                            }
                            
                            if sub_explanation:
                                sub_explanations.append(sub_explanation)
                        
                        # 서브크라이테리아 설명을 모아서 카테고리 설명으로 사용
                        if sub_explanations and not explanation:
                            explanation = " ".join(sub_explanations)
                    
                    # 카테고리 점수 저장
                    category_scores[category_key] = CriterionScore(
                        score=score,
                        explanation=explanation,
                        subcriteria_scores=subcriteria_scores_for_category
                    )
                    
            # categories가 리스트인 경우 (이전 형식 호환성)
            elif isinstance(categories, list):
                for category_data in categories:
                    # 카테고리 이름과 점수 추출
                    category_name = category_data.get("name", "")
                    score = category_data.get("score", 0)
                    
                    # 점수 범위 제한 (0-5)
                    score = max(0, min(5, score))
                    
                    # 카테고리 키 찾기
                    category_key = self._map_category_name_to_key(category_name)
                    
                    if not category_key:
                        # 이전 방식으로 시도 (직접 비교)
                        for key, name in CATEGORY_DISPLAY_NAMES.items():
                            if name.lower() == category_name.lower() or name.lower() in category_name.lower() or category_name.lower() in name.lower():
                                category_key = key
                                break
                    
                    if not category_key or category_key not in category_scores:
                        continue
                    
                    # 카테고리 설명 추출
                    explanation = category_data.get("explanation", "")
                    if not isinstance(explanation, str):
                        explanation = ""
                    
                    # subcriteria 처리 - 세부 항목 점수 추출
                    subcriteria_scores_for_category = {}
                    if "subcriteria" in category_data:
                        subcriteria = category_data.get("subcriteria", [])
                        
                        if subcriteria:
                            # subcriteria가 리스트인지 확인
                            sub_explanations = []
                            if isinstance(subcriteria, list):
                                for sub_data in subcriteria:
                                    sub_name = sub_data.get("name", "")
                                    sub_explanation = sub_data.get("explanation", "")
                                    sub_score = sub_data.get("score", 0)
                                    
                                    # 점수 범위 제한 (0-1)
                                    sub_score = max(0, min(1, sub_score))
                                    
                                    # 서브크라이테리아 키 찾기
                                    sub_key = None
                                    if category_key in SUBCRITERIA_KEYS:
                                        for sk in SUBCRITERIA_KEYS[category_key]:
                                            full_key = f"{category_key}.{sk}"
                                            if full_key in SUBCRITERIA_DISPLAY_NAMES:
                                                name = SUBCRITERIA_DISPLAY_NAMES[full_key]
                                                if name.lower() == sub_name.lower() or name.lower() in sub_name.lower() or sub_name.lower() in name.lower():
                                                    sub_key = sk
                                                    break
                                    
                                    if not sub_key:
                                        continue
                                    
                                    # 서브크라이테리아 점수 저장
                                    subcriteria_scores_for_category[sub_key] = {
                                        "score": sub_score,
                                        "explanation": sub_explanation
                                    }
                                    
                                    if sub_explanation:
                                        sub_explanations.append(sub_explanation)
                            
                            if sub_explanations:
                                explanation = " ".join(sub_explanations)
                    
                    # 카테고리 점수 저장
                    category_scores[category_key] = CriterionScore(
                        score=score,
                        explanation=explanation,
                        subcriteria_scores=subcriteria_scores_for_category
                    )
                    
                # 총점 계산 (카테고리 점수의 합)
                if total_score == 0:
                    total_score = sum(cat.score for cat in category_scores.values() if cat.score is not None)
            
            # 총점 범위 제한 (0-30)
            total_score = max(0, min(30, total_score))
            
            # 강점 및 개선점 추출
            strengths = result_json.get("strengths", [])
            if not isinstance(strengths, list):
                strengths = []
            
            areas_for_improvement = result_json.get("improvement_areas", [])
            if not isinstance(areas_for_improvement, list):
                areas_for_improvement = []
            
            # 개선된 피드백 관련 코드 제거
            
            # 결과 객체 생성
            return FeedbackScoreResult(
                objective_focus=category_scores["objective_focus"],
                positive_tone=category_scores["positive_tone"],
                future_orientation=category_scores["future_orientation"],
                specificity=category_scores["specificity"],
                clarity=category_scores["clarity"],
                recipient_adaptation=category_scores["recipient_adaptation"],
                total_score=total_score,
                strengths=strengths,
                improvement_areas=areas_for_improvement,
                original_feedback=original_feedback
            )
            
        except Exception as ex:
            print(f"결과 객체 생성 중 오류 발생: {ex}")
            print(traceback.format_exc())
            return self._create_error_result(original_feedback, str(ex))
