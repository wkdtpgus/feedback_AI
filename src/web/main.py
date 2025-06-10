import streamlit as st
import sys
import os
import pandas as pd

# 상위 디렉토리 경로 추가하여 scoring_engine 모듈 임포트 가능하게 함
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
from scoring_engine.claude_scorer import ClaudeFeedbackScorer
import time

# API KEY 정보로드
load_dotenv()

# API Key 확인 (Anthropic API Key 필요)
if os.getenv("ANTHROPIC_API_KEY") is None:
    st.error("환경 변수 'ANTHROPIC_API_KEY'가 설정되지 않았습니다.")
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
    model_name = st.selectbox(
        "모델 선택",
        [
            "claude-3-haiku-20240307",
        ],
        index=0,
    )

# 피드백 텍스트 입력 받기
feedback_text = st.text_area("피드백 텍스트를 입력하세요:", height=300)

# 분석 버튼
if st.button("피드백 분석하기", type="primary", disabled=not feedback_text):
    # 총점 표시를 위한 컨테이너 미리 생성
    st.subheader("피드백 분석 점수")
    total_score_container = st.empty()
    
    # 초기 총점 0점 표시
    total_score_container.metric("총점", "0/30", help="총 30점 만점 중 현재 피드백의 점수입니다.")
    
    with st.spinner("피드백을 분석 중입니다..."):
        try:
            # 스코러 초기화 및 분석 실행
            scorer = ClaudeFeedbackScorer(model_name=model_name)
            response = scorer.score_feedback(feedback_text)

            if response and response.get("success", False):
                # 실제 분석 결과 가져오기
                result = response.get("result", {})

                # 현재 결과를 세션 상태에 저장
                st.session_state.current_result = result

                # 디버깅용 로그
                print(f"Feedback analysis result: {result.keys()}")
                if "feedback_scoring" in result:
                    print(f"Categories: {len(result['feedback_scoring'])}")
                if "final_score" in result:
                    print(f"Final score: {result['final_score']}")

                # 파일 경로 표시
                if "file_path" in response:
                    st.success(f"결과가 저장되었습니다: {response['file_path']}")

                # 카테고리별 점수를 간단한 텍스트로 표시
                if "feedback_scoring" in result:
                    # 영어 카테고리명을 한글로 변환하는 사전
                    category_translation = {
                        "Goal and Outcome Focus": "목표 및 결과 중심성",
                        "Goal and Outcome Orientation": "목표 및 결과 중심성",
                        "Tone and Attitude of Expression": "표현의 톤과 자세",
                        "Specificity: Content and Context": "구체성: 내용 및 맥락",
                        "Clarity: Sentence/Language Structure": "명확성: 문장/언어 구조",
                        "Recipient Customization": "수용자 맞춤성",
                        "Future Orientation and Feasibility": "미래 지향성 및 실행 가능성"
                    }
                
                # 최종 총점 계산
                final_score = 0
                if "feedback_scoring" in result:
                    for category in result["feedback_scoring"]:
                        if "total_score" in category:
                            final_score += category["total_score"]
                elif "final_score" in result:
                    final_score = result["final_score"]
                
                # 점수를 0부터 시작해서 최종 점수까지 1점씩 올리는 애니메이션 효과
                for i in range(final_score + 1):
                    # 현재 점수 표시
                    total_score_container.metric("총점", f"{i}/30", help="총 30점 만점 중 현재 피드백의 점수입니다.")
                    
                    # 약간의 딜레이 추가 (너무 빠르지 않게)
                    time.sleep(0.15)

                # 각 카테고리별 상세 분석 결과
                st.subheader("상세 분석 결과")
                if "feedback_scoring" in result:
                    for category in result["feedback_scoring"]:
                        # 영어 카테고리명을 한글로 변환
                        category_name = category_translation.get(category['category'], category['category'])
                        with st.expander(
                            f"{category_name} ({category['total_score']}/5)"
                        ):
                            # 항목별 점수를 표로 표시
                            items = []
                            item_scores = []
                            reasons = []

                            for item in category["items"]:
                                items.append(item["item"])
                                item_scores.append(item["score"])
                                reasons.append(item.get("reason", "-"))

                            item_df = pd.DataFrame(
                                {
                                    "평가 항목": items,
                                    "점수": item_scores,
                                    "평가 이유": reasons,
                                }
                            )

                            st.dataframe(item_df, use_container_width=True)

                # 피드백 텍스트 추가 (저장된 결과에 없을 수 있음)
                if "feedback_text" not in result:
                    result["feedback_text"] = feedback_text

            else:
                st.error(
                    f"분석 중 오류가 발생했습니다: {response.get('error', '알 수 없는 오류')}"
                )
        except Exception as e:
            st.error(f"오류 발생: {str(e)}")
