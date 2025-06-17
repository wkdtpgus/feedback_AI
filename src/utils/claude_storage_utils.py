import os
import json
import logging
from typing import Dict, Optional
from datetime import datetime

# 내부 모듈 가져오기
from src.models.scoring_engine.claude.structure import ClaudeFeedbackResult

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

def save_claude_result(result: ClaudeFeedbackResult, save_dir: str, model_name: Optional[str] = None) -> Dict:
    """
    Claude 평가 결과를 JSON 파일로 저장.
    
    Args:
        result: 평가 결과 (ClaudeFeedbackResult Pydantic 모델)
        save_dir: 저장 디렉토리 경로
        model_name: 사용된 모델 이름
        
    Returns:
        저장 결과 정보
    """
    try:
        # 타임스태프 생성
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 저장할 데이터 구성
        data = {
            "timestamp": timestamp,
            "final_score": result.final_score if hasattr(result, 'final_score') else 0
        }
        
        # 피드백 텍스트가 있는 경우 추가
        if hasattr(result, 'feedback_text'):
            data["feedback"] = result.feedback_text
        
        # 모델 정보가 제공된 경우 추가
        if model_name:
            data["model"] = model_name
            
        # 카테고리 점수 추가
        if hasattr(result, 'feedback_scoring'):
            data["categories"] = []
            for category in result.feedback_scoring:
                cat_data = {
                    "category": category.category,
                    "total_score": category.total_score,
                    "items": []
                }
                for item in category.items:
                    cat_data["items"].append({
                        "item": item.item,
                        "score": item.score,
                        "reason": item.reason
                    })
                data["categories"].append(cat_data)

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
            "final_score": result.final_score if hasattr(result, 'final_score') else 0
        }

    except Exception as e:
        error_msg = f"결과 저장 중 오류 발생: {str(e)}"
        logger.error(error_msg)
        return {
            "success": False,
            "error": error_msg
        }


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
        feedback_scoring=[],
        final_score=0,
        feedback_text=feedback_text,
        success=False,
        error=f"피드백 분석 오류: {error_message}",
    )

    return result
