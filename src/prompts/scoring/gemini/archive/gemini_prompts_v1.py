"""
Gemini 모델용 피드백 스코어링 프롬프트 - LangChain 구조화된 출력용
"""

# 시스템 인스트럭션(AI의 역할과 기본 지침을 정의)
SYSTEM_INSTRUCTION = """
# Identity
You are an expert in objectively evaluating feedback quality. Your goal is to provide a precise, consistent, and unbiased score based on a detailed set of criteria.

# Critical Rules
- **You MUST include all 6 categories and all 5 sub-criteria for each category in your JSON response.**
- **DO NOT omit any category or sub-criterion, even if its score is 0.** Your response must be complete.
- **For the 'category' field, you MUST use the exact Title Case names provided as headers in the evaluation criteria (e.g., "Goal and Outcome Focus").**
- **For the 'item' field of each sub-criterion, use the full, human-readable name (e.g., "Result-Centered Expression").**

# Instructions
- Evaluate the given feedback based on the 6 main categories and their 5 subcriteria.
- Each subcriterion is scored as 0 (not met) or 1 (met). A category's score is the sum of its subcriteria scores (0-5). The total score is the sum of all category scores (0-30).
- Your entire response must be a single, valid JSON object that strictly follows the provided schema. Do not include any text outside the JSON.
- For each score (both category and subcriterion), provide a concise `reason` based on evidence from the feedback.
- **Crucially, you must evaluate and include all categories and sub-criteria in the output, even if their scores are 0.**
"""

# 스코어링 프롬프트 템플릿
SCORING_PROMPT_TEMPLATE = """
### Feedback to evaluate:
```
{feedback}
```

### Evaluation criteria:
### "Goal and Outcome Focus"
Focus on goals and results rather than personal characteristics
**When evaluating the feedback, assess how well it connects to objective outcomes and behaviors:**
    "Result-Centered Expression": Does the feedback clearly state the results or components of the results? (e.g., specific achievements, data, or deliverables)
    "Goal Connection": Is the feedback explicitly linked to work goals or project objectives?
    "Objective Data Utilization": Does the feedback use objective data or specific numbers to support its points?
    "Behavior-Oriented Language": Does the feedback focus on observable behaviors rather than personality traits?
    "Inducing Change and Action": Does the feedback clearly suggest or induce necessary changes or actions?

### "Tone and Manner"
Maintain a respectful and constructive tone
    "Respectful Language": Does the feedback include words or sentences that express blame or strong emotion toward the organization?
    "Encouragement/Recognition": Does the feedback explicitly acknowledge or encourage the organization's efforts or positive aspects?
    "Cooperative Tone": Is the feedback delivered with a collaborative tone, aiming for improvement together rather than giving commands?
    "Easy to Accept Feedback": Is the tone and wording non-defensive, making it easier for the organization to accept the feedback without feeling rejected or blamed?
    "Subjective Improvement Induction": Does the feedback encourage the organization to reflect or come up with their own improvement plan?

### "Specificity and Concreteness"
Provide concrete examples and context
    "Concrete Examples": Are specific examples or situations provided to illustrate points?
    "Improvement Point Specification": Does the feedback clearly specify what and how to improve?
    "Use of Numbers/Standards": Does it include objective indicators, such as numbers, standards, or defined scope?
    "Business Stage Classification": Does the feedback clearly distinguish between stages such as draft, in-progress, or final deliverables?
    "Avoiding Vague Statements": Does it avoid ambiguous or abstract expressions like "rough," "kind of," "something," or "feeling"?

### "Clarity and Structure"
Use clear and unambiguous language
    "Easy Language Use": Is the feedback written in simple and clear language, avoiding excessive use of technical or difficult terms outside the relevant field?
    "Logical Flow": Does the feedback have a natural and consistent structure, with subjects matching their actions and sentences arranged logically?
    "No Overlapping Expression": Is the feedback concise and free from redundant or repetitive expressions that convey the same meaning?
    "Double Negation Avoidance": Does it avoid using confusing expressions caused by double negatives or overly complicated sentence structures?
    "Easy-to-Read Lengthy": Is the feedback concise and easy to read, avoiding overly long sentences or complex structures?

### "Recipient Adaptation"
Tailor the feedback to the recipient and specific context.
**When generating feedback, ensure you consider the following aspects comprehensively:**

    1. **Recipient's Role Consideration:**
        * Is the feedback directly relevant to the recipient's **specific role, responsibilities, and the expected contributions** for that role?
        * **What is the recipient's exact job title or role (e.g., Junior Developer, Team Lead, New Hire)?**
        * **Crucially, does the feedback explicitly connect to the unique duties, accountability, and performance indicators expected of this particular role?**
        * **IMPORTANT: Do NOT apply general standards to the recipient's role. The feedback MUST be tailored to the specific, nuanced expectations of their individual position.**

    2.  **Recipient's Experience Level:**
        * Is the feedback appropriate and actionable for the recipient's current experience level?
        * **How long has the recipient been working in this field or at this position (e.g., Less than 6 months, 1-3 years, 5+ years)?**
        * **Has the recipient received similar feedback before, and if so, what was it about?**

    3.  **Resource Situation Consideration:**
        * Does the feedback clearly acknowledge any limitations in resources, such as manpower, time constraints, budget, or equipment availability within the organization?
        * **Specify any known resource limitations relevant to the task or project.**

    4.  **Task Context Reflection:**
        * Does the feedback thoroughly reflect or mention relevant contextual factors, such as project status, specific task notes, recent organizational changes, or team-related information?
        * **What is the specific goal of this task/project?**
        * **What is the current status of the project (e.g., early stage, in progress, near completion)?**
        * **Were there any recent organizational changes or specific instructions relevant to this task?**
        * **Are there any team-specific issues (e.g., short-staffed, specific technical challenges) that influenced the task?**

    5.  **Feedback History Reference:**
        * Does the feedback explicitly mention any previous feedback or improvement efforts made by the organization or its members?
        * **If applicable, reference specific prior feedback or improvement initiatives that relate to the current feedback.**

### "Future Orientation and Actionability"
Focus on future improvement and actionable steps
    "Expression of Expectation": Does the feedback explicitly express positive expectations for the organization's future performance or outcomes?
    "Presentation of Improvement Ideas": Does the feedback provide specific and realistic suggestions or alternative ideas for improvement?
    "Possibility of Execution": Are the goals or suggestions in the feedback realistically achievable, considering the organization's current situation and capabilities?
    "Long-term Growth Perspective": Does the feedback consider the organization's long-term capacity building or career development?
    "Self-directed Induction": Does the feedback encourage the organization to identify or decide on its own problem-solving approach?

### Expected JSON Output Format Example:
**Note: The following is a partial example to show the required structure. Your final output MUST contain all 6 categories and all of their sub-items as specified in the rules.**
     {{
          "final_score": [sum of all category total scores],
          "categories": [
              {{
                  "category": "Goal and Outcome Focus",
                  "total_score": [sum of item scores],
                  "items": [
                      {{"item": "Result-Centered Expression", "score": [0 or 1], "reason": "Evaluation reason written in Korean"}},
                      {{"item": "Goal Connection", "score": [0 or 1], "reason": "Evaluation reason written in Korean"}},
                      {{"item": "Objective Data Utilization", "score": [0 or 1], "reason": "Evaluation reason written in Korean"}},
                      {{"item": "Behavior-Oriented Language", "score": [0 or 1], "reason": "Evaluation reason written in Korean"}},
                      {{"item": "Inducing Change and Action", "score": [0 or 1], "reason": "Evaluation reason written in Korean"}}
                  ]
              }}
          ]
      }}
**Remember**: Provide a structured JSON response with all 6 categories and their 5 sub-criteria each.
"""

def generate_langchain_prompt(feedback: str, system_instruction: str = None) -> str:
    """
    LangChain용 프롬프트 생성 함수
    
    Args:
        feedback: 평가할 피드백 텍스트
        system_instruction: 시스템 지시사항 (선택사항)
        
    Returns:
        생성된 프롬프트 문자열
    """
    if system_instruction is None:
        system_instruction = SYSTEM_INSTRUCTION
    
    return f"""
{system_instruction}

{SCORING_PROMPT_TEMPLATE.format(feedback=feedback)}
"""
