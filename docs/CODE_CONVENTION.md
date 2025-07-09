# Orblit AI 코드 컨벤션

이 문서는 Orblit AI 프로젝트의 일관된 코드 스타일과 아키텍처 원칙을 정의하여, 팀원 간의 원활한 협업과 유지보수 효율성 증대를 목표로 합니다.

## 목차

1.  [일반 규칙](#1-일반-규칙)
2.  [프로젝트 구조](#2-프로젝트-구조)
3.  [네이밍 컨벤션](#3-네이밍-컨벤션)
4.  [코딩 스타일 및 포맷팅](#4-코딩-스타일-및-포맷팅)
5.  [LangGraph 개발 가이드](#5-langgraph-개발-가이드)
6.  [설정(Configuration) 관리](#6-설정-관리)
7.  [프롬프트 관리](#7-프롬프트-관리)
8.  [로깅(Logging)](#8-로깅)
9.  [예외 처리](#9-예외-처리)
10. [테스트](#10-테스트)

---

## 일반 규칙

-   **단일 책임 원칙 (SRP):** 모든 클래스와 함수는 하나의 명확한 책임을 가져야 합니다.
-   **관심사의 분리 (SoC):** 설정, 프롬프트, 비즈니스 로직, 유틸리티, 테스트는 명확히 분리합니다.
-   **가독성 우선:** 코드는 실행되기 전에 사람에게 읽혀야 합니다. 항상 명확하고 이해하기 쉬운 코드를 작성합니다.
-   **타입 힌트 적극 사용:** `typing` 모듈을 사용하여 함수의 입력과 출력 타입을 명시하여 코드의 안정성을 높입니다.
-   **불필요한 코드 제거:** 사용하지 않는 함수, 클래스, 변수, 임포트는 즉시 제거하여 코드베이스를 깨끗하게 유지합니다.
-   **유틸리티 분리:** 여러 모듈에서 공통으로 사용될 수 있는 함수는 `src/utils/` 아래의 적절한 파일로 분리하여 재사용성을 높입니다.

---

### 2. 프로젝트 구조

프로젝트는 기능적 역할에 따라 명확하게 분리된 디렉토리 구조를 따릅니다.

```
Orblit_AI/
│
├── data/                      # 데이터 및 결과 파일
│   ├── feedback_generator_debug_runs/ # 피드백 생성기 디버깅 결과
│   └── feedback_scores/       # 모델별 스코어링 로그
│       ├── claude/
│       ├── gemini/
│       └── gpt/
│
├── docs/                      # 프로젝트 관련 문서
│   ├── CODE_CONVENTION.md
│   └── CONTRIBUTING.md
│
├── src/                       # 주요 소스 코드
│   ├── config/                # 전역 설정 관리
│   │   └── config.py
│   │
│   ├── models/                # 핵심 AI 로직
│   │   ├── feedback_generator/  # 피드백 생성 및 최적화
│   │   │   └── langgraph_optimizer.py
│   │   └── feedback_scorer/     # 피드백 평가
│   │       └── feedback_scorer.py
│   │
│   ├── prompts/               # LLM 프롬프트 템플릿
│   │   ├── feedback_rewrite_prompts.py
│   │   └── feedback_scorer_prompts.py
│   │
│   └── utils/                 # 공통 유틸리티 및 스키마
│       ├── debug_utils.py
│       ├── label_translation.py
│       ├── mock_db.py
│       ├── schema.py
│       └── utils.py
│
├── tests/                     # 테스트 코드
│   ├── archive/               # 사용하지 않는 과거 테스트
│   ├── data/                  # 테스트용 데이터
│   ├── feedback_examples.py   # 테스트에 사용될 피드백 예시
│   └── test_feedback_optimization.py
│
├── poetry.lock                # 의존성 버전 고정
├── pyproject.toml             # 프로젝트 메타데이터 및 의존성 관리
└── README.md
```

#### Archive 디렉토리 정책

`archive` 라는 이름의 디렉토리는 더 이상 사용되지 않는 이전 버전의 코드를 보관하는 용도로 사용됩니다. 

-   **참조용:** 이 디렉토리의 파일들은 과거 구현을 참고하기 위한 용도로만 유지됩니다.
-   **수정 금지:** 새로운 기능 개발이나 리팩토링 시 `archive` 내부의 파일은 **수정하거나 현재 코드로 간주해서는 안 됩니다.**
-   **검색 제외:** 코드 검색이나 분석 시 이 디렉토리들은 기본적으로 제외되어야 합니다.

---

### 3. 네이밍 컨벤션

| 종류 | 규칙 | 예시 |
| :--- | :--- | :--- |
| **디렉토리** | `snake_case` | `feedback_generator`, `utils` |
| **Python 파일** | `snake_case.py` | `langgraph_optimizer.py`, `schema.py` |
| **클래스** | `PascalCase` | `FeedbackOptimizer`, `GeminiFeedbackScorer` |
| **함수/메서드** | `snake_case()` | `run()`, `score_feedback()` |
| **내부 함수/메서드** | `_`로 시작 | `_create_graph()`, `_prepare_initial_state()` |
| **상수** | `UPPER_SNAKE_CASE` | `MAX_ITERATIONS`, `GEMINI_MODEL` |
| **Enum 클래스** | `PascalCase` | `GraphNodes` |
| **Enum 멤버** | `UPPER_SNAKE_CASE` | `SCORE_FEEDBACK`, `REWRITE_FEEDBACK` |
| **변수** | `snake_case` | `initial_state`, `user_id` |

---

### 4. 코딩 스타일 및 포맷팅

-   **기본:** **PEP 8** 스타일 가이드를 준수합니다.
-   **포매터:** **`black`** (코드 포맷팅), **`isort`** (import 정렬)를 사용하여 코드 스타일을 일관되게 유지합니다. 커밋 전에 항상 포매터를 실행하는 것을 권장합니다.
-   **최대 줄 길이:** 100자 내외로 유연하게 관리하되, 가독성을 최우선으로 고려합니다.
-   **임포트:** 라이브러리, 외부 모듈, 내부 모듈 순으로 그룹화하여 정렬합니다 (`isort`가 자동 처리). 절대 경로 임포트를 원칙으로 합니다.
    ```python
    # 1. 표준 라이브러리
    import json
    import logging
    
    # 2. 서드파티 라이브러리
    from langchain_core.prompts import ChatPromptTemplate
    
    # 3. 내부 모듈
    from src.config.config import GEMINI_MODEL
    from src.utils.schema import FeedbackOptimizationState
    ```
-   **주석:** 
    -   코드가 "무엇"을 하는지보다 **"왜"** 그렇게 작성되었는지 설명하는 데 집중합니다. 복잡한 비즈니스 로직이나 특정 결정의 배경에 대해 주석을 답니다.
    -   명백한 코드를 설명하는 주석(e.g. `i = i + 1  # i를 1 증가시킴`)이나, 사용하지 않아 주석 처리된 코드 블록은 남기지 않고 제거합니다.

---

### 5. LangGraph 개발 가이드

`FeedbackOptimizer`와 같이 LangGraph를 사용하는 컴포넌트는 다음 원칙을 따릅니다.

-   **상태 객체 (State):**
    -   워크플로우 전체에서 사용되는 데이터는 `src/utils/schema.py`에 `TypedDict` 또는 Pydantic 모델로 명확히 정의합니다.
    -   상태 객체는 데이터의 유일한 진실 공급원(Single Source of Truth) 역할을 합니다.
-   **노드 (Node):**
    -   각 노드는 클래스의 내부 메서드(`_`로 시작)로 구현하며, 명확한 단일 책임을 가집니다. (예: `_score_feedback`, `_rewrite_feedback`)
    -   노드는 입력으로 `state`를 받고, 처리 후 **복사된** `state` 객체 (`state.copy()`)를 수정하여 반환합니다. 이는 상태의 불변성을 유지하고 부작용을 방지합니다.
-   **엣지 (Edge):**
    -   노드 간의 흐름을 정의합니다.
    -   조건부 분기는 `_should_rewrite`와 같이 별도의 엣지 함수로 구현하여 분기 로직을 명확히 합니다.
-   **그래프 생성:**
    -   `_create_graph`와 같은 별도 메서드에서 노드와 엣지를 조합하여 그래프를 생성하고 컴파일합니다. 이 메서드는 `__init__`에서 호출되어 인스턴스 생성 시점에 그래프가 준비되도록 합니다.

---

### 6. 설정(Configuration) 관리

-   모든 전역 설정 (모델 이름, 온도, 임계값 등)은 `src/config/config.py`에서 관리합니다.
-   설정 변수는 `UPPER_SNAKE_CASE`를 따릅니다.
-   관련 설정들은 접두사를 사용하여 그룹화합니다. (예: `FEEDBACK_OPTIMIZER_MAX_ITERATIONS`)
-   API 키와 같은 민감 정보는 `.env` 파일에 저장하고, 코드에서는 `os.getenv()`를 통해 접근합니다. `.env` 파일은 Git 추적에서 제외합니다.

---

### 7. 프롬프트 관리

-   모든 LLM 프롬프트는 `src/prompts/` 디렉토리 내의 별도 Python 파일에서 관리합니다.
-   프롬프트는 역할(예: `feedback_rewrite_prompts.py`)에 따라 파일을 분리합니다.
-   프롬프트 내용은 `UPPER_SNAKE_CASE`를 따르는 상수로 정의합니다.
-   F-string이나 `ChatPromptTemplate`을 사용하여 동적 값을 주입합니다.
-   **불필요한 마크업 지양:** 프롬프트 내용에 특정 포맷(e.g., `json`)을 명시하거나 백틱(\`)으로 감싸는 것은 모델의 성능에 영향을 주거나 예측을 제한할 수 있으므로, 꼭 필요한 경우가 아니라면 지양합니다.

---

### 8. 로깅(Logging)

-   Python의 내장 `logging` 모듈을 사용합니다.
-   파일 상단에서 모듈 레벨 로거를 설정합니다. 로거 이름은 모듈의 역할을 나타내는 문자열을 사용합니다.
    ```python
    # 좋은 예
    logger = logging.getLogger("feedback_optimizer")
    
    # 지양
    # logger = logging.getLogger(__name__) 
    ```
-   로그 레벨(INFO, DEBUG, WARNING, ERROR)을 상황에 맞게 사용하여 로그의 중요도를 구분합니다.
-   사용자 입력이나 LLM 결과와 같이 중요한 데이터는 INFO 레벨로 기록하여 흐름 추적을 용이하게 합니다.

---

### 9. 예외 처리

-   LLM API 호출, 파일 I/O 등 외부 시스템과의 연동 지점에는 반드시 `try...except` 블록을 사용하여 예외를 처리합니다.
-   발생한 예외는 로그로 기록하고, 함수의 반환 타입을 `Optional[T]`로 설정하거나 명확한 에러 메시지를 담은 객체를 반환하여 상위 호출자에게 실패를 알립니다.

---

### 10. 테스트

-   주요 비즈니스 로직과 기능은 반드시 `tests/` 디렉토리 아래에 테스트 코드를 작성합니다.
-   테스트 파일명은 `test_` 접두사로 시작합니다. (예: `test_feedback_optimization.py`)
-   `pytest`를 테스트 프레임워크로 사용합니다.
-   외부 API 의존성이 있는 테스트의 경우, `MockDB`나 `unittest.mock`을 사용하여 의존성을 격리하고 테스트의 안정성을 높입니다.
