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

# 모델별 최대 토큰 제한
# Claude 모델 토큰 제한
CLAUDE_MODEL_TOKEN_LIMITS = {
    "claude-3-haiku-20240307": 4096,
    "claude-3-sonnet-20240229": 8192,
    "claude-sonnet-4-20250514": 8192,
    "claude-3-opus-20240229": 16384,
}

# GPT 모델 토큰 제한
GPT_MODEL_TOKEN_LIMITS = {
    "gpt-3.5-turbo": 4096,
    "gpt-4": 8192,
    "gpt-4.1-mini": 8192,
    "gpt-4-turbo": 16384,
    "gpt-4o": 32768
}

# 전체 모델 토큰 제한 (효용성을 위해 유지)
MODEL_TOKEN_LIMITS = {**CLAUDE_MODEL_TOKEN_LIMITS, **GPT_MODEL_TOKEN_LIMITS}
