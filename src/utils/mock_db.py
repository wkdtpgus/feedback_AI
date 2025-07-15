MOCK_CONTEXT_DB = {
    "park_ji_hoon": {
        "recipient_profile": {
            "name": "박지훈",
            "team": "데이터옵스팀",
            "role": "프로젝트 책임자",
            "experience_level": "5년차",
            "past_feedback_summary": ["지표는 충분히 상승, 추가 실험 제안", "배포 정상 확인"],
            "use_core_values": False,
            "core_values": []
        },
        "current_tasks": [
            {
                "project_name": "AI 피드백 최적화 시스템",
                "task_title": "프롬프트 템플릿 개선",
                "task_status": "진행중",
                "priority": "가장높음",
                "details": "기준 불일치 사례 분석 후 프롬프트 수정",
                "kpi": "평가 일치도 ≥ 95 %",
                "due_date": "2025-07-15",
                "notes": [
                    "Gemini 전용 프롬프트와 Claude 전용 프롬프트 별도 관리 필요",
                    "Claude쪽 온도 민감도도 테스트해 주세요",
                ],
            }
        ],
    },
    "kim_min_seo": {
        "recipient_profile": {
            "name": "김민서",
            "team": "추천시스템팀",
            "role": "프로젝트 책임자",
            "past_feedback_summary": [
                "실습 데이터를 더 늘려보자",
                "UX 디자이너 피드백 반영 예정",
                "Latency 크게 줄었음"
            ],
            "use_core_values": True,
            "core_values": ["성장", "소통", "투명성"]
        },
        "current_tasks": [
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "personalized 모드 정밀도 개선",
                "task_status": "진행중",
                "priority": "가장높음",
                "details": "태그 유사도 + 난이도 적합도 파라미터 튜닝",
                "kpi": "추천 Top 3 정답률 ≥ 80 %",
                "due_date": "2025-07-18",
                "notes": [
                    "인기 문제 fallback logic 유지",
                    "Optuna로 탐색 계획"
                ],
            },
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "Discord 봇 인터랙션 최적화",
                "task_status": "계획됨",
                "priority": "높음",
                "details": "슬래시 커맨드 추가, 비동기 처리 개선",
                "kpi": "응답 ≤ 1.0 s",
                "due_date": "2025-07-25",
                "notes": [ "Preview 환경 배포 포함" ],
            },
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "tier 모드 추천 로직 개선",
                "task_status": "진행중",
                "priority": "보통",
                "details": "solver ≥ 100 조건 → 동적 조정",
                "kpi": "사용자 만족도 4 / 5 이상",
                "due_date": "2025-07-10",
                "notes": [
                    "비정상적인 낮은 tier는 예외 처리",
                    "edge case 수집 중"
                ],
            },
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "사용 패턴 기반 AB 테스트 설계",
                "task_status": "백로그",
                "priority": "보통",
                "details": "실험군/대조군 정의, 메트릭 설정",
                "kpi": "성공 임계 p < 0.05",
                "due_date": "미정",
                "notes": [ "Notion에 기획 초안 업로드 예정" ],
            },
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "solved.ac API 캐싱 모듈",
                "task_status": "완료",
                "priority": "높음",
                "details": "Redis + TTL 설정, 장애 테스트",
                "kpi": "API 호출 감소 50 %",
                "due_date": "2025-07-02",
                "notes": [
                    "운영 환경에 적용 완료",
                    "메모리 사용량 모니터링"
                ],
            }
        ],
    },
    "kim_joon_hee": {
        "recipient_profile": {
            "name": "김준희",
            "team": "AI 개발팀",
            "role": "피드백 최적화 AI 개발",
            "experience_level": "인턴",
            "past_feedback_summary": ["코드 컨벤션 준수율 높음", "테스트 코드 작성법 학습 완료"],
            "use_core_values": True,
            "core_values": ["주도성", "적극성", "리더십", "도전"]
        },
        "current_tasks": [
            {
                "project_name": "피드백 개인화 기능",
                "task_title": "데이터팀에 사용자 로그 데이터 요청 및 협업",
                "task_status": "진행중",
                "priority": "높음",
                "details": "피드백 수신자의 과거 피드백 반응 데이터를 모델 컨텍스트에 추가하기 위한 데이터 요청",
                "kpi": "데이터팀으로부터 주간 배치 데이터 수신 완료",
                "due_date": "2025-07-20",
                "notes": ["개인정보 비식별화 처리 방안 논의 필요"]
            },
            {
                "project_name": "차세대 피드백 시스템 기획",
                "task_title": "경영진 및 기획팀과 2분기 로드맵 회의",
                "task_status": "계획됨",
                "priority": "가장높음",
                "details": "동영 이사, 세현 기획자와 함께 다음 분기 피드백 시스템의 핵심 기능과 목표 설정",
                "kpi": "회의록 작성 및 주요 결정사항 요약",
                "due_date": "2025-07-22",
                "notes": ["회의 전 기획 초안 공유 필수"]
            }
        ]
    },
    "jang_se_hyeon": {
        "recipient_profile": {
            "name": "장세현",
            "team": "AI 개발팀",
            "role": "AI 엔지니어",
            "experience_level": "인턴",
            "past_feedback_summary": ["새로운 기술 도입에 적극적", "문제 해결 능력 우수"],
            "use_core_values": True,
            "core_values": ["주도성","리더십"]
        },
        "current_tasks": [
            {
                "project_name": "오블릿 기획회의",
                "task_title": "제품팀 기획회의 시 회의록 작성 제안",
                "task_status": "완료",
                "priority": "높음",
                "details": "문제 분석 및 팀 상황에 맞는 템플릿 제작 및 반영 후 로드맵 제안",
                "kpi": "회의 후 정리시간 30분 절감",
                "due_date": "2025-06-31",
                "notes": ["회의록 제안 배경 자료", "회의록 템플릿"]
            }
        ]
    }
    # 필요에 따라 다른 사용자 컨텍스트 추가 가능
}


DEFAULT_CORE_VALUES = ["주도성", "리더십", "도전", "창의성"]


class MockDB:
    """
    테스트 및 개발 목적으로 실제 DB 연결을 모방하는 클래스입니다.
    딕셔너리에서 사용자 컨텍스트 데이터를 조회합니다.
    """
    def get_user_context(self, user_id: str) -> dict:
        """
        주어진 사용자 ID에 대한 컨텍스트 데이터를 반환합니다.
        ID가 존재하지 않으면 빈 딕셔너리를 반환합니다.
        """
        print(f"모의 DB에서 '{user_id}'의 컨텍스트를 조회합니다.")
        return MOCK_CONTEXT_DB.get(user_id, {}) 

PARK_JI_HOON_SAMPLE_TASKS = MOCK_CONTEXT_DB["park_ji_hoon"]["current_tasks"] 