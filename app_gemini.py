import streamlit as st
import os
import time
import json
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
from typing import Dict, Any, Optional

# 임포트 경로 설정 후 임포트
from src.config.config import GEMINI_MODEL, MAX_TOKENS
from src.models.scoring_engine.gemini.gemini_scorer import GeminiFeedbackScorer
from src.utils.translation_utils import translate_category, translate_item
from src.utils.feedback_collector import GitHubFeedbackCollector

# API KEY 정보로드
load_dotenv()

# API Key 확인 (Gemini API Key만 확인)
api_keys_missing = []
if os.getenv("GOOGLE_APPLICATION_CREDENTIALS") is None or os.getenv("GOOGLE_CLOUD_PROJECT") is None:
    api_keys_missing.append("GOOGLE_APPLICATION_CREDENTIALS 또는 GOOGLE_CLOUD_PROJECT")

if api_keys_missing:
    st.error(f"다음 환경 변수가 설정되지 않았습니다: {', '.join(api_keys_missing)}")
    st.stop()

st.set_page_config(
    page_title="피드백 스코어링",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 세션 상태 초기화
if 'analysis_history' not in st.session_state:
    st.session_state.analysis_history = []
if 'current_result' not in st.session_state:
    st.session_state.current_result = None
if 'current_feedback' not in st.session_state:
    st.session_state.current_feedback = None

st.title("피드백 스코어링")

# 사이드바 생성
with st.sidebar:
    # 설정 탭
    st.header("설정")
    
    # Gemini 모델만 표시
    st.info("현재 모델: Gemini")
    model_name = st.selectbox(
        "Gemini 모델 선택",
        [
            GEMINI_MODEL,  # config에서 가져온 기본 모델
        ],
        index=0,
    )
    
    st.markdown("---")
    
    # 분석 히스토리 섹션
    st.header("분석 히스토리")
    
    if st.session_state.analysis_history:
        st.info(f"총 {len(st.session_state.analysis_history)}개의 분석 결과")
        
        # 히스토리 클리어 버튼
        if st.button("히스토리 초기화", type="secondary"):
            st.session_state.analysis_history = []
            st.session_state.current_result = None
            st.session_state.current_feedback = None
            st.rerun()
        
        # 최근 분석 결과 표시 (최대 5개)
        recent_history = st.session_state.analysis_history[-5:]
        for i, history_item in enumerate(reversed(recent_history)):
            timestamp = history_item['timestamp']
            feedback_preview = history_item['feedback'][:30] + "..." if len(history_item['feedback']) > 30 else history_item['feedback']
            score = history_item['score']
            
            if st.button(
                f"📄 {timestamp}\n점수: {score}/30\n{feedback_preview}", 
                key=f"history_{len(recent_history)-1-i}",
                help="클릭하면 해당 분석 결과를 다시 볼 수 있습니다"
            ):
                st.session_state.current_result = history_item['result']
                st.session_state.current_feedback = history_item['feedback']
                st.rerun()
    else:
        st.write("아직 분석 결과가 없습니다.")

# 피드백 텍스트 입력 받기
feedback_text = st.text_area("피드백 텍스트를 입력하세요:", height=300)

# 분석 버튼
if st.button("피드백 분석하기", type="primary", disabled=not feedback_text):
    # 피드백 텍스트 검증
    processed_feedback = feedback_text.strip()
    if not processed_feedback:
        st.error(
            "피드백 텍스트가 제공되지 않았습니다. 평가할 피드백 내용을 입력해 주세요."
        )
        st.stop()
    elif len(processed_feedback) < 10:
        st.error("피드백 텍스트가 너무 짧습니다. 최소 10자 이상 입력해 주세요.")
        st.stop()
    
    # 총점 표시를 위한 컨테이너 미리 생성
    st.subheader("피드백 분석 점수")
    total_score_container = st.empty()

    # 초기 총점 0점 표시
    total_score_container.metric(
        "총점", "0/30", help="총 30점 만점 중 현재 피드백의 점수입니다."
    )

    with st.spinner("피드백을 분석 중입니다..."):
        try:
            # Gemini 스코어러 초기화 및 분석 실행
            scorer = GeminiFeedbackScorer(model_name=model_name, max_tokens=MAX_TOKENS)
            response = scorer.score_feedback(feedback_text)
            
            # Gemini 스코어러는 FeedbackEvaluation 객체를 반환
            is_success = response is not None and hasattr(response, "final_score")

            if is_success:
                # Gemini 스코어 결과 처리
                result = response

                # 결과가 없는 경우 처리
                if not result.categories:
                    is_success = False
                    st.error("분석 결과에 카테고리 정보가 없습니다.")
                else:
                    # 현재 결과를 세션 상태에 저장
                    st.session_state.current_result = result
                    st.session_state.current_feedback = processed_feedback

                    # 히스토리에 추가
                    history_item = {
                        'timestamp': datetime.now().strftime("%m/%d %H:%M"),
                        'feedback': processed_feedback,
                        'score': result.final_score,
                        'result': result
                    }
                    st.session_state.analysis_history.append(history_item)

                    # 총점 계산
                    final_score = result.final_score

                    # 파일 경로 표시
                    if hasattr(response, "file_path") and response.file_path:
                        st.success(f"결과가 저장되었습니다: {response.file_path}")
                    else:
                        st.success(f"결과가 저장되었습니다")

                    # 애니메이션 효과를 위한 점수 표시
                    if final_score > 0:
                        # 점수를 0부터 시작해서 최종 점수까지 1점씩 올리는 애니메이션 효과
                        for i in range(final_score + 1):
                            # 현재 점수 표시
                            total_score_container.metric(
                                "총점",
                                f"{i}/30",
                                help="총 30점 만점 중 현재 피드백의 점수입니다.",
                            )

                            # 약간의 딜레이 추가 (너무 빠르지 않게)
                            time.sleep(0.15)
                    else:
                        # 점수가 0이거나 계산되지 않은 경우
                        total_score_container.metric(
                            "총점", "0/30", help="총 30점 만점 중 현재 피드백의 점수입니다."
                        )

            else:
                if response and hasattr(response, "error") and response.error:
                    st.error(f"피드백 분석 실패: {response.error}")
                elif response is None:
                    st.error("🚨 피드백 분석 실패: Gemini 모델에서 오류가 발생했습니다.")
                    st.error("💡 가능한 원인:")
                    st.error("- API 할당량 초과")
                    st.error("- 네트워크 연결 문제")
                    st.error("- 모델 서비스 일시 중단")
                    st.error("- 입력 텍스트가 너무 길거나 부적절한 내용 포함")
                    st.info("잠시 후 다시 시도해보세요. 문제가 지속되면 관리자에게 문의하세요.")
                elif not hasattr(response, "final_score"):
                    st.error("피드백 분석 실패: 점수 정보가 없습니다.")
                else:
                    st.error(f"피드백 분석 실패: 예상치 못한 응답 형식입니다. (타입: {type(response)})")
        except Exception as e:
            st.error(f"오류 발생: {str(e)}")

# 현재 분석 결과 또는 선택된 히스토리 결과 표시
if st.session_state.current_result:
    result = st.session_state.current_result
    
    # 선택된 피드백 원문 표시 (히스토리에서 선택했거나 새로 분석한 경우)
    if st.session_state.current_feedback:
        st.subheader("피드백 원문")
        st.info(st.session_state.current_feedback)
        st.markdown("---")
    
    # 각 카테고리별 상세 분석 결과
    st.subheader("상세 분석 결과")

    # Gemini 결과 표시
    if hasattr(result, "categories") and result.categories:
        # 카테고리 수 확인
        st.info(f"총 {len(result.categories)}개 카테고리 분석 결과")

        for category in result.categories:
            # 카테고리 이름 한글로 번역하여 표시
            category_name = translate_category(category.category)

            with st.expander(f"{category_name} ({category.total_score}/5)"):
                # 항목별 점수를 표로 표시
                items = []
                item_scores = []
                reasons = []

                for item in category.items:
                    if not hasattr(item, "item"):
                        st.warning("항목 이름 정보가 없습니다.")
                        continue
                    # 전역 항목 번역 사전 사용
                    item_name = translate_item(item.item)
                    items.append(item_name)
                    # 점수가 없으면 0으로 처리
                    item_scores.append(
                        item.score if hasattr(item, "score") else 0
                    )
                    # 이유가 없으면 "-"로 표시
                    reasons.append(
                        item.reason if hasattr(item, "reason") else "-"
                    )

                if items:  # 항목이 있을 경우에만 표 생성
                    item_df = pd.DataFrame(
                        {
                            "평가 항목": items,
                            "점수": item_scores,
                            "평가 이유": reasons,
                        }
                    )
                    # 데이터프레임을 화면에 표시
                    st.dataframe(item_df, use_container_width=True)

# 사용자 피드백 수집 섹션
st.markdown("---")
st.subheader("의견을 남겨주세요!")

# 피드백 수집기 초기화
feedback_collector = GitHubFeedbackCollector()

# 피드백 섹션 UI
col1, col2 = st.columns([2, 1])

with col1:
        
        # 피드백 내용 입력
        user_feedback = st.text_area(
            "피드백 내용",
            placeholder="예: 특정 카테고리에서 스코어링이 근거가 이상해요 등",
            height=100
        )
        
        # 현재 분석 결과 포함 여부
        include_analysis = st.checkbox(
            "현재 분석 결과 포함",
            value=False,
            help="체크하면 현재 분석 결과가 피드백과 함께 전송됩니다"
        )
        
        # 피드백 제출 버튼
        if st.button("피드백 제출하기", type="secondary", disabled=not user_feedback.strip()):
            if user_feedback.strip():
                # 분석 결과 포함 여부 결정
                analysis_data = None
                if include_analysis and st.session_state.current_result:
                    # 실제 분석 결과 객체와 함께 추가 정보 포함
                    analysis_data = {
                        "feedback_text": st.session_state.current_feedback,
                        "score": st.session_state.current_result.final_score,
                        "categories": len(st.session_state.current_result.categories),
                        "detailed_result": st.session_state.current_result  # 상세한 분석 결과 객체
                    }
                
                # 항상 파일로 저장
                success = feedback_collector.create_feedback_issue(
                    feedback_type="일반 피드백",
                    feedback_content=user_feedback.strip(),
                    user_email=None,
                    analysis_result=analysis_data
                )
                
                if success:
                    # 성공시 폼 초기화
                    st.balloons()
                    st.info("소중한 의견 감사합니다! 서비스 개선에 반영하겠습니다.")


# 푸터
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <small>
        Powered by Google Gemini | 
        피드백 품질 평가 시스템 | 
저장된 피드백은 GitHub 저장소의 data/user_feedback 폴더에서 확인할 수 있습니다
    </small>
</div>
""", unsafe_allow_html=True) 