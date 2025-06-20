"""
GPT 피드백 스코어링 결과 저장 유틸리티 함수
"""
import os
import json
import traceback
from datetime import datetime
import logging

# 로깅 설정
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("gpt_storage_utils")

# 유틸리티 함수

def setup_gpt_save_directory():
    """
    GPT 결과 저장을 위한 디렉토리를 설정하고 생성합니다.
    
    Returns:
        str: 생성된 저장 디렉토리 경로
    """
    # 상대 경로를 사용하여 저장 경로 설정
    save_dir = os.path.abspath(os.path.join(
        os.path.dirname(__file__), 
        "../../src/data/feedback_scores/gpt"
    ))
    
    # 디렉토리가 없으면 생성
    os.makedirs(save_dir, exist_ok=True)
    logger.info(f"GPT 결과 저장 경로: {save_dir}")
    
    return save_dir

def save_gpt_result(result, save_dir, model_name=None, feedback_text=None):
    """
    GPT 평가 결과를 JSON 파일로 저장합니다.

    Args:
        result: 평가 결과 객체 또는 에러 정보 딕셔너리
        save_dir (str): 저장 디렉토리 경로
        model_name (str, optional): 사용된 모델 이름
        feedback_text (str, optional): 원본 피드백 텍스트

    Returns:
        dict: 저장 결과 정보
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
                if hasattr(attr_value, 'score') and hasattr(attr_value, 'reason'):
                    category_key = attr_name
                    category_score = attr_value
                    
                    # 카테고리 표시 이름 - 원래 이름 사용
                    category_display_name = category_key.replace('_', ' ').title()
                    
                    items_for_json = {}
                    
                    # 서브크라이테리아 점수 추가
                    if hasattr(category_score, 'items') and category_score.items:
                        for sub_key, sub_data in category_score.items.items():
                            # 서브크라이테리아 표시 이름 - sub_key가 이미 "Title Case" 형태일 수 있으나, 일관성을 위해 변환
                            sub_display_name = sub_key.replace('_', ' ').title()
                            
                            items_for_json[sub_key] = { # sub_key는 "Result-Centered Expression"과 같은 형태
                                "name": sub_display_name,
                                "score": sub_data.score,
                                "reason": sub_data.reason
                            }
                    
                    category_data = {
                        "category": category_display_name,
                        "items": items_for_json,
                        "total_score": category_score.score # Use the pre-calculated score from FeedbackScoreResult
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
                "feedback_text": feedback_text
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
