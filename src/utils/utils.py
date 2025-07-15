import os
import json
import logging
import traceback
from typing import Dict, Optional, Union, Any
from datetime import datetime

# 내부 모듈 가져오기
from src.utils.schema import FeedbackEvaluation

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
        model_type: 모델 타입 ("claude", "gpt", 또는 "gemini")

    Returns:
        str: 생성된 저장 디렉토리 경로
    """
    # 모델 타입에 따라 경로 설정
    model_type = model_type.lower()
    if model_type == "claude":
        save_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../data/feedback_scores/claude")
        )
    elif model_type == "gpt":
        save_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../data/feedback_scores/gpt")
        )
    elif model_type == "gemini":
        save_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../data/feedback_scores/gemini")
        )
    else:
        raise ValueError(f"지원하지 않는 모델 타입: {model_type}")

    # 디렉토리가 없으면 생성
    os.makedirs(save_dir, exist_ok=True)
    logger.info(f"{model_type.capitalize()} 결과 저장 경로: {save_dir}")

    return save_dir


def save_result(
    result: Union[FeedbackEvaluation, Dict],
    model_type: str,
    save_dir: Optional[str] = None,
    model_name: Optional[str] = None,
    feedback_text: Optional[str] = None,
) -> Dict:
    """
    피드백 평가 결과를 JSON 파일로 저장합니다.

    Args:
        result: 평가 결과 (FeedbackEvaluation 객체 또는 에러 정보 딕셔너리)
        model_type: 모델 타입 ("claude", "gpt", 또는 "gemini")
        save_dir: 저장 디렉토리 경로 (None인 경우 자동 생성)
        model_name: 사용된 모델 이름

    Returns:
        Dict: 저장 결과 정보
    """
    # 현재 버전은 Gemini 전용 저장만 지원
    model_type = model_type.lower()

    if model_type != "gemini":
        raise ValueError("현재 버전에서는 Gemini 모델 결과 저장만 지원합니다.")

    # 저장 디렉토리 지정 또는 자동 생성
    if save_dir is None:
        save_dir = setup_save_directory("gemini")

    return save_gemini_result(result, save_dir, model_name, feedback_text)


# --- Gemini 관련 함수 ---


def save_gemini_result(
    result: Union[FeedbackEvaluation, Dict],
    save_dir: str,
    model_name: Optional[str] = None,
    feedback_text: Optional[str] = None,
) -> Dict:
    """
    Gemini 평가 결과(FeedbackEvaluation)를 JSON 파일에 저장합니다.
    """
    try:
        # 에러 정보인 경우 (딕셔너리 형태)
        if isinstance(result, dict) and "error" in result:
            logger.error(f"피드백 저장 실패: {result.get('error', 'Unknown error')}")
            return {
                "success": False,
                "error": result.get("error", "Unknown error"),
                "timestamp": result.get("timestamp", datetime.now().isoformat()),
                "feedback_text": result.get("feedback", feedback_text),
            }

        # 타임스태프 생성
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        data = {
            "final_score": result.final_score if hasattr(result, "final_score") else 0,
            "summary": result.summary if hasattr(result, "summary") else "",
            "categories": [],
            "original_feedback": feedback_text or "",
        }

        if hasattr(result, "categories"):
            for category_data in result.categories:
                items = []
                if hasattr(category_data, "items"):
                    for item in category_data.items:
                        items.append(
                            {
                                "item": item.item,
                                "score": item.score,
                                # "reason": item.reason, # reason 필드 제거
                            }
                        )

                # 카테고리 객체 생성
                category = {
                    "category": category_data.category,
                    "total_score": (
                        category_data.total_score
                        if hasattr(category_data, "total_score")
                        else 0
                    ),
                    "items": items,
                }
                data["categories"].append(category)

        # 파일명 생성
        filename = f"feedback_score_{timestamp}.json"
        file_path = os.path.join(save_dir, filename)

        # JSON 파일로 저장
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"결과가 저장되었습니다: {file_path}")
        return {
            "success": True,
            "file_path": file_path,
            "final_score": data["final_score"],
        }

    except Exception as e:
        logger.error(f"결과 저장 중 오류 발생: {str(e)}")
        return {"success": False, "error": str(e)}
