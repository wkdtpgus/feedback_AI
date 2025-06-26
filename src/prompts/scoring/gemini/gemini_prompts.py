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
**When evaluating the feedback, assess how well it connects to objective outcomes and behaviors.**
    1. Result-Centered Expression: 
        * Does the feedback clearly state the results or components of the results? (e.g., specific achievements, data, or deliverables)
        * **Does it mention specific achievements, data points, or deliverables?**
        * **IMPORTANT: Vague statements about performance are not sufficient. The feedback must point to tangible outcomes.**
    
    2. Goal Connection: Is the feedback explicitly linked to work goals or project objectives?
        * Is the feedback explicitly linked to **pre-defined work goals or project objectives**?
        * **Does it clarify how the behavior or outcome impacts the team's or company's goals?**
        * **Is there a clear line drawn between the feedback content and a specific, stated objective?**
        * **IMPORTANT: It should mention or imply a specific objective or goal when it comes to the recipient's role and work.**

    3. Objective Data Utilization: Does the feedback use objective data or specific numbers to support its points?
        * Does the feedback use **objective, verifiable data or specific numbers** to support its points?
        * **Are there metrics, statistics, or concrete figures used instead of subjective opinions?**
        * **Example: Instead of "good progress," does it say "completed 3 of 5 project milestones"?**
    
    4. Behavior-Oriented Language: Does the feedback focus on observable behaviors rather than personality traits?
        * Does the feedback focus on **observable actions and behaviors** rather than interpreting personality or traits?
        * **Does it describe *what* the person did, not *who* the person is?**
        * **IMPORTANT: Avoid character judgments (e.g., "you are lazy"). Focus on actions (e.g., "the report was submitted after the deadline").**
    
    5. Inducing Change and Action: 
        * Does the feedback clearly suggest or induce **necessary changes or specific actions**?
        * **Does it move beyond simple observation to guide the recipient toward a concrete next step?**
        * It goes beyond simple observation by guiding the recipient toward a concrete next step.
        * It's unmistakably clear WHAT the recipient needs to do differently and HOW they should do it.
        * **IMPORTANT: To achieve a score of 1, feedback must go beyond general advice and offer concrete, methodological action plans that clearly guide the recipient on what to do and, crucially, how to do it.**
        * Feedback of score 0 simply states a problem or provides a general, vague suggestion, entirely lacking actionable methods or a clear plan.

### "Tone and Manner"
Maintain a respectful and constructive tone to foster a positive and collaborative environment.
**When evaluating the tone, consider its psychological impact and its potential to motivate rather than discourage:**
    1. **Respectful Language:** 
        * Does the feedback use **respectful and professional language**, avoiding words or sentences that express blame, personal attacks, or strong negative emotions?
        * **Is the language focused on the situation or behavior, not on the individual's character?**
        * **IMPORTANT: The absence of overtly disrespectful language is the minimum standard. The feedback should actively feel respectful.**
    
    2. **Encouragement/Recognition:** 
        * Does the feedback explicitly **acknowledge or encourage the recipient's efforts, strengths, or positive aspects**?
        * **Does it balance constructive criticism with genuine recognition of what went well?**
        * **Even in negative feedback, is there an element of encouragement for future success?**
    
    3. **Cooperative Tone:** 
        * Is the feedback delivered with a **collaborative "we're in this together" tone**, rather than a top-down, command-like manner?
        * **Does it sound like a partnership for improvement (e.g., "How can we solve this?") versus a directive (e.g., "You must fix this.")?**
    
    4. **Easy to Accept Feedback:**
        * **Is the tone and wording **non-defensive**, making it easier for the recipient to accept the feedback without feeling attacked or rejected?**
        * **Does the feedback create psychological safety, allowing for an open conversation?**
        * **Consider whether the phrasing is likely to trigger a defensive reaction.**

    5. **Subjective Improvement Induction:** 
        * **Does the feedback encourage the organization to reflect or come up with their own improvement plan?**
        * **Does the feedback encourage the recipient to **reflect on their own performance or develop their own improvement plan**?**
        * **Does it ask questions or use phrasing that promotes ownership and self-discovery? (e.g., "What are your thoughts on how this could be improved?")**

### "Specificity and Concreteness"
Provide concrete, evidence-based examples and context to ensure the feedback is clear and actionable.
**When evaluating specificity, look for tangible details that leave no room for misinterpretation.**
    1. **Concrete Examples:**
        * **Are **specific, real-world examples or situations** provided to illustrate the points being made?**
        * **Instead of "your presentations need work," does it say "in the Q2 presentation, the data on slide 5 was unclear"?**
        * **IMPORTANT: The feedback must be grounded in actual, observable events.**
    
    2. **Improvement Point Specification:**
        * Does the feedback clearly specify **not just *what* to improve, but also *how* it could be improved**?
        * **Is there a clear, actionable suggestion tied to the observation?**
        * **Does the recipient know the next step to take based on the feedback?**
    
    3. **Use of Numbers/Standards:** 
        * Does the feedback include **objective indicators like numbers, metrics, or pre-defined standards**?
        * **Does it quantify the issue? (e.g., "The report was 2 days late" vs. "The report was late").**
        * **Does it refer to a specific quality bar or standard operating procedure (SOP)?**
    
    4. **Business Stage Classification:** 
        * Does the feedback clearly distinguish between stages such as draft, in-progress, or final deliverables?
        * Does the feedback clearly distinguish between and consider the context, such as the **stage of a project (e.g., draft, in-progress, final)**?
        * **Is the feedback appropriate for the current state of the work? (e.g., feedback on a first draft should differ from feedback on a final submission).**
    
    5. **Avoiding Vague Statements:**
        * Does the feedback avoid **ambiguous or abstract expressions** like "do better," "be more proactive," "kind of," "something," or "a feeling"?
        * **IMPORTANT: Every key point in the feedback should be precise. If a statement could be interpreted in multiple ways, it is not specific enough.**

### "Clarity and Structure"
Use clear, simple, and well-organized language to ensure the message is easily understood.
**When evaluating clarity, focus on the ease of comprehension for the recipient.**
    1. **Easy Language Use:** 
        * Is the feedback written in **simple, direct language**, avoiding unnecessary jargon, acronyms, or overly technical terms?
        * **Could someone from a different department understand the core message?**
        * **The goal is to be understood, not to sound impressive.**
    
    2. **Logical Flow:** 
        * Does the feedback have a **natural and logical structure**?
        * **Are the points presented in a coherent order (e.g., context, observation, impact, suggestion)?**
        * **Is it easy to follow the train of thought from beginning to end?**

    3. **No Overlapping Expression:** 
        * Is the feedback **concise and to the point**, free from redundant phrases or repetitive sentences?
        * **Does it deliver the message efficiently without unnecessary words?**
        * **IMPORTANT: Longer feedback is not necessarily better. Clarity often comes from brevity.**
    
    4. **Double Negation Avoidance:** 
        * Does it avoid using confusing expressions caused by double negatives or overly complicated sentence structures?
        * **Is each sentence constructed to have one clear meaning?**
    
    5. **Easy-to-Read Lengthy:** 
        * Is the feedback concise and easy to read, avoiding overly long sentences or complex structures?
        * Is the feedback easy to read, using **short sentences and paragraphs**?
        * **If the feedback is long, is it broken up with formatting (like bullet points or bolding) to improve readability?**

### "Recipient Adaptation"
Tailor the feedback to the recipient and specific context.
**When generating feedback, ensure you consider the following aspects comprehensively:**

    1. Recipient's Role Consideration:
        * Is the feedback directly relevant to the recipient's **specific role, responsibilities, and the expected contributions** for that role?
        * **What is the recipient's exact job title or role (e.g., Junior Developer, Team Lead, New Hire)?**
        * **Crucially, does the feedback explicitly connect to the unique duties, accountability, and performance indicators expected of this particular role?**
        * **IMPORTANT: Do NOT apply general standards to the recipient's role. The feedback MUST be tailored to the specific, nuanced expectations of their individual position.**

    2.  Recipient's Experience Level:
        * Is the feedback appropriate and actionable for the recipient's current experience level?
        * **How long has the recipient been working in this field or at this position (e.g., Less than 6 months, 1-3 years, 5+ years)?**
        * **Has the recipient received similar feedback before, and if so, what was it about?**

    3.  Resource Situation Consideration:
        * Does the feedback clearly acknowledge any limitations in resources, such as manpower, time constraints, budget, or equipment availability within the organization?
        * **Specify any known resource limitations relevant to the task or project.**

    4.  Task Context Reflection:
        * Does the feedback thoroughly reflect or mention relevant contextual factors, such as project status, specific task notes, recent organizational changes, or team-related information?
        * **What is the specific goal of this task/project?**
        * **What is the current status of the project (e.g., early stage, in progress, near completion)?**
        * **Were there any recent organizational changes or specific instructions relevant to this task?**
        * **Are there any team-specific issues (e.g., short-staffed, specific technical challenges) that influenced the task?**

    5.  Feedback History Reference:
        * Does the feedback explicitly mention any previous feedback or improvement efforts made by the organization or its members?
        * **If applicable, reference specific prior feedback or improvement initiatives that relate to the current feedback.**

### "Future Orientation and Actionability"
Focus on forward-looking improvement and provide concrete, actionable steps for growth.
**When evaluating actionability, determine if the feedback empowers the recipient to improve in the future:**
    1. **Expression of Positive Expectation:**
        * Does the feedback explicitly express **confidence or positive expectations** for the recipient's future performance?
        * **Does it convey a belief in the recipient's ability to grow and succeed? (e.g., "I'm confident you can master this.")**
        * **This helps frame the criticism as a tool for future success, not a judgment of past failure.**

    2. **Actionable Improvement Ideas:**
        * Does the feedback provide **specific, concrete, and realistic suggestions** or alternative ideas for improvement?
        * **Does it go beyond identifying a problem to proposing a viable solution or a path forward?**
        * **IMPORTANT: The recipient must know *what to do* after receiving the feedback. "Be more strategic" is not actionable; "Next time, let's outline the project's top 3 risks before starting" is.**

    3. **Realistic and Achievable Suggestions:**
        * Are the goals or suggestions in the feedback **realistically achievable**, considering the recipient's role, experience, and available resources?
        * **Does it set the recipient up for a win, or does it ask for the impossible?**

    4. **Long-Term Growth Perspective:**
        * Does the feedback connect the immediate issue to the recipient's **long-term professional growth or career development**?
        * **Does it help the recipient see how improving this skill will benefit them in the long run?**
        * **Example: "Developing this skill will be crucial for your goal of becoming a team lead."**

    5. **Encouraging Ownership and Self-Direction:**
        * Does the feedback encourage the recipient to **identify their own solutions or take ownership** of the problem-solving process?
        * **Does it use coaching questions to foster autonomy? (e.g., "What are some ways you think we could approach this differently next time?")**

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
