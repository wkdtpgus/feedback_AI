"""
피드백 스코어링 시스템 설정
이 모듈은 일관된 피드백 평가를 위한 기준과 설정을 정의합니다.
- 평가 기준
- 점수 체계
- api호출 시 사용할 프롬프트 정의
"""

# OpenAI 모델 설정
DEFAULT_MODEL = "gpt-4.1-mini"
DEFAULT_TEMPERATURE = 0.0  # 일관된 결과를 위해 낮은 온도 설정

# 피드백 스코어링 기준
SCORING_CRITERIA = {
    # 1. 목표 및 결과 중심성
    "objective_focus": {
        "name": "목표 및 결과 중심성",
        "description": "피드백이 개인이 아닌 목표와 결과에 초점을 맞추는 정도",
        "weight": 1.0,  # 가중치 (선택 사항)
        "subcriteria": {
            "result_centered": {
                "name": "결과물 중심 표현",
                "description": "피드백이 구체적인 '결과물' 또는 그 구성 요소를 직접 언급하는가?"
            },
            "goal_connection": {
                "name": "업무 목표와 연결",
                "description": "피드백 내용이 조직원의 '업무 목표' 또는 '프로젝트 목표'와 명확히 연결되는가?"
            },
            "evidence_based": {
                "name": "성과/비성과 근거 언급",
                "description": "피드백에 객관적인 '수치', '데이터', 또는 '사실'이 근거로 제시되는가?"
            },
            "behavior_focused": {
                "name": "개인이 아닌 행위 지적",
                "description": "피드백이 조직원의 개선 가능한 '행위'를 지적하는가? (개인 성향/태도 제외)"
            },
            "change_inducing": {
                "name": "행동 변화 유도 여부",
                "description": "피드백이 조직원에게 특정 '행동'을 통해 '변화'를 유도하는가?"
            }
        }
    },
    
    # 2. 표현의 톤과 자세
    "positive_tone": {
        "name": "표현의 톤과 자세",
        "description": "피드백의 톤과 태도가 건강하고 긍정적인 정도",
        "weight": 1.0,
        "subcriteria": {
            "no_blame": {
                "name": "비난/감정 배제",
                "description": "피드백에 '비난'하거나 '감정'을 표현하는 단어나 문장이 없는가?"
            },
            "encouragement": {
                "name": "격려/인정 포함",
                "description": "피드백에 조직원의 '노력'이나 '긍정적인 부분'을 명시적으로 인정하거나 격려하는 내용이 포함되어 있는가?"
            },
            "collaborative_tone": {
                "name": "협력적 어조",
                "description": "명령이 아닌 함께 개선하자는 태도인가"
            },
            "receptivity": {
                "name": "피드백 수용 용이성",
                "description": "피드백의 어조나 표현이 조직원이 '방어적'이거나 '거부감'을 느끼지 않도록 구성되었는가?"
            },
            "self_improvement": {
                "name": "주체적 개선 유도",
                "description": "피드백이 조직원에게 스스로 '개선 방안'을 '생각'하거나 '제안'하도록 유도하는가?"
            }
        }
    },
    
    # 3. 구체성: 내용, 맥락 측면
    "specificity": {
        "name": "구체성: 내용, 맥락 측면",
        "description": "피드백이 구체적인 사례와 개선 포인트를 포함하는 정도",
        "weight": 1.0,
        "subcriteria": {
            "specific_examples": {
                "name": "구체적 사례 포함",
                "description": "피드백이 실무 상황, 관련 문서, 특정 위치 등 구체적 대상이 명확하게 언급되는가?"
            },
            "improvement_points": {
                "name": "개선 포인트 명시",
                "description": "어디를 어떻게 개선해야 하는지 구체적으로 제시하는가?"
            },
            "metrics_included": {
                "name": "수치/기준 포함",
                "description": "수치,기준,범위 등 객관적 지표나 정확한 날짜 등 시간 관련 구체적 정보가 포함되어 있는가?"
            },
            "work_stage_distinction": {
                "name": "업무 단계 구분",
                "description": "피드백에서 초안,중간,최종 등 업무 진행 단계를 명확히 구분해 언급하는가?"
            },
            "avoid_ambiguity": {
                "name": "모호한 표현 회피",
                "description": "'대충', '대강', '뭔가', '느낌상' 등 모호하고 추상적인 표현 사용을 피하는가?"
            }
        }
    },
    
    # 4. 명확성: 문장/언어 표현 구조
    "clarity": {
        "name": "명확성: 문장/언어 표현 구조",
        "description": "피드백이 이해하기 쉬운 언어와 명확한 표현으로 작성된 정도",
        "weight": 1.0,
        "subcriteria": {
            "simple_language": {
                "name": "쉬운 언어 사용",
                "description": "업무적 영역 외 전문 용어나 어려운 단어를 과도하게 쓰지 않고 이해하기 쉬운 언어로 작성되었는가?"
            },
            "logical_flow": {
                "name": "논리적 흐름",
                "description": "문장 내 주어와 서술어가 일치하며, 문장들의 배열과 구성도 자연스럽고 일관성 있는가?"
            },
            "no_redundancy": {
                "name": "중복 표현 없음",
                "description": "동일한 의미를 반복하는 표현이 없이 간결하게 작성되었는가?"
            },
            "avoid_double_negatives": {
                "name": "이중부정 회피",
                "description": "부정이 중복되어 의미가 모호해지는 표현을 사용하지 않았는가?"
            },
            "readable_length": {
                "name": "읽기 쉬운 길이",
                "description": "한 문장이 지나치게 길지 않고 적절한 길이로 구성되어 있어 읽기 편한가?(예: 25단어 이내 권장)"
            }
        }
    },
    
    # 5. 수용자 맞춤성
    "recipient_adaptation": {
        "name": "수용자 맞춤성",
        "description": "피드백이 수신자의 상황과 맥락을 고려하는 정도",
        "weight": 1.0,
        "subcriteria": {
            "role_consideration": {
                "name": "역할 고려",
                "description": "피드백이 조직원의 현재 '역할'에 기반한 기대치나 내용을 포함하는가?"
            },
            "career_level": {
                "name": "경력 수준 반영",
                "description": "피드백이 조직원의 '신입', '주니어', '시니어' 등 '경력 수준'에 맞는 어조나 기대를 포함하는가?"
            },
            "resource_awareness": {
                "name": "리소스 상황 고려",
                "description": "피드백이 인력 배분, 시간 가용성, 자금 및 장비 자원 등 현재 조직 내 구체적 자원과 물리적 조건의 제한 사항을 명확히 언급하거나 현실적인 상황을 반영하는가?"
            },
            "context_reflection": {
                "name": "작업 컨텍스트 반영",
                "description": "피드백이 프로젝트의 중단 여부, 변화, 태스크별 노트와 댓글, 팀 관련 데이터 등 조직과 환경 전반에 걸친 다양한 맥락을 포괄적으로 언급하거나 반영하는가?"
            },
            "feedback_history": {
                "name": "피드백 이력 연계",
                "description": "피드백에 조직원의 '이전 피드백' 내용 또는 그에 대한 '개선 노력'이 명시적으로 언급되는가?"
            }
        }
    },
    
    # 6. 미래 지향성 및 실행 가능성
    "future_orientation": {
        "name": "미래 지향성 및 실행 가능성",
        "description": "피드백이 미래 개선과 실행 가능한 변화에 초점을 맞추는 정도",
        "weight": 1.0,
        "subcriteria": {
            "expectation_expression": {
                "name": "기대감 표현",
                "description": "피드백에 조직원의 '미래 성과'에 대한 '긍정적인 기대'가 명시적으로 표현되는가?"
            },
            "improvement_ideas": {
                "name": "개선 아이디어 제시",
                "description": "피드백에 구체적이고 실현 가능한 '개선 아이디어' 또는 '대안'이 포함되어 있는가?"
            },
            "feasibility": {
                "name": "실행 가능성",
                "description": "피드백에서 제시된 목표나 방안이 조직원의 '현실적 상황'에서 실제로 '실행 가능'한가?"
            },
            "long_term_growth": {
                "name": "장기 성장 관점",
                "description": "피드백이 조직원의 '장기적인 역량 강화'나 '커리어 성장'과 연결되는 내용을 포함하는가?"
            },
            "self_directed": {
                "name": "자기주도 유도",
                "description": "피드백이 조직원에게 스스로 '문제 해결 방안'을 '모색'하거나 '결정'하도록 유도하는가?"
            }
        }
    }
}

# 점수 산정 방법
# 각 카테고리별로 세부 항목 점수의 합을 구한 후, 6개 카테고리 평균을 최종 점수로 계산
SCORING_METHOD = {
    "name": "카테고리별 평균 후 종합 평균",
    "description": "각 카테고리별 세부 항목 점수의 합을 구한 후, 카테고리 평균들의 종합 평균을 계산"
}

# 점수 범위 및 해석
SCORE_INTERPRETATION = {
    "category_range": {
        "min": 0,
        "max": 5
    },
    "total_range": {
        "min": 0,  # 각 카테고리 최소 0점
        "max": 30  # 각 카테고리 최대 5점
    },
    "category_levels": {
        "0": "매우 미흡 - 즉시 개선 필요",
        "1": "미흡 - 상당한 개선 필요",
        "2": "보통 - 일부 개선 필요",
        "3": "우수 - 약간의 개선으로 더 좋아질 수 있음",
        "4": "탁월 - 모범적인 피드백",
        "5": "탁월 - 모범적인 피드백"
    },
    "total_levels": {
        "0-6": "매우 미흡 - 즉시 개선 필요",
        "7-12": "미흡 - 상당한 개선 필요",
        "13-18": "보통 - 일부 개선 필요",
        "19-24": "우수 - 약간의 개선으로 더 좋아질 수 있음",
        "25-30": "탁월 - 모범적인 피드백"
    }
}