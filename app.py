import streamlit as st
import os
import time
import pandas as pd
from dotenv import load_dotenv
from unittest.mock import patch

# 임포트 경로 설정 후 임포트
from src.config.config import GEMINI_MODEL
from src.models.feedback_scorer.feedback_scorer import ContextualGeminiFeedbackScorer
from src.utils.label_translation import translate_category, translate_item
# 테스트용 목업 데이터 함수 임포트
from tests.context_data_examples import get_mock_context

# .env 파일에서 환경 변수 로드
load_dotenv()

# Google Cloud 인증 정보 확인
if not os.getenv("GOOGLE_API_KEY"):
    st.error("GOOGLE_API_KEY 환경 변수가 설정되지 않았습니다. .env 파일을 확인해주세요.")
    st.stop()

st.set_page_config(
    page_title="컨텍스트 기반 피드백 스코어링 (Gemini)",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("컨텍스트 기반 피드백 스코어링 (Gemini)")
st.info(
    "수신자의 역할, 경험, 현재 업무 등 컨텍스트 정보를 반영하여 피드백을 평가합니다. "
    "테스트를 위해 `park_ji_hoon`을 ID로 입력해보세요."
)


# --- 사이드바 설정 ---
with st.sidebar:
    st.header("설정")
    model_name = st.selectbox(
        "Gemini 모델 선택",
        [GEMINI_MODEL],
        index=0,
        disabled=True,
    )
    # 컨텍스트 기반 분석을 위한 수신자 ID 입력 필드 추가
    recipient_id = st.text_input(
        "수신자 ID (Recipient ID)", 
        placeholder="예: park_ji_hoon",
        help="피드백을 받는 사람의 고유 ID를 입력하세요."
    )

# --- 메인 화면 ---
feedback_text = st.text_area("평가할 피드백 텍스트를 입력하세요:", height=300)

# 분석 버튼 (recipient_id와 feedback_text가 모두 있어야 활성화)
if st.button("피드백 분석하기", type="primary", disabled=not feedback_text or not recipient_id):
    processed_feedback = feedback_text.strip()
    
    # 입력 값 유효성 검사
    if not processed_feedback or len(processed_feedback) < 10:
        st.warning("최소 10자 이상의 피드백 텍스트를 입력해주세요.")
        st.stop()
    if not recipient_id.strip():
        st.warning("수신자 ID를 입력해주세요.")
        st.stop()

    st.subheader("피드백 분석 점수")
    total_score_container = st.empty()
    total_score_container.metric("총점", "계산 중...")

    # `_get_context_from_db` 메서드를 테스트용 함수로 교체하여 실행
    with patch(
        'src.models.feedback_scorer.feedback_scorer.ContextualGeminiFeedbackScorer._get_context_from_db', 
        new=get_mock_context
    ):
        with st.spinner("컨텍스트 정보를 포함하여 Gemini 모델이 피드백을 분석 중입니다..."):
            try:
                # Contextual 스코어러 초기화 및 분석 실행
                scorer = ContextualGeminiFeedbackScorer(model_name=model_name)
                response = scorer.score_feedback(
                    feedback=processed_feedback,
                    recipient_id=recipient_id.strip()
                )

                if response and response.categories:
                    result = response
                    final_score = result.final_score

                    st.success("결과 분석이 완료되었습니다.")

                    # 애니메이션 효과를 위한 점수 표시
                    if final_score > 0:
                        for i in range(final_score + 1):
                            total_score_container.metric(
                                "총점",
                                f"{i}/30",
                                help="총 30점 만점 중 현재 피드백의 점수입니다.",
                            )
                            time.sleep(0.05)
                    else:
                        total_score_container.metric(
                            "총점", "0/30", help="총 30점 만점 중 현재 피드백의 점수입니다."
                        )
                    
                    # 상세 분석 결과 출력
                    st.subheader("상세 분석 결과")
                    for category in result.categories:
                        category_name = translate_category(category.category)
                        with st.expander(f"{category_name} ({category.total_score}/5)"):
                            df_data = {
                                "평가 항목": [translate_item(item.item) for item in category.items],
                                "점수": [item.score for item in category.items],
                                "평가 이유": [item.reason for item in category.items],
                            }
                            st.dataframe(pd.DataFrame(df_data), use_container_width=True)
                else:
                    # 목업 데이터에 해당 ID가 없는 경우
                    if not get_mock_context(recipient_id.strip()):
                        st.error(f"ID '{recipient_id.strip()}'에 대한 컨텍스트 데이터를 찾을 수 없습니다. "
                                 f"'park_ji_hoon'으로 시도해보세요.")
                    else:
                        st.error("피드백 분석에 실패했습니다. 모델 응답을 확인해주세요.")

            except Exception as e:
                st.error(f"오류가 발생했습니다: {e}")
