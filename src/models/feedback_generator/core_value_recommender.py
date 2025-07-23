import os
import json
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_vertexai import ChatVertexAI
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser 
from langgraph.graph import StateGraph, END
from typing import TypedDict, Any

from src.config.config import GEMINI_MODEL_COREVALUE, GEMINI_TEMPERATURE
from src.prompts.core_value_recommendation_prompts import (
    COMBINED_CORE_VALUE_SYSTEM_INSTRUCTION,
    COMBINED_CORE_VALUE_HUMAN_TEMPLATE
)
from src.utils.mock_db import DEFAULT_CORE_VALUES

load_dotenv()


class CoreValueState(TypedDict):
    """Represents the state of our core value recommendation workflow.

    Attributes:
        feedback_text: 피드백 원문
        current_tasks: 수용자의 데이터(db)
        allowed_core_values: 디폴트로 주어지는 핵심가치
        classified_result: 긍정/부정으로 분류된 핵심가치
    """
    feedback_text: str
    current_tasks: list[dict]
    allowed_core_values: str
    classified_result: dict[str, list[str]]

def generate_core_values_section(core_values: list[str]) -> str:
    """주어진 핵심가치 리스트를 바탕으로 프롬프트에 삽입할 핵심가치 섹션 문자열을 생성합니다."""
    if not core_values:
        return ""
    
    values_list = "\n".join([f"- {val}" for val in core_values])
    return f"""### Core Values to Reflect:\n```\n{values_list}\n```"""

def _call_llm_for_classification(
    state: CoreValueState
) -> dict[str, dict[str, list[str]]]:
    """
    피드백 기반으로 핵심가치를 분류하는 llm 호출(랭그래프 노드)
    """
    llm = ChatVertexAI(
        model_name=GEMINI_MODEL_COREVALUE,
        temperature=GEMINI_TEMPERATURE,
        project=os.getenv("GOOGLE_CLOUD_PROJECT"),
        location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
    )

    combined_chain = ChatPromptTemplate.from_messages([
        ("system", COMBINED_CORE_VALUE_SYSTEM_INSTRUCTION),
        ("human", COMBINED_CORE_VALUE_HUMAN_TEMPLATE)
    ]) | llm | JsonOutputParser() 

    current_tasks_json = json.dumps(state["current_tasks"], ensure_ascii=False, indent=2)

    classified_result = combined_chain.invoke({
        "feedback_text": state["feedback_text"],
        "current_tasks": current_tasks_json,
        "allowed_core_values": state["allowed_core_values"]
    })

    # 결과가 올바른 JSON 형식인지 확인하고 기본값 설정
    positive_values = classified_result.get("positive", [])
    negative_values = classified_result.get("negative", [])

    return {"classified_result": {"positive": positive_values, "negative": negative_values}}

def recommend_core_values_for_recipient(
    feedback_text: str,
    current_tasks: list[dict]
) -> dict[str, list[str]]: 
    """피드백 대상자에게 추천할 핵심가치 리스트를 반환합니다.
    추천된 핵심가치는 피드백 원문에 기반하여 긍정/부정으로 분류됩니다.

    Args:
        feedback_text (str): 피드백 원문.
        current_tasks (list[dict]): 피드백 대상자의 현재 작업 리스트.

    Returns:
        dict[str, list[str]]: 긍정/부정으로 분류된 핵심가치 리스트 
        (예: {"positive": [...], "negative": [...]}).
    """
    # 그래프 빌드
    workflow = StateGraph(CoreValueState)

    # 노드 추가
    workflow.add_node("classify_core_values", _call_llm_for_classification)

    # 시작점 설정
    workflow.set_entry_point("classify_core_values")

    # 종료점 설정 (단일 노드이므로 바로 종료)
    workflow.add_edge("classify_core_values", END)

    app = workflow.compile()

    initial_state: CoreValueState = CoreValueState(
        feedback_text=feedback_text,
        current_tasks=current_tasks,
        allowed_core_values=", ".join(DEFAULT_CORE_VALUES),
        classified_result={"positive": [], "negative": []}
    )

    final_state = app.invoke(initial_state)

    return final_state["classified_result"] 