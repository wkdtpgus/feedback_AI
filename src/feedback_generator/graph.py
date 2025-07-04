import os
import json
from dotenv import load_dotenv

# Langchain 및 Langgraph 관련 임포트
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_vertexai import ChatVertexAI
from langgraph.graph import END, StateGraph

# 프로젝트 내부 모듈 임포트
from src.models.feedback_scorer.feedback_scorer import ContextualGeminiFeedbackScorer
from src.utils.schema import FeedbackGenerationState
from src.utils.mock_db import MockDB

# .env 파일에서 환경 변수 로드
load_dotenv()

# --- 모델, 프롬프트, 스코어러 설정 ---

# LLM 모델 초기화
llm = ChatVertexAI(
    model_name="gemini-1.5-flash", 
    temperature=0.7,
    project=os.getenv("GOOGLE_CLOUD_PROJECT"),
    location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
)
# 스코어러 및 모의 DB 인스턴스 생성
scorer = ContextualGeminiFeedbackScorer()
mock_db_conn = MockDB()

# 피드백 개선을 위한 프롬프트 템플릿 수정
refine_feedback_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant that refines feedback based on a critique and user context. Use the provided context data to make the feedback more specific and grounded in real data, especially for metrics like KPIs."),
    ("human", """### User Context Data:
```json
{context}
```

### Original Feedback:
{initial_feedback}

### Critique of Original Feedback:
{critique}

Please refine the feedback. It is very important that you use the 'User Context Data' to fill in specific details (like names, roles, and KPI numbers) and avoid making up information.
""")
])
refine_feedback_chain = refine_feedback_prompt | llm

# --- 그래프 노드 정의 ---

def prepare_critique(state: FeedbackGenerationState) -> FeedbackGenerationState:
    """비평 단계를 위해 상태에 모의 DB 연결을 추가하고 로그를 남깁니다."""
    print("info: prepare_critique 노드 실행됨")
    new_state = state.copy()
    
    new_state.setdefault('generation_logs', []).append("피드백 생성 프로세스 시작됨.")
    new_state['db_conn'] = mock_db_conn
    
    return new_state

def critique_with_scorer(state: FeedbackGenerationState) -> FeedbackGenerationState:
    """스코어러를 사용하여 피드백을 비평하고 상태를 업데이트합니다."""
    print("info: critique_with_scorer 노드 실행됨")
    new_state = state.copy()
    
    initial_feedback = new_state.get('initial_feedback')
    recipient_id = new_state.get('recipient_id')
    db_conn = new_state.get('db_conn')

    if not initial_feedback or not recipient_id:
        raise ValueError("비평을 위한 피드백 또는 수신자 ID가 없습니다.")

    evaluation = scorer.score_feedback(
        feedback=initial_feedback, recipient_id=recipient_id, db_conn=db_conn
    )

    new_state.setdefault('generation_logs', []).append("스코어러 기반 비평 완료.")
    new_state['critique'] = evaluation
    
    return new_state

def refine_feedback(state: FeedbackGenerationState) -> FeedbackGenerationState:
    """비평과 '컨텍스트'를 바탕으로 피드백을 개선하고 상태를 업데이트합니다."""
    print("info: refine_feedback 노드 실행됨")
    new_state = state.copy()

    initial_feedback = new_state.get('initial_feedback')
    critique = new_state.get('critique')
    recipient_id = new_state.get('recipient_id')
    db_conn = new_state.get('db_conn')

    # 타입 체커를 위한 명시적 None 체크
    if not initial_feedback or not critique or not recipient_id or not db_conn:
        raise ValueError("개선을 위한 필수 정보(피드백, 비평, ID, DB연결)가 부족합니다.")

    # 컨텍스트를 조회하여 LLM에 전달
    context_data = db_conn.get_user_context(recipient_id)
    context_str = json.dumps(context_data, ensure_ascii=False, indent=2)

    critique_json = critique.model_dump_json(indent=2)
    response = refine_feedback_chain.invoke({
        "initial_feedback": initial_feedback,
        "critique": critique_json,
        "context": context_str
    })
    
    refined_text = response.content if hasattr(response, 'content') else str(response)

    new_state.setdefault('generation_logs', []).append("최종 피드백 생성 완료.")
    new_state['final_feedback'] = refined_text

    return new_state

# --- 그래프 구성 ---
graph_builder = StateGraph(FeedbackGenerationState)

graph_builder.add_node("prepare_critique", prepare_critique)
graph_builder.add_node("critique_with_scorer", critique_with_scorer)
graph_builder.add_node("refine_feedback", refine_feedback)

graph_builder.set_entry_point("prepare_critique")
graph_builder.add_edge("prepare_critique", "critique_with_scorer")
graph_builder.add_edge("critique_with_scorer", "refine_feedback")
graph_builder.add_edge("refine_feedback", END)

compiled_graph = graph_builder.compile()
print("피드백 최적화 그래프가 성공적으로 컴파일되었습니다.")

# --- FastAPI 앱 래퍼 (선택 사항) ---
try:
    from fastapi import FastAPI
    from langserve import add_routes

    app = FastAPI(
        title="Feedback Optimizer API",
        version="1.0",
    )
    add_routes(
        app,
        compiled_graph,
        path="/optimize",
        input_type=FeedbackGenerationState,
        output_type=FeedbackGenerationState,
    )
    print("FastAPI 앱에 그래프가 통합되었습니다.")
except ImportError:
    app = None
    print("FastAPI/LangServe가 설치되지 않아 API 서버를 시작하지 않습니다.")

if __name__ == "__main__":
    import uvicorn
    # uvicorn.run(app, host="0.0.0.0", port=8000)
    # --reload 옵션을 사용하려면 uvicorn.run 대신 CLI에서 직접 실행하는 것이 좋습니다.
    # 예: poetry run uvicorn src.feedback_generator.graph:app --reload
    pass

print("피드백 최적화 그래프가 성공적으로 컴파일되었고, FastAPI 앱에 통합되었습니다.") 