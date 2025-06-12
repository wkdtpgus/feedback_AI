"""
Feedback Scoring Prompts for GPT Model (v3)
This module imports scoring criteria from the central configuration and formats them for GPT prompts.
"""

import json
from src.config.scoring_config import SCORING_CRITERIA, SCORE_INTERPRETATION

# System message for GPT model (role assignment, scoring system and response format instructions)
SYSTEM_INSTRUCTION = """You are an expert in objectively evaluating feedback quality. Please evaluate the given feedback accurately and consistently according to the specified criteria.

Each subcategory item is scored as either 0 or 1 point, with a maximum of 5 points per category. The total score is the sum of all 6 categories, with a maximum of 30 points.

You must respond in JSON format and provide concise and clear explanations for each score. In particular, you must specify concrete evidence for why each subcategory item received 0 or 1 point. Do not use generic phrases like 'explanation not found'."""


def generate_scoring_prompt(feedback_text):
    """
    Generate a complete scoring prompt with the feedback text and evaluation criteria.
    
    Args:
        feedback_text (str): The feedback text to be evaluated
        
    Returns:
        str: Complete prompt with feedback and evaluation criteria
    """
    prompt = """
You are an expert in objectively evaluating feedback quality.

# Feedback to evaluate:
{feedback}

# Evaluation criteria:
Please evaluate the feedback according to the following 6 main categories and 5 subcriteria for each category.
"""
    
    # Add category descriptions
    for category_key, category_data in SCORING_CRITERIA.items():
        category_name = category_data['name']
        category_desc = category_data['description']
        prompt += f"\n## {category_name}\n"
        prompt += f"{category_desc}\n\n"
        
        # Add subcriteria
        if 'subcriteria' in category_data:
            prompt += "Subcriteria:\n"
            for sub_key, sub_data in category_data['subcriteria'].items():
                sub_name = sub_data['name']
                sub_desc = sub_data['description']
                prompt += f"- {sub_name}: {sub_desc}\n"
            prompt += "\n"
    
    # Add scoring instructions
    prompt += """
# Scoring instructions:
- For each subcriterion, assign a score of 1 if it is present in the feedback, or 0 if it is not.
- For each category, the score is the sum of its subcriteria scores (maximum 5 points).
- The total score is the sum of all category scores (maximum 30 points).

# Response format:
Please provide your evaluation in JSON format with the following structure:
```json
{
  "categories": [
    {
      "name": "Category Name",
      "score": X,
      "subcriteria": [
        {"name": "Subcriterion Name", "score": 0 or 1, "explanation": "Brief explanation with evidence"},
        ...
      ]
    },
    ...
  ],
  "total_score": XX,
  "interpretation": "Overall interpretation of the feedback quality"
}
```
"""
    
    # Replace the feedback placeholder
    return prompt.replace("{feedback}", feedback_text)


def get_score_interpretation(score):
    """
    Get the interpretation for a given total score.
    
    Args:
        score (int): The total score (0-30)
        
    Returns:
        str: Interpretation of the score
    """
    for range_str, interpretation in SCORE_INTERPRETATION['total_levels'].items():
        min_score, max_score = map(int, range_str.split('-'))
        if min_score <= score <= max_score:
            return interpretation
    return "Score interpretation not available"


def get_category_interpretation(score):
    """
    Get the interpretation for a given category score.
    
    Args:
        score (int): The category score (0-5)
        
    Returns:
        str: Interpretation of the score
    """
    return SCORE_INTERPRETATION['category_levels'].get(str(score), "Score interpretation not available")


def get_criteria_as_json():
    """
    Return the scoring criteria in JSON format for use in prompts.
    
    Returns:
        str: JSON string of scoring criteria
    """
    return json.dumps(SCORING_CRITERIA, ensure_ascii=False, indent=2)


def get_criteria_as_markdown():
    """
    Return the scoring criteria in Markdown format for use in prompts.
    
    Returns:
        str: Markdown formatted scoring criteria
    """
    md = "# Feedback Evaluation Criteria\n\n"
    
    for category_key, category_data in SCORING_CRITERIA.items():
        md += f"## {category_data['name']}\n"
        md += f"{category_data['description']}\n\n"
        
        if 'subcriteria' in category_data:
            for sub_key, sub_data in category_data['subcriteria'].items():
                md += f"### {sub_data['name']}\n"
                md += f"{sub_data['description']}\n\n"
    
    return md
