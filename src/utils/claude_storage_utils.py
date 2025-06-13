"""
Claude 피드백 스코어링 결과 저장 유틸리티 함수
"""
import os
import json
import logging
from datetime import datetime

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("claude_storage_utils")

def setup_claude_save_directory():
    """
    Claude 결과 저장을 위한 디렉토리를 설정하고 생성합니다.
    
    Returns:
        str: 생성된 저장 디렉토리 경로
    """
    # 상대 경로를 사용하여 저장 경로 설정
    save_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "../../data/feedback_scores")
    )
    
    # 디렉토리가 없으면 생성
    os.makedirs(save_dir, exist_ok=True)
    logger.info(f"Claude 결과 저장 경로: {save_dir}")
    
    return save_dir

def save_claude_result(save_dir, result, feedback_text, model_name=None):
    """
    Claude 평가 결과를 JSON 파일로 저장.
    
    Args:
        save_dir (str): 저장 디렉토리 경로
        result (dict): 평가 결과
        feedback_text (str): 원본 피드백 텍스트
        model_name (str, optional): 사용된 모델 이름
        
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
            "scores": result
        }
        
        # 모델 정보가 제공된 경우 추가
        if model_name:
            data["model"] = model_name

        # 파일명 생성
        filename = f"feedback_score_{timestamp}.json"
        file_path = os.path.join(save_dir, filename)

        # JSON 파일로 저장
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        # 성공 결과 반환 - 웹 인터페이스와의 호환성을 위해 scores 키를 최상위에도 추가
        return {
            "success": True,
            "file_path": file_path,
            "scores": result,
            "feedback_scoring": result.get("feedback_scoring", []),
            "final_score": result.get("final_score", 0),
        }

    except Exception as e:
        # 기타 예상치 못한 오류
        error_msg = f"결과 저장 중 예상치 못한 오류 발생: {str(e)}"
        logger.error(error_msg)
        return {
            "success": False,
            "error": error_msg
        }
