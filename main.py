from fastapi import FastAPI
from fastapi.responses import StreamingResponse
import json
from src.models.feedback_generator.feedback_graph import create_optimization_workflow
from src.utils.schema import FeedbackOptimizationState
from pydantic import BaseModel
from typing import Dict, Any, List, Callable
from langgraph.graph.state import CompiledStateGraph
from langchain_core.runnables import RunnableConfig
import logging

logger = logging.getLogger(__name__)

app = FastAPI()

class FeedbackRequest(BaseModel):
    original: str

async def astream_graph_resposne(
    graph: CompiledStateGraph,
    inputs: Dict[str, Any],
    config: RunnableConfig,
    node_names: List[str] = [],
    callback: Callable[[Dict[str, str]], None] = None,
):
    prev_node = ""
    async for chunk_msg, metadata in graph.astream(
        inputs, config, stream_mode="messages"
    ):
        curr_node = metadata["langgraph_node"]

        if not node_names or curr_node in node_names:
            message = {"node": curr_node, "content": chunk_msg.content}

            if hasattr(chunk_msg, "additional_kwargs") and chunk_msg.additional_kwargs:
                message["additional_kwargs"] = chunk_msg.additional_kwargs
                logger.info(
                    f"Additional kwargs for node {curr_node}: {chunk_msg.additional_kwargs}"
                )

            yield message

        prev_node = curr_node

@app.post("/test-optimization-workflow")
async def test_optimization_workflow(request: FeedbackRequest):
    """
    create_optimization_workflow를 스트리밍으로 테스트하는 API 엔드포인트
    """

    
    async def generate_stream():
        try:
            # workflow 생성
            workflow = create_optimization_workflow()
            
            # 입력 상태 생성
            state = {"original": request.original}
            
            # RunnableConfig 생성
            config = RunnableConfig()
            
            # astream_graph_response를 사용하여 스트리밍 실행
            async for message in astream_graph_resposne(workflow, state, config):
                yield f"data: {json.dumps(message, ensure_ascii=False)}\n\n"
                
        except Exception as e:
            error_message = {"error": str(e), "success": False}
            yield f"data: {json.dumps(error_message, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(generate_stream(), media_type="text/plain")

@app.get("/")
async def root():
    return {"message": "Feedback Optimization API Server"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=4444)