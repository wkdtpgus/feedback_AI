MOCK_CONTEXT_DB = {
    "park_ji_hoon": {
        "recipient_profile": {
            "name": "박지훈",
            "team": "데이터옵스팀",
            "role": "프로젝트 책임자",
            "experience_level": "5년차",
            "past_feedback_summary": [
                "지표는 충분히 상승, 추가 실험 제안",
                "배포 정상 확인",
            ],
            "use_core_values": False,
            "core_values": [],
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
                "Latency 크게 줄었음",
            ],
            "use_core_values": True,
            "core_values": ["성장", "소통", "투명성"],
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
                "notes": ["인기 문제 fallback logic 유지", "Optuna로 탐색 계획"],
            },
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "Discord 봇 인터랙션 최적화",
                "task_status": "계획됨",
                "priority": "높음",
                "details": "슬래시 커맨드 추가, 비동기 처리 개선",
                "kpi": "응답 ≤ 1.0 s",
                "due_date": "2025-07-25",
                "notes": ["Preview 환경 배포 포함"],
            },
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "tier 모드 추천 로직 개선",
                "task_status": "진행중",
                "priority": "보통",
                "details": "solver ≥ 100 조건 → 동적 조정",
                "kpi": "사용자 만족도 4 / 5 이상",
                "due_date": "2025-07-10",
                "notes": ["비정상적인 낮은 tier는 예외 처리", "edge case 수집 중"],
            },
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "사용 패턴 기반 AB 테스트 설계",
                "task_status": "백로그",
                "priority": "보통",
                "details": "실험군/대조군 정의, 메트릭 설정",
                "kpi": "성공 임계 p < 0.05",
                "due_date": "미정",
                "notes": ["Notion에 기획 초안 업로드 예정"],
            },
            {
                "project_name": "Baekjoon 문제 추천 봇 고도화",
                "task_title": "solved.ac API 캐싱 모듈",
                "task_status": "완료",
                "priority": "높음",
                "details": "Redis + TTL 설정, 장애 테스트",
                "kpi": "API 호출 감소 50 %",
                "due_date": "2025-07-02",
                "notes": ["운영 환경에 적용 완료", "메모리 사용량 모니터링"],
            },
        ],
    },
    "kim_joon_hee": {
        "recipient_profile": {
            "name": "김준희",
            "team": "AI 개발팀",
            "role": "피드백 최적화 AI 개발",
            "experience_level": "인턴",
            "past_feedback_summary": [
                """내가 한 것에 대해서 '전달'하는 능력은 매우 중요해요. 개인적으로는 '내가 수행한 것에 대한 알맞은 인정과 피드백을 받을 수 있다는 점'에서 중요하고, 팀적으로도 '상황과 이슈를 바로 파악하고 적절한 의견을 줄 수 있다는 점'에서 매우 중요해요. 모든 소통, 즉 협업의 시작점이기도 해요.

무언가를 그저 번지르르하게 만들기 위해서 이 능력을 키우는 것은 올바르지 못하지만, 팀의 속도와 정확성을 위해서는 필요해요.

저는 말솜씨가 없고, 말을 많이 더듬기도 해서 항상 이걸 어떻게 전달하는 것이 좋을지도 함께 고민해요. 그리고 내가 전달하기 쉽게 내용을 보기 좋게 정리하려 해요. 준희님도 '어떻게 잘 전달할 것인가'를 고민해보면 어떨까요? 사실, 텍스트를 보면 생각을 정리하는 역량은 아주 좋다고 생각해요. 그렇다면 구두로 전달할 때는 어떤 준비가 좀 더 있으면 좋을지 고민해보면 더 좋겠네요.""",
                """
준희님, 이번 한 주도 정말 고생 많았어요!

준희님이 가진 역량을 믿고 있기에, 스트림릿이나 배포 같은 역할들을 믿고 맡기게 되는 것 같아요. 기대만큼 훌륭하게 잘 해내주고 있어서 항상 고맙게 생각합니다.

앞으로 프로젝트가 진행되면서 새로운 역할들을 더 부탁하게 될 수도 있는데, 혹시라도 부담이 되면 편하게 이야기해주세요. 그리고 더 좋은 코드를 위해 한 가지만 제안할게요! 코드를 머지하기 전에, 이전에 나눴던 피드백이나 팀의 코드 컨벤션을 마지막으로 한 번만 더 체크해 주는 습관을 들이면 어떨까요? 세현님과 서로 코드 리뷰를 하면서 이런 부분을 함께 챙겨봐도 정말 좋을 것 같고요.

곧 시작할 '피드백 최적화' 부분은 지금보다 공부할 것도 많고 조금 어려울 수 있어요. 하지만 그만큼 더 재미있게 프로젝트를 함께 완성해나갈 수 있을 거라 믿습니다. 언제든 궁금한 점은 편하게 물어보세요. 제가 아는 선에서 최선을 다해 도와드릴게요!

요즘 표정이 한결 편안해 보여서 저도 덩달아 기분이 좋네요. 앞으로도 파이팅입니다! 👏
""",
            ],
            "use_core_values": True,
            "core_values": ["도전", "주도성"],
        },
        "current_tasks": [
            {
                "project_name": "피드백 스코어링 AI",
                "task_title": [
                    "Gemini 붙여서 배포",
                    "모델 선정 평가 기준 정하기",
                    "Gemini 프롬프트 엔지니어링",
                ],
                "task_status": "완료",
                "priority": "높음",
                "details": "피드백 스코어링 AI를 배포하고 모델 선정 평가 기준을 정하고 Gemini 프롬프트 엔지니어링을 진행.",
                "kpi": "피드백 스코어링 AI 스트림릿 배포 완료",
                "due_date": "2025-07-20",
                "notes": ["쿼리 100개 테스트", "모델 선정 기준"],
            },
            {
                "project_name": "피드백 스코어링 AI",
                "task_title": [
                    "테스트 결과 분석",
                    "max_token 오류 수정",
                    "회의 결과 프롬프트에 반영 작업",
                ],
                "task_status": "완료",
                "priority": "중간",
                "details": "피드백 스코어링 AI를 배포하고 모델 선정 평가 기준을 정하고 Gemini 프롬프트 엔지니어링을 진행.",
                "kpi": "피드백 스코어링 AI 스트림릿 배포 완료",
                "due_date": "2025-07-22",
                "notes": ["max_token 오류 수정", "회의 결과 프롬프트에 반영 작업"],
            },
        ],
    },
    "jang_se_hyeon": {
        "recipient_profile": {
            "name": "장세현",
            "team": "AI 개발팀",
            "role": "AI 엔지니어",
            "experience_level": "인턴",
            "past_feedback_summary": [
                "새로운 기술 도입에 적극적",
                "문제 해결 능력 우수",
            ],
            "use_core_values": True,
            "core_values": ["도전"],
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
                "notes": ["회의록 제안 배경 자료", "회의록 템플릿"],
            }
        ],
    },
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
