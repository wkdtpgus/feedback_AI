"""
피드백 스코어링 결과 저장 유틸리티 함수

이 모듈은 Claude와 GPT 모델의 피드백 스코어링 결과를 저장하기 위한 통합 유틸리티 함수를 제공합니다.
기존 분리된 저장 유틸리티를 통합하여 코드 중복을 제거하고 유지보수성을 향상시킵니다.
"""
import os
import json
import logging
import traceback
from typing import Dict, Optional, Union, Any
from datetime import datetime

# 내부 모듈 가져오기
from src.utils.structure import ClaudeFeedbackResult, GPTFeedbackResult, BaseFeedbackResult

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("storage_utils")


# --- 공통 함수 ---

def setup_save_directory(model_type: str) -> str:
    """
    피드백 결과 저장을 위한 디렉토리를 설정하고 생성합니다.

    Args:
        model_type: 모델 타입 ("claude" 또는 "gpt")

    Returns:
        str: 생성된 저장 디렉토리 경로
    """
    # 모델 타입에 따라 경로 설정
    model_type = model_type.lower()
    if model_type == "claude":
        save_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../data/feedback_scores/claude")
        )
    elif model_type == "gpt":
        save_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../data/feedback_scores/gpt")
        )
    else:
        raise ValueError(f"지원하지 않는 모델 타입: {model_type}")

    # 디렉토리가 없으면 생성
    os.makedirs(save_dir, exist_ok=True)
    logger.info(f"{model_type.capitalize()} 결과 저장 경로: {save_dir}")

    return save_dir


def save_result(
    result: Union[BaseFeedbackResult, Dict], 
    model_type: str,
    save_dir: Optional[str] = None, 
    model_name: Optional[str] = None
) -> Dict:
    """
    피드백 평가 결과를 JSON 파일로 저장합니다.

    Args:
        result: 평가 결과 (BaseFeedbackResult 객체 또는 에러 정보 딕셔너리)
        model_type: 모델 타입 ("claude" 또는 "gpt")
        save_dir: 저장 디렉토리 경로 (None인 경우 자동 생성)
        model_name: 사용된 모델 이름

    Returns:
        Dict: 저장 결과 정보
    """
    # 모델 타입 확인
    model_type = model_type.lower()
    if model_type not in ["claude", "gpt"]:
        raise ValueError(f"지원하지 않는 모델 타입: {model_type}")
    
    # 저장 디렉토리가 없으면 자동 생성
    if save_dir is None:
        save_dir = setup_save_directory(model_type)
    
    # 모델 타입에 따라 적절한 저장 함수 호출
    if model_type == "claude":
        return save_claude_result(result, save_dir, model_name)
    else:  # gpt
        return save_gpt_result(result, save_dir, model_name)


# --- Claude 관련 함수 ---

def setup_claude_save_directory():
    """
    Claude 결과 저장을 위한 디렉토리를 설정하고 생성합니다.

    Returns:
        str: 생성된 저장 디렉토리 경로
    """
    return setup_save_directory("claude")


def save_claude_result(
    result: Union[ClaudeFeedbackResult, Dict], 
    save_dir: str, 
    model_name: Optional[str] = None
) -> Dict:
    """
    Claude 평가 결과를 JSON 파일로 저장.

    Args:
        result: 평가 결과 (ClaudeFeedbackResult Pydantic 모델 또는 에러 정보 딕셔너리)
        save_dir: 저장 디렉토리 경로
        model_name: 사용된 모델 이름

    Returns:
        Dict: 저장 결과 정보
    """
    try:
        # 에러 정보인 경우 (딕셔너리 형태)
        if isinstance(result, dict) and 'error' in result:
            return result  # 에러 정보 그대로 반환
        
        # 타임스태프 생성
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 저장할 데이터 구성
        data = {
            "final_score": result.final_score if hasattr(result, 'final_score') else 0
        }
        
        # 카테고리 점수 추가
        if hasattr(result, 'categories'):
            data["categories"] = []
            for category in result.categories:
                cat_data = {
                    "category": category.category,
                    "total_score": category.total_score,
                    "items": [],
                }
                for item in category.items:
                    cat_data["items"].append(
                        {"item": item.item, "score": item.score, "reason": item.reason}
                    )
                data["categories"].append(cat_data)
                
        # 피드백 텍스트가 있는 경우 추가
        if hasattr(result, 'original_feedback'):
            data["original_feedback"] = result.original_feedback

        # 파일명 생성
        filename = f"feedback_score_{timestamp}.json"
        file_path = os.path.join(save_dir, filename)

        # JSON 파일로 저장
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        # 성공 결과 반환
        return {
            "success": True,
            "file_path": file_path,
            "final_score": result.final_score if hasattr(result, "final_score") else 0,
        }

    except Exception as e:
        error_msg = f"결과 저장 중 오류 발생: {str(e)}"
        logger.error(error_msg)
        return {"success": False, "error": error_msg}


def create_claude_error_response(
    feedback_text: str = "", error_message: str = ""
) -> ClaudeFeedbackResult:
    """
    오류 발생 시 기본 오류 응답을 생성합니다.
    
    Args:
        feedback_text: 원본 피드백 텍스트
        error_message: 오류 메시지

    Returns:
        ClaudeFeedbackResult: 기본 오류 응답 구조
    """
    logger.warning(f"오류 발생: {error_message}")

    # 오류 메시지를 포함한 결과 객체 생성
    result = ClaudeFeedbackResult(
        categories=[],
        final_score=0,
        original_feedback=feedback_text,
        success=False,
        error=f"피드백 분석 오류: {error_message}",
    )

    return result


# --- GPT 관련 함수 ---

def setup_gpt_save_directory():
    """
    GPT 결과 저장을 위한 디렉토리를 설정하고 생성합니다.
    
    Returns:
        str: 생성된 저장 디렉토리 경로
    """
    return setup_save_directory("gpt")


def save_gpt_result(result: Any, save_dir: str, model_name: Optional[str] = None, feedback_text: Optional[str] = None) -> Dict:
    """
    GPT 평가 결과를 JSON 파일로 저장합니다.

    Args:
        result: 평가 결과 객체 또는 에러 정보 딕셔너리
        save_dir: 저장 디렉토리 경로
        model_name: 사용된 모델 이름
        feedback_text: 원본 피드백 텍스트

    Returns:
        Dict: 저장 결과 정보
    """
    try:
        # 타임스탬프 생성
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 에러 정보인 경우 (딕셔너리 형태)
        if isinstance(result, dict) and 'error' in result:
            # 에러 정보를 저장할 데이터 구조 생성
            data = {
                "success": False,
                "error": result.get('error', 'Unknown error'),
                "timestamp": result.get('timestamp', datetime.now().isoformat()),
                "feedback_text": result.get('feedback', feedback_text)
            }
            
            # 파일명에 error 표시 추가
            filename = f"feedback_score_error_{timestamp}.json"
        
        # 정상 결과인 경우 (FeedbackScoreResult 객체)
        else:
            # 새로운 JSON 구조 생성
            feedback_scoring = []
            
            # 카테고리별 점수 및 설명 추가 - 객체 속성 동적 확인
            # result 객체의 속성 중 CategoryScore 형태인 것만 처리
            for attr_name, attr_value in result.__dict__.items():
                # CategoryScore 형태의 속성만 처리 (점수와 설명이 있는 속성)
                if hasattr(attr_value, 'score') or hasattr(attr_value, 'total_score'):
                    category_key = attr_name
                    category_score = attr_value
                    
                    # 카테고리 표시 이름 - 원래 이름 사용
                    category_display_name = category_key.replace('_', ' ').title()
                    
                    items_for_json = {}
                    
                    # 서브크라이테리아 점수 추가
                    if hasattr(category_score, 'items'):
                        # items가 딕셔너리인 경우
                        if isinstance(category_score.items, dict):
                            for sub_key, sub_data in category_score.items.items():
                                # 서브크라이테리아 표시 이름
                                sub_display_name = sub_key.replace('_', ' ').title()
                                
                                items_for_json[sub_key] = {
                                    "name": sub_display_name,
                                    "score": sub_data.score,
                                    "reason": sub_data.reason
                                }
                        # items가 리스트인 경우
                        elif isinstance(category_score.items, list):
                            for item in category_score.items:
                                if hasattr(item, 'item') and hasattr(item, 'score') and hasattr(item, 'reason'):
                                    sub_key = item.item
                                    sub_display_name = sub_key.replace('_', ' ').title()
                                    
                                    items_for_json[sub_key] = {
                                        "name": sub_display_name,
                                        "score": item.score,
                                        "reason": item.reason
                                    }
                    
                    # 카테고리 총점 계산
                    total_score = category_score.total_score if hasattr(category_score, 'total_score') else \
                                 category_score.score if hasattr(category_score, 'score') else 0
                    
                    category_data = {
                        "category": category_display_name,
                        "items": items_for_json,
                        "total_score": total_score
                    }
                    
                    feedback_scoring.append(category_data)
            
            # 최종 데이터 구조 생성
            data = {
                "success": True,
                "result": {
                    "feedback_scoring": feedback_scoring,
                    "final_score": result.total_score if hasattr(result, 'total_score') else 0
                },
                "final_score": result.total_score if hasattr(result, 'total_score') else 0,
                "feedback_text": feedback_text or (result.original_feedback if hasattr(result, 'original_feedback') else None)
            }
            
            # 일반 파일명 사용
            filename = f"feedback_score_{timestamp}.json"
        file_path = os.path.join(save_dir, filename)

        # JSON 파일로 저장
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"결과가 저장되었습니다: {file_path}")
        # 성공 결과 반환
        return {"success": True, "file_path": file_path, "result": data["result"]}

    except Exception as e:
        logger.error(f"결과 저장 중 오류 발생: {str(e)}")
        logger.error(traceback.format_exc())
        return {"success": False, "error": str(e)}


def create_gpt_error_response(feedback_text: str = "", error_message: str = "") -> Dict:
    """
    오류 발생 시 기본 오류 응답을 생성합니다.
    
    Args:
        feedback_text: 원본 피드백 텍스트
        error_message: 오류 메시지

    Returns:
        Dict: 기본 오류 응답 구조
    """
    logger.warning(f"오류 발생: {error_message}")
    
    return {
        "success": False,
        "error": f"피드백 분석 오류: {error_message}",
        "timestamp": datetime.now().isoformat(),
        "feedback": feedback_text
    }
