import streamlit as st
import os
import time
import pandas as pd
from dotenv import load_dotenv

# 임포트 경로 설정 후 임포트
from src.config.config import GEMINI_MODEL, MAX_TOKENS
from src.models.feedback_scorer.feedback_scorer import GeminiFeedbackScorer
from src.utils.label_translation import translate_category, translate_item

# API KEY 정보로드
load_dotenv()

# API Key 확인
if (
    os.getenv("GOOGLE_APPLICATION_CREDENTIALS") is None
    or os.getenv("GOOGLE_CLOUD_PROJECT") is None
):
    st.error(
        "GOOGLE_APPLICATION_CREDENTIALS 또는 GOOGLE_CLOUD_PROJECT 환경 변수가 설정되지 않았습니다."
    )
    st.stop()

st.set_page_config(
    page_title="피드백 스코어링 (Gemini)",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("피드백 스코어링 (Gemini)")

# 사이드바 생성
with st.sidebar:
    st.header("설정")
    model_name = st.selectbox(
        "Gemini 모델 선택",
        [GEMINI_MODEL],  # config에서 가져온 기본 모델
        index=0,
        disabled=True,  # 현재는 단일 모델만 지원
    )

# 피드백 텍스트 입력 받기
feedback_text = st.text_area("피드백 텍스트를 입력하세요:", height=300)

# 분석 버튼
if st.button("피드백 분석하기", type="primary", disabled=not feedback_text):
    processed_feedback = feedback_text.strip()
    if not processed_feedback:
        st.error(
            "피드백 텍스트가 제공되지 않았습니다. 평가할 피드백 내용을 입력해 주세요."
        )
        st.stop()
    elif len(processed_feedback) < 10:
        st.error("피드백 텍스트가 너무 짧습니다. 최소 10자 이상 입력해 주세요.")
        st.stop()

    st.subheader("피드백 분석 점수")
    total_score_container = st.empty()
    total_score_container.metric(
        "총점", "0/30", help="총 30점 만점 중 현재 피드백의 점수입니다."
    )

    with st.spinner("Gemini 모델이 피드백을 분석 중입니다..."):
        try:
            # Gemini 스코어러 초기화 및 분석 실행
            scorer = GeminiFeedbackScorer(model_name=model_name, max_tokens=MAX_TOKENS)
            response = scorer.score_feedback(feedback_text)
            is_success = response is not None and response.categories

            if is_success:
                result = response
                st.session_state.current_result = result
                final_score = result.final_score

                if hasattr(response, "file_path") and response.file_path:
                    st.success(f"결과가 저장되었습니다: {response.file_path}")
                else:
                    st.success("결과 분석이 완료되었습니다.")

                # 애니메이션 효과를 위한 점수 표시
                if final_score > 0:
                    for i in range(final_score + 1):
                        total_score_container.metric(
                            "총점",
                            f"{i}/30",
                            help="총 30점 만점 중 현재 피드백의 점수입니다.",
                        )
                        time.sleep(0.05)  # 딜레이 단축
                else:
                    total_score_container.metric(
                        "총점", "0/30", help="총 30점 만점 중 현재 피드백의 점수입니다."
                    )

                # 각 카테고리별 상세 분석 결과
                st.subheader("상세 분석 결과")
                st.info(f"총 {len(result.categories)}개 카테고리 분석 결과")

                for category in result.categories:
                    category_name = translate_category(category.category)
                    with st.expander(f"{category_name} ({category.total_score}/5)"):
                        items = []
                        item_scores = []
                        reasons = []

                        for item in category.items:
                            item_name = translate_item(item.item)
                            items.append(item_name)
                            item_scores.append(
                                item.score if hasattr(item, "score") else 0
                            )
                            reasons.append(
                                item.reason if hasattr(item, "reason") else "-"
                            )

                        if items:
                            item_df = pd.DataFrame(
                                {
                                    "평가 항목": items,
                                    "점수": item_scores,
                                    "평가 이유": reasons,
                                }
                            )
                            st.dataframe(item_df, use_container_width=True)
            else:
                error_message = "피드백 분석 실패: 알 수 없는 오류가 발생했습니다."
                if response and hasattr(response, "error") and response.error:
                    error_message = f"피드백 분석 실패: {response.error}"
                st.error(error_message)

        except Exception as e:
            st.error(f"오류 발생: {str(e)}")
