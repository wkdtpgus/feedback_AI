# Orblit_AI 코드 컨벤션

이 문서는 Orblit_AI 프로젝트에서 팀원 간 일관된 코드 스타일과 협업을 위해 작성된 가이드입니다.

## 목차

- [일반 규칙](#일반-규칙)
- [프로젝트 구조](#프로젝트-구조)
- [모델 설정 중앙화](#모델-설정-중앙화)
- [파일 및 디렉토리 네이밍](#파일-및-디렉토리-네이밍)
- [네이밍 컨벤션](#네이밍-컨벤션)
- [코드 포맷팅](#코드-포맷팅)
- [임포트 방식](#임포트-방식)
- [주석](#주석)
- [예외 처리](#예외-처리)
- [테스트](#테스트)
- [문서화](#문서화)

---

## 일반 규칙

- **PEP 8** 스타일 가이드를 기본으로 따릅니다.
- **black**, **isort**, **flake8**을 사용하여 코드 스타일을 자동으로 관리합니다.
- 최대 줄 길이는 **88자**로 제한합니다 (black 기본값).
- 불필요한 import는 제거합니다.
- 함수와 클래스는 **단일 책임 원칙**을 따라야 합니다.
- 코드 중복은 피하고 재사용 가능한 함수/클래스로 분리합니다.

## 프로젝트 구조

현재 Orblit_AI 프로젝트는 다음과 같은 구조로 구성되어 있습니다:

```
Orblit_AI/
│── src/                       # 소스 코드
│   ├── config/                # 설정 파일
│   │   └── config.py          # 통합 설정 (모델 설정 중앙화)
│   ├── data/                  # 데이터 관련 파일
│   │   └── feedback_scores_log/ # 피드백 점수 로그 저장
│   ├── models/                # 모델 관련 코드
│   │   └── scoring_engine/    # 피드백 스코어링 엔진
│   │       ├── Claude/        # Claude 모델 스코어링 구현
│   │       └── GPT/           # GPT 모델 스코어링 구현(추후 구현 예정)
│   ├── prompts/               # 프롬프트 템플릿
│   │   └── scoring/           # 스코어링 관련 프롬프트
│   │       ├── gpt/           # GPT 모델용 프롬프트
│   │       └── claude/        # Claude 모델용 프롬프트
│   ├── utils/                 # 유틸리티 함수(아직 미사용)
│   └── web/                   # 웹 애플리케이션
│       ├── main.py             # Streamlit 웹 애플리케이션
│       ├── .streamlit/          # Streamlit 설정 파일
│       └── pages/               # Streamlit 페이지
├── docs/                      # 문서
│   └── CODE_CONVENTION.md    # 코드 컨벤션 가이드
├── .env                       # 환경 변수 파일 (비공개)
└── README.md                  # 프로젝트 설명
```

### 파일 구성 원칙

- 각 파일은 하나의 주요 기능/클래스에 집중해야 합니다.
- 파일 크기가 300줄을 초과하면 분리를 고려하세요.
- 기능별로 디렉토리를 구분하여 관리합니다.

## 파일 및 디렉토리 네이밍

### 디렉토리 네이밍

| 디렉토리 유형 | 네이밍 규칙 | 예시 |
|------------|------------|------|
| 기능/도메인 | `snake_case` | `scoring_engine`, `feedback_analysis` |
| 모델명 | `PascalCase` | `Claude`, `GPT` |
| 기본 구조 | 짧은 이름 | `src`, `docs`, `tests`, `data` |

### 파일 네이밍

| 파일 유형 | 네이밍 규칙 | 예시 |
|------------|------------|------|
| 모듈 파일 | `snake_case.py` | `claude_scorer.py`, `run_claude_scorer.py` |
| 설정 파일 | `snake_case.py` | `config.py` |
| 웹 애플리케이션 | `snake_case.py` | `main.py` |
| 인터페이스/추상 클래스 | `base_또는 abstract_` 접두어 | `base_scorer.py`, `abstract_scorer.py` |
| 테스트 파일 | `test_<모듈명>.py` | `test_scorer.py`, `test_config.py` |

## 모델 설정 중앙화

프로젝트에서는 모델 설정을 중앙화하여 관리합니다. 이를 통해 모델 변경 시 config.py 파일만 수정하면 전체 시스템에 반영되도록 구현했습니다.

### 중앙화된 설정 구조

```python
# src/config/config.py

# Claude 모델 설정
CLAUDE_MODEL = "claude-sonnet-4-20250514"
CLAUDE_TEMPERATURE = 0.0

# GPT 모델 설정
GPT_MODEL = "gpt-4.1-mini"
GPT_TEMPERATURE = 0.0

# 모델별 토큰 제한
CLAUDE_TOKEN_LIMITS = {
    "claude-sonnet-4-20250514": 8192,
    "claude-3-haiku-20240307": 4000,
    # 추가 Claude 모델
}

GPT_TOKEN_LIMITS = {
    "gpt-4.1-mini": 4096,
    "gpt-4o": 8192,
    # 추가 GPT 모델
}

# 호환성을 위한 통합 토큰 제한
MODEL_TOKEN_LIMITS = {**CLAUDE_TOKEN_LIMITS, **GPT_TOKEN_LIMITS}
```

### 중앙화된 설정 사용

```python
# 설정 가져오기
from src.config.config import CLAUDE_MODEL, CLAUDE_TEMPERATURE, CLAUDE_TOKEN_LIMITS

# 클래스에서 사용
class ClaudeFeedbackScorer:
    # 클래스 변수로 할당
    TOKEN_LIMITS = CLAUDE_TOKEN_LIMITS
    
    def __init__(self, model_name=CLAUDE_MODEL, max_tokens=None):
        # 중앙화된 설정 사용
        self.llm = ChatAnthropic(
            model_name=model_name, 
            max_tokens=max_tokens, 
            temperature=CLAUDE_TEMPERATURE
        )
```

### 모델별 프롬프트 구분

현재 프로젝트에서는 다음과 같이 모델별로 프롬프트를 구분하여 관리합니다:

```
src/prompts/
├── scoring/
    ├── gpt/
    └── claude/
```

## 네이밍 컨벤션

### 변수 및 함수

| 유형 | 네이밍 규칙 | 예시 |
|------------|------------|------|
| 변수명 | `snake_case` | `user_feedback`, `mbti_type` |
| 함수명 | `snake_case` | `process_feedback()`, `calculate_score()` |
| 상수 | `UPPER_SNAKE_CASE` | `MAX_SCORE`, `DEFAULT_THRESHOLD` |
| 비공개 변수/함수 | `_leading_underscore` | `_internal_helper()` |

### 클래스

| 유형 | 네이밍 규칙 | 예시 |
|------------|------------|------|
| 클래스명 | `PascalCase` | `FeedbackProcessor`, `MbtiAnalyzer` |
| 메서드명 | `snake_case` | `process_input()`, `get_score()` |
| 비공개 메서드 | `_leading_underscore` | `_validate_input()`, `_parse_data()` |

### 약어 사용

| 유형 | 네이밍 규칙 | 예시 |
|------------|------------|------|
| 일반 변수/함수의 약어 | 소문자로 통일 | `http_request`, `json_data` |
| 클래스의 약어 | PascalCase 유지 | `HttpRequest`, `JsonParser` |

## 코드 포맷팅

### 들여쓰기

- 탭을 사용하여 들여쓰기를 합니다 (4칸 스페이스 대신).
- 현재 프로젝트에서는 탭 사용을 권장하여 코드 가독성과 일관성을 유지합니다.
- 함수 인자가 여러 줄에 걸칠 경우 첫 줄 뒤에 탭을 넣거나 괄호에 맞춰 들여씁니다.

```python
# 좋은 예 (탭 사용)
def long_function_name(
	var_one, var_two, var_three,
	var_four):
	print(var_one)
```

### 줄 바꿈

- 연산자 앞에서 줄을 바꿉니다.
- 괄호/브래킷/중괄호 안의 요소들은 첫 줄에 요소가 있으면 내부 요소에 맞춰 정렬합니다.

```python
# 좋은 예
items = [
    'item1', 'item2', 'item3',
    'item4', 'item5'
]

# 또는
items = ['item1', 'item2', 'item3',
         'item4', 'item5']
```

### 공백

- 연산자 앞뒤, 콤마 뒤에 공백을 넣습니다.
- 함수 정의/호출의 괄호 앞에는 공백을 넣지 않습니다.
- 키워드 인자 할당(=)의 앞뒤에는 공백을 넣지 않습니다.

```python
# 좋은 예
x = 1
y = 2
long_variable = 3
result = x + y * long_variable
function_call(arg1, arg2, kwarg1=value1)
```

## 임포트 방식

### 기본 원칙

- 절대 경로 임포트를 사용합니다: `from src.config.config import CLAUDE_MODEL`
- 상대 경로 임포트는 같은 패키지 내에서만 사용합니다: `from .claude_scorer import ClaudeFeedbackScorer`
- 순환 임포트(circular import)를 방지하기 위해 임포트 구조를 신중하게 설계합니다.

### 현재 프로젝트 방식

- 현재 프로젝트에서는 `sys.path.append`를 사용하여 경로를 추가하는 경우가 있지만, 점진적으로 Python 모듈 시스템을 활용하는 방향으로 전환합니다.

```python
# 절대 경로 임포트 사용
from src.config.config import CLAUDE_MODEL, CLAUDE_TEMPERATURE, MODEL_TOKEN_LIMITS

# 같은 패키지 내에서 상대 경로 임포트 사용
from .claude_scorer import ClaudeFeedbackScorer
```

현재 프로젝트에서는 다음과 같은 방식으로 경로를 추가하는 경우가 있지만, 점진적으로 개선할 예정입니다:

```python
import os
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..")))
```

## 주석

- 코드가 "무엇"을 하는지가 아니라 "왜" 그렇게 하는지 설명합니다.
- 주석은 항상 최신 상태로 유지합니다.
- 복잡한 알고리즘이나 비즈니스 로직에는 반드시 주석을 추가합니다.


### 코드 설명 주석

현재 프로젝트에서는 중요한 로직이나 복잡한 과정에 대해 한글로 상세한 주석을 달아 이해도를 높이고 있습니다.

```python
# 템플릿 처리 함수 호출
processed_template = process_template_for_langchain(prompt_template)
    
# JSON 중괄호를 이스케이프 처리하여 LangChain의 변수 치환 문법과 충돌하지 않도록 함
```

## 예외 처리

- 구체적인 예외를 사용합니다 (`Exception` 대신 `ValueError`, `TypeError` 등).
- 예외 메시지는 명확하고 유용한 정보를 제공해야 합니다.
- 예외를 잡을 때는 가능한 좁은 범위의 코드 블록을 사용합니다.

```python
try:
    mbti_score = calculate_mbti_score(user_input)
except ValueError as e:
    logger.error(f"입력 값 오류: {e}")
    raise ValueError(f"MBTI 계산 중 오류 발생: {e}")
```

## 테스트

- 테스트는 tests 파일에서 진행합니다.

## 문서화

- 프로젝트 구조와 코드 컨벤션은 `docs/CODE_CONVENTION.md`에 문서화합니다.
- 모델 설정은 중앙화된 `src/config/config.py`에서 관리합니다.
- 프롬프트 템플릿은 모델별로 구분하여 `src/prompts/scoring/` 디렉토리에 저장합니다.
- 피드백 점수 결과는 `data/feedback_scores_log/` 디렉토리에 JSON 형식으로 저장합니다.
- `README.md` 파일에는 프로젝트 개요, 설치 방법, 기본 사용법을 포함합니다.

---

이 코드 컨벤션은 프로젝트의 발전에 따라 지속적으로 업데이트됩니다.