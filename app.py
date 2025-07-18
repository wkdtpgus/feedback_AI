import streamlit as st
import os
import time
import pandas as pd
from dotenv import load_dotenv
from unittest.mock import patch

# 임포트 경로 설정 후 임포트
from src.config.config import GEMINI_MODEL
from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer
from src.utils.label_translation import translate_category, translate_item
from src.utils.mock_db import MockDB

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

    try:
        with st.spinner("피드백을 LangGraph 워크플로우로 분석 중입니다..."):
            # FeedbackOptimizer 초기화 (debug_mode는 선택사항)
            optimizer = FeedbackOptimizer(debug_mode=False)
            
            # LangGraph 워크플로우를 직접 호출하기 위한 초기 상태 준비
            initial_state = {
                "original": processed_feedback,
                "feedback": processed_feedback,
                "iteration": 0,
                "status": "initialized"
            }
            
            # 스코어링 워크플로우 직접 실행
            response = optimizer.scoring_graph.invoke(initial_state)

            if response and response.get("status") == "completed":
                # 새로운 워크플로우 결과 형식 처리
                scores_obj = response.get("scores")  # FeedbackEvaluation 객체
                final_score = response.get("final_score", 0)
                summary = response.get("summary", "")

                st.success("LangGraph 워크플로우 분석이 완료되었습니다.")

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

                # 서머리 표시 (있는 경우)
                if summary and summary.strip():
                    st.subheader("🔍 개선 포인트")
                    st.info("피드백을 더 효과적으로 만들기 위한 주요 개선사항입니다:")
                    
                    # 서머리 파싱 및 표시
                    summary_lines = summary.strip().split('\n')
                    improvement_points = []
                    
                    for line in summary_lines:
                        line = line.strip()
                        if line and (line.startswith(tuple(f"{i}. " for i in range(1, 11))) or line.startswith("- ")):
                            # 번호 제거 후 내용만 추출
                            if '. ' in line:
                                content = line.split('. ', 1)[1] if len(line.split('. ', 1)) > 1 else line
                            elif line.startswith("- "):
                                content = line[2:]
                            else:
                                content = line
                            improvement_points.append(content)
                    
                    # 개선 포인트들을 보기 좋게 표시
                    for i, point in enumerate(improvement_points, 1):
                        st.markdown(f"**{i}.** {point}")

                # 상세 분석 결과 출력
                st.subheader("상세 분석 결과")
                
                if scores_obj and hasattr(scores_obj, 'categories'):
                    for category in scores_obj.categories:
                        category_name = translate_category(category.category)
                        category_scores = category.scores
                        category_total_score = sum(category_scores)
                        
                        with st.expander(f"{category_name} ({category_total_score}/5)"):
                            df_data = {
                                "평가 항목": [f"항목 {i + 1}" for i in range(len(category_scores))],
                                "점수": category_scores,
                            }
                            st.dataframe(pd.DataFrame(df_data), use_container_width=True, hide_index=True)
                else:
                    st.warning("카테고리별 상세 점수 정보를 찾을 수 없습니다.")
            else:
                # 목업 데이터에 해당 ID가 없는 경우
                mock_db_check = MockDB()
                if not mock_db_check.get_user_context(recipient_id.strip()):
                    st.error(f"ID '{recipient_id.strip()}'에 대한 컨텍스트 데이터를 찾을 수 없습니다. "
                             f"'park_ji_hoon'으로 시도해보세요.")
                else:
                    st.error("피드백 분석에 실패했습니다. 모델 응답을 확인해주세요.")

    except Exception as e:
        st.error(f"오류가 발생했습니다: {e}")
