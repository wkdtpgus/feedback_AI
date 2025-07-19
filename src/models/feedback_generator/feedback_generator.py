import json
import os
import logging
from dotenv import load_dotenv
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_google_vertexai import ChatVertexAI
from src.prompts import feedback_rewrite_prompts
from src.prompts import feedback_scorer_prompts_no_summary
from src.config.config import (
    GEMINI_MODEL,
    GEMINI_TEMPERATURE,
    MAX_TOKENS
)
from src.utils.schema import FeedbackOptimizationState

logger = logging.getLogger(__name__)

load_dotenv()

# Project configuration
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")
LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION")

# Initialize models
feedback_generator = ChatVertexAI(
    model_name=GEMINI_MODEL,
    temperature=GEMINI_TEMPERATURE,
    max_output_tokens=MAX_TOKENS,
    project=PROJECT_ID, 
    location=LOCATION,
    thinking_budget=0
)

feedback_scorer = ChatVertexAI(
    model_name=GEMINI_MODEL,
    temperature=GEMINI_TEMPERATURE,
    max_output_tokens=MAX_TOKENS,
    project=PROJECT_ID, 
    location=LOCATION,
    thinking_budget=1000
)

async def rewrite_feedback(state: FeedbackOptimizationState) -> dict:
    feedback = state.get("original", "")
    improve_plan = state.get("improvement_plan", "")
    profile = state.get("profile", {})
    current_tasks = state.get("current_tasks", [])
    core_values = state.get("core_values", [])
    core_values_section = "\n".join(core_values) if core_values else ""
    
    logger.debug(f"Rewriting feedback with improvement plan: {improve_plan[:100]}...")

    messages = [
        SystemMessage(content=feedback_rewrite_prompts.SYSTEM_INSTRUCTION),
        HumanMessage(content=feedback_rewrite_prompts.HUMAN_TEMPLATE.format(
            feedback=feedback,
            improvement_plan=improve_plan,
            profile=profile,
            current_tasks=current_tasks,
            core_values_section=core_values_section
        ))
    ]
    
    response = await feedback_generator.ainvoke(messages)
    
    logger.info(f"Feedback rewritten successfully")
    
    return {
        "improved": response.content
    }

async def scoring_feedback(state: FeedbackOptimizationState) -> dict:
    # Use improved feedback if available, otherwise use original
    feedback = state.get("improved", state.get("original", ""))
    profile = state.get("profile", {})
    current_tasks = state.get("current_tasks", [])
    
    # Format context data from profile and current_tasks
    context_data = ""
    if profile:
        context_data += f"Profile: {json.dumps(profile, ensure_ascii=False)}\n"
    if current_tasks:
        context_data += f"Current Tasks: {json.dumps(current_tasks, ensure_ascii=False)}"
    
    human_content = f"""Please evaluate the following feedback:

### Feedback to Evaluate:
{feedback}

### Evaluation Criteria:
{feedback_scorer_prompts_no_summary.EVALUATION_CRITERIA.format(context_data=context_data)}
"""
    
    messages = [
        SystemMessage(content=feedback_scorer_prompts_no_summary.SYSTEM_INSTRUCTION),
        HumanMessage(content=human_content)
    ]
    
    response = await feedback_scorer.ainvoke(messages)

    
    try:
        # Strip markdown code blocks if present
        content = response.content.strip()
        if content.startswith("```json"):
            content = content[7:]  # Remove ```json
        if content.startswith("```"):
            content = content[3:]  # Remove ```
        if content.endswith("```"):
            content = content[:-3]  # Remove trailing ```
        content = content.strip()
        
        score_data = json.loads(content)
        final_score = score_data.get("final_score", "0")
        iteration = state.get("iteration", 0)
        
        logger.info(f"Score: {final_score}/30")
        logger.info(f"Current iteration: {iteration}")
        
        return {
            "scores": {
                "feedback_text": feedback,
                "final_score": int(final_score),
                "categories": score_data.get("categories", [])
            },
            "iteration": iteration + 1
        }
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse scoring response: {e}")
        logger.error(f"Response content was: {response.content}")
        return {
            "scores": {
                "feedback_text": feedback,
                "final_score": 0,
                "categories": []
            },
            "iteration": state.get("iteration", 0) + 1
        }
    