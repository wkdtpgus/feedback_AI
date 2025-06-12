"""
피드백 스코어링 시스템 설정
이 모듈은 일관된 피드백 평가를 위한 기준과 설정을 정의합니다.
- 평가 기준
- 점수 체계
- api호출 시 사용할 프롬프트 정의
"""

# 모델 설정
GPT_MODEL = "gpt-4.1-mini"  # OpenAI GPT 모델
# CLAUDE_MODEL = "claude-3-sonnet-20240229"  # Anthropic Claude 모델 (주석 해제하여 사용)

# 모델 옵션
DEFAULT_TEMPERATURE = 0.0  # 일관된 결과를 위해 낮은 온도 설정

# 모델별 토큰 제한
GPT_MODEL_TOKEN_LIMITS = {
    "gpt-4.1-mini": 8192,
    "gpt-4": 8192,
    "gpt-4-turbo": 128000,
    "gpt-3.5-turbo": 16385
}