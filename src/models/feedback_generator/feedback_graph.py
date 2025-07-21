import logging
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from src.models.feedback_generator.feedback_generator import (
    scoring_feedback, 
    rewrite_feedback, 
    generate_diff, 
    should_continue
)
from src.utils.schema import FeedbackOptimizationState

logger = logging.getLogger(__name__)

async def start_node(state: FeedbackOptimizationState) -> dict:
    """Initial node that prepares the state"""
    original_feedback = state.get("original", "")
    return {
        "original": original_feedback,
        "best_feedback": original_feedback, # best_feedback을 원본으로 초기화
        "profile": state.get("profile", {}),
        "current_tasks": state.get("current_tasks", []),
        "core_values": state.get("core_values", []),
        "improvement_plan": state.get("improvement_plan", ""),
        "iteration": 0
    }


def create_feedback_workflow():
    """Create the feedback processing workflow graph"""
    
    # Create the state graph
    workflow = StateGraph(FeedbackOptimizationState)
    
    # Add nodes
    workflow.add_node("start", start_node)
    workflow.add_node("scoring_feedback", scoring_feedback)
    workflow.add_node("rewrite_feedback", rewrite_feedback)
    workflow.add_node("generate_diff", generate_diff) # generate_diff 노드 추가
    
    # Set entry point
    workflow.set_entry_point("start")
    
    # Add edges
    workflow.add_edge("start", "rewrite_feedback")
    
    # After rewriting, go to scoring
    workflow.add_edge("rewrite_feedback", "scoring_feedback")
    
    # Add conditional edge from scoring_feedback
    workflow.add_conditional_edges(
        "scoring_feedback",
        should_continue,
        {
            "rewrite_feedback": "rewrite_feedback",
            "generate_diff": "generate_diff" # end 대신 generate_diff로 연결
        }
    )
    
    # After generating diff, end the workflow
    workflow.add_edge("generate_diff", END)
    
    # Compile the graph with memory
    memory = MemorySaver() # 없어도됨
    graph = workflow.compile(checkpointer=memory)
    
    return graph


# Create the compiled graph
feedback_graph = create_feedback_workflow()