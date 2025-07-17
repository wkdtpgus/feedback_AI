import os
import json
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_vertexai import ChatVertexAI
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser 

from src.config.config import GEMINI_MODEL, GEMINI_TEMPERATURE
from src.prompts.core_value_recommendation_prompts import (
    CORE_VALUE_RECOMMENDATION_SYSTEM_INSTRUCTION,
    CORE_VALUE_RECOMMENDATION_HUMAN_TEMPLATE,
    CORE_VALUE_CLASSIFICATION_SYSTEM_INSTRUCTION,
    CORE_VALUE_CLASSIFICATION_HUMAN_TEMPLATE      
)
from src.utils.mock_db import DEFAULT_CORE_VALUES

load_dotenv()

def generate_core_values_section(core_values: list[str]) -> str:
    """주어진 핵심가치 리스트를 바탕으로 프롬프트에 삽입할 핵심가치 섹션 문자열을 생성합니다."""
    if not core_values:
        return ""
    
    values_list = "\n".join([f"- {val}" for val in core_values])
    return f"""### Core Values to Reflect:\n```\n{values_list}\n```"""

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
        dict[str, list[str]]: 긍정/부정으로 분류된 핵심가치 리스트 (예: {"positive": [...], "negative": [...]}).
    """
    llm = ChatVertexAI(
        model_name=GEMINI_MODEL,
        temperature=GEMINI_TEMPERATURE,
        project=os.getenv("GOOGLE_CLOUD_PROJECT"),
        location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
    )
    
    # 1. 핵심 가치 추천 체인
    recommendation_chain = ChatPromptTemplate.from_messages([
        ("system", CORE_VALUE_RECOMMENDATION_SYSTEM_INSTRUCTION),
        ("human", CORE_VALUE_RECOMMENDATION_HUMAN_TEMPLATE)
    ]) | llm | StrOutputParser()

    current_tasks_json = json.dumps(current_tasks, ensure_ascii=False, indent=2)
    allowed_core_values_str = ", ".join(DEFAULT_CORE_VALUES) # DEFAULT_CORE_VALUES를 문자열로 변환

    recommended_values_str = recommendation_chain.invoke({
        "feedback_text": feedback_text,
        "current_tasks": current_tasks_json,
        "allowed_core_values": allowed_core_values_str # 프롬프트에 추가
    })
    
    llm_recommended_values = []
    if recommended_values_str:
        # LLM이 생성한 핵심 가치를 쉼표로 분리하고 공백 제거 (이제 LLM이 필터링된 값을 반환할 것으로 기대)
        llm_recommended_values = [value.strip() for value in recommended_values_str.split(",") if value.strip()]
    
    # 2. 핵심 가치 분류 체인
    if not llm_recommended_values:
        return {"positive": [], "negative": []}

    classification_chain = ChatPromptTemplate.from_messages([
        ("system", CORE_VALUE_CLASSIFICATION_SYSTEM_INSTRUCTION),
        ("human", CORE_VALUE_CLASSIFICATION_HUMAN_TEMPLATE)
    ]) | llm | JsonOutputParser() 

    core_values_list_str = ", ".join(llm_recommended_values)

    classified_result = classification_chain.invoke({
        "feedback_text": feedback_text,
        "core_values_list": core_values_list_str
    })

    # 결과가 올바른 JSON 형식인지 확인하고 기본값 설정
    positive_values = classified_result.get("positive", [])
    negative_values = classified_result.get("negative", [])

    return {"positive": positive_values, "negative": negative_values} 