# 피드백 스코어링 프롬프트 패키지

# 아래 import는 필요한 모듈이 없어서 주석 처리함
# from src.prompts.scoring.base_prompts import (
#     SCORING_CATEGORIES,
#     SCORING_CRITERIA,
#     SCORE_INTERPRETATION,
#     RESPONSE_SCHEMA
# )
from src.prompts.scoring.gpt.gpt_prompts_eng_v4 import (
    SYSTEM_INSTRUCTION,
    SCORING_PROMPT_TEMPLATE
)

__all__ = [
    # 기본 프롬프트 요소 - 현재 사용하지 않음
    # 'SCORING_CATEGORIES',
    # 'SCORING_CRITERIA',
    # 'SCORE_INTERPRETATION',
    # 'RESPONSE_SCHEMA',
    
    # 프롬프트
    'SYSTEM_INSTRUCTION',
    'SCORING_PROMPT_TEMPLATE'
]
