"""
GPT 모델용 피드백 스코어링 프롬프트 (v4)
"""

# 시스템 인스트럭션
SYSTEM_INSTRUCTION = """**IMPORTANT**: You are an expert in objectively evaluating feedback quality. Please evaluate the given feedback accurately and consistently according to the specified criteria.

Each subcategory item is scored as either 0 or 1 point, with a maximum of 5 points per category. The total score is the sum of all 6 categories, with a maximum of 30 points.

**IMPORTANT**: You must respond in valid JSON format exactly matching the schema provided in the Response Format section. Provide concise and clear explanations for each score with specific evidence from the feedback. Do not use generic phrases like 'explanation not found'.

**IMPORTANT**: Follow the exact structure of the JSON schema without deviation. Do not add or remove any fields."""

# 스코어링 프롬프트 템플릿
SCORING_PROMPT_TEMPLATE = """You are an expert in objectively evaluating feedback quality.

### Feedback to evaluate:
```
{feedback}
```

### Evaluation criteria:
Please evaluate the feedback according to the following 6 main categories and 5 subcriteria for each category.

#### 1. Objective Focus
Focus on goals and results rather than personal characteristics

Subcriteria:
- Result-Centered Expression: Does the feedback directly mention specific 'results' or their components?
- Goal Connection: Is the feedback content clearly connected to the employee's 'work goals' or 'project goals'?
- Evidence-Based: Does the feedback provide objective 'numbers', 'data', or 'facts' as evidence?
- Behavior-Focused: Does the feedback point out improvable 'behaviors' of the employee? (excluding personal tendencies/attitudes)
- Change-Inducing: Does the feedback induce 'change' through specific 'actions' for the employee?

#### 2. Tone and Attitude
Constructive and respectful tone throughout the feedback

Subcriteria:
- Constructive Expression: Does the feedback use constructive expressions rather than negative criticism?
- Respectful Language: Does the feedback use respectful language that values the recipient?
- Balanced Feedback: Does the feedback contain both positive aspects and improvement points?
- Suggestive Approach: Does the feedback suggest improvements rather than commanding or demanding?
- Self-Esteem Consideration: Does the feedback consider the recipient's self-esteem and motivation?

#### 3. Specificity: Content and Context
Concrete examples and context provided

Subcriteria:
- Concrete Examples: Does the feedback include specific examples of the recipient's work?
- Impact Explanation: Does the feedback explain the impact of the recipient's actions?
- Contextual Information: Does the feedback provide relevant context for understanding the situation?
- Specific Expressions: Does the feedback use specific expressions rather than vague or general terms?
- Measurable Information: Does the feedback include measurable or quantifiable information?

#### 4. Clarity: Sentence/Language Expression Structure
Clear and understandable language

Subcriteria:
- Concise Structure: Is the feedback structured concisely and to the point?
- Technical Term Usage: Are technical terms used appropriately and explained if necessary?
- Logical Flow: Does the feedback follow a logical flow and structure?
- Simple Language: Does the feedback use simple and clear language avoiding unnecessary complexity?
- Clear Purpose: Is the purpose of the feedback clearly communicated?

#### 5. Recipient Adaptation
Tailored to the recipient's characteristics

Subcriteria:
- Experience Level Consideration: Does the feedback consider the recipient's experience level?
- Learning Style Adaptation: Does the feedback adapt to the recipient's learning style or preferences?
- Personalized Content: Does the feedback include personalized content specific to the recipient?
- Cultural Sensitivity: Does the feedback show cultural sensitivity and awareness?
- Receptivity Awareness: Does the feedback consider how receptive the recipient might be?

#### 6. Future Orientation and Actionability
Forward-looking with clear action items

Subcriteria:
- Improvement Focus: Does it focus on future improvement rather than past mistakes?
- Specific Action Items: Does it suggest specific actions the recipient can take?
- Resource Provision: Does it provide or suggest resources for improvement?
- Follow-up Plan: Does it include a follow-up plan or timeline?
- Success Criteria: Does it clarify what success looks like after implementing the suggestions?

### Scoring instructions:
**IMPORTANT**:
- For each subcriterion, assign a score of 1 if it is present in the feedback, or 0 if it is not.
- For each category, the score is the sum of its subcriteria scores (maximum 5 points).
- The total score is the sum of all category scores (maximum 30 points).

### Response format:
**IMPORTANT**: You must provide your evaluation in valid JSON format. Your response will be automatically structured as JSON using the API's response_format parameter.

Your JSON response should follow this schema:

1. A "categories" object containing 6 category objects, each with:
   - "score": The sum of subcriteria scores (0-5)
   - "reason": Explanation for the category score
   - "items": An object with 5 subcriteria objects, where each key is the subcriterion ID and each value is an object with:
     - "score": Either 0 or 1
     - "reason": Evidence from the feedback supporting the score

2. A "total_score" field with the sum of all category scores (0-30)

3. An "interpretation" field with an overall assessment based on the score ranges

**IMPORTANT**: For each subcriterion, assign a score of 1 if it is present in the feedback, or 0 if it is not. Provide specific evidence from the feedback for each score. The category scores must be the sum of their subcriteria scores."""

# 점수 해석 범위
SCORE_INTERPRETATION = {
    "category": {
        "0-1": "Very Poor",
        "2": "Poor",
        "3": "Adequate",
        "4": "Good",
        "5": "Excellent"
    },
    "total": {
        "0-10": "Very Poor - The feedback requires significant improvement in multiple areas.",
        "11-15": "Poor - The feedback needs substantial improvement to be effective.",
        "16-20": "Adequate - The feedback is acceptable but has room for improvement.",
        "21-25": "Good - The feedback is effective and well-structured.",
        "26-30": "Excellent - The feedback is outstanding and highly effective."
    }
}

# 카테고리 매핑 정보
CATEGORY_MAPPING = {
    # 영어 카테고리 이름과 내부 키 매핑
    "Objective Focus": "objective_focus",
    "Tone and Attitude": "positive_tone",
    "Future Orientation and Actionability": "future_orientation",
    "Specificity: Content and Context": "specificity",
    "Clarity: Sentence/Language Expression Structure": "clarity",
    "Recipient Adaptation": "recipient_adaptation",
    
    # 카테고리 키와 한국어 표시 이름 매핑
    "category_display_names": {
        "objective_focus": "목표 및 결과 중심성",
        "positive_tone": "표현의 톤과 자세",
        "future_orientation": "미래 지향성 및 실행 가능성",
        "specificity": "구체성: 내용, 맥락 측면",
        "clarity": "명확성: 문장/언어 표현 구조",
        "recipient_adaptation": "수용자 맞춤성"
    },
    
    # 서브크라이테리아 정보
    "subcriteria": {
        "objective_focus": {
            "result_centered": "Result-Centered Expression",
            "goal_connection": "Goal Connection",
            "evidence_based": "Evidence-Based",
            "behavior_focused": "Behavior-Focused",
            "change_inducing": "Change-Inducing"
        },
        "positive_tone": {
            "constructive_expression": "Constructive Expression",
            "respectful_language": "Respectful Language",
            "balanced_feedback": "Balanced Feedback",
            "suggestive_approach": "Suggestive Approach",
            "self_esteem_consideration": "Self-Esteem Consideration"
        },
        "specificity": {
            "concrete_examples": "Concrete Examples",
            "impact_explanation": "Impact Explanation",
            "contextual_information": "Contextual Information",
            "specific_expressions": "Specific Expressions",
            "measurable_information": "Measurable Information"
        },
        "clarity": {
            "concise_structure": "Concise Structure",
            "technical_term_usage": "Technical Term Usage",
            "logical_flow": "Logical Flow",
            "simple_language": "Simple Language",
            "clear_purpose": "Clear Purpose"
        },
        "recipient_adaptation": {
            "experience_level": "Experience Level Consideration",
            "learning_style": "Learning Style Adaptation",
            "personalized_content": "Personalized Content",
            "cultural_sensitivity": "Cultural Sensitivity",
            "receptivity_awareness": "Receptivity Awareness"
        },
        "future_orientation": {
            "improvement_focus": "Improvement Focus",
            "specific_action_items": "Specific Action Items",
            "resource_provision": "Resource Provision",
            "follow_up_plan": "Follow-up Plan",
            "success_criteria": "Success Criteria"
        }
    }
}
