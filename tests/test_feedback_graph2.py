import asyncio
import json
from src.models.feedback_generator.feedback_graph import optimization_graph
from src.models.feedback_scorer.feedback_scorer import FeedbackScorer
from src.utils.schema import FeedbackOptimizationState
import logging
# from langchain_teddynote.messages import astream_graph 


# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def test_feedback_workflow_streaming():
    """Test the feedback optimization workflow with streaming"""
    
    # Test data
    original_feedback = """
    준희님, 이번 주 드디어 Gemini 연동 배포까지 성공적으로 마무리했네요! 정말 고생 많았어요. 하나의 사이클을 완벽하게 끝낸 중요한 경험이 되었을 거예요.

    특히 요즘 회의에 적극적으로 참여하고, 피그마에 구체적인 의견을 남겨주는 모습에서 팀에 완전히 적응하고 자기 의견을 내는 데 편안함을 느끼는 것 같아 보기 좋았어요. 이런 주도적인 태도가 정말 인상 깊었습니다.

    이제 '피드백 최적화'라는 새로운 파트를 시작하게 될 텐데요. 지금까지 주어진 업무를 묵묵하고 안정적으로 잘 수행해 주었다면, 이번 파트에서는 준희님이 조금 더 욕심을 내고 '도전'해 봤으면 좋겠어요. 제가 드리는 조언 외에도 '어떻게 하면 더 개선할 수 있을까?' 스스로 고민하며 새로운 아이디어를 마음껏 제안해 주세요. 개발적으로나 기획적으로 다양한 것들을 직접 알아보고 도입해보는 경험이 준희님을 더 크게 성장시킬 거라고 확신합니다.

    남은 기간 동안 저와 다른 팀원분들과도 더 가까워지면서 즐겁게 일해요! 이번 주도 파이팅 넘치게 시작해 봅시다!    
    """
    
    user_id = "kim_joon_hee"
    
    # Mock profile data
    profile = {
        "name": "김준희",
        "team": "개발팀",
        "role": "인턴",
        "experience_level": "intern",
        "past_feedback_summary": [
            "코드 머지 전 컨벤션 체크 습관과 코드 리뷰 강화 제안",
        ],
    }
    
    # Mock current tasks
    current_tasks = [
        {
            "project_name": "피드백 스코어링&피드백 최적화",
            "task_title": "Gemini 붙여서 배포",
            "task_state" : "done",
            "kpi": "모델 성능 비교 완료",
            "due_date": "2025-07-31",
            "notes": "Gemini 모델 배포 및 운영 환경 구축"
        },
        {
            "project_name": "피드백 스코어링&피드백 최적화",
            "task_title": "temperature 테스트 결과 해석 및 공유",
            "task_state" : "done",
            "kpi": "최적 temperature 값 도출",
            "due_date": "2025-07-25",
            "notes": "temperature 파라미터 테스트 결과 분석 및 팀 공유"
        },
        {
            "project_name": "피드백 스코어링&피드백 최적화",
            "task_title": "Use of Numbers/Standards/Objective Data Utilization 디스크립션 수정",
            "task_state" : "progress",
            "kpi": "평가 기준 명확화",
            "due_date": "2025-07-24",
            "notes": "객관적 데이터 활용 평가 항목 설명 개선"
        },
        {
            "project_name": "피드백 스코어링&피드백 최적화",
            "task_title": "프롬프트 내용 뜯어보기",
            "task_state" : "progress",
            "kpi": "프롬프트 최적화 완료",
            "due_date": "2025-07-26",
            "notes": "기존 프롬프트 구조 분석 및 개선점 도출"
        },
        {
            "project_name": "피드백 스코어링&피드백 최적화",
            "task_title": "dev에 feat/gemini-env-improvements PR 및 머지",
            "task_state" : "done",
            "kpi": "코드 배포 완료",
            "due_date": "2025-07-23",
            "notes": "Gemini 환경 개선 사항 개발 브랜치 반영"
        },
        {
            "project_name": "피드백 스코어링&피드백 최적화",
            "task_title": "쿼리 100개 gpt/gemini 테스트 진행",
            "task_state" : "done",
            "kpi": "모델 비교 데이터 100건 확보",
            "due_date": "2025-07-27",
            "notes": "GPT와 Gemini 모델 성능 비교 테스트 실행"
        },
        {
            "project_name": "피드백 스코어링&피드백 최적화",
            "task_title": "모델 선정 평가 기준 정하기",
            "task_state" : "done",
            "kpi": "평가 기준 문서화 완료",
            "due_date": "2025-07-24",
            "notes": "AI 모델 선택을 위한 객관적 평가 기준 수립"
        },
        {
            "project_name": "피드백 스코어링&피드백 최적화",
            "task_title": "app.py 한글 번역 개선",
            "task_state" : "done",
            "kpi": "한글 지원 품질 향상",
            "due_date": "2025-07-26",
            "notes": "애플리케이션 한국어 번역 품질 개선"
        }
    ]
    
    # Mock core values
    core_values = ["주도성","창의성","리더십"]
    
    use_core_values = True
    
    # 실제 스코어링을 통해 improvement_plan 생성
    logger.info("🔍 피드백 스코어링을 통해 improvement_plan 생성 중...")
    scorer = FeedbackScorer(save_results=False)  # 테스트용이므로 결과 저장 안함
    scoring_result = scorer.score_feedback(original_feedback, with_summary=True)
    
    if scoring_result and scoring_result.summary:
        improvement_plan = scoring_result.summary
        logger.info(f"✅ 스코어링 완료 - 최종 점수: {scoring_result.final_score}/30")
        logger.info(f"📝 생성된 improvement_plan:\n{improvement_plan}")
    else:
        logger.warning("⚠️ 스코어링 실패, 기본 improvement_plan 사용")
        improvement_plan = """
        1. 피드백이 특정 업무 목표나 핵심 결과(KR)와 명확하게 연결되어 있지 않아, 수신자가 자신의 행동이 어떤 구체적인 목표 달성에 기여했는지 파악하기 어렵습니다.
        2. 개선점에 대한 구체적인 방법론이나 단계별 실행 계획이 제시되지 않아, 수신자가 무엇을 어떻게 개선해야 할지 명확히 알기 어렵습니다.
        3. 피드백 내용이 수신자의 과거 피드백 이력을 고려하거나 언급하지 않아, 지속적인 성장 관점에서 피드백의 연속성이 부족합니다.
        """
    
    # Initial state
    initial_state: FeedbackOptimizationState = {
        "original": original_feedback.strip(),
        "best_feedback": original_feedback.strip(), # best_feedback 초기화
        "iteration": 0, # iteration 초기화
        "profile": profile,
        "current_tasks": current_tasks,
        "core_values": core_values,
        "use_core_values": use_core_values, # use_core_values 플래그 추가
        "improvement_plan": improvement_plan.strip()
    }
    
    logger.info("=== Feedback Optimization Workflow Test (STREAMING) ===")
    logger.info(f"\nOriginal Feedback:\n{original_feedback}")
    logger.info(f"\nUser ID: {user_id}")
    logger.info(f"\nProfile: {json.dumps(profile, ensure_ascii=False, indent=2)}")
    logger.info(f"\nCore Values: {', '.join(core_values)}")
    logger.info("\n" + "="*50 + "\n")
    
    # Run the workflow with streaming
    config = {} 
    
    try:
        logger.info("🔄 Starting workflow stream...\n")
        
        # astream_events를 사용하여 토큰 단위 스트리밍을 처리합니다.
        final_state = None
        async for event in optimization_graph.astream_events(initial_state, config=config, version="v2"):
            kind = event["event"]
            if kind == "on_chat_model_stream":
                content = event["data"]["chunk"].content
                if content:
                    # 생성되는 토큰을 실시간으로 출력합니다.
                    print(content, end="", flush=True)
            elif kind == "on_tool_end":
                # 각 노드 실행 완료 후 로그를 출력합니다.
                print()  # 스트리밍 출력 후 줄바꿈
                logger.info(f"--- Node '{event['name']}' finished ---")
            
            # 'end' 이벤트에 의존하는 대신, 'output'이 포함된 모든 이벤트에서 마지막 상태를 추적합니다.
            if "data" in event and "output" in event["data"] and event["data"]["output"]:
                # output이 리스트 형태일 수 있으므로 마지막 요소를 가져옵니다.
                if isinstance(event["data"]["output"], list):
                    final_state = event["data"]["output"][-1]
                else:
                    final_state = event["data"]["output"]

        logger.info("\n✅ Workflow stream completed!")
        
        # 최종 상태에서 결과를 추출합니다.
        result = final_state
        
        logger.info("\n=== FINAL RESULTS ===")
        logger.info(f"Total iterations: {result.get('iteration', 0)}")
        
        if "scores" in result:
            scores = result["scores"]
            logger.info(f"Final Score: {scores.get('final_score', 0)}/30")
            
            if scores.get('categories'):
                logger.info("\nCategory Scores:")
                for category in scores['categories']:
                    total = sum(category.get('scores', []))
                    logger.info(f"  - {category.get('category', 'Unknown')}: {total}/5")
        
        if "improved" in result:
            logger.info(f"\n✨ Final Improved Feedback:\n{result['improved']}")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ Error running workflow: {e}")
        import traceback
        traceback.print_exc()
        return None


async def main():
    """Run all tests"""
    logger.info("🚀 Starting Feedback Graph Tests with Streaming\n")
    
    # Test 1: Normal feedback
    await test_feedback_workflow_streaming()

    logger.info("\n\n✅ All tests completed!")


if __name__ == "__main__":
    asyncio.run(main())