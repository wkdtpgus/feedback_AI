import streamlit as st
import os
import time
import json
import pandas as pd
from dotenv import load_dotenv
from typing import Dict, Any, Optional

# 임포트 경로 설정 후 임포트
from src.config.config import CLAUDE_MODEL, GPT_MODEL, GEMINI_MODEL, GPT_TEMPERATURE, MAX_TOKENS
from src.models.scoring_engine.claude.claude_scorer import ClaudeFeedbackScorer
from src.models.scoring_engine.gpt.gpt_scorer import GPTFeedbackScorer
from src.models.scoring_engine.gemini.gemini_scorer import GeminiFeedbackScorer
from src.utils.translation_utils import translate_category, translate_item
from src.utils.feedback_collector import GitHubFeedbackCollector

# API KEY 정보로드
load_dotenv()

# API Key 확인 (필요한 API Key 확인)
api_keys_missing = []
if os.getenv("ANTHROPIC_API_KEY") is None:
    api_keys_missing.append("ANTHROPIC_API_KEY")
if os.getenv("OPENAI_API_KEY") is None:
    api_keys_missing.append("OPENAI_API_KEY")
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

st.title("피드백 스코어링")

# 사이드바 생성
with st.sidebar:
    # 설정 탭
    st.header("설정")
    model_type = st.radio(
        "모델 타입 선택",
        ["Claude", "GPT", "Gemini"],
        index=0,
    )

    # 모델 타입에 따라 다른 모델 선택 옵션 제공
    if model_type == "Claude":
        model_name = st.selectbox(
            "Claude 모델 선택",
            [
                CLAUDE_MODEL,  # config에서 가져온 기본 모델
            ],
            index=0,
        )
    elif model_type == "GPT":  # GPT 모델
        model_name = st.selectbox(
            "GPT 모델 선택",
            [
                GPT_MODEL,  # config에서 가져온 기본 모델
            ],
            index=0,
        )
    else:  # Gemini 모델
        model_name = st.selectbox(
            "Gemini 모델 선택",
            [
                GEMINI_MODEL,  # config에서 가져온 기본 모델
            ],
            index=0,
        )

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
            # 스트리밍 응답을 표시할 컨테이너 생성
            response_container = st.empty()
            full_response = ""

            # 모델 타입에 따라 다른 스코러 초기화 및 분석 실행
            if model_type == "Claude":
                scorer = ClaudeFeedbackScorer(
                    model_name=model_name, max_tokens=MAX_TOKENS
                )
                response = scorer.score_feedback(feedback_text)

                # Claude 스코러는 Pydantic 모델 객체를 반환
                is_success = response and (
                    hasattr(response, "success") and response.success
                )
            elif model_type == "GPT":  # GPT 모델
                scorer = GPTFeedbackScorer(model_name=model_name, max_tokens=MAX_TOKENS)
                response = scorer.score_feedback(feedback_text)
                # GPT 스코러는 FeedbackScoreResult 객체를 반환
                is_success = response is not None
            else:  # Gemini 모델
                scorer = GeminiFeedbackScorer(model_name=model_name, max_tokens=MAX_TOKENS)
                response = scorer.score_feedback(feedback_text)
                # Gemini 스코러는 FeedbackScoreResult 객체를 반환
                is_success = response is not None

            if is_success and (
                model_type == "Claude"
                or model_type == "Gemini"
                or (
                    model_type == "GPT"
                    and hasattr(response, "total_score")
                    or (isinstance(response, dict) and "total_score" in response)
                )
            ):
                # 모델 타입에 따라 다른 방식으로 결과 처리
                if model_type == "Claude" or model_type == "Gemini":
                    # Claude/Gemini 스코러는 Pydantic 모델 객체를 반환함
                    result = response

                    # 결과가 없는 경우 처리
                    if not result.categories:
                        is_success = False

                    # 현재 결과를 세션 상태에 저장
                    st.session_state.current_result = result

                    # 총점 계산
                    final_score = result.final_score

                    # 파일 경로 표시
                    if hasattr(response, "file_path") and response.file_path:
                        st.success(f"결과가 저장되었습니다: {response.file_path}")
                    else:
                        st.success(f"결과가 저장되었습니다")

                    # 카테고리별 점수 표시 준비
                    has_categories = bool(result.categories)
                elif model_type == "GPT":  # GPT 모델
                    # 현재 결과를 세션 상태에 저장
                    st.session_state.current_result = response

                    # 총점 가져오기
                    final_score = response.total_score

                    # 파일 경로 표시
                    st.success(f"결과가 저장되었습니다")

                    # GPT 결과 처리
                    result = response
                

                # translation_utils.py에 정의된 translate_category 함수 사용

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

                # 각 카테고리별 상세 분석 결과
                st.subheader("상세 분석 결과")

                # 모델 타입에 따라 다른 방식으로 상세 분석 결과 표시
                if (
                    (model_type == "Claude" or model_type == "Gemini")
                    and hasattr(result, "categories")
                    and result.categories
                ):
                    # 카테고리 수 확인
                    st.info(f"총 {len(result.categories)}개 카테고리 분석 결과")

                    # 전역 변수로 정의된 번역 사전 사용

                    for category in result.categories:
                        # Claude/Gemini 모델은 Pydantic 모델을 사용하므로 항상 category 속성이 있음

                        # 카테고리 이름 한글로 번역하여 표시
                        category_name = translate_category(category.category)

                        with st.expander(f"{category_name} ({category.total_score}/5)"):
                            # Claude/Gemini 모델은 Pydantic 모델을 사용하므로 항상 items 속성이 있음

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

                # GPT 모델 결과 표시
                elif model_type == "GPT":
                    # 카테고리 속성 정의
                    category_attrs = [
                        "objective_focus",
                        "positive_tone",
                        "future_orientation",
                        "specificity",
                        "clarity",
                        "recipient_adaptation",
                    ]

                    # 사용 가능한 카테고리 확인
                    available_categories = [
                        attr
                        for attr in category_attrs
                        if hasattr(result, attr) and getattr(result, attr) is not None
                    ]
                    st.info(f"총 {len(available_categories)}개 카테고리 분석 결과")

                    for category_attr in available_categories:
                        # 각 카테고리 객체 가져오기 (예: result.objective_focus)
                        category_obj = getattr(result, category_attr)

                        # 카테고리 이름 한글로 번역 (통합 사전 사용)
                        category_name = translate_category(category_attr)

                        # 카테고리 점수 가져오기 (통합 구조에서는 total_score 사용)
                        category_score = (
                            category_obj.total_score if hasattr(category_obj, "total_score") else
                            category_obj.score if hasattr(category_obj, "score") else 0
                        )

                        with st.expander(f"{category_name} ({category_score}/5)"):
                            # 카테고리 이유 표시
                            if hasattr(category_obj, "reason") and category_obj.reason:
                                st.write(f"평가 이유: {category_obj.reason}")

                            # 카테고리의 세부 항목 가져오기
                            if hasattr(category_obj, "items") and category_obj.items:
                                items = []
                                item_scores = []
                                reasons = []

                                # 세부 항목 처리
                                # 통합 구조에서는 items가 리스트일 수 있음
                                if isinstance(category_obj.items, list):
                                    # 리스트 형태의 items 처리 (통합 구조)
                                    for item in category_obj.items:
                                        # 항목명 추출
                                        if hasattr(item, 'item'):
                                            item_name = item.item
                                        else:
                                            continue
                                            
                                        # 번역 사전에서 항목명 찾기
                                        translated_item_name = translate_item(item_name)
                                        
                                        # 점수와 이유 추출
                                        item_score = item.score if hasattr(item, 'score') else 0
                                        item_reason = item.reason if hasattr(item, 'reason') else '-'
                                        
                                        items.append(translated_item_name)
                                        item_scores.append(item_score)
                                        reasons.append(item_reason)
                                else:
                                    # 기존 딕셔너리 형태의 items 처리
                                    for item_key, item_data in category_obj.items.items():
                                        # 항목명 추출 및 번역 (translate_item 함수 사용)
                                        # GPT 결과에서는 이미 항목명이 "Concrete Examples"와 같은 형식으로 제공됨
                                        if (
                                            isinstance(item_data, dict)
                                            and "item" in item_data
                                        ):
                                            # 결과에 item 필드가 있는 경우 해당 값 사용
                                            item_name = item_data["item"]
                                        else:
                                            # 기존 방식으로 item_key를 변환
                                            item_name = item_key.replace("_", " ").title()

                                        # 번역 사전에서 항목명 찾기
                                        translated_item_name = translate_item(item_name)

                                        # 점수와 이유 추출
                                        if hasattr(item_data, "score"):
                                            item_score = item_data.score
                                        elif (
                                            isinstance(item_data, dict)
                                            and "score" in item_data
                                        ):
                                            item_score = item_data["score"]
                                        else:
                                            item_score = 0

                                        if hasattr(item_data, "reason"):
                                            item_reason = item_data.reason
                                        elif (
                                            isinstance(item_data, dict)
                                            and "reason" in item_data
                                        ):
                                            item_reason = item_data["reason"]
                                        else:
                                            item_reason = "-"
                                            
                                        items.append(translated_item_name)
                                        item_scores.append(item_score)
                                        reasons.append(item_reason)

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

            else:
                if model_type == "Claude" and response and hasattr(response, "error") and response.error:
                    st.error(f"피드백 분석 실패: {response.error}")
                elif model_type == "Gemini" and response and hasattr(response, "error") and response.error:
                    st.error(f"피드백 분석 실패: {response.error}")
                elif model_type == "GPT" and response and hasattr(response, "error") and response.error:
                    st.error(f"피드백 분석 실패: {response.error}")
                else:
                    st.error("피드백 분석 실패: 알 수 없는 오류가 발생했습니다.")
        except Exception as e:
            st.error(f"오류 발생: {str(e)}")

# 사용자 피드백 수집 섹션
st.markdown("---")
st.subheader("💬 서비스 개선을 위한 피드백")

# 피드백 수집기 초기화
feedback_collector = GitHubFeedbackCollector()

# 피드백 섹션 UI
col1, col2 = st.columns([2, 1])

with col1:
    with st.expander("서비스에 대한 의견을 남겨주세요", expanded=False):
        st.write("이 서비스를 더 좋게 만들기 위해 여러분의 의견이 필요합니다!")
        
        # 피드백 내용 입력
        user_feedback = st.text_area(
            "피드백 내용",
            placeholder="예: 분석 속도가 느려요, 새로운 기능을 추가해주세요, 인터페이스가 불편해요 등",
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
                if include_analysis and hasattr(st.session_state, 'current_result') and st.session_state.current_result:
                    # 모델 타입에 따라 다른 방식으로 점수 추출
                    current_result = st.session_state.current_result
                    if hasattr(current_result, 'final_score'):
                        score = current_result.final_score
                        categories_count = len(current_result.categories) if hasattr(current_result, 'categories') else 0
                    elif hasattr(current_result, 'total_score'):
                        score = current_result.total_score
                        categories_count = 6  # GPT 모델의 기본 카테고리 수
                    else:
                        score = 0
                        categories_count = 0
                    
                    analysis_data = {
                        "feedback_text": feedback_text if 'feedback_text' in locals() else "분석된 피드백",
                        "score": score,
                        "categories": categories_count
                    }
                
                # GitHub Issues에 피드백 제출 시도
                if feedback_collector.is_configured():
                    success = feedback_collector.create_feedback_issue(
                        feedback_type="일반 피드백",  # 기본값으로 설정
                        feedback_content=user_feedback.strip(),
                        user_email=None,  # 이메일 제거
                        analysis_result=analysis_data
                    )
                else:
                    # GitHub 설정이 없으면 로컬에 저장
                    st.warning("GitHub 설정이 없어 로컬에 저장합니다.")
                    success = feedback_collector.save_local_feedback(
                        feedback_type="일반 피드백",  # 기본값으로 설정
                        feedback_content=user_feedback.strip(),
                        user_email=None,  # 이메일 제거
                        analysis_result=analysis_data
                    )
                
                if success:
                    # 성공시 폼 초기화
                    st.balloons()
                    st.info("소중한 의견 감사합니다! 서비스 개선에 반영하겠습니다.")

with col2:
    st.info("""
    **피드백 안내**
    - 모든 피드백은 GitHub Issues로 자동 등록됩니다
    - 개발팀이 직접 확인하고 답변드립니다
    - 개인정보는 안전하게 처리됩니다
    """)

# 푸터
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <small>
        Powered by Claude, GPT, Gemini | 
        피드백 품질 평가 시스템 | 
        <a href="https://github.com/your-username/Orblit_AI/issues" target="_blank">피드백 확인하기</a>
    </small>
</div>
""", unsafe_allow_html=True)
