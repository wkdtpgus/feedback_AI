import streamlit as st
import sys
import os
import pandas as pd

# 상위 디렉토리 경로 추가하여 모듈 임포트 가능하게 함
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
# 상위 디렉토리의 __init__.py 파일을 거치지 않고 직접 모듈을 import
import importlib.util
import os

# claude_scorer.py 파일의 절대 경로 가져오기
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, "../.."))
scorer_path = os.path.join(project_root, "src/models/scoring_engine/claude/claude_scorer.py")

# 모듈 동적 로드
spec = importlib.util.spec_from_file_location("claude_scorer", scorer_path)
claudeScorer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(claudeScorer)

# ClaudeFeedbackScorer 클래스 가져오기
ClaudeFeedbackScorer = claudeScorer.ClaudeFeedbackScorer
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
                # Claude 스코러는 'scores' 키에 결과를 저장함
                result = response.get("scores", {})
                
                # 디버깅용 로그
                print(f"Response keys: {response.keys()}")
                print(f"Response content: {response}")
                
                # 현재 결과를 세션 상태에 저장
                st.session_state.current_result = result
                
                if "feedback_scoring" in result:
                    print(f"Categories: {len(result['feedback_scoring'])}")
                if "final_score" in result:
                    print(f"Final score: {result['final_score']}")
                    
                # 총점 미리 계산
                final_score = result.get("final_score", 0)
                if not final_score and "feedback_scoring" in result:
                    # final_score가 없으면 각 카테고리의 total_score를 합산
                    for category in result["feedback_scoring"]:
                        if "total_score" in category:
                            final_score += category["total_score"]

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
                
                # 애니메이션 효과를 위한 점수 표시
                if final_score > 0:
                    # 점수를 0부터 시작해서 최종 점수까지 1점씩 올리는 애니메이션 효과
                    for i in range(final_score + 1):
                        # 현재 점수 표시
                        total_score_container.metric("총점", f"{i}/30", help="총 30점 만점 중 현재 피드백의 점수입니다.")
                        
                        # 약간의 딜레이 추가 (너무 빠르지 않게)
                        time.sleep(0.15)
                else:
                    # 점수가 0이거나 계산되지 않은 경우
                    total_score_container.metric("총점", "0/30", help="총 30점 만점 중 현재 피드백의 점수입니다.")

                # 각 카테고리별 상세 분석 결과
                st.subheader("상세 분석 결과")
                
                # 디버깅용 정보 추가
                if "feedback_scoring" not in result:
                    st.warning("피드백 점수 데이터가 없습니다. 결과 구조: " + str(list(result.keys())))
                
                if "feedback_scoring" in result:
                    # 카테고리 수 확인
                    st.info(f"총 {len(result['feedback_scoring'])}개 카테고리 분석 결과")
                    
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
                    
                    for category in result["feedback_scoring"]:
                        # 카테고리 정보 확인
                        if 'category' not in category:
                            st.warning(f"카테고리 정보가 없습니다: {category.keys()}")
                            continue
                            
                        # 총점 정보 확인
                        if 'total_score' not in category:
                            st.warning(f"카테고리 {category['category']}의 총점 정보가 없습니다.")
                            category['total_score'] = 0
                        
                        # 영어 카테고리명을 한글로 변환
                        category_name = category_translation.get(category['category'], category['category'])
                        
                        with st.expander(f"{category_name} ({category['total_score']}/5)"):
                            # 항목 정보 확인
                            if 'items' not in category:
                                st.warning(f"카테고리 {category_name}의 항목 정보가 없습니다.")
                                continue
                                
                            # 항목별 점수를 표로 표시
                            items = []
                            item_scores = []
                            reasons = []

                            for item in category["items"]:
                                if 'item' not in item:
                                    st.warning("항목 이름 정보가 없습니다.")
                                    continue
                                    
                                items.append(item["item"])
                                item_scores.append(item.get("score", 0))  # 점수가 없으면 0으로 처리
                                reasons.append(item.get("reason", "-"))  # 이유가 없으면 "-"로 표시

                            if items:  # 항목이 있을 경우에만 표 생성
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
