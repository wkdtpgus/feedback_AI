# FastAPI 서버 설정 및 실행 가이드

## 개요

이 문서는 피드백 스코어링 및 최적화를 위한 FastAPI 서버 설정과 실행 방법을 설명합니다.

## 필수 조건

1. **Python 3.11**: Poetry로 관리되는 프로젝트입니다.
2. **Google API Key**: Gemini 모델 사용을 위해 필요합니다.
3. **Poetry**: 의존성 관리를 위해 필요합니다.

## 설정 단계

### 1. 환경 변수 설정

프로젝트 루트에 `.env` 파일을 생성하고 다음 내용을 추가하세요:

```env
# Google Cloud Vertex AI 설정
GOOGLE_CLOUD_PROJECT=your_google_cloud_project_id
GOOGLE_CLOUD_LOCATION=us-central1
GOOGLE_GENAI_USE_VERTEXAI=true
GOOGLE_APPLICATION_CREDENTIALS=path/to/your/service-account-key.json

# LangSmith (선택사항 - 디버깅용)
LANGSMITH_API_KEY=your_langsmith_api_key_here
LANGSMITH_PROJECT=feedback-scoring-mbti-ai
LANGSMITH_TRACING=true
```

**중요**: Google Cloud 서비스 계정 키 파일이 필요합니다. 
1. [Google Cloud Console](https://console.cloud.google.com/)에서 서비스 계정을 생성
2. JSON 키 파일을 다운로드
3. `GOOGLE_APPLICATION_CREDENTIALS`에 해당 파일의 경로를 설정

### 2. 의존성 설치

```bash
# Poetry를 사용하여 의존성 설치
poetry install

# 또는 pip를 사용하는 경우
pip install fastapi uvicorn python-dotenv
```

### 3. 서버 실행

다음 중 하나의 방법으로 서버를 실행할 수 있습니다:

#### 방법 1: 실행 스크립트 사용 (권장)

```bash
python run_api_server.py
```

#### 방법 2: Poetry 환경에서 실행

```bash
poetry run python run_api_server.py
```

#### 방법 3: 직접 uvicorn 실행

```bash
uvicorn api_server:app --host 0.0.0.0 --port 8000 --reload
```

## API 엔드포인트

서버가 실행되면 다음 엔드포인트를 사용할 수 있습니다:

### 1. 피드백 점수 계산

```http
POST http://localhost:8000/api/score-feedback
Content-Type: application/json

{
    "feedback_text": "피드백 내용",
    "recipient_id": "park_ji_hoon"  // 선택사항
}
```

**응답 예시:**
```json
{
    "final_score": 18,
    "categories": [
        {
            "category": "Goal and Outcome Focus",
            "scores": [0, 1, 0, 1, 1],
            "total_score": 3
        }
    ],
    "summary": "개선 포인트 요약",
    "status": "success"
}
```

### 2. 피드백 최적화

```http
POST http://localhost:8000/api/optimize-feedback
Content-Type: application/json

{
    "feedback_text": "피드백 내용",
    "recipient_id": "park_ji_hoon"  // 선택사항
}
```

**응답 예시:**
```json
{
    "original_feedback": "원본 피드백",
    "original_score": 15,
    "optimized_feedback": "최적화된 피드백",
    "optimized_score": 22,
    "comparison": [],
    "iterations": 2,
    "status": "success"
}
```

### 3. 사용자 컨텍스트 조회

```http
GET http://localhost:8000/api/user-context/{user_id}
```

## 웹 인터페이스

서버가 실행되면 웹 브라우저에서 다음 주소로 접속할 수 있습니다:

- **API 문서**: http://localhost:8000/docs (Swagger UI)
- **웹 인터페이스**: `src/web/index-optimized.html` 파일을 브라우저에서 열기

## 문제 해결

### 1. Google Cloud 환경 변수 오류

```
❌ Missing required environment variables: GOOGLE_CLOUD_PROJECT, GOOGLE_APPLICATION_CREDENTIALS
```

- `.env` 파일에 다음 변수들이 올바르게 설정되어 있는지 확인하세요:
  - `GOOGLE_CLOUD_PROJECT`: Google Cloud 프로젝트 ID
  - `GOOGLE_CLOUD_LOCATION`: 지역 (예: us-central1)  
  - `GOOGLE_APPLICATION_CREDENTIALS`: 서비스 계정 JSON 키 파일 경로

### 2. 모듈 임포트 오류

```
ModuleNotFoundError: No module named 'src'
```

- 프로젝트 루트 디렉토리에서 실행하고 있는지 확인하세요.
- Poetry 환경이 활성화되어 있는지 확인하세요.

### 3. 포트 충돌

```
OSError: [Errno 48] Address already in use
```

- 8000 포트가 이미 사용 중인 경우, 다른 포트를 사용하거나 기존 프로세스를 종료하세요.

## 개발 참고사항

- 서버는 `--reload` 옵션으로 실행되어 코드 변경 시 자동으로 재시작됩니다.
- 프론트엔드에서 API 호출 시 CORS 정책에 의해 차단될 수 있으므로, 로컬 서버에서 HTML 파일을 서빙하는 것을 권장합니다.
- 로그는 콘솔에 출력되며, 디버깅에 유용한 정보를 제공합니다.

## 보안 주의사항

- **프로덕션 환경**에서는 `allow_origins=["*"]`를 특정 도메인으로 제한하세요.
- API Key와 같은 민감한 정보는 절대 코드에 하드코딩하지 마세요.
- `.env` 파일은 `.gitignore`에 추가하여 버전 관리에서 제외하세요.