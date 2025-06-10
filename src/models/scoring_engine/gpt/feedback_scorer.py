import json
import re
import traceback
from typing import Dict, Any, List, Optional

from src.models.scoring_engine.gpt.gpt_model import GPTModel
from src.models.scoring_engine.gpt.structure import FeedbackScoreResult, CriterionScore
from src.config.config import SCORING_CRITERIA

# SCORING_CRITERIA에서 필요한 상수 추출
CATEGORY_KEYS = list(SCORING_CRITERIA.keys())
CATEGORY_DISPLAY_NAMES = {key: data['name'] for key, data in SCORING_CRITERIA.items()}

# 모든 서브크라이테리아 키와 표시 이름 추출
SUBCRITERIA_KEYS = {}
SUBCRITERIA_DISPLAY_NAMES = {}
for category_key, category_data in SCORING_CRITERIA.items():
    if 'subcriteria' in category_data:
        for sub_key, sub_data in category_data['subcriteria'].items():
            full_key = f"{category_key}.{sub_key}"
            SUBCRITERIA_KEYS[category_key] = SUBCRITERIA_KEYS.get(category_key, []) + [sub_key]
            SUBCRITERIA_DISPLAY_NAMES[full_key] = sub_data['name']


class FeedbackScorer:
    """
    AI 모델을 사용하여 피드백 품질을 평가하는 스코어링 엔진
    
    주요 기능:
    1. 피드백 텍스트 분석 및 점수 산출 (6개 카테고리, 30점 만점)
    2. 카테고리별 세부 항목(subcriteria) 평가 및 설명 제공
    3. 강점 및 개선점 분석
    4. 개선된 피드백 제안
    """

    def __init__(self, 
                 model_name = None, 
                 temperature = None,
                 api_key = None,
                 system_instruction = None,
                 prompt_template = None):
        """
        FeedbackScorer 초기화
        
        Args:
            model_name: 사용할 모델 이름(기본값: config에서 정의된 DEFAULT_MODEL)
            temperature: 응답 다양성 조정 파라미터 (기본값: config.DEFAULT_TEMPERATURE)
            api_key: API 키 (기본값: 환경 변수에서 가져옴)
            system_instruction: 시스템 인스트럭션 (기본값: None)
            prompt_template: 프롬프트 템플릿 (기본값: None)
        """
        # 모델 인스턴스 생성 - 매개변수가 None이 아닌 경우에만 전달
        model_params = {}
        if model_name is not None:
            model_params['model_name'] = model_name
        if temperature is not None:
            model_params['temperature'] = temperature
        if api_key is not None:
            model_params['api_key'] = api_key
        
        # 시스템 인스트럭션과 프롬프트 템플릿 저장
        self.system_instruction = system_instruction
        self.prompt_template = prompt_template
        
        # GPT 모델 초기화
        self.model = GPTModel(**model_params)
    
    def score_feedback(self, feedback: str) -> FeedbackScoreResult:
        """
        피드백 텍스트를 평가하고 점수와 분석 결과 반환
        
        Args:
            feedback: 평가할 피드백 텍스트
            
        Returns:
            FeedbackScoreResult: 평가 결과 객체
        """
        try:
            # 빈 피드백 체크
            if not feedback or not feedback.strip():
                return self._create_error_result(feedback, "피드백이 비어 있습니다.")
            
            # 피드백 길이 체크
            if len(feedback) < 10:
                return self._create_error_result(feedback, "피드백이 너무 짧습니다.")
            
            # OpenAI API 호출 및 결과 처리
            result_json = self._evaluate_feedback(feedback)
            return self._create_score_result(result_json, feedback)
            
        except Exception as ex:
            print(f"피드백 평가 중 오류 발생: {ex}")
            print(traceback.format_exc())
            return self._create_error_result(feedback, str(ex))
    
    def _evaluate_feedback(self, feedback: str) -> Dict[str, Any]:
        """
        GPTModel을 사용하여 피드백 평가 수행
        
        Args:
            feedback: 평가할 피드백 텍스트
            
        Returns:
            Dict[str, Any]: 평가 결과 JSON(확신도 정보 포함)
        """
        try:
            # GPT 모델을 사용하여 피드백 평가 (logprobs=True로 설정)
            # 모델 클래스가 프롬프트 템플릿과 시스템 인스트럭션을 처리함
            result_json = self.model.score_feedback(feedback, logprobs=True)
            
            #확신도 정보가 있으면 저장
            if 'confidence_metrics' in result_json:
                self.last_confidence_metrics = result_json['confidence_metrics']

                #낮은 확신도 항목 로깅
                if self.last_confidence_metrics['average_token_confidence'] < 0.85:
                    print(f"경고: 모델 확신도가 낮습니다 ({self.last_confidence_metrics['average_token_confidence']:.2f})")
                
                    # 카테고리별 확신도 확인
                    for category, confidence in self.last_confidence_metrics['category_confidence'].items():
                        if confidence < 0.8:
                            print(f"  - {category} 카테고리 확신도 낮음: {confidence:.2f}")
                return result_json
                
        except Exception as ex:
            print(f"피드백 평가 중 오류 발생: {ex}")
            print(traceback.format_exc())
            
            # 오류 발생 시 기본 결과 생성
            fallback_json = self._create_fallback_json("오류 발생: " + str(ex))
            return fallback_json
    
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
        # Remove markdown code blocks ```json ... ```
        text = re.sub(r'```(?:json)?\s*(.+?)\s*```', r'\1', text, flags=re.DOTALL)
        
        # 앞뒤 공백 제거
        text = text.strip()
        
        # JSON 시작 위치 찾기
        json_start = text.find('{')
        if json_start != -1:
            text = text[json_start:]
        
        # JSON 끝 위치 찾기
        json_end = text.rfind('}')
        if json_end != -1:
            text = text[:json_end+1]
        
        return text
    
    def _create_fallback_json(self, result_text: str) -> Dict[str, Any]:
        """
        파싱 실패 시 기본 JSON 결과 생성
        
        Args:
            result_text: 원본 응답 텍스트
            
        Returns:
            Dict[str, Any]: 기본 JSON 결과
        """
        # 기본 카테고리 점수 구성
        categories = {}
        for key in CATEGORY_KEYS:
            categories[key] = {
                "score": 0,
                "explanation": f"파싱 오류로 인해 {key} 점수를 계산할 수 없습니다."
            }
        
        # 기본 결과 구성
        return {
            "categories": categories,
            "total_score": 0,
            "strengths": ["파싱 오류로 인해 강점을 추출할 수 없습니다."],
            "improvement_areas": ["파싱 오류로 인해 개선점을 추출할 수 없습니다."],
            "improved_feedback": "파싱 오류로 인해 개선된 피드백을 생성할 수 없습니다."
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
        # 기본 카테고리 점수 생성
        category_scores = {}
        for key in CATEGORY_KEYS:
            display_name = CATEGORY_DISPLAY_NAMES.get(key, key)
            category_scores[key] = CriterionScore(
                score=0,
                explanation=f"오류: {error_message}",
                subcriteria_scores={}
            )
        
        # 결과 객체 생성
        return FeedbackScoreResult(
            objective_focus=category_scores.get('objective_focus'),
            positive_tone=category_scores.get('positive_tone'),
            future_orientation=category_scores.get('future_orientation'),
            specificity=category_scores.get('specificity'),
            clarity=category_scores.get('clarity'),
            recipient_adaptation=category_scores.get('recipient_adaptation'),
            total_score=0,
            strengths=[f"오류: {error_message}"],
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
            
            # 카테고리별 점수 및 설명 추출
            category_scores = {}
            total_score = 0
            
            # 각 카테고리 처리
            for category_key in ["objective_focus", "positive_tone", "specificity", 
                               "clarity", "recipient_adaptation", "future_orientation"]:
                # 카테고리 데이터 가져오기
                category_data = categories.get(category_key, {})
                
                # 점수 추출
                score = category_data.get("score", 0)
                if not isinstance(score, (int, float)):
                    score = 0
                
                # 점수 범위 제한 (0-5)
                score = max(0, min(5, score))
                total_score += score
                
                # 설명 추출
                explanation = category_data.get("explanation", "")
                if not isinstance(explanation, str):
                    explanation = ""
                
                # 카테고리 표시 이름 가져오기
                display_name = CATEGORY_DISPLAY_NAMES.get(category_key, category_key)
                
                # subcriteria 처리 - 세부 항목 점수 추출
                subcriteria_scores = {}
                if "subcriteria" in category_data:
                    subcriteria = category_data.get("subcriteria", {})
                    
                    
                    if subcriteria:
                        # subcriteria가 딕셔너리인지 확인
                        sub_explanations = []
                        if isinstance(subcriteria, dict):
                            for sub_name, sub_data in subcriteria.items():
                                
                                sub_explanation = sub_data.get("explanation", "")
                                sub_score = sub_data.get("score", 0)
                                
                                # 점수 범위 제한 (0-1)
                                sub_score = max(0, min(1, sub_score))
                                
                                # 표시 이름 가져오기
                                display_name = SUBCRITERIA_DISPLAY_NAMES.get(
                                    f"{category_key}.{sub_name}", 
                                    sub_name
                                )
                                
                                subcriteria_scores[sub_name] = {
                                    "name": display_name,
                                    "score": sub_score,
                                    "explanation": sub_explanation
                                }
                                if sub_explanation:
                                    sub_explanations.append(sub_explanation)
                        if sub_explanations:
                            explanation = " ".join(sub_explanations)
                
                # CriterionScore 객체 생성
                category_scores[category_key] = CriterionScore(
                    score=score,
                    explanation=explanation,
                    subcriteria_scores=subcriteria_scores
                )
            
            # 총점 범위 제한 (0-30)
            total_score = max(0, min(30, total_score))
            
            # 강점 및 개선점 추출
            strengths = result_json.get("strengths", [])
            if not isinstance(strengths, list):
                strengths = []
            
            improvement_areas = result_json.get("improvement_areas", [])
            if not isinstance(improvement_areas, list):
                improvement_areas = []
            
            # 개선된 피드백 추출
            improved_feedback = result_json.get("improved_feedback", "")
            if not isinstance(improved_feedback, str):
                improved_feedback = ""
            
            # 결과 객체 생성
            return FeedbackScoreResult(
                objective_focus=category_scores.get('objective_focus'),
                positive_tone=category_scores.get('positive_tone'),
                future_orientation=category_scores.get('future_orientation'),
                specificity=category_scores.get('specificity'),
                clarity=category_scores.get('clarity'),
                recipient_adaptation=category_scores.get('recipient_adaptation'),
                total_score=total_score,
                strengths=strengths,
                improvement_areas=improvement_areas,
                improved_feedback=improved_feedback,
                original_feedback=original_feedback
            )
            
        except Exception as ex:
            print(f"결과 객체 생성 중 오류 발생: {ex}")
            print(traceback.format_exc())
            return self._create_error_result(original_feedback, str(ex))
