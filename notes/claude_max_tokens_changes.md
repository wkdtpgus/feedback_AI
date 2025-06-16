# Claude 스코러 개선 내역

## 날짜
2025-06-15

## 변경 목적
1. config 파일에서 max_token 설정을 제거하고 Claude 관련 파일에서 직접 3000으로 지정하여 사용하도록 변경
2. 절대경로 임포트를 정리하여 코드 일관성 향상
3. Pydantic 데이터 모델을 도입하여 GPT 스코러와 유사한 구조로 리팩토링
4. JsonOutputParser와 Pydantic 모델을 통합하여 타입 안전성 및 유지보수성 향상

## 변경 내용 요약

### 1. src/models/scoring_engine/Claude/claude_scorer.py
- config에서 `CLAUDE_MODEL_TOKEN_LIMITS` 임포트 제거
- `TOKEN_LIMITS` 클래스 변수 제거
- `__init__` 메서드에서 max_tokens 기본값을 3000으로 직접 설정
- 모델 제한에 따른 토큰 수 조정 로직 제거
- `ChatAnthropic` 객체 생성 시 max_tokens 값을 3000으로 하드코딩
- 불필요한 `sys` 모듈 임포트 제거
- 프롬프트 템플릿 경로를 절대경로 형식으로 유지
- PydanticOutputParser 대신 JsonOutputParser 사용
- JSON 파싱 결과를 Pydantic 모델로 변환하는 로직 추가
- 오류 처리 개선 및 traceback 모듈 추가

### 2. src/models/scoring_engine/Claude/run_claude_scorer.py
- 명령줄 인자 `--max-tokens`의 기본값을 4000에서 3000으로 변경
- 불필요한 `sys.path` 설정 코드 제거

### 3. src/config/config.py
- `CLAUDE_MODEL_TOKEN_LIMITS` 딕셔너리 제거
- "Claude 모델 토큰 제한" 주석 제거

### 4. app.py
- `ClaudeFeedbackScorer` 초기화 시 `max_tokens=3000` 매개변수 추가
- 임포트 구문 정리 및 간소화
- `sys.time.sleep` 오류를 `time.sleep`으로 수정
- `time` 모듈 임포트 추가

### 5. src/models/scoring_engine/Claude/structure.py
- Pydantic 기반 데이터 모델 추가 (ItemScore, CategoryScore, ClaudeFeedbackResult, ClaudeResponse)
- GPT 스코러와 유사한 구조로 데이터 모델링
- 점수 계산 및 요약을 위한 유틸리티 메서드 구현

## 변경 이유
- 코드 간소화: 토큰 제한을 중앙에서 관리하는 대신 Claude 관련 파일에서 직접 설정하여 코드 복잡성 감소
- 유지보수 용이성: 토큰 수 변경 시 Claude 관련 파일만 수정하면 되도록 개선
- 타입 안전성: Pydantic 모델을 사용하여 데이터 구조 검증 및 타입 안전성 향상
- 코드 일관성: GPT 스코러와 유사한 구조로 리팩토링하여 프로젝트 전체의 일관성 향상
- 오류 처리 개선: 구체적인 오류 메시지 및 로깅을 통한 디버깅 용이성 향상

## 영향 범위
- Claude 스코러 관련 기능에만 영향을 미치며, 다른 기능에는 영향 없음
- 기존 토큰 제한 로직이 제거되어 모델별 최대 토큰 제한 체크 기능은 더 이상 작동하지 않음
- 출력 데이터 구조가 Pydantic 모델을 기반으로 하여 더 일관되고 예측 가능한 형태로 변경됨
- JsonOutputParser와 Pydantic 모델을 함께 사용하여 파싱 실패 시 fallback 메커니즘 구현

## 테스트 방법
1. Claude 스코러 실행: `python -m src.models.scoring_engine.Claude.run_claude_scorer`
2. 로그에서 max_tokens=3000 설정 확인
3. 다양한 피드백 텍스트로 정상 작동 여부 확인
4. 웹 애플리케이션 실행: `streamlit run app.py`
5. 웹 UI에서 피드백 분석 기능 테스트

## GPT 모델 지원 추가 (2025-06-16)

### 변경 내용
1. app.py 파일에 GPT 모델 지원 기능 추가
   - 모델 타입 선택 옵션 추가 (Claude/GPT)
   - GPT 모델 선택 리스트 추가 (GPT_MODEL, gpt-4, gpt-4-turbo, gpt-4o, gpt-3.5-turbo)
   - 모델 타입에 따른 스코러 초기화 및 결과 처리 로직 분리

2. API 키 검증 개선
   - ANTHROPIC_API_KEY와 OPENAI_API_KEY 모두 확인
   - 누락된 API 키가 있을 경우 목록으로 표시

3. 결과 처리 로직 개선
   - GPT 스코러의 FeedbackScoreResult 객체를 Claude 형식으로 변환
   - 카테고리 점수와 세부 항목을 Claude 형식에 맞게 구성
   - 오류 처리 개선 (모델 타입에 따라 다른 오류 메시지 처리)

### 테스트 방법
1. 환경 변수 설정 확인: ANTHROPIC_API_KEY와 OPENAI_API_KEY 모두 설정
2. 웹 애플리케이션 실행: `streamlit run app.py`
3. 사이드바에서 "Claude"와 "GPT" 모델 타입 선택 후 테스트
4. 각 모델 타입별로 다양한 모델 선택 후 피드백 분석 기능 테스트
