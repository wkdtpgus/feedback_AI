import json
import os
import logging
from dotenv import load_dotenv
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langchain_google_vertexai import ChatVertexAI
from src.prompts import feedback_rewrite_prompts
from src.prompts import feedback_scorer_prompts as feedback_scorer_prompts_with_summary
from src.config.config import (
    GEMINI_MODEL,
    GEMINI_TEMPERATURE,
    MAX_TOKENS
)
from src.utils.schema import FeedbackOptimizationState, DiffResult
import difflib
from typing import List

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
    thinking_budget=0
)

async def rewrite_feedback(state: FeedbackOptimizationState) -> dict:
    # 원본이 아닌, 현재까지 가장 점수가 높은 피드백을 기반으로 재작성합니다.
    feedback = state.get("best_feedback", state.get("original", ""))
    improve_plan = state.get("improvement_plan", "")
    profile = state.get("profile", {})
    current_tasks = state.get("current_tasks", [])
    
    core_values_section = ""
    use_core_values = state.get("use_core_values", False)
    core_values = state.get("core_values", {})  # 딕셔너리로 받음
    # use_core_values 플래그와 core_values 내용에 따라 핵심가치 섹션 생성
    if use_core_values and core_values:
        positive_values = core_values.get("positive_core_values", [])
        negative_values = core_values.get("negative_core_values", [])
        
        sections = []
        if positive_values:
            positive_section = "\n[Praise for Excelling in Core Values]\n- " + "\n- ".join(positive_values)
            sections.append(positive_section)
        
        if negative_values:
            negative_section = "\n[Areas for Growth in Core Values]\n- " + "\n- ".join(negative_values)
            sections.append(negative_section)
            
        if sections:
            core_values_section = "\n".join(sections)
    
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

async def scoring_feedback(state: FeedbackOptimizationState, is_optimization_step: bool = False) -> dict:
    """
    Scores the feedback. Based on the `is_optimization_step` flag, it can either
    act as a simple scorer or as a part of the optimization loop.
    """
    # 최적화 단계에서는 개선된 피드백을, 단순 채점에서는 원본 피드백을 평가합니다.
    if is_optimization_step:
        feedback_to_score = state.get("improved", state.get("original", ""))
    else:
        feedback_to_score = state.get("original", "")

    profile = state.get("profile", {})
    current_tasks = state.get("current_tasks", [])
    core_values = state.get("core_values", [])
    
    context_data = ""
    if profile:
        context_data += f"Profile: {json.dumps(profile, ensure_ascii=False)}\n"
    if current_tasks:
        context_data += f"Current Tasks: {json.dumps(current_tasks, ensure_ascii=False)}\n"
    if core_values:
        context_data += f"Core Values: {json.dumps(core_values, ensure_ascii=False)}"
    
    human_content = f"""Please evaluate the following feedback:

### Feedback to Evaluate:
{feedback_to_score}

### Evaluation Criteria:
{feedback_scorer_prompts_with_summary.EVALUATION_CRITERIA.format(context_data=context_data)}
"""
    
    messages = [
        SystemMessage(content=feedback_scorer_prompts_with_summary.SYSTEM_INSTRUCTION),
        HumanMessage(content=human_content)
    ]
    
    response = await feedback_scorer.ainvoke(messages)
    
    try:
        content = response.content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        
        score_data = json.loads(content)
        summary = score_data.get("summary", "")
        
        current_scores = {
            "feedback_text": feedback_to_score,
            "final_score": int(score_data.get("final_score", 0)),
            "categories": score_data.get("categories", [])
        }
        
        logger.info(f"Scoring complete. Score: {current_scores['final_score']}/30. Mode: {'Optimization' if is_optimization_step else 'Simple'}")

        # 최적화 단계일 경우에만 추가 로직을 수행합니다.
        if is_optimization_step:
            iteration = state.get("iteration", 0)
            best_scores = state.get("best_scores", {"final_score": 0})
            new_best_feedback = state.get("best_feedback", state.get("original", ""))
            new_best_scores = best_scores

            if current_scores["final_score"] > best_scores.get("final_score", 0):
                logger.info(f"New best score found: {current_scores['final_score']} (previous: {best_scores.get('final_score', 0)})")
                new_best_feedback = feedback_to_score
                new_best_scores = current_scores
            else:
                logger.info(f"Score {current_scores['final_score']} is not better than the best score {best_scores.get('final_score', 0)}. Keeping previous best.")

            return {
                "scores": current_scores,
                "best_feedback": new_best_feedback,
                "best_scores": new_best_scores,
                "improvement_plan": summary,
                "iteration": iteration + 1,
            }
        else:
            # 단순 채점 모드일 경우, 점수와 개선 계획만 반환합니다.
            return {
                "scores": current_scores,
                "improvement_plan": summary
            }

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse scoring response: {e}")
        logger.error(f"Response content was: {response.content}")
        return {
            "scores": { "feedback_text": feedback_to_score, "final_score": 0, "categories": [] },
            "improvement_plan": "",
            # 최적화 모드일 때 필요한 필드들을 안전하게 추가해줍니다.
            "best_feedback": state.get("best_feedback", state.get("original", "")) if is_optimization_step else None,
            "best_scores": state.get("best_scores", {}) if is_optimization_step else None,
            "iteration": state.get("iteration", 0) + 1 if is_optimization_step else None,
        }


def generate_diff(state: FeedbackOptimizationState) -> dict:
    """difflib를 사용하여 원본/개선 피드백의 차이점을 구조화된 리스트로 생성합니다."""
    logger.info("Generating diff between original and best feedback...")
    original = state.get("original", "")
    best_feedback = state.get("best_feedback", "")

    comparison_result: List[DiffResult] = []
    if not best_feedback or original == best_feedback:
        comparison_result.append({"operation": "equal", "value": original})
    else:
        matcher = difflib.SequenceMatcher(None, original, best_feedback)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'replace':
                deleted_text = original[i1:i2]
                inserted_text = best_feedback[j1:j2]
                
                # 삭제된 텍스트 처리 - 의미있는 텍스트만 delete로 처리
                deleted_stripped = deleted_text.strip()
                # 이스케이프 문자 제거 후 실제 문자 길이 확인
                deleted_clean = deleted_stripped.replace('\\', '')
                should_delete = len(deleted_clean) >= 2 and any(c not in '.,!?;:' for c in deleted_clean)
                
                # 삽입된 텍스트 처리 - 의미있는 텍스트만 insert로 처리
                inserted_stripped = inserted_text.strip()
                # 이스케이프 문자 제거 후 실제 문자 길이 확인
                inserted_clean = inserted_stripped.replace('\\', '')
                should_insert = len(inserted_clean) >= 2 and any(c not in '.,!?;:' for c in inserted_clean)
                
                if should_delete:
                    comparison_result.append({"operation": "delete", "value": deleted_text})
                
                if should_insert:
                    comparison_result.append({"operation": "insert", "value": inserted_text})
                
                # 둘 다 하이라이트하지 않을 경우 equal로 처리
                if not should_delete and not should_insert:
                    comparison_result.append({"operation": "equal", "value": inserted_text})
                    
            elif tag == 'delete':
                deleted_text = original[i1:i2]
                # 의미있는 텍스트만 delete로 처리
                deleted_stripped = deleted_text.strip()
                # 이스케이프 문자 제거 후 실제 문자 길이 확인
                deleted_clean = deleted_stripped.replace('\\', '')
                if len(deleted_clean) >= 2 and any(c not in '.,!?;:' for c in deleted_clean):
                    comparison_result.append({"operation": "delete", "value": deleted_text})
                    
            elif tag == 'insert':
                inserted_text = best_feedback[j1:j2]
                # 의미있는 텍스트만 insert로 처리
                stripped_text = inserted_text.strip()
                # 이스케이프 문자 제거 후 실제 문자 길이 확인
                clean_text = stripped_text.replace('\\', '')
                if len(clean_text) >= 2 and any(c not in '.,!?;:' for c in clean_text):
                    comparison_result.append({"operation": "insert", "value": inserted_text})
                else:
                    # 짧은 텍스트나 구두점만 있는 경우는 equal로 처리 (하이라이트 안됨)
                    comparison_result.append({"operation": "equal", "value": inserted_text})
                    
            elif tag == 'equal':
                comparison_result.append({"operation": "equal", "value": original[i1:i2]})
    
    logger.info("Diff generation complete.")
    return {"comparison_result": comparison_result}


def should_continue(state: FeedbackOptimizationState) -> str:
    """
    Determine if the workflow should continue or end.
    
    Returns:
        - "rewrite_feedback": if score < 25 and iterations < 2
        - "generate_diff": if score >= 25 or iterations >= 2
    """
    scores = state.get("best_scores", {}) # best_scores를 사용
    final_score = scores.get("final_score", 0)
    iteration = state.get("iteration", 0)
    
    logger.info(f"Conditional edge check - Best Score: {final_score}/30, Iteration: {iteration}/2")
    
    if final_score >= 25 or iteration >= 2:
        logger.info(f"Condition met to end rewriting. Proceeding to generate diff.")
        return "generate_diff"
    
    logger.info(f"Score {final_score} is below threshold and iterations are not maxed out. Continuing to rewrite.")
    return "rewrite_feedback"
    