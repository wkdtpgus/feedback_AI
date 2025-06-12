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

import openai
from openai.types.completion_choice import Logprobs

from src.models.scoring_engine.gpt.structure import FeedbackScoreResult, CriterionScore
from src.config.config import GPT_MODEL, DEFAULT_TEMPERATURE, GPT_MODEL_TOKEN_LIMITS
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
    4. 개선된 피드백 제안
    """
    
    # GPT 모델별 최대 토큰 제한
    MODEL_TOKEN_LIMITS = GPT_MODEL_TOKEN_LIMITS

    def __init__(self, 
                 model_name = None, 
                 temperature = None,
                 api_key = None,
                 system_instruction = None,
                 prompt_template = None,
                 max_tokens = None,
                 save_results = True):
        """
        FeedbackScorer 초기화
        
        Args:
            model_name: 사용할 모델 이름(기본값: config에서 정의된 GPT_MODEL)
            temperature: 응답 다양성 조정 파라미터 (기본값: config.DEFAULT_TEMPERATURE)
            api_key: API 키 (기본값: 환경 변수에서 가져옴)
            system_instruction: 시스템 인스트럭션 (기본값: None)
            prompt_template: 프롬프트 템플릿 (기본값: None)
            max_tokens: 최대 토큰 수 (기본값: 모델별 기본 제한 사용)
            save_results: 결과를 파일로 저장할지 여부 (기본값: True)
        """
        # 모델 설정
        self.model_name = model_name if model_name is not None else GPT_MODEL
        self.temperature = temperature if temperature is not None else DEFAULT_TEMPERATURE
        self.system_instruction = system_instruction if system_instruction is not None else SYSTEM_INSTRUCTION
        self.prompt_template = prompt_template if prompt_template is not None else SCORING_PROMPT_TEMPLATE
        self.save_results = save_results
        
        # API 키 설정
        if api_key:
            self.api_key = api_key
            openai.api_key = api_key
        else:
            self.api_key = os.environ.get("OPENAI_API_KEY")
            openai.api_key = self.api_key
            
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
    
    def _extract_confidence_metrics(self, logprobs_data) -> Dict[str, Any]:
        """
        logprobs 데이터에서 확신도 메트릭 추출
        
        Args:
            logprobs_data: API 응답의 logprobs 데이터
            
        Returns:
            Dict[str, Any]: 확신도 메트릭을 담은 딕셔너리
        """
        metrics = {
            "average_token_confidence": 0.0,
            "min_token_confidence": 1.0,
            "uncertain_tokens": [],
            "uncertain_tokens_ratio": 0.0,
            "category_confidence": {
                "objective_focus": 0.0,
                "positive_tone": 0.0,
                "future_orientation": 0.0,
                "specificity": 0.0,
                "clarity": 0.0,
                "recipient_adaptation": 0.0,
                "total": 0.0
            },
            "lowest_confidence_token": {
                "token": "",
                "prob": 1.0,
                "top_alternatives": []
            }
        }
        
        # logprobs가 없는 경우 기본값 반환
        if not logprobs_data or not hasattr(logprobs_data, 'content'):
            return metrics
            
        # 토큰별 확신도 계산 준비
        token_logprobs = []
        total_tokens = 0
        uncertain_tokens = 0
        lowest_confidence = 1.0
        lowest_confidence_token = metrics["lowest_confidence_token"]
        
        # 카테고리별 토큰 확신도 추적
        category_tokens = {
            "objective_focus": [],
            "positive_tone": [],
            "future_orientation": [],
            "specificity": [],
            "clarity": [],
            "recipient_adaptation": []
        }
        current_category = None
        
        # 각 토큰 처리
        for token_info in logprobs_data.content:
            total_tokens += 1
            
            # 토큰 텍스트와 확률 추출
            token_text = token_info.token
            token_prob = math.exp(token_info.logprob) if hasattr(token_info, 'logprob') else 0.0
            
            # 토큰 확률 저장
            token_logprobs.append(token_prob)
            
            # 현재 카테고리 감지 (JSON 키 기반)
            if '"objective' in token_text or '"Objective' in token_text:
                current_category = "objective_focus"
            elif '"positive' in token_text or '"Positive' in token_text:
                current_category = "positive_tone"
            elif '"future' in token_text or '"Future' in token_text:
                current_category = "future_orientation"
            elif '"specific' in token_text or '"Specific' in token_text:
                current_category = "specificity"
            elif '"clarity' in token_text or '"Clarity' in token_text:
                current_category = "clarity"
            elif '"recipient' in token_text or '"Recipient' in token_text:
                current_category = "recipient_adaptation"
            
            # 현재 카테고리에 토큰 확률 추가
            if current_category and current_category in category_tokens:
                category_tokens[current_category].append(token_prob)
            
            # 가장 낮은 확신도 토큰 업데이트
            if token_prob < lowest_confidence:
                lowest_confidence = token_prob
                lowest_confidence_token["token"] = token_text
                lowest_confidence_token["prob"] = token_prob
                lowest_confidence_token["top_alternatives"] = []
                
                # 대체 토큰 추출 (상위 5개)
                if hasattr(token_info, 'top_logprobs'):
                    # top_logprobs가 리스트인 경우 (새 API 형식)
                    if isinstance(token_info.top_logprobs, list):
                        for alt_info in token_info.top_logprobs:
                            if hasattr(alt_info, 'token') and hasattr(alt_info, 'logprob'):
                                if alt_info.token != token_text:  # 선택된 토큰 제외
                                    lowest_confidence_token["top_alternatives"].append({
                                        "token": alt_info.token,
                                        "prob": math.exp(alt_info.logprob)
                                    })
                    # top_logprobs가 딕셔너리인 경우 (이전 API 형식)
                    elif isinstance(token_info.top_logprobs, dict):
                        for alt_token, alt_logprob in token_info.top_logprobs.items():
                            if alt_token != token_text:  # 선택된 토큰 제외
                                lowest_confidence_token["top_alternatives"].append({
                                    "token": alt_token,
                                    "prob": math.exp(alt_logprob)
                                })
            
            # 낮은 확률의 토큰 카운트 (임계값: 0.9)
            if token_prob < 0.9:
                uncertain_tokens += 1
                # 불확실한 토큰 정보 저장
                uncertain_token_info = {
                    "token": token_text,
                    "prob": token_prob,
                    "top_alternatives": []
                }
                
                # 대체 토큰 추출 (상위 5개)
                if hasattr(token_info, 'top_logprobs'):
                    # top_logprobs가 리스트인 경우 (새 API 형식)
                    if isinstance(token_info.top_logprobs, list):
                        for alt_info in token_info.top_logprobs:
                            if hasattr(alt_info, 'token') and hasattr(alt_info, 'logprob'):
                                if alt_info.token != token_text:  # 선택된 토큰 제외
                                    uncertain_token_info["top_alternatives"].append({
                                        "token": alt_info.token,
                                        "prob": math.exp(alt_info.logprob)
                                    })
                    # top_logprobs가 딕셔너리인 경우 (이전 API 형식)
                    elif isinstance(token_info.top_logprobs, dict):
                        for alt_token, alt_logprob in token_info.top_logprobs.items():
                            if alt_token != token_text:  # 선택된 토큰 제외
                                uncertain_token_info["top_alternatives"].append({
                                    "token": alt_token,
                                    "prob": math.exp(alt_logprob)
                                })
                
                metrics["uncertain_tokens"].append(uncertain_token_info)
        
        # 평균 토큰 확신도 계산
        if token_logprobs:
            metrics["average_token_confidence"] = sum(token_logprobs) / len(token_logprobs)
            metrics["min_token_confidence"] = min(token_logprobs)
            metrics["lowest_confidence_token"] = lowest_confidence_token
        
        # 불확실한 토큰 비율
        if total_tokens > 0:
            metrics["uncertain_tokens_ratio"] = uncertain_tokens / total_tokens
        
        # 카테고리별 평균 확신도 계산
        # 모든 카테고리에 대해 확신도 계산 (토큰이 없는 경우에도 기본값 설정)
        for category, tokens in category_tokens.items():
            if tokens:
                metrics["category_confidence"][category] = sum(tokens) / len(tokens)
            else:
                # 해당 카테고리 섹션이 감지되지 않은 경우 기본값 설정
                metrics["category_confidence"][category] = 0.0
        
        # 전체 평균 카테고리 확신도 계산
        category_confidences = [conf for conf in metrics["category_confidence"].values() if conf > 0]
        if category_confidences:
            metrics["category_confidence"]["total"] = sum(category_confidences) / len(category_confidences)
        else:
            metrics["category_confidence"]["total"] = 0.0
        
        # 불확실한 토큰들을 확신도 오름차순으로 정렬
        metrics["uncertain_tokens"] = sorted(metrics["uncertain_tokens"], key=lambda x: x["prob"])
        
        return metrics
        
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
                "improvement_areas": result.improvement_areas,
                "improved_feedback": result.improved_feedback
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
    
    def score_feedback(self, feedback: str, logprobs: bool = False) -> FeedbackScoreResult:
        """
        피드백 텍스트를 평가하고 점수와 분석 결과 반환
        
        Args:
            feedback: 평가할 피드백 텍스트
            logprobs: 확신도 정보 수집 여부
            
        Returns:
            FeedbackScoreResult: 평가 결과 객체
        """
        try:
            # 피드백 평가 수행
            result_json = self._evaluate_feedback(feedback, logprobs)
            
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
    
    def _evaluate_feedback(self, feedback: str, logprobs: bool = False) -> Dict[str, Any]:
        """
        OpenAI API를 사용하여 피드백 평가 수행
        
        Args:
            feedback: 평가할 피드백 텍스트
            logprobs: 확신도 정보 수집 여부
            
        Returns:
            Dict[str, Any]: 평가 결과 JSON(확신도 정보 포함)
        """
        try:
            # 프롬프트 생성
            prompt = self.prompt_template.replace('{feedback}', feedback)
            
            # API 호출 파라미터
            params = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": self.system_instruction},
                    {"role": "user", "content": prompt}
                ],
                "temperature": self.temperature,
                "response_format": {"type": "json_object"},
                "max_tokens": self.max_tokens
            }

            # logprobs 파라미터 추가(GPT-4 Turbo 이상에서 지원)
            if logprobs and "gpt-4" in self.model_name:
                params['logprobs'] = True
                params['top_logprobs'] = 5  # 상위 5개 토큰의 logprob 값 요청

            # API 호출
            response = openai.chat.completions.create(**params)

            # 응답 파싱
            result = response.choices[0].message.content
            print(f"GPT 응답 원본: {result[:200]}...")  # 디버깅용 출력 (응답 앞부분만)

            # JSON 파싱
            try:
                result_json = json.loads(result)
            except json.JSONDecodeError:
                # JSON 파싱 실패 시 텍스트 정리 후 다시 시도
                cleaned_result = self._clean_response_text(result)
                result_json = json.loads(cleaned_result)
            
            # 카테고리 이름 매핑 및 형식 변환
            # GPT 응답에서 'categories'가 리스트인 경우 딕셔너리로 변환
            if 'categories' in result_json and isinstance(result_json['categories'], list):
                # 리스트 형태의 카테고리는 그대로 유지
                # _create_score_result에서 매핑 처리
                pass
            
            # 이전 버전 호환성: category_scores가 있는 경우 categories로 변환
            if 'category_scores' in result_json and not 'categories' in result_json:
                result_json['categories'] = result_json['category_scores']
            
            # 확신도 정보 추출 (logprobs가 있는 경우)
            confidence_data = {}
            if logprobs and hasattr(response.choices[0], 'logprobs'):
                confidence_data = self._extract_confidence_metrics(response.choices[0].logprobs)
                result_json['confidence_metrics'] = confidence_data
            
            return result_json
            
        except Exception as ex:
            print(f"피드백 평가 중 오류 발생: {ex}")
            print(traceback.format_exc())
            # 빈 결과 반환
            return self._create_fallback_json(str(ex))
    
    def _clean_response_text(self, text: str) -> str:
        """
        응답 텍스트에서 JSON만 추출하고 정리
        
        Args:
            text: 정리할 텍스트
            
        Returns:
            str: 정리된 JSON 텍스트
        
        주요 정리 과정:
        1. 마크다운 코드 블록(```) 제거
        2. 앞뒤 공백 제거
        3. JSON 시작 위치 찾기
        4. JSON 끝 위치 찾기
        """
        # 마크다운 코드 블록 제거
        text = re.sub(r'```(?:json)?\s*|\s*```', '', text)
        
        # 앞뒤 공백 제거
        text = text.strip()
        
        # JSON 시작 위치 찾기
        start_index = text.find('{')
        if start_index == -1:
            return text
        
        # JSON 끝 위치 찾기
        end_index = text.rfind('}')
        if end_index == -1:
            return text
        
        # JSON 부분만 추출
        return text[start_index:end_index+1]
    
    def _create_fallback_json(self, result_text: str) -> Dict[str, Any]:
        """
        파싱 실패 시 기본 JSON 결과 생성
        
        Args:
            result_text: 원본 응답 텍스트
            
        Returns:
            Dict[str, Any]: 기본 JSON 결과
        """
        # 기본 JSON 구조 생성
        fallback_json = {
            "categories": [],
            "total_score": 0,
            "strengths": ["파싱 오류로 인해 강점을 추출할 수 없습니다."],
            "improvement_areas": ["파싱 오류로 인해 개선점을 추출할 수 없습니다."],
            "improved_feedback": "",
            "interpretation": f"파싱 오류: {result_text[:100]}..."
        }
        
        # 각 카테고리별 기본 점수 설정
        for category_key in CATEGORY_KEYS:
            fallback_json["categories"].append({
                "name": CATEGORY_DISPLAY_NAMES.get(category_key, category_key),
                "score": 0,
                "subcriteria": []
            })
        
        return fallback_json
    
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
            improved_feedback="",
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
            
            # categories가 딕셔너리인 경우 (gpt_model.py에서 변환된 형식)
            if isinstance(categories, dict):
                for category_key, category_data in categories.items():
                    # 카테고리 키가 유효한지 확인
                    if category_key not in category_scores:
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
                    print(f"카테고리 매핑: {category_name} -> {category_key}")
                    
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
            
            # 개선된 피드백 추출
            improved_feedback = result_json.get("improved_feedback", "")
            if not isinstance(improved_feedback, str):
                improved_feedback = ""
            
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
                improved_feedback=improved_feedback,
                original_feedback=original_feedback
            )
            
        except Exception as ex:
            print(f"결과 객체 생성 중 오류 발생: {ex}")
            print(traceback.format_exc())
            return self._create_error_result(original_feedback, str(ex))
