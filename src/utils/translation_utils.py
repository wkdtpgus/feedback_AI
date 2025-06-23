"""
번역 관련 유틸리티 함수 모음
"""

from typing import Dict, Any, Optional

# 영어 카테고리명과 항목명을 한글로 변환하는 통합 사전
CATEGORY_TRANSLATION = {
    # GPT 카테고리 (이전 버전)
    "objective_focus": "목표 및 결과 중심성",
    "Objective Focus": "목표 및 결과 중심성",
    "positive_tone": "긍정적 어조",
    "Positive Tone": "긍정적 어조",
    "future_orientation": "미래 지향성",
    "Future Orientation": "미래 지향성",
    "specificity": "구체성",
    "Specificity": "구체성",
    "clarity": "명확성",
    "Clarity": "명확성",
    "recipient_adaptation": "수용자 적응성",
    "Recipient Adaptation": "수용자 적응성",
    
    # Claude 카테고리 (최신 버전)
    "Goal and Outcome Focus": "목표 및 결과 중심성",
    "Tone and Manner": "표현의 톤과 방식",
    "Future Orientation and Actionability": "미래 지향성 및 행동성",
    "Specificity and Concreteness": "구체성 및 상세성",
    "Clarity and Structure": "명확성 및 구조",
    "Recipient Adaptation": "수용자 적응성",
    
    # 항목 번역 (Tone and Manner)
    "Respectful Language": "존중하는 언어",
    "Encouragement/Recognition": "격려 및 인정",
    "Cooperative Tone": "협력적 어조",
    "Easy to Accept Feedback": "수용하기 쉬운 피드백",
    "Subjective Improvement Induction": "주관적 개선 유도",
    "Constructive Framing": "건설적 프레이밍",
    "Avoiding Emotional Language": "감정적 표현 회피",
    "Balanced Perspective": "균형있는 관점",
    "Professional Demeanor": "전문적 태도",
    
    # 항목 번역 (Future Orientation and Actionability)
    "Expression of Expectation": "기대 표현",
    "Presentation of Improvement Ideas": "개선 아이디어 제시",
    "Possibility of Execution": "실행 가능성",
    "Long-term Growth Perspective": "장기적 성장 관점",
    "Self-directed Induction": "자기주도적 유도",
    "Forward-Looking Perspective": "미래지향적 관점",
    "Actionable Suggestions": "실행가능한 제안",
    "Realistic Expectations": "현실적 기대치",
    "Resource/Support Indication": "자원/지원 제시",
    "Encouraging Growth": "성장 장려",
    
    # 항목 번역 (Goal and Outcome Focus)
    "Result-Centered Expression": "결과 중심 표현",
    "Goal Connection": "목표와의 연결성",
    "Objective Data Utilization": "객관적 데이터 활용",
    "Behavior-Oriented Language": "행동 중심 언어",
    "Inducing Change and Action": "변화와 행동 유도",
    "Inducing Change And Action": "변화와 행동 유도",  # 대소문자 변형 추가
    "Clear Context": "맥락 정보",
    "Actionable Observations": "실행가능한 관찰",
    "Detail Level": "세부사항 수준",
    
    # 항목 번역 (Specificity and Concreteness)
    "Concrete Examples": "구체적 예시",
    "Improvement Point Specification": "개선점 명세",
    "Use of Numbers/Standards": "수치/기준 활용",
    "Business Stage Classification": "업무 단계 구분",
    "Avoiding Vague Statements": "모호한 표현 회피",
    "Clear Context": "맥락 정보",
    "Actionable Observations": "실행가능한 관찰",
    "Detail Level": "세부사항 수준",
    
    # 항목 번역 (Clarity and Structure)
    "Easy Language Use": "쉬운 언어 사용",
    "Logical Flow": "논리적 흐름",
    "No Overlapping Expression": "중복 표현 없음",
    "Double Negation Avoidance": "이중 부정 회피",
    "Easy-to-Read Lengthy": "읽기 쉬운 길이",
    "Unambiguous Wording": "명확한 표현",
    "Concise Expression": "간결한 표현",
    "Logical Structure": "논리적 구조",
    "Grammatical Correctness": "문법적 정확성",
    "Appropriate Vocabulary": "적절한 어휘",
    
    # 항목 번역 (Recipient Adaptation)
    "Recipient's Role Consideration": "수신자 역할 고려",
    "Recipient'S Role Consideration": "수신자 역할 고려",  # 대소문자 변형 추가
    "Recipient's Experience Level": "수신자 경험 수준",
    "Recipient'S Experience Level": "수신자 경험 수준",  # 대소문자 변형 추가
    "Resource Situation Consideration": "자원 상황 고려",
    "Task Context Reflection": "업무 맥락 반영",
    "Feedback History Reference": "피드백 이력 참조",
    "Avoiding Assumptions": "가정 회피",
    "Empathy and Understanding": "공감과 이해",
    "Empathy And Understanding": "공감과 이해",  # 대소문자 변형 추가
    "Cultural Sensitivity": "문화적 민감성",
    # 기존 항목들
    "Connection to work objectives": "업무 목표와 연결",
    "Evidence of performance/non-performance": "성과/비성과 근거 언급",
    "Focus on actions rather than individuals": "개인이 아닌 행위 지적",
    "Encouragement of behavior change": "행동 변화 장려"
}

def translate_category(category_name: str) -> str:
    """
    영어 카테고리명을 한글로 번역합니다.
    
    Args:
        category_name: 번역할 영어 카테고리명
        
    Returns:
        번역된 한글 카테고리명 (번역이 없는 경우 원본 반환)
    """
    return CATEGORY_TRANSLATION.get(category_name, category_name)

def translate_item(item_name: str) -> str:
    """
    영어 항목명을 한글로 번역합니다.
    
    Args:
        item_name: 번역할 영어 항목명
        
    Returns:
        번역된 한글 항목명 (번역이 없는 경우 원본 반환)
    """
    return CATEGORY_TRANSLATION.get(item_name, item_name)
