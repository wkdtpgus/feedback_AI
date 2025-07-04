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

# --- 평가 기준 부품들 ---

GOAL_FOCUS_CRITERIA = """
### "Goal and Outcome Focus"
Focus on goals and results rather than personal characteristics
**When evaluating the feedback, assess how well it connects to objective outcomes and behaviors.**
    1. Result-Centered Expression: 
        * Does the feedback clearly state the results or components of the results? (e.g., specific achievements, data, or deliverables)
        * **Does it mention specific achievements, data points, or deliverables?**
        * **IMPORTANT: Vague statements about performance are not sufficient. The feedback must point to tangible outcomes.**
    
    2. Goal Connection: 
        * Is the feedback explicitly linked to **pre-defined work goals or project objectives**?
        * **Does it clarify how the behavior or outcome impacts the team's or company's goals?**
        * **Is there a clear line drawn between the feedback content and a specific, stated objective?**
        * **IMPORTANT: It should mention or imply a specific objective or goal when it comes to the recipient's role and work.**

    3. Linking Action and Result to Performance Data : 
        * It's about whether the feedback explicitly ties into pre-established work goals, project objectives, or company-wide aims.
        * Check: Does it explain how the figures contributed to goal achievement or performance change?
        * Check: Are before-and-after metrics or performance shifts shown?
        * Example (1): "As a result, CSAT rose from 72% to 76%, **exceeding our target of 75% due to improved agent training.**"
        * Example (0): "There was a 2-day delay." 

    4. Behavior-Oriented Language: 
        * Does the feedback describe specific, observable actions or the tangible results of those actions, rather than interpreting personality traits, inherent abilities, or abstract characteristics?
        * The feedback should precisely state what the person did or produced, not who the person is or what kind of person they are. 
        * **IMPORTANT: It should describe *what* the person did, not *who* the person is.**
        * Example (1): Focus on the concrete actions that demonstrate these qualities (e.g., "you consistently provided timely updates to stakeholders," "you clearly articulated the project vision during the team meeting," "the report was submitted after the deadline").
        * Example (0): Character judgments (e.g., "you are lazy," "you are meticulous"). And describing abstract skills or qualities without specific behavioral examples (e.g., "you have good communication skills," "your leadership is strong," "your organizational ability is excellent"). 

    5. Actionable Guidance: 
        * This item assesses if the feedback provides **clear, specific, and actionable guidance** to the recipient.
        * It goes beyond merely identifying a problem by unmistakably outlining **what needs to be done differently and, crucially, how to do it**.
        * Check: Does the feedback offer concrete, methodological action plans?
        * Check: Is it clear both "what" the recipient needs to do and "how" to do it?
        * Score 1: Feedback provides a concrete, step-by-step action plan guiding both what and how.
        * Score 0: Feedback only states a problem or offers vague, general suggestions without actionable methods or a clear plan."""

TONE_MANNER_CRITERIA = """
### "Tone and Manner"
Maintain a respectful and constructive tone to foster a positive and collaborative environment.
**When evaluating the tone, consider its psychological impact and its potential to motivate rather than discourage:**
    1. Respectful Language:
        * Does the feedback use **respectful and professional language**, avoiding words or sentences that express blame, personal attacks, or strong negative emotions?
        * **Is the language focused on the situation or behavior, not on the individual's character?**
        * **IMPORTANT: The absence of overtly disrespectful language is the minimum standard. The feedback should actively feel respectful.**
    
    2. Encouragement/Recognition:
        * Does the feedback explicitly **acknowledge or encourage the recipient's efforts, strengths, or positive aspects**?
        * **Does it balance constructive criticism with genuine recognition of what went well?**
        * **Even in negative feedback, is there an element of encouragement for future success?**
    
    3. Cooperative Tone:
        * Is the feedback delivered with a **collaborative "we're in this together" tone**, rather than a top-down, command-like manner?
        * **Does it sound like a partnership for improvement (e.g., "How can we solve this?") versus a directive (e.g., "You must fix this.")?**
    
    4. Easy to Accept Feedback:
        * **Is the tone and wording **non-defensive**, making it easier for the recipient to accept the feedback without feeling attacked or rejected?**
        * **Does the feedback create psychological safety, allowing for an open conversation?**
        * **Consider whether the phrasing is likely to trigger a defensive reaction.**

    5. Fostering Self-Reflection (Nuance): 
        * **Does the feedback encourage the recipient to **reflect on their own performance or develop their own improvement plan**?**
        * It uses a suggestive, questioning tone to promote self-discovery rather than simply dictating solutions.
        * Check: Does the feedback prompt self-reflection or invite the recipient to develop their own plan?
        * Check: Does it use questions or phrasing that promotes personal ownership and insight (e.g., "What are your thoughts on how this could be improved?" or "How might you approach this differently next time?")?"""

SPECIFICITY_CRITERIA = """
### "Specificity and Concreteness"
Provide concrete, evidence-based examples and context to ensure the feedback is clear and actionable.
**When evaluating specificity, look for tangible details that leave no room for misinterpretation.**
    1. Concrete Examples:
        * **Are **specific, real-world examples or situations** provided to illustrate the points being made?**
        * **Instead of "your presentations need work," does it say "in the Q2 presentation, the data on slide 5 was unclear"?**
        * **IMPORTANT: The feedback must be grounded in actual, observable events.**
    
    2. Improvement Point Specification:
        * Does the feedback clearly specify **not just *what* to improve, but also *how* it could be improved**?
        * **Is there a clear, actionable suggestion tied to the observation?**
        * **Does the recipient know the next step to take based on the feedback?**
    
    3. Using Specific Figures/Standards:
        * Is this feedback concrete? This check is done without considering the outcome—it's purely about the presence of specific data.
        * Determine whether the feedback includes exact figures or defined thresholds (numbers, percentages, dates, durations, SOP/SLA/KPI references) without regard to outcome.
        * Check: Does the feedback include specific numbers or percentages?
        * Check: Does it reference a predefined standard or threshold?
        * Example(1): "The report was submitted 2 days late."
        * Example(0): "The report was late."
 
    4. Business Stage Classification:
        * Does the feedback clearly distinguish between stages such as draft, in-progress, or final deliverables?
        * Does the feedback clearly distinguish between and consider the context, such as the **stage of a project (e.g., draft, in-progress, final)**?
        * **Is the feedback appropriate for the current state of the work? (e.g., feedback on a first draft should differ from feedback on a final submission).**
    
    5. Avoiding Vague Statements:
        * Does the feedback avoid vague, subjective, or abstract expressions that lack concrete meaning or actionable insights, such regardless of positive or negative framing?
        * Examples of expressions to avoid include "do better," "be more proactive," "kind of," "something," "a feeling," "good job," "great effort," "amazing work," "above expectations," or "strong point" without specific supporting details. 
        * Every key point in the feedback must be precise and clearly understood. If a statement could be interpreted in multiple ways, it is not specific enough."""

CLARITY_CRITERIA = """
### "Clarity and Structure"
Use clear, simple, and well-organized language to ensure the message is easily understood.
**When evaluating clarity, focus on the ease of comprehension for the recipient.**
    1. Easy Language Use: 
        * Is the feedback written in **simple, direct language**, avoiding unnecessary jargon, acronyms, or overly technical terms?
        * **Could someone from a different department understand the core message?**
        * **The goal is to be understood, not to sound impressive.**
    
    2. Logical Flow:
        * Does the feedback have a **natural and logical structure**?
        * **Are the points presented in a coherent order (e.g., context, observation, impact, suggestion)?**
        * **Is it easy to follow the train of thought from beginning to end?**

    3. No Overlapping Expression:
        * Is the feedback **concise and to the point**, free from redundant phrases or repetitive sentences?
        * **Does it deliver the message efficiently without unnecessary words?**
        * **IMPORTANT: Longer feedback is not necessarily better. Clarity often comes from brevity.**
    
    4. Double Negation Avoidance:
        * Does it avoid using confusing expressions caused by double negatives or overly complicated sentence structures?
        * **Is each sentence constructed to have one clear meaning?**
    
    5. Easy-to-Read Lengthy:
        * Is the feedback concise and easy to read, avoiding overly long sentences or complex structures?
        * Is the feedback easy to read, using **short sentences and paragraphs**?
        * **If the feedback is long, is it broken up with formatting (like bullet points or bolding) to improve readability?"""

RECIPIENT_ADAPTATION_STATIC = """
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
        * **If applicable, reference specific prior feedback or improvement initiatives that relate to the current feedback.**"""

RECIPIENT_ADAPTATION_CONTEXTUAL = """
### "Recipient Adaptation"
Tailor the feedback to the recipient and specific context.
**When generating feedback, ensure you consider the following aspects comprehensively by referring to the provided contextual information.**

### Contextual Information:
```
{context_data}
```

**Now, evaluate the following sub-criteria based on the feedback AND the context provided above:**

    1. Recipient's Role Consideration:
        * Is the feedback directly relevant to the recipient's **specific role, responsibilities, and the expected contributions** for that role?
        * **(Check against context)** Does the feedback align with the recipient's `team` and `role` mentioned in the `recipient_profile`?
        * **Crucially, does the feedback explicitly connect to the unique duties, accountability, and performance indicators expected of this particular role?**
        * **IMPORTANT: Do NOT apply general standards to the recipient's role. The feedback MUST be tailored to the specific, nuanced expectations of their individual position.**

    2.  Recipient's Experience Level:
        * Is the feedback appropriate and actionable for the recipient's current experience level?
        * **(Check against context)** If `experience_level` is available in the `recipient_profile`, is the feedback's complexity and expectation level suitable?
        * **Has the recipient received similar feedback before, and if so, what was it about?**

    3.  Resource Situation Consideration:
        * Does the feedback clearly acknowledge any limitations in resources, such as manpower, time constraints, budget, or equipment availability within the organization?
        * **(Check against context)** Do the `due_date` or `notes` in `current_tasks` suggest any time or resource pressure that the feedback should consider?

    4.  Task Context Reflection:
        * Does the feedback thoroughly reflect or mention relevant contextual factors, such as project status, specific task notes, recent organizational changes, or team-related information?
        * **(Check against context)** Is the feedback relevant to the `project_name`, `task_title`, `kpi`, and `notes` described in `current_tasks`?
        * **What is the specific goal of this task/project?**
        * **What is the current status of the project (e.g., early stage, in progress, near completion)?**

    5.  Feedback History Reference:
        * Does the feedback explicitly mention any previous feedback or improvement efforts made by the organization or its members?
        * **(Check against context)** Does the feedback acknowledge or build upon the information in the `past_feedback_summary`?"""

FUTURE_ACTIONABILITY_CRITERIA = """### "Future Orientation and Actionability"
Focus on forward-looking improvement and provide concrete, actionable steps for growth.
**When evaluating actionability, determine if the feedback empowers the recipient to improve in the future:**
    1. Expression of Expectation:
        * Does the feedback explicitly express confidence or positive expectations for the recipient's future performance or development? This goes beyond simply acknowledging past achievements.
        * Does it convey a clear belief in the recipient's ability to grow, overcome challenges, and achieve greater success?  
        * **Does it convey a belief in the recipient's ability to grow and succeed? (e.g., "I'm confident you can master this.")**
        * This goes beyond simply acknowledging past achievements or current positive states.
        * **This helps frame the criticism as a tool for future success, not a judgment of past failure.**
        * Example (1): "I'm confident you can master this." or "I'm confident you'll master this technique soon."
        * Example (0): "You did a good job." or "above expectations", "I hope you manage time well", "It's better you do it this way."
        * IMPORTANT: This criterion focuses on projecting future success based on current observations, rather than just general praise for past actions or gentle suggestions for improvement.

    2. Presentation of Improvement Ideas:
        * Does the feedback provide **specific, concrete,일 and realistic suggestions** or alternative ideas for improvement?
        * **Does it go beyond identifying a problem to proposing a viable solution or a path forward?**
        * **IMPORTANT: The recipient must know *what to do* after receiving the feedback. "Be more strategic" is not actionable; "Next time, let's outline the project's top 3 risks before starting" is.**

    3. Possibility of Execution:
        * Are the goals or suggestions in the feedback **realistically achievable**, considering the recipient's role, experience, and available resources?
        * **Does it set the recipient up for a win, or does it ask for the impossible?**

    4. Long-term Growth Perspective:
        * Does the feedback connect the immediate issue to the recipient's **long-term professional growth or career development**?
        * **Does it help the recipient see how improving this skill will benefit them in the long run?**
        * **Example: "Developing this skill will be crucial for your goal of becoming a team lead."**

    5. trategic Self-Development:
        * This item assesses whether the feedback encourages the recipient to proactively define their own long-term growth and strategic development path.
        * It goes beyond immediate next steps by empowering the individual to envision and plan for their sustained future improvement and broader career trajectory.
        * Check: Does the feedback prompt the recipient to consider their long-term learning, skill development, or career aspirations in relation to their performance?
        * Check: Does it use coaching questions that guide the recipient to formulate strategic, self-driven plans for future growth (e.g., "What skills do you aim to develop for your next career stage?", "How will you proactively build expertise in this area over the next six months?", or "Considering your long-term goals, what approach will you take to master this challenge?")?
        * Score 1: The feedback explicitly encourages and guides the recipient to create a strategic, self-directed plan for their long-term professional development.
        * Score 0: The feedback focuses only on immediate or short-term actions, or it lacks encouragement for the recipient to consider their broader developmental journey."""

EXPECTED_JSON_FORMAT = """### Expected JSON Output Format Example:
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