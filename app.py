import streamlit as st
import os
import sys
import time
import json
import pandas as pd
from dotenv import load_dotenv
from typing import Dict, Any, Optional

# 임포트 경로 설정 후 임포트
from src.config.config import CLAUDE_MODEL, GPT_MODEL, GPT_TEMPERATURE, MAX_TOKENS
from src.models.scoring_engine.claude.claude_scorer import ClaudeFeedbackScorer
from src.models.scoring_engine.gpt.gpt_scorer import GPTFeedbackScorer

# API KEY 정보로드
load_dotenv()

# API Key 확인 (필요한 API Key 확인)
api_keys_missing = []
if os.getenv("ANTHROPIC_API_KEY") is None:
    api_keys_missing.append("ANTHROPIC_API_KEY")
if os.getenv("OPENAI_API_KEY") is None:
    api_keys_missing.append("OPENAI_API_KEY")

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
        ["Claude", "GPT"],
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
    else:  # GPT 모델
        model_name = st.selectbox(
            "GPT 모델 선택",
            [
                GPT_MODEL,  # config에서 가져온 기본 모델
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
                with st.spinner("Claude 모델로 분석 중입니다..."):
                    scorer = ClaudeFeedbackScorer(model_name=model_name, max_tokens=3000)
                    response = scorer.score_feedback(feedback_text)
                    is_success = response and response.get("success", False)
            else:  # GPT 모델
                with st.spinner("GPT 모델로 분석 중입니다..."):
                    scorer = GPTFeedbackScorer(model_name=model_name, max_tokens=MAX_TOKENS, temperature=GPT_TEMPERATURE)
                    response = scorer.score_feedback(feedback_text)
                    is_success = response is not None

            if is_success and (model_type == "Claude" or (model_type == "GPT" and hasattr(response, 'total_score') or (isinstance(response, dict) and 'total_score' in response))):
                # 모델 타입에 따라 다른 방식으로 결과 처리
                if model_type == "Claude":
                    # Claude 스코러는 'scores' 키에 결과를 저장함
                    result = response.get("scores", {})

                    # scores가 비어있는 경우 response 자체를 결과로 사용 (호환성 개선)
                    if not result and isinstance(response, dict):
                        result = response

                    # 디버깅용 로그
                    print(f"Claude Response keys: {response.keys()}")
                    print(f"Claude Response content: {response}")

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
                    has_feedback_scoring = "feedback_scoring" in result
                else:  # GPT 모델
                    # GPT 스코러는 FeedbackScoreResult 객체를 반환
                    # 디버깅용 로그
                    print(f"GPT Response type: {type(response)}")
                    
                    # 현재 결과를 세션 상태에 저장
                    st.session_state.current_result = response
                    
                    # 총점 가져오기
                    final_score = response.total_score
                    
                    # 파일 경로 표시 (GPT 스코러에서는 다른 방식으로 저장될 수 있음)
                    st.success(f"결과가 저장되었습니다")
                    
                    # GPT 모델은 feedback_scoring 대신 카테고리 객체를 직접 사용
                    has_feedback_scoring = False
                    
                    # GPT 결과를 Claude 형식으로 변환하여 호환성 유지
                    result = {
                        "final_score": response.total_score,
                        "feedback_scoring": [
                            {"category": "Goal and Outcome Focus", "total_score": response.objective_focus.score, "items": []},
                            {"category": "Tone and Attitude of Expression", "total_score": response.positive_tone.score, "items": []},
                            {"category": "Future Orientation and Feasibility", "total_score": response.future_orientation.score, "items": []},
                            {"category": "Specificity: Content and Context", "total_score": response.specificity.score, "items": []},
                            {"category": "Clarity: Sentence/Language Structure", "total_score": response.clarity.score, "items": []},
                            {"category": "Recipient Customization", "total_score": response.recipient_adaptation.score, "items": []}
                        ],
                        "feedback_text": response.original_feedback
                    }
                    
                    # 각 카테고리의 세부 항목 추가
                    for i, category_key in enumerate(["objective_focus", "positive_tone", "future_orientation", "specificity", "clarity", "recipient_adaptation"]):
                        subcriteria = response.get_subcriteria_scores(category_key)
                        for sub_key, sub_data in subcriteria.items():
                            result["feedback_scoring"][i]["items"].append({
                                "item": sub_key,
                                "score": sub_data.score,
                                "reason": sub_data.reason
                            })

                # 카테고리별 점수를 간단한 텍스트로 표시
                if has_feedback_scoring:
                    # 영어 카테고리명을 한글로 변환하는 사전
                    category_translation = {
                        "Goal and Outcome Focus": "목표 및 결과 중심성",
                        "Goal and Outcome Orientation": "목표 및 결과 중심성",
                        "Tone and Attitude of Expression": "표현의 톤과 자세",
                        "Specificity: Content and Context": "구체성: 내용 및 맥락",
                        "Clarity: Sentence/Language Structure": "명확성: 문장/언어 구조",
                        "Recipient Customization": "수용자 맞춤성",
                        "Future Orientation and Feasibility": "미래 지향성 및 실행 가능성",
                    }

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

                # 디버깅용 정보 추가
                if "feedback_scoring" not in result:
                    st.warning(
                        "피드백 점수 데이터가 없습니다. 결과 구조: "
                        + str(list(result.keys()))
                    )

                if "feedback_scoring" in result:
                    # 카테고리 수 확인
                    st.info(
                        f"총 {len(result['feedback_scoring'])}개 카테고리 분석 결과"
                    )

                    # 영어 카테고리명을 한글로 변환하는 사전
                    category_translation = {
                        "Goal and Outcome Focus": "목표 및 결과 중심성",
                        "Goal and Outcome Orientation": "목표 및 결과 중심성",
                        "Goal and Result Orientation": "목표 및 결과 중심성",
                        "Tone and Attitude of Expression": "표현의 톤과 자세",
                        "Tone and Attitude": "표현의 톤과 자세",
                        "Specificity: Content and Context": "구체성: 내용 및 맥락",
                        "Clarity: Sentence/Language Structure": "명확성: 문장/언어 구조",
                        "Clarity and Structure": "명확성과 구조",
                        "Recipient Customization": "수용자 맞춤성",
                        "Contextual Consideration": "맥락과 상황 고려",
                        "Future Orientation and Feasibility": "미래 지향성 및 실행 가능성",
                        "Future Orientation": "미래 지향성",
                    }

                    for category in result["feedback_scoring"]:
                        # 카테고리 정보 확인
                        if "category" not in category:
                            st.warning(f"카테고리 정보가 없습니다: {category.keys()}")
                            continue

                        # 카테고리 이름 한글로 번역하여 표시
                        category_name = category_translation.get(
                            category["category"], category["category"]
                        )

                        with st.expander(
                            f"{category_name} ({category['total_score']}/5)"
                        ):
                            # 항목 정보 확인
                            if "items" not in category:
                                st.warning(
                                    f"카테고리 {category_name}의 항목 정보가 없습니다."
                                )
                                continue

                            # 항목별 점수를 표로 표시
                            items = []
                            item_scores = []
                            reasons = []

                            # 평가 항목명 한글 번역 사전
                            item_translation = {
                                "Result-oriented expression": "결과물 중심 표현",
                                "Connection to work objectives": "업무 목표와 연결",
                                "Evidence of performance/non-performance": "성과/비성과 근거 언급",
                                "Focus on actions rather than individuals": "개인이 아닌 행위 지적",
                                "Encouragement of behavior change": "행동 변화 장려",
                                "Absence of blame/emotion": "비난/감정 표현 배제",
                                "Inclusion of encouragement/recognition": "격려/인정 포함",
                                "Collaborative tone": "협력적 어조",
                                "Ease of feedback acceptance": "피드백 수용 용이성",
                                "Promotion of self-improvement": "자기 개선 장려",
                                "Inclusion of specific examples": "구체적 사례 포함",
                                "Clear improvement points": "명확한 개선점 제시",
                                "Inclusion of metrics/standards": "지표/기준 포함",
                                "Distinction of work phases": "업무 단계 구분",
                                "Avoidance of ambiguous expressions": "모호한 표현 회피",
                                "Use of simple language": "쉬운 언어 사용",
                                "Logical flow": "논리적 흐름",
                                "Absence of redundant expressions": "중복 표현 배제",
                                "Avoidance of double negatives": "이중 부정 표현 회피",
                                "Readable length": "읽기 쉬운 길이",
                                "Consideration of role": "역할 고려",
                                "Reflection of career level": "경력 수준 반영",
                                "Consideration of resource situation": "리소스 상황 고려",
                                "Reflection of work context": "작업 컨텍스트 반영",
                                "Connection to feedback history": "피드백 이력 연계",
                                "Expression of expectations": "기대감 표현",
                                "Suggestion of improvement ideas": "개선 아이디어 제시",
                                "Feasibility": "실현 가능성",
                                "Long-term growth perspective": "장기적 성장 관점",
                                "Encouragement of self-direction": "자기 주도성 장려",
                            }

                            for item in category["items"]:
                                if "item" not in item:
                                    st.warning("항목 이름 정보가 없습니다.")
                                    continue

                                # 항목명 한글 번역
                                item_name = item_translation.get(
                                    item["item"], item["item"]
                                )
                                items.append(item_name)
                                item_scores.append(
                                    item.get("score", 0)
                                )  # 점수가 없으면 0으로 처리
                                reasons.append(
                                    item.get("reason", "-")
                                )  # 이유가 없으면 "-"로 표시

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
                if model_type == "Claude":
                    error_msg = response.get('error', '알 수 없는 오류')
                else:  # GPT 모델
                    error_msg = "분석 결과가 없습니다."
                st.error(f"분석 중 오류가 발생했습니다: {error_msg}")
        except Exception as e:
            st.error(f"오류 발생: {str(e)}")
