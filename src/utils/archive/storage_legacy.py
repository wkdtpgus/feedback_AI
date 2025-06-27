import os
import json
import logging
from datetime import datetime
from typing import Dict, Optional, Any, Union

from src.utils.schema import ClaudeFeedbackResult, GPTFeedbackResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Legacy: Claude 저장 함수들
# ---------------------------------------------------------------------------


def setup_claude_save_directory(base_dir: Optional[str] = None) -> str:
    """Claude 결과 저장 디렉터리 생성 (과거 버전용)"""
    if base_dir is None:
        base_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../data/feedback_scores/claude")
        )
    os.makedirs(base_dir, exist_ok=True)
    return base_dir


def save_claude_result(
    result: Union[ClaudeFeedbackResult, Dict],
    save_dir: str,
    model_name: Optional[str] = None,
) -> Dict:
    """Claude 평가 결과를 JSON 파일로 저장 (Deprecated)."""
    try:
        if isinstance(result, dict) and "error" in result:
            return result

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        data: Dict[str, Any] = {
            "final_score": getattr(result, "final_score", 0),
        }

        if hasattr(result, "categories"):
            data["categories"] = []
            for category in result.categories:
                cat_data = {
                    "category": category.category,
                    "total_score": category.total_score,
                    "items": [
                        {
                            "item": item.item,
                            "score": item.score,
                            "reason": item.reason,
                        }
                        for item in category.items
                    ],
                }
                data["categories"].append(cat_data)

        if hasattr(result, "original_feedback"):
            data["original_feedback"] = result.original_feedback

        filename = f"feedback_score_{timestamp}.json"
        file_path = os.path.join(save_dir, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return {
            "success": True,
            "file_path": file_path,
            "final_score": data["final_score"],
        }

    except Exception as e:
        logger.error(f"Claude 결과 저장 오류: {e}")
        return {"success": False, "error": str(e)}


def create_claude_error_response(
    feedback_text: str = "", error_message: str = ""
) -> ClaudeFeedbackResult:
    """Claude 전용 오류 응답 (Deprecated)"""
    return ClaudeFeedbackResult(
        categories=[],
        final_score=0,
        original_feedback=feedback_text,
        success=False,
        error=f"피드백 분석 오류: {error_message}",
    )


# ---------------------------------------------------------------------------
# Legacy: GPT 저장 함수
# ---------------------------------------------------------------------------


def save_gpt_result(
    result: GPTFeedbackResult,
    save_dir: str,
    model_name: Optional[str] = None,
    feedback_text: Optional[str] = None,
) -> Dict:
    """GPT 평가 결과를 JSON 파일로 저장 (Deprecated)."""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"feedback_score_{timestamp}.json"
        file_path = os.path.join(save_dir, filename)

        data = result.dict() if hasattr(result, "dict") else {}

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        return {"success": True, "file_path": file_path, "result": data}
    except Exception as e:
        logger.error(f"GPT 결과 저장 오류: {e}")
        return {"success": False, "error": str(e)}
