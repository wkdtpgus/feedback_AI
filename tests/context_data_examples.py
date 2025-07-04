MOCK_CONTEXT_DB = {
    "park_ji_hoon": {
        "recipient_profile": {
            "name": "박지훈",
            "team": "데이터옵스팀",
            "role": "프로젝트 책임자",
            "experience_level": "5년차",
            "past_feedback_summary": ["지표는 충분히 상승, 추가 실험 제안", "배포 정상 확인"],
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
    }
}


def get_mock_context(self, recipient_id: str) -> dict:
    """
    테스트용 목업 컨텍스트 데이터를 반환합니다.
    ID가 존재하지 않으면 빈 딕셔너리를 반환합니다.
    (클래스 메서드를 패치하기 위해 self 인자를 포함합니다)
    """
    return MOCK_CONTEXT_DB.get(recipient_id, {}) 