from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import Dict, Any

from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer

# --- Pydantic 모델 정의 ---

class FeedbackRequest(BaseModel):
    """피드백 분석 요청 모델"""
    user_id: str = Field(..., description="피드백 수신자의 고유 ID", example="park_ji_hoon")
    feedback: str = Field(..., description="분석할 피드백 원문", example="준희님, 이번 주 드디어 Gemini 연동 배포까지 성공적으로 마무리했네요! 정말 고생 많았어요.")

class ScoreResponse(BaseModel):
    """피드백 점수 응답 모델"""
    feedback: str
    scores: Dict[str, Any] # final_score와 summary는 이 안에 포함됩니다.
    status: str
    workflow_type: str

app = FastAPI(
    title="Feedback Optimization API",
    description="피드백을 평가하고 최적화하는 API입니다.",
    version="0.1.0",
)

# FeedbackOptimizer 인스턴스를 애플리케이션 시작 시 한 번만 생성 (선택적)
# optimizer = FeedbackOptimizer() 

@app.get("/")
async def read_root():
    """
    API 서버의 상태를 확인하는 기본 엔드포인트입니다.
    """
    return {"message": "Welcome to the Feedback Optimization API"}

@app.post("/score", response_model=ScoreResponse, summary="피드백 점수 평가")
async def score_feedback(request: FeedbackRequest):
    """
    주어진 피드백 텍스트를 평가하고 점수와 분석 결과를 반환합니다.
    """
    optimizer = FeedbackOptimizer() # 매 요청마다 새로 생성하거나, 앱 시작시 생성
    
    scoring_initial_state = {
        "original": request.feedback,
        "feedback": request.feedback,
    }
    
    # 스코어링 워크플로우 직접 실행
    # FeedbackOptimizer의 scoring_graph는 FeedbackOptimizationState를 받으므로,
    # 테스트에서처럼 필요한 필드를 채워줍니다.
    # _prepare_initial_state를 직접 호출하는 것은 비공개 메서드이므로 지양합니다.
    user_context = optimizer.db_conn.get_user_context(request.user_id)
    if user_context:
        scoring_initial_state.update({
            "profile": user_context.get("recipient_profile", {}),
            "current_tasks": user_context.get("current_tasks", []),
            "core_values": user_context.get("recipient_profile", {}).get("core_values", []),
        })
        
    result_state = optimizer.scoring_graph.invoke(scoring_initial_state)

    # 최종 응답으로 result 딕셔너리만 추출
    final_result = result_state.get("result", {})

    # FeedbackEvaluation 객체를 dict로 변환하여 JSON 직렬화가 가능하도록 함
    if final_result and 'scores' in final_result:
        scores_obj = final_result['scores']
        if hasattr(scores_obj, 'model_dump'):
             final_result['scores'] = scores_obj.model_dump()
        
    return final_result 