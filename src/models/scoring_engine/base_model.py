"""
기본 모델 클래스
모든 AI 모델 클래스의 기본 클래스를 정의합니다.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class BaseModel(ABC):
    """
    모든 AI 모델의 기본 클래스
    """
    def __init__(
        self, 
        model_name: str,
        temperature: float,
        api_key: Optional[str] = None
    ):
        """
        기본 모델 초기화
        
        Args:
            model_name: 사용할 모델 이름
            temperature: 생성 다양성 조절 파라미터
            api_key: API 키 (기본값: None, 환경 변수에서 가져옴)
        """
        self.model_name = model_name
        self.temperature = temperature
        self.api_key = api_key
    
    @abstractmethod
    def score_feedback(self, feedback_text: str) -> Dict[str, Any]:
        """
        피드백 텍스트를 평가하여 점수와 개선 제안을 반환
        
        Args:
            feedback_text: 평가할 피드백 텍스트
            
        Returns:
            평가 결과를 담은 딕셔너리
        """
        pass
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        현재 설정된 모델 정보 반환
        
        Returns:
            모델 정보를 담은 딕셔너리
        """
        return {
            "model_name": self.model_name,
            "temperature": self.temperature,
            "api_key_set": bool(self.api_key)
        }
