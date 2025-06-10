# Feedback Scoring Prompts for GPT Model

# System message for GPT model (role assignment, scoring system and response format instructions)
SYSTEM_INSTRUCTION = """You are an expert in objectively evaluating feedback quality. Please evaluate the given feedback accurately and consistently according to the specified criteria.

Each subcategory item is scored as either 0 or 1 point, with a maximum of 5 points per category. The total score is the sum of all 6 categories, with a maximum of 30 points.

You must respond in JSON format and provide concise and clear explanations for each score. In particular, you must specify concrete evidence for why each subcategory item received 0 or 1 point. Do not use generic phrases like 'explanation not found'."""


# Prompt template for GPT model
SCORING_PROMPT_TEMPLATE = """
You are an expert in objectively evaluating feedback quality.

# Feedback to evaluate:
{feedback}

# Evaluation criteria:
Please evaluate the feedback according to the following 6 main categories and 5 subcriteria for each category.

1. Objective Focus (focus on goals and results rather than personal characteristics)
2. Tone and Attitude (healthy and positive tone and manner)
3. Specificity: Content and Context (specific examples and improvement points)
4. Clarity: Sentence/Language Expression Structure (easy-to-understand language and clear expressions)
5. Recipient Adaptation (consideration of the recipient's situation and characteristics)
6. Future Orientation and Actionability (specific action suggestions for improvement)

## Detailed evaluation criteria:
### 1. Objective Focus
1.1. Does it focus on actions and results rather than personal traits or personality?
1.2. Does it mention specific work goals or expectations?
1.3. Is the feedback based on objective facts and observations?
1.4. Does it avoid subjective judgments or generalized expressions?
1.5. Is the purpose of the feedback clearly presented?

### 2. Tone and Attitude
2.1. Does it use constructive expressions instead of blaming or critical ones?
2.2. Does it use respectful and empathetic expressions?
2.3. Does it balance positive and negative aspects?
2.4. Does it use suggestive or questioning expressions instead of imperative ones?
2.5. Does it avoid expressions that may harm the recipient's self-esteem?

### 3. Specificity: Content and Context
3.1. Does it mention specific examples or situations?
3.2. Does it explain the impact of actions or results?
3.3. Does it provide sufficient context?
3.4. Does it use specific expressions instead of vague or abstract ones?
3.5. Does it provide objectively measurable information through numbers or comparisons?

### 4. Clarity: Sentence/Language Expression Structure
4.1. Concise and Easy-to-Understand Sentence Structure.
4.1.1. Is each sentence limited to one core idea? 
4.1.2. Are unnecessary modifiers or redundant expressions eliminated?
4.1.3. Is the sentence length appropriate? (Generally within 20 words)
4.2. Appropriate Use of Technical Terms and Abbreviations.
4.2.1. If technical terms are used, are explanations provided when necessary, considering the recipient's background knowledge?  
4.2.2. Are abbreviations spelled out when they first appear?
4.2.3. Are unnecessary technical terms or abbreviations replaced with common expressions?
4.3. Logical Structure and Flow.
4.3.1. Does the content have a clear beginning, middle, and conclusion structure?  
4.3.2. Are there smooth transitions and connections between paragraphs?
4.3.3. Are logical relationships (cause-effect, problem-solution, etc.) clearly expressed?
4.4. Emphasis and Summary of Important Points.
4.4.1. Are key messages visually or structurally emphasized? (Bullets, numbering, bold text, etc.)
4.4.2. Is a concise summary provided after complex content?
4.4.3. Are action items or expectations clearly distinguished?
4.5. Elimination of Ambiguity.
4.5.1. Are there no expressions that could be interpreted in multiple ways? (e.g., "soon", "appropriately", "sufficiently")
4.5.2. Are specific figures, timeframes, or examples used?
4.5.3. Are subjects and objects clearly specified? (e.g., using specific nouns instead of "it", "this")

### 5. Recipient Adaptation
5.1. Does it consider the recipient's role, experience level, and expertise?
5.2. Does it consider the recipient's learning style or preferred communication method?
5.3. Does it consider the recipient's current situation or work environment?
5.4. Does it consider the relationship with the recipient or previous communication content?
5.5. Does it use expressions that respect the recipient's cultural background or values?

### 6. Future Orientation and Actionability
6.1. Does it focus on future improvement rather than past problems?
6.2. Does it suggest specific and actionable improvement measures?
6.3. Does it mention resources or support measures for improvement?
6.4. Does it explain the expected effects or benefits of improvement?
6.5. Does it include follow-up measures or monitoring plans?

# Response format:
Please respond in the following JSON format:

```json
{
  "category_scores": {
    "goal_result_focus": {
      "score": 0,
      "details": [
        {"criterion": "1.1", "score": 0, "explanation": "..."},
        {"criterion": "1.2", "score": 0, "explanation": "..."},
        {"criterion": "1.3", "score": 0, "explanation": "..."},
        {"criterion": "1.4", "score": 0, "explanation": "..."},
        {"criterion": "1.5", "score": 0, "explanation": "..."}
      ],
      "explanation": "..."
    },
    "tone_attitude": {
      "score": 0,
      "details": [
        {"criterion": "2.1", "score": 0, "explanation": "..."},
        {"criterion": "2.2", "score": 0, "explanation": "..."},
        {"criterion": "2.3", "score": 0, "explanation": "..."},
        {"criterion": "2.4", "score": 0, "explanation": "..."},
        {"criterion": "2.5", "score": 0, "explanation": "..."}
      ],
      "explanation": "..."
    },
    "specificity": {
      "score": 0,
      "details": [
        {"criterion": "3.1", "score": 0, "explanation": "..."},
        {"criterion": "3.2", "score": 0, "explanation": "..."},
        {"criterion": "3.3", "score": 0, "explanation": "..."},
        {"criterion": "3.4", "score": 0, "explanation": "..."},
        {"criterion": "3.5", "score": 0, "explanation": "..."}
      ],
      "explanation": "..."
    },
    "clarity": {
      "score": 0,
      "details": [
        {"criterion": "4.1", "score": 0, "explanation": "..."},
        {"criterion": "4.2", "score": 0, "explanation": "..."},
        {"criterion": "4.3", "score": 0, "explanation": "..."},
        {"criterion": "4.4", "score": 0, "explanation": "..."},
        {"criterion": "4.5", "score": 0, "explanation": "..."}
      ],
      "explanation": "..."
    },
    "recipient_focus": {
      "score": 0,
      "details": [
        {"criterion": "5.1", "score": 0, "explanation": "..."},
        {"criterion": "5.2", "score": 0, "explanation": "..."},
        {"criterion": "5.3", "score": 0, "explanation": "..."},
        {"criterion": "5.4", "score": 0, "explanation": "..."},
        {"criterion": "5.5", "score": 0, "explanation": "..."}
      ],
      "explanation": "..."
    },
    "future_orientation": {
      "score": 0,
      "details": [
        {"criterion": "6.1", "score": 0, "explanation": "..."},
        {"criterion": "6.2", "score": 0, "explanation": "..."},
        {"criterion": "6.3", "score": 0, "explanation": "..."},
        {"criterion": "6.4", "score": 0, "explanation": "..."},
        {"criterion": "6.5", "score": 0, "explanation": "..."}
      ],
      "explanation": "..."
    }
  },
  "total_score": 0,
  "strengths": ["...", "...", "..."],
  "improvement_areas": ["...", "...", "..."],
}
```

Each category score is the sum of the scores of its subcategory items. The total score is the sum of all category scores.
Strengths (strengths) are areas with high scores, and improvement areas (improvement_areas) are areas with low scores.
"""
