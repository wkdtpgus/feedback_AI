# 피드백 스코어링 프롬프트 패키지

from src.prompts.scoring.base_prompts import (
    SCORING_CATEGORIES,
    SCORING_CRITERIA,
    SCORE_INTERPRETATION,
    RESPONSE_SCHEMA
)
from src.prompts.scoring.gpt.gpt_prompts import (
    SYSTEM_INSTRUCTION,
    SCORING_PROMPT_TEMPLATE
)

__all__ = [
    # 기본 프롬프트 요소
    'SCORING_CATEGORIES',
    'SCORING_CRITERIA',
    'SCORE_INTERPRETATION',
    'RESPONSE_SCHEMA',
    
    # 프롬프트
    'SYSTEM_INSTRUCTION',
    'SCORING_PROMPT_TEMPLATE'
]
