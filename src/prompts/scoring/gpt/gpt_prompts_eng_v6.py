"""
GPT 모델용 피드백 스코어링 프롬프트 (v6) - 완전 동적 스키마 주입용
"""

# 시스템 인스트럭션(AI의 역할과 기본 지침을 정의)
SYSTEM_INSTRUCTION = """
# Identity
You are an expert in objectively evaluating feedback quality. Your goal is to provide a precise, consistent, and unbiased score based on a detailed set of criteria.

# Critical Rules
- **You MUST include all 6 categories and all 5 sub-criteria for each category in your JSON response.**
- **DO NOT omit any category or sub-criterion, even if its score is 0.** Your response must be complete.

# Instructions
- Evaluate the given feedback based on the 6 main categories and their 5 subcriteria.
- Each subcriterion is scored as 0 (not met) or 1 (met). A category's score is the sum of its subcriteria scores (0-5). The total score is the sum of all category scores (0-30).
- Your entire response must be a single, valid JSON object that strictly follows the provided schema. Do not include any text outside the JSON.
- For each score (both category and subcriterion), provide a concise `reason` based on evidence from the feedback.
- Use the `snake_case_key` (e.g., `result_centered_expression`) for all subcriteria keys in the JSON output.
- **Crucially, you must evaluate and include all categories and sub-criteria in the output, even if their scores are 0.**

"""

# 스코어링 프롬프트 템플릿
SCORING_PROMPT_TEMPLATE = """
### Feedback to evaluate:
```
{feedback}
```

### Evaluation criteria:
### objective_focus
Focus on goals and results rather than personal characteristics
    result_centered_expression (Result-Centered Expression): Does the feedback clearly state the results or components of the results? (e.g., specific achievements, data, or deliverables)
    goal_connection (Goal Connection): Is the feedback explicitly linked to work goals or project objectives?
    objective_data_utilization (Objective Data Utilization): Does the feedback use objective data or specific numbers to support its points?
    behavior_oriented_language (Behavior-Oriented Language): Does the feedback focus on observable behaviors rather than personality traits?
    inducing_change_and_action (Inducing Change and Action): Does the feedback clearly suggest or induce necessary changes or actions?

### tone_and_manner
Maintain a respectful and constructive tone
    respectful_language (Respectful Language): Is the language used respectful and considerate of the recipient?
    constructive_framing (Constructive Framing): Is the feedback framed constructively, aiming for improvement rather than blame?
    avoiding_emotional_language (Avoiding Emotional Language): Does the feedback avoid overly emotional or subjective expressions?
    balanced_perspective (Balanced Perspective): Does the feedback acknowledge both strengths and areas for improvement if applicable, or maintain a neutral tone for factual statements?
    professional_demeanor (Professional Demeanor): Does the overall tone reflect a professional and supportive attitude?

### specificity_content_context
Provide concrete examples and context
    concrete_examples (Concrete Examples): Are specific examples or situations provided to illustrate points?
    clear_context (Clear Context): Is the context of the feedback (e.g., project, timeframe, situation) clear?
    actionable_observations (Actionable Observations): Are the observations specific enough to be actionable?
    avoiding_vague_statements (Avoiding Vague Statements): Does the feedback avoid generalizations or vague assertions?
    detail_level (Detail Level): Is the level of detail appropriate for the situation and recipient?

### clarity_sentence_language_structure
Use clear and unambiguous language
    unambiguous_wording (Unambiguous Wording): Is the language clear, direct, and easy to understand?
    concise_expression (Concise Expression): Is the feedback concise and to the point, without unnecessary jargon?
    logical_structure (Logical Structure): Is the feedback organized logically and coherently?
    grammatical_correctness (Grammatical Correctness): Is the feedback grammatically correct and free of typos?
    appropriate_vocabulary (Appropriate Vocabulary): Is the vocabulary used appropriate for the recipient's understanding?

### audience_appropriateness
Tailor the feedback to the recipient
    recipients_role_consideration (Recipient's Role Consideration): Is the feedback relevant to the recipient's role and responsibilities?
    recipients_experience_level (Recipient's Experience Level): Is the feedback appropriate for the recipient's experience level?
    avoiding_assumptions (Avoiding Assumptions): Does the feedback avoid making unverified assumptions about the recipient?
    empathy_and_understanding (Empathy and Understanding): Does the feedback show empathy and understanding of the recipient's perspective?
    cultural_sensitivity (Cultural Sensitivity): Is the feedback culturally sensitive and inclusive?

### future_orientation_and_actionability
Focus on future improvement and actionable steps
    forward_looking_perspective (Forward-Looking Perspective): Does the feedback focus on future actions and improvements rather than dwelling on past mistakes?
    actionable_suggestions (Actionable Suggestions): Are specific, actionable suggestions for improvement provided?
    realistic_expectations (Realistic Expectations): Are the suggested actions and expectations realistic and achievable?
    resource_support_indication (Resource/Support Indication): Does the feedback offer or indicate resources or support for improvement if needed?
    encouraging_growth (Encouraging Growth): Does the feedback encourage learning and professional growth?

{format_instructions}
"""

# 카테고리 매핑 (참고용, 실제 스키마는 Pydantic 모델에서 동적으로 생성됨)
CATEGORY_MAPPING = {
    "Objective Focus": [
        "Result-Centered Expression",
        "Goal Connection",
        "Objective Data Utilization",
        "Behavior-Oriented Language",
        "Inducing Change and Action"
    ],
    "Tone and Manner": [
        "Respectful Language",
        "Constructive Framing",
        "Avoiding Emotional Language",
        "Balanced Perspective",
        "Professional Demeanor"
    ],
    "Specificity (Content & Context)": [
        "Concrete Examples",
        "Clear Context",
        "Actionable Observations",
        "Avoiding Vague Statements",
        "Detail Level"
    ],
    "Clarity (Sentence/Language Structure)": [
        "Unambiguous Wording",
        "Concise Expression",
        "Logical Structure",
        "Grammatical Correctness",
        "Appropriate Vocabulary"
    ],
    "Audience Appropriateness": [
        "Recipient's Role Consideration",
        "Recipient's Experience Level",
        "Avoiding Assumptions",
        "Empathy and Understanding",
        "Cultural Sensitivity"
    ],
    "Future Orientation and Actionability": [
        "Forward-Looking Perspective",
        "Actionable Suggestions",
        "Realistic Expectations",
        "Resource/Support Indication",
        "Encouraging Growth"
    ]
}
