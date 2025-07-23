'''
모델 설정 관련 내용
- 모델명 및 토큰 제한 등의 설정을 중앙에서 관리
- 모델 변경 시 이 파일만 수정하면 전체 시스템에 반영됨
'''

# Claude 모델 설정
CLAUDE_MODEL = "claude-sonnet-4-20250514"  # 기본 모델 설정
CLAUDE_TEMPERATURE = 0.0  # 일관된 결과를 위해 낮은 온도 설정

# GPT 모델 설정
GPT_MODEL = "gpt-4.1-mini"  # 기본 모델 설정
GPT_TEMPERATURE = 0.0  # 일관된 결과를 위해 낮은 온도 설정

# Gemini 모델 설정
GEMINI_MODEL = "gemini-2.5-flash"  # 기본 모델 설정 (gemini-2.5-flash 사용)
GEMINI_MODEL_COREVALUE = "gemini-2.5-flash-lite" # 핵심가치 추천용
GEMINI_TEMPERATURE = 0.0  # 일관된 결과를 위해 낮은 온도 설정


# 전체 모델 토큰 제한 (효용성을 위해 유지)
MAX_TOKENS = 10000 

# 피드백 생성기 (LangGraph Optimizer) 설정
FEEDBACK_OPTIMIZER_MAX_ITERATIONS = 2
FEEDBACK_OPTIMIZER_REWRITE_THRESHOLD_SCORE = 25 
