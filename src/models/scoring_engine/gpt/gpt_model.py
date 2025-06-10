"""
GPT 모델 관련 클래스 및 유틸리티
이 모듈은 OpenAI GPT 모델을 사용하기 위한 클래스와 유틸리티를 제공합니다.
"""
import os
import json
import math
from typing import Dict, Any, Optional, List

import openai
from openai.types.completion_choice import Logprobs

from src.config.config import DEFAULT_MODEL, DEFAULT_TEMPERATURE
from src.prompts.scoring.gpt.gpt_prompts_eng import SYSTEM_INSTRUCTION, SCORING_PROMPT_TEMPLATE
from src.models.scoring_engine.base_model import BaseModel


class GPTModel(BaseModel):
    """
    OpenAI GPT 모델을 사용하기 위한 클래스
    """
    def __init__(
        self, 
        model_name: str = DEFAULT_MODEL, 
        temperature: float = DEFAULT_TEMPERATURE,
        api_key: Optional[str] = None
    ):
        """
        GPT 모델 초기화
        
        Args:
            model_name: 사용할 모델 이름 (기본값: config에서 정의된 DEFAULT_MODEL)
            temperature: 생성 다양성 조절 파라미터 (기본값: config에서 정의된 DEFAULT_TEMPERATURE)
            api_key: OpenAI API 키 (기본값: 환경 변수에서 가져옴)
        """
        super().__init__(model_name, temperature, api_key)
        
        # API 키 설정
        if api_key:
            openai.api_key = api_key
        else:
            openai.api_key = os.environ.get("OPENAI_API_KEY")
    
    def score_feedback(self, feedback_text: str, logprobs: bool = True) -> Dict[str, Any]:
        """
        피드백 텍스트를 평가하여 점수와 개선 제안을 반환
        
        Args:
            feedback_text: 평가할 피드백 텍스트
            logprobs: logprob 값을 요청할지 여부
            
        Returns:
            평가 결과를 담은 딕셔너리(확신도 정보 포함)
        """
        try:
            # 프롬프트 생성
            # format() 대신 문자열 대체 사용
            prompt = SCORING_PROMPT_TEMPLATE.replace('{feedback}', feedback_text)
            
            # API 호출 파라미터
            params = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": SYSTEM_INSTRUCTION},
                    {"role": "user", "content": prompt}
                ],
                "temperature": self.temperature,
                "response_format": {"type": "json_object"}
            }

            # logprobs 파라미터 추가(GPT-4 Turbo 이상에서 지원)
            if logprobs and "gpt-4" in self.model_name:
                params['logprobs'] = True
                params['top_logprobs'] = 5 # 상위 5개 토큰의 logprob 값 요청

            # API 호출
            response = openai.chat.completions.create(**params)

            # 응답 파싱
            result = response.choices[0].message.content

            # 확신도 정보 추출 (logprobs가 있는 경우)
            confidence_data = {}
            if logprobs and hasattr(response.choices[0], 'logprobs'):
                confidence_data = self._extract_confidence_metrics(response.choices[0].logprobs)
            
            # JSON 문자열을 파이썬 딕셔너리로 변환
            result_dict = json.loads(result)
            
            # 확신도 정보 추가
            if confidence_data:
                result_dict['confidence_metrics'] = confidence_data
            
            # openai_scorer.py에서 기대하는 형식으로 변환
            # category_scores 키를 categories로 변환
            if 'category_scores' in result_dict:
                result_dict['categories'] = result_dict.pop('category_scores')
                
                # 카테고리 키 매핑 (프롬프트와 스코링 엔진 키 이름 일치시키기)
                key_mapping = {
                    'goal_result_focus': 'objective_focus',
                    'tone_attitude': 'positive_tone',
                    'future_orientation': 'future_orientation',
                    'specificity': 'specificity',
                    'clarity': 'clarity',
                    'recipient_focus': 'recipient_adaptation'
                }
                
                # 카테고리 키 이름 변환
                categories = result_dict['categories']
                for old_key, new_key in key_mapping.items():
                    if old_key in categories:
                        category_data = categories.pop(old_key)
                        
                        # 'details' 키를 'subcriteria'로 변환
                        if 'details' in category_data:
                            details = category_data.pop('details')
                            
                            # 서브항목 데이터 형식 변환
                            subcriteria = {}
                            for item in details:
                                criterion = item.get('criterion', '')
                                subcriteria[criterion] = {
                                    'score': item.get('score', 0),
                                    'explanation': item.get('explanation', '')
                                }
                            
                            category_data['subcriteria'] = subcriteria
                        
                        categories[new_key] = category_data
            
            return result_dict
        
        except Exception as e:
            print(f"피드백 평가 중 오류 발생: {e}")
            raise
    
    def _extract_confidence_metrics(self, logprobs_data):
        """
        logprobs 데이터에서 확신도 메트릭 추출
    
        Args:
            logprobs_data: API 응답의 logprobs 데이터
        
        Returns:
            확신도 메트릭을 담은 딕셔너리
        """
        # 기본 메트릭 초기화
        metrics = {
            "average_token_confidence": 0.0,
            "min_token_confidence": 1.0,
            "uncertain_tokens_ratio": 0.0,
            "key_tokens_confidence": {},
            "category_confidence": {},
            "uncertain_tokens": [],  # 불확실한 토큰 목록 추가
            "lowest_confidence_token": None  # 최소 확신도 토큰 추가
        }
    
        if not logprobs_data or not hasattr(logprobs_data, 'content'):
            return metrics
    
        # 토큰별 logprob 추출
        token_logprobs = []
        uncertain_tokens = 0
        total_tokens = len(logprobs_data.content)
        lowest_confidence = 1.0
        lowest_confidence_token = None
    
        # 카테고리별 토큰 확신도 추적
        key_categories = ["objective_focus", "positive_tone", "future_orientation", 
                        "specificity", "clarity", "recipient_adaptation"]
        # 한글 카테고리 매핑
        korean_categories = {
            "목표 및 결과 중심성": "objective_focus",
            "표현의 톤과 자세": "positive_tone",
            "미래 지향성 및 실행 가능성": "future_orientation",
            "구체성: 내용, 맥락 측면": "specificity",
            "명확성: 문장/언어 표현 구조": "clarity",
            "수용자 맞춤성": "recipient_adaptation"
        }
        category_tokens = {category: [] for category in key_categories}
        category_sections = {category: False for category in key_categories}
        current_category = None
        
        # JSON 구조 분석을 위한 변수
        bracket_level = 0  # 중괄호 중첩 레벨 추적
        in_category_section = False  # 카테고리 섹션 내부 여부
    
        # 각 토큰의 logprob 분석
        for token_info in logprobs_data.content:
            # 토큰의 logprob 값 (확률의 로그값)
            token_logprob = token_info.logprob
            token_text = token_info.token
        
            # logprob을 확률로 변환 (e^logprob)
            token_prob = math.exp(token_logprob)
            token_logprobs.append(token_prob)
        
            # 카테고리 섹션 감지 (JSON 구조 분석)
            # JSON 구조 분석을 위한 중괄호 레벨 추적
            if '{' in token_text:
                bracket_level += 1
            if '}' in token_text:
                bracket_level -= 1
                
            # 카테고리 시작 감지 (예: "objective_focus": {)
            for category in key_categories:
                if f'"{category}"' in token_text or f'\"{category}\"' in token_text:  # 따옴표가 있는 카테고리 키 감지
                    current_category = category
                    category_sections[category] = True
                    in_category_section = True
                    print(f"영어 카테고리 감지: {token_text} -> {category}, 레벨: {bracket_level}")
                    break
            
            # 영어 카테고리가 감지되지 않은 경우에만 한글 카테고리 검사
            if not current_category:
                for kor_category, eng_category in korean_categories.items():
                    if f'"{kor_category}"' in token_text or f'\"{kor_category}\"' in token_text:
                        current_category = eng_category
                        category_sections[eng_category] = True
                        in_category_section = True
                        print(f"한글 카테고리 감지: {token_text} -> {eng_category}, 레벨: {bracket_level}")
                        break
            
            # 카테고리 섹션 종료 감지 - 중괄호 레벨을 활용
            if current_category and in_category_section and '}' in token_text:
                # 카테고리 섹션이 끝나는 경우
                if bracket_level == 1:  # 최상위 레벨에서 닫히는 중괄호
                    print(f"카테고리 섹션 종료: {current_category}, 토큰: {token_text}")
                    category_sections[current_category] = False
                    current_category = None
                    in_category_section = False
        
            # 현재 카테고리에 토큰 추가
            if current_category and category_sections[current_category]:
                category_tokens[current_category].append(token_prob)
        
            # 최소 확신도 토큰 추적
            if token_prob < lowest_confidence:
                lowest_confidence = token_prob
                lowest_confidence_token = {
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
