# FeedBack Scoring MBTI AI

피드백 품질을 객관적으로 평가하고 MBTI 유형에 맞게 최적화하는 AI 기반 피드백 개선 시스템입니다.

## 프로젝트 개요

Orblit AI는 매니저가 작성한 피드백을 분석하여 품질을 점수화하고, 받는 사람의 MBTI 성격 유형에 맞게 조정하는 시스템입니다. 이를 통해 더 효과적이고 개인화된 피드백 문화를 조성합니다.

### 주요 기능

1. **피드백 품질 평가**: 피드백의 목표 중심성, 구체성, 균형성, 성장 지향성 등 다양한 기준으로 점수화 (진행중)
2. **MBTI 맞춤형 피드백 변환**: 수신자의 MBTI 유형을 고려한 최적의 커뮤니케이션 방식으로 피드백 재구성
3. **웹 기반 인터페이스**: Streamlit을 활용한 사용자 친화적 웹 애플리케이션 제공 (진행중)

## 기술 스택

- **언어**: Python 3.11
- **AI 모델**: Anthropic Claude API, OpenAI GPT API
- **웹 프레임워크**: Streamlit
- **의존성 관리**: Poetry
- **환경 변수 관리**: python-dotenv

## 프로젝트 구조

```
Orblit_AI/
│── src/                       # 소스 코드
│   ├── config/                # 설정 파일
│   │   └── config.py          # 통합 설정 (모델 설정 중앙화)
│   ├── data/                  # 데이터 관련 파일
│   │   └── feedback_scores_log/ # 피드백 점수 로그 저장
│   ├── models/                # 모델 관련 코드
│   │   └── scoring_engine/    # 피드백 스코어링 엔진
│   │       ├── claude/        # Claude 모델 스코어링 구현
│   │       └── gpt/           # GPT 모델 스코어링 구현
│   ├── prompts/               # 프롬프트 템플릿
│   │   └── scoring/           # 스코어링 관련 프롬프트
│   │       ├── claude/        # Claude 모델용 프롬프트
│   │       └── gpt/           # GPT 모델용 프롬프트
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

## 설치 및 실행

### 필수 요구사항

- Python 3.11 이상
- Poetry (의존성 관리)
- Anthropic Claude API 키 (claude-sonnet-4-20250514 모델 사용)
- OpenAI API 키 (gpt-4.1-mini 모델 사용)

### 설치 방법

```bash
# 저장소 복제
git clone https://github.com/reversemountain-dev-team/Orblit_AI.git
cd Orblit_AI

# 의존성 설치
pip install -r requirements.txt

# 환경 변수 설정
# .env 파일에 API 키 설정
# ANTHROPIC_API_KEY=your_api_key
# OPENAI_API_KEY=your_api_key
```

### 실행 방법

```bash
poetry run python src/main.py
```

## 협업 가이드라인

### 브랜치 전략

- `main`: 안정적인 릴리스 버전
- `dev2`: 개발 중인 코드 통합
- 기능 브랜치: `feature/기능명`
- 버그 수정: `bugfix/버그명`

### 개발 워크플로우

1. 이슈 생성 및 할당
2. 기능 브랜치 생성 (`git checkout -b feature/기능명`)
3. 코드 개발 및 테스트
4. Pull Request 생성
5. 코드 리뷰 및 승인
6. `dev2` 브랜치에 병합 (수정예정)
7. 정기적으로 `dev2`에서 `main`으로 병합 (수정예정)

## 문서화

- 코드 컨벤션 및 개발 가이드라인은 [CODE_CONVENTION.md](docs/CODE_CONVENTION.md)를 참조하세요.
- 모든 함수와 클래스에는 한글 docstring을 작성합니다.
- 주석은 코드의 '이유'를 설명하는 데 중점을 둡니다.

## 라이센스

이 프로젝트는 비공개 소프트웨어로, 모든 권리는 reversemountain-dev-team에 있습니다.
