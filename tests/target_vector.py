import sys
import os

# 프로젝트 루트 디렉토리를 Python 경로에 추가
# 이렇게 하면 'python tests/target_vector.py' 실행 시 'src' 모듈을 찾을 수 있습니다.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import json
from dotenv import load_dotenv
import numpy as np
from typing import List, Dict

# Langchain 및 프로젝트 모듈 임포트
from langchain_google_vertexai import VertexAIEmbeddings
from langchain_core.prompts import ChatPromptTemplate
# graph.py에서 실제 사용하는 llm 인스턴스를 직접 가져옵니다.
from src.feedback_generator.graph import llm
# prompts.py에서는 템플릿과 기본 다이얼 설정, 유저 프롬프트를 가져옵니다.
from src.prompts.feedback_generator_prompts import SYSTEM_INSTRUCTION_TEMPLATE, USER_PROMPT_TEMPLATE, DEFAULT_DIAL_SETTINGS
from src.utils.mock_db import MockDB

# --- 실험 설정: 관점 다이얼 ---

DIAL_SETTINGS_VARIATIONS = {
    "Supportive_Coach (Default)": DEFAULT_DIAL_SETTINGS,
    "Direct_Manager": {
        "perspective": "Write from the perspective of a direct manager focused on results.",
        "empathy_level": "Low. Focus on facts and objective performance, not feelings.",
        "formality": "High. Use formal, professional language.",
        "action_focus": "Very High. The feedback must contain clear, non-negotiable next steps and deadlines.",
        "tone_strength": "Neutral and objective. Avoid emotional language."
    },
    "Friendly_Peer": {
        "perspective": "Write from the perspective of a friendly and supportive peer.",
        "empathy_level": "Very High. Express strong personal support and understanding.",
        "formality": "Low. Use casual, approachable, and informal language.",
        "action_focus": "Medium. Suggest collaborative next steps or ideas, not directives.",
        "tone_strength": "Encouraging and positive. Use 'we' and 'us' frequently."
    }
}

# --- 실험 설정: 고정값 ---

IDEAL_FEEDBACK_TEXT = """
박지훈님, "AI 피드백 최적화 시스템" 프로젝트에서 프롬프트 템플릿 개선을 위한 기준 불일치 사례 분석을 통해 평가 일치도를 크게 향상시킨 점에 대해 깊은 감사를 드립니다.  특히,  Gemini와 Claude 모델의 프롬프트를 별도로 관리하는 아이디어는 매우 효율적이었고,  덕분에 현재 평가 일치도가 90%에서 93%로 상승하는 성과를 거둘 수 있었습니다.
이러한 탁월한 분석력과 실행력은 프로젝트 성공에 큰 기여를 했습니다.
지난 분기 피드백에서 말씀드렸던 추가 실험 제안 및 배포 확인 과정에 대한 부분을 조금 더 자세히 이야기 나눠보고 싶습니다.  
현재 태스크의 우선순위가 가장 높은 만큼,  팀원들이 명확한 방향을 이해하고 효율적으로 작업할 수 있도록  구체적인 가이드라인을 함께 만들어보는 건 어떨까요?  
예를 들어,  추가 실험의 경우,  어떤 변수를 어떻게 조정하여 어떤 결과를 예상하는지,  그리고 그 결과를 어떻게 평가할 것인지에 대한 세부 계획을  함께 논의하고 문서화하면  팀 전체의 이해도를 높일 수 있을 것 같습니다.  
또한,  Claude 모델의 온도 민감도 테스트는  평가 일치도를 95% 이상으로 높이는 데 중요한 역할을 할 것으로 예상됩니다.  
이 테스트를 위한 구체적인 계획과 일정을 함께 세워,  실험 결과를  프롬프트 개선에 효과적으로 반영할 수 있도록  지원하겠습니다.  
박지훈님의 리더십과 문제 해결 능력은 이미 팀 내에서 인정받고 있으며,  앞으로도 팀의 성장과 프로젝트 성공에 큰 기여를 할 것이라고 확신합니다.  함께 머리를 맞대고  더욱 효율적이고 성공적인 프로젝트 진행을 위해 노력해 나가도록 하겠습니다.
"""
EMBEDDING_MODEL_NAME = "text-embedding-004"
FIXED_CRITIQUE = "제공된 모든 컨텍스트(수신자 프로필, 현재 과업, 초기 피드백)를 종합적으로 고려하여, 가장 건설적이고 효과적인 최종 피드백으로 개선해주세요."

# --- 모델 초기화 ---
# 임베딩 모델은 테스트에서만 사용하므로 여기서 초기화합니다.
embedding_model = VertexAIEmbeddings(model_name=EMBEDDING_MODEL_NAME)

# --- 핵심 기능 함수 ---

def generate_feedback_with_dial_settings(system_instruction: str, context: dict) -> str:
    """주어진 시스템 지시사항을 사용하여 피드백을 생성합니다."""
    try:
        # graph.py의 llm을 사용하여 동적으로 프롬프트 체인을 구성합니다.
        prompt_chain = ChatPromptTemplate.from_messages([
            ("system", system_instruction),
            ("human", USER_PROMPT_TEMPLATE)
        ]) | llm

        db_conn = context['db_conn']
        recipient_id = context['recipient_id']
        context_data = db_conn.get_user_context(recipient_id)
        
        response = prompt_chain.invoke({
            "initial_feedback": context["initial_feedback"],
            "critique": FIXED_CRITIQUE,
            "recipient_profile": json.dumps(context_data.get("recipient_profile", {}), ensure_ascii=False),
            "current_tasks": json.dumps(context_data.get("current_tasks", []), ensure_ascii=False),
        })
        
        return str(response.content)
    except Exception as e:
        print(f"피드백 생성 중 오류 발생: {e}")
        return ""

def get_embedding(text: str) -> List[float]:
    """주어진 텍스트의 임베딩 벡터를 반환합니다."""
    try:
        return embedding_model.embed_query(text)
    except Exception as e:
        print(f"임베딩 생성 중 오류 발생: {e}")
        return []

def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """두 벡터 간의 코사인 유사도를 계산합니다."""
    vec1 = np.array(v1)
    vec2 = np.array(v2)
    return np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))

def get_fixed_context() -> dict:
    """실험에 사용할 고정된 컨텍스트 데이터를 반환합니다."""
    return {
        "recipient_id": "kim_min_seo",
        "initial_feedback": "이번 분기 KPI 달성률이 조금 아쉽네요. 다음 분기에는 더 노력해주세요.",
        "db_conn": MockDB()
    }

# --- 메인 실행 로직 ---

def main():
    """실험을 실행하고 결과를 출력하는 메인 함수입니다."""
    load_dotenv()
    print("실험을 시작합니다: 관점 다이얼 기반 최적 시스템 프롬프트 찾기\n")

    fixed_context = get_fixed_context()

    print("1. 목표 관점 벡터를 생성합니다...")
    target_vector = get_embedding(IDEAL_FEEDBACK_TEXT)
    if not target_vector:
        print("오류: 목표 벡터를 생성할 수 없습니다. 실험을 중단합니다.")
        return
    print("   ...목표 벡터 생성 완료.\n")

    print("2. 다양한 관점 다이얼을 사용하여 피드백을 생성하고 유사도를 측정합니다...")
    results = []
    for name, settings in DIAL_SETTINGS_VARIATIONS.items():
        print(f"  - 실험 중인 관점 다이얼: \"{name}\"")
        
        system_instruction = SYSTEM_INSTRUCTION_TEMPLATE.format(**settings)
        
        generated_feedback = generate_feedback_with_dial_settings(system_instruction, fixed_context)
        if not generated_feedback:
            print("     ...피드백 생성 실패. 다음으로 넘어갑니다.")
            continue
            
        feedback_vector = get_embedding(generated_feedback)
        if not feedback_vector:
            print("     ...임베딩 생성 실패. 다음으로 넘어갑니다.")
            continue
            
        similarity = cosine_similarity(target_vector, feedback_vector)
        results.append((name, similarity, generated_feedback))

    print("   ...모든 관점 다이얼에 대한 실험 완료.\n")

    print("3. 목표 관점과 가장 유사한 피드백을 생성한 관점 다이얼 Top 3:\n")
    results.sort(key=lambda x: x[1], reverse=True)

    for i, (name, sim, feedback) in enumerate(results[:3], 1):
        print(f"--- 🏆 순위 {i} ---")
        print(f"🔵 유사도: {sim:.4f}")
        print(f"📝 사용된 관점 다이얼: \"{name}\"")
        print(f"💬 생성된 피드백:\n{feedback.strip()}")
        print("-" * (13 + len(str(i))))

if __name__ == "__main__":
    main()
