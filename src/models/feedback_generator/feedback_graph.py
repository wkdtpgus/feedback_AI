import logging
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from src.models.feedback_generator.feedback_generator import scoring_feedback, rewrite_feedback
from src.utils.schema import FeedbackOptimizationState

logger = logging.getLogger(__name__)


async def start_node(state: FeedbackOptimizationState) -> dict:
    """Initial node that prepares the state"""
    return {
        "original": state.get("original", ""),
        "profile": state.get("profile", {}),
        "current_tasks": state.get("current_tasks", []),
        "core_values": state.get("core_values", []),
        "improvement_plan": state.get("improvement_plan", ""),
        "iteration": 0
    }


def should_continue(state: FeedbackOptimizationState) -> str:
    """
    Determine if the workflow should continue or end.
    
    Returns:
        - "rewrite_feedback": if score < 25 and iterations < 2
        - "end": if score >= 25 or iterations >= 2
    """
    scores = state.get("scores", {})
    final_score = scores.get("final_score", 0)
    iteration = state.get("iteration", 0)
    
    logger.info(f"Conditional edge check - Score: {final_score}/30, Iteration: {iteration}/2")
    
    # If score is 25 or higher, we're done
    if final_score >= 25:
        logger.info(f"Score {final_score} is satisfactory (>= 25). Ending workflow.")
        return "end"
    
    # If we've already tried 2 times, stop
    if iteration >= 2:
        logger.info(f"Maximum iterations (2) reached. Ending workflow.")
        return "end"
    
    # Otherwise, continue to rewrite
    logger.info(f"Score {final_score} is below threshold. Continuing to rewrite.")
    return "rewrite_feedback"


def create_feedback_workflow():
    """Create the feedback processing workflow graph"""
    
    # Create the state graph
    workflow = StateGraph(FeedbackOptimizationState)
    
    # Add nodes
    workflow.add_node("start", start_node)
    workflow.add_node("scoring_feedback", scoring_feedback)
    workflow.add_node("rewrite_feedback", rewrite_feedback)
    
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
            "end": END
        }
    )
    
    # Compile the graph with memory
    memory = MemorySaver()
    graph = workflow.compile(checkpointer=memory)
    
    return graph


# Create the compiled graph
feedback_graph = create_feedback_workflow()