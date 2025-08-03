import sys
import os

# 프로젝트 루트 디렉토리를 Python 경로에 추가
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import json
import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from typing import List, Dict, Tuple
from dotenv import load_dotenv
from sklearn.decomposition import PCA

# Langchain 및 프로젝트 모듈 임포트
from langchain_google_vertexai import VertexAIEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from src.feedback_generator.graph import llm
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

# --- 실험 설정: 탐색 공간 (Greedy Search) ---
DIAL_SEARCH_SPACE = {
    "perspective": [
        "Write from the perspective of a direct manager focused on results.",
        "Write from the perspective of a friendly and supportive peer.",
        "Write from the perspective of an experienced mentor guiding a junior member.",
        "Write from the perspective of a neutral HR representative.",
    ],
    "empathy_level": [
        "None. Focus solely on facts and data.",
        "Low. Focus on facts and objective performance, not feelings.",
        "Medium. Acknowledge feelings but prioritize performance and facts.",
        "High. Show significant empathy and understanding of the recipient's feelings.",
        "Very High. Express strong personal support and understanding.",
    ],
    "formality": [
        "Low. Use casual, approachable, and informal language.",
        "Medium. Use professional yet friendly language.",
        "High. Use formal, professional language.",
    ],
    "action_focus": [
        "Low. Focus on reflection and understanding, not next steps.",
        "Medium. Suggest collaborative next steps or ideas, not directives.",
        "High. Provide clear, actionable next steps.",
        "Very High. The feedback must contain clear, non-negotiable next steps and deadlines.",
    ],
    "tone_strength": [
        "Neutral and objective. Avoid emotional language.",
        "Slightly encouraging and positive.",
        "Encouraging and positive. Use 'we' and 'us' frequently.",
        "Very encouraging and motivational.",
    ]
}


# --- 실험 설정: 고정값 (Anchor & Context) ---
IDEAL_FEEDBACK_TEXT = """
박지훈님, "AI 피드백 최적화 시스템" 프로젝트에서 프롬프트 템플릿 개선을 위한 기준 불일치 사례 분석을 통해 평가 일치도를 크게 향상시킨 점에 대해 깊은 감사를 드립니다. 특히, Gemini와 Claude 모델의 프롬프트를 별도로 관리하는 아이디어는 매우 효율적이었고, 덕분에 현재 평가 일치도가 90%에서 93%로 상승하는 성과를 거둘 수 있었습니다.
이러한 탁월한 분석력과 실행력은 프로젝트 성공에 큰 기여를 했습니다. 지난 분기 피드백에서 말씀드렸던 추가 실험 제안 및 배포 확인 과정에 대한 부분을 조금 더 자세히 이야기 나눠보고 싶습니다.
현재 태스크의 우선순위가 가장 높은 만큼, 팀원들이 명확한 방향을 이해하고 효율적으로 작업할 수 있도록 구체적인 가이드라인을 함께 만들어보는 건 어떨까요?
예를 들어, 추가 실험의 경우, 어떤 변수를 어떻게 조정하여 어떤 결과를 예상하는지, 그리고 그 결과를 어떻게 평가할 것인지에 대한 세부 계획을 함께 논의하고 문서화하면 팀 전체의 이해도를 높일 수 있을 것 같습니다.
또한, Claude 모델의 온도 민감도 테스트는 평가 일치도를 95% 이상으로 높이는 데 중요한 역할을 할 것으로 예상됩니다.
이 테스트를 위한 구체적인 계획과 일정을 함께 세워, 실험 결과를 프롬프트 개선에 효과적으로 반영할 수 있도록 지원하겠습니다.
박지훈님의 리더십과 문제 해결 능력은 이미 팀 내에서 인정받고 있으며, 앞으로도 팀의 성장과 프로젝트 성공에 큰 기여를 할 것이라고 확신합니다. 함께 머리를 맞대고 더욱 효율적이고 성공적인 프로젝트 진행을 위해 노력해 나가도록 하겠습니다.
"""
EMBEDDING_MODEL_NAME = "text-embedding-004"


class PerspectiveEvaluator:
    """
    대조 학습 원리와 체계적 프롬프트 엔지니어링을 적용하여
    관점 공간을 평가, 최적화, 시각화하는 클래스.
    """
    """대조 학습 원리를 적용하여 관점 공간을 평가하고 시각화하는 클래스."""

    def __init__(self, embedding_model, llm_instance):
        self.embedding_model = embedding_model
        self.llm = llm_instance
        self.all_embeddings = []
        self.all_labels = []
        self.pca_model = None
        self.anchor_2d = None

    def _generate_feedback(self, system_instruction: str, context: dict) -> str:
        """주어진 시스템 지시사항으로 피드백을 생성합니다."""
        try:
            prompt_chain = ChatPromptTemplate.from_messages([
                ("system", system_instruction),
                ("human", USER_PROMPT_TEMPLATE)
            ]) | self.llm

            db_conn = context['db_conn']
            recipient_id = context['recipient_id']
            context_data = db_conn.get_user_context(recipient_id)
            
            response = prompt_chain.invoke({
                "initial_feedback": context["initial_feedback"],

                "recipient_profile": json.dumps(context_data.get("recipient_profile", {}), ensure_ascii=False),
                "current_tasks": json.dumps(context_data.get("current_tasks", []), ensure_ascii=False),
            })
            return str(response.content)
        except Exception as e:
            print(f"  [Error] 피드백 생성 중 오류: {e}")
            return ""

    def _get_embedding(self, text: str, label: str, store: bool = True) -> List[float]:
        """텍스트 임베딩을 생성하고 시각화를 위해 저장 여부를 결정합니다."""
        try:
            embedding = self.embedding_model.embed_query(text)
            if store:
                self.all_embeddings.append(embedding)
                self.all_labels.append(label)
            return embedding
        except Exception as e:
            print(f"  [Error] 임베딩 생성 중 오류: {e}")
            return []

    def _euclidean_distance(self, p1: np.ndarray, p2: np.ndarray) -> float:
        """2D 공간에서 유클리드 거리를 계산합니다."""
        return np.linalg.norm(p1 - p2)

    def prepare_perspective_space(self, anchor_text: str, variations: Dict, context: Dict) -> bool:
        """
        초기 관점들을 기반으로 PCA 공간(좌표계)을 설정합니다.
        1. 초기 관점들의 피드백과 임베딩을 생성합니다.
        2. 생성된 임베딩들로 PCA 모델을 학습(fit)시킵니다.
        3. Anchor 텍스트를 학습된 PCA 공간의 2D 좌표로 변환합니다.
        """
        print("1. Perspective Space(좌표계)를 설정합니다...")
        
        # Anchor 임베딩 생성 (저장은 하되, PCA 학습에는 미포함)
        anchor_vector = self._get_embedding(anchor_text, "Anchor (Ideal)")
        if not anchor_vector:
            print("[Error] Anchor 벡터 생성 실패. 실험을 중단합니다.")
            return False

        # 초기 관점(variations)들의 임베딩 생성
        initial_embeddings = []
        for name, settings in variations.items():
            print(f"  - 기준 관점 생성 중: \"{name}\"")
            system_instruction = SYSTEM_INSTRUCTION_TEMPLATE.format(**settings)
            generated_feedback = self._generate_feedback(system_instruction, context)
            if generated_feedback:
                # 임베딩 생성 및 저장
                feedback_vector = self._get_embedding(generated_feedback, name)
                if feedback_vector:
                    initial_embeddings.append(feedback_vector)

        if len(initial_embeddings) < 2:
            print("[Error] PCA 공간을 생성하기 위한 기준 관점이 부족합니다.")
            return False

        # PCA 모델 학습
        print("   ...생성된 기준 관점들로 PCA 모델을 학습합니다.")
        self.pca_model = PCA(n_components=2)
        self.pca_model.fit(np.array(initial_embeddings))

        # Anchor 벡터를 2D로 변환
        self.anchor_2d = self.pca_model.transform(np.array([anchor_vector]))[0]
        print("   ...좌표계 설정 완료.\n")
        return True

    def find_optimal_settings_by_distance(self, search_space: Dict, context: Dict) -> Tuple[Dict, float]:
        """
        Greedy coordinate descent와 유클리드 거리를 사용하여 최적의 다이얼 설정을 찾습니다.
        손실 함수: 2D PCA 공간에서의 유클리드 거리 (L2 Norm)
        """
        print("--- 최적 다이얼 설정 탐색 시작 (Greedy Search by Euclidean Distance) ---\n")
        
        if self.pca_model is None or self.anchor_2d is None:
            print("[Error] PCA 공간이 먼저 설정되어야 합니다. `prepare_perspective_space`를 호출하세요.")
            return {}, float('inf')

        best_settings = DEFAULT_DIAL_SETTINGS.copy()
        
        # 초기 설정의 거리 계산
        initial_instruction = SYSTEM_INSTRUCTION_TEMPLATE.format(**best_settings)
        initial_feedback = self._generate_feedback(initial_instruction, context)
        if not initial_feedback:
            print("[Error] 초기 설정의 피드백 생성 실패. 최적화를 중단합니다.")
            return {}, float('inf')
        
        initial_vector = self.embedding_model.embed_query(initial_feedback)
        initial_2d = self.pca_model.transform(np.array([initial_vector]))[0]
        min_distance = self._euclidean_distance(self.anchor_2d, initial_2d)

        # 최적화 과정에서 생성된 피드백은 시각화를 위해 마지막 하나만 저장
        self._get_embedding(initial_feedback, "Optimal_GCD", store=True)
        
        print(f"시작 설정 (Default): 거리 = {min_distance:.4f}")
        print("각 다이얼 축에 대해 순차적으로 최적화를 진행합니다...")

        for param, values in search_space.items():
            print(f"  - 최적화 중인 다이얼: '{param}'")
            current_best_value = best_settings[param]
            
            for value in values:
                temp_settings = best_settings.copy()
                temp_settings[param] = value
                
                system_instruction = SYSTEM_INSTRUCTION_TEMPLATE.format(**temp_settings)
                generated_feedback = self._generate_feedback(system_instruction, context)
                if not generated_feedback: continue

                feedback_vector = self.embedding_model.embed_query(generated_feedback)
                feedback_2d = self.pca_model.transform(np.array([feedback_vector]))[0]
                distance = self._euclidean_distance(self.anchor_2d, feedback_2d)

                if distance < min_distance:
                    print(f"    -> 값 변경: '{current_best_value}' -> '{value}' (거리: {min_distance:.4f} -> {distance:.4f})")
                    min_distance = distance
                    current_best_value = value
                    # 최적의 피드백 임베딩을 시각화를 위해 교체
                    self.all_embeddings[-1] = feedback_vector
            
            if best_settings[param] != current_best_value:
                 best_settings[param] = current_best_value
            else:
                print(f"    -> 값 유지: '{current_best_value}' (현재 최소 거리: {min_distance:.4f})")

        print("\n--- 최적 다이얼 설정 탐색 완료 ---")
        return best_settings, min_distance

    def visualize_perspective_space(self, save_path: str = "perspective_space.png"):
        """PCA를 사용하여 관점 공간을 2D로 시각화하고 저장합니다."""
        if len(self.all_embeddings) < 2:
            print("\n[Info] 시각화를 위한 임베딩 벡터가 충분하지 않습니다.")
            return

        print(f"\n4. PCA를 사용하여 관점 공간을 시각화합니다...")
        if self.pca_model is None:
            print("[Error] PCA 모델이 학습되지 않았습니다.")
            return
            
        embeddings_2d = self.pca_model.transform(np.array(self.all_embeddings))

        df = pd.DataFrame(embeddings_2d, columns=["PC1", "PC2"])
        df['label'] = self.all_labels

        # --- PCA 축 의미 분석 로직 ---
        # PCA 학습에 사용된 기준점들만 필터링
        reference_labels = [l for l in self.all_labels if l not in ['Anchor (Ideal)', 'Optimal_GCD']]
        reference_df = df[df['label'].isin(reference_labels)]

        # 각 축(PC1, PC2)의 최소, 최대 지점에 해당하는 라벨 찾기
        pc1_min_label = reference_df.loc[reference_df['PC1'].idxmin()]['label']
        pc1_max_label = reference_df.loc[reference_df['PC1'].idxmax()]['label']
        pc2_min_label = reference_df.loc[reference_df['PC2'].idxmin()]['label']
        pc2_max_label = reference_df.loc[reference_df['PC2'].idxmax()]['label']

        # 동적 축 라벨 생성
        xlabel = f"PC1: {pc1_min_label} <---> {pc1_max_label}"
        ylabel = f"PC2: {pc2_min_label} <---> {pc2_max_label}"
        print(f"   - X축 의미: {xlabel}")
        print(f"   - Y축 의미: {ylabel}")
        # --------------------------

        plt.figure(figsize=(16, 12))
        sns.scatterplot(data=df, x='PC1', y='PC2', hue='label', style='label', s=200, edgecolor='w', alpha=0.9)

        plt.scatter(self.anchor_2d[0], self.anchor_2d[1], marker='*', s=600, c='gold', edgecolor='black', zorder=5, label='Anchor (Ideal)')

        for i, row in df.iterrows():
            plt.text(row['PC1']+0.01, row['PC2'], row['label'], fontsize=10, weight='bold')

        plt.title('Perspective Space Optimization (PCA + Euclidean Distance)', fontsize=20, weight='bold', pad=20)
        plt.xlabel(xlabel, fontsize=14, weight='bold')
        plt.ylabel(ylabel, fontsize=14, weight='bold')
        plt.legend(title='Perspective Dial', bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=12)
        plt.grid(True, linestyle='--', alpha=0.6)
        plt.tight_layout(rect=[0, 0, 0.85, 1]) # 범례 공간 확보
        
        plt.savefig(save_path)
        print(f"   ...시각화 완료. 결과가 '{save_path}'에 저장되었습니다.")

def get_fixed_context() -> dict:
    """실험에 사용할 고정된 컨텍스트 데이터를 반환합니다."""
    return {
        "recipient_id": "kim_min_seo",
        "initial_feedback": "이번 분기 KPI 달성률이 조금 아쉽네요. 다음 분기에는 더 노력해주세요.",
        "db_conn": MockDB()
    }

def main():
    """실험을 실행하고 결과를 출력하는 메인 함수입니다.""" 
    load_dotenv()
    print("--- 관점 공간 최적화 실험 시작 (Loss: Euclidean Distance in PCA Space) ---\n")

    # 모델 초기화
    embedding_model = VertexAIEmbeddings(model_name=EMBEDDING_MODEL_NAME)
    evaluator = PerspectiveEvaluator(embedding_model=embedding_model, llm_instance=llm)
    context = get_fixed_context()

    # 1. 초기 관점들로 Perspective Space(좌표계) 설정
    is_space_ready = evaluator.prepare_perspective_space(
        anchor_text=IDEAL_FEEDBACK_TEXT,
        variations=DIAL_SETTINGS_VARIATIONS,
        context=context
    )

    if not is_space_ready:
        print("\n--- 실험 비정상 종료 ---")
        return

    # 2. Greedy Search로 최적의 설정 찾기
    optimal_settings, min_distance = evaluator.find_optimal_settings_by_distance(
        search_space=DIAL_SEARCH_SPACE,
        context=context
    )

    print("\n--- 최종 최적화 결과 ---")
    print(f"🏆 최소 거리 (L2 Norm): {min_distance:.4f}")
    print("⚙️  최적 다이얼 설정:")
    print(json.dumps(optimal_settings, indent=2, ensure_ascii=False))
    print("------------------------\n")

    # 3. 결과 시각화 (기준 관점 + 최적 관점)
    evaluator.visualize_perspective_space(save_path="perspective_space_euclidean.png")

    print("\n--- 실험 종료 ---")

if __name__ == "__main__":
    main()
