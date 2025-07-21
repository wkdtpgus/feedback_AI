import asyncio
import json
from src.models.feedback_generator.feedback_graph import optimization_graph
from src.utils.schema import FeedbackOptimizationState
import logging
# from langchain_teddynote.messages import astream_graph # 더 이상 사용하지 않음


# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def test_feedback_workflow_streaming():
    """Test the feedback optimization workflow with streaming"""
    
    # Test data
    original_feedback = """
    세현님, 이번 주 기획회의 때 회의록 도입을 제안하고 직접 준비까지 해온 덕분에 회의가 정말 체계적으로 진행됐어요. 세현님이 만들어온 회의록 포맷이 실제 회의 상황에 꼭 맞아서 저도 무척 만족스러웠습니다. 주도적으로 좋은 의견을 내고 실행까지 하는 모습이 인상 깊었어요. 앞으로도 좋은 아이디어가 있다면 언제든 편하게 제안해주세요!
    """
    
    user_id = "jang_se_hyeon"
    
    # Mock profile data
    profile = {
        "name": "장세현",
        "team": "기획팀",
        "role": "주니어 기획자",
        "experience_level": "junior",
        "past_feedback_summary": [
            "회의록 도입으로 인한 효율성 향상",
            "주도적 도전과 체계적 실행 가치 강조",
            "다음 단계로 발전할 수 있는 구체적인 방향 제시",
            "주니어 기획자로서의 성장 포인트 강조"
        ],
    }
    
    # Mock current tasks
    current_tasks = [
        {
            "project_name": "신제품 런칭 프로젝트",
            "task_title": "회의록 시스템 도입",
            "kpi": "회의 효율성 30% 향상",
            "due_date": "2024-02-28",
            "notes": "회의록 포맷 표준화 및 도입"
        }
    ]
    
    # Mock core values
    core_values = ["도전"]
    
    use_core_values = True
    # Mock improvement plan
    improvement_plan = """
    1. 구체적인 성과 지표 추가: 회의록 도입으로 인한 효율성 향상 정도를 수치화
    2. 핵심 가치 강조: '주도적 도전'과 '체계적 실행' 가치를 피드백에 명시적으로 연결
    3. 미래 지향적 조언 추가: 다음 단계로 발전할 수 있는 구체적인 방향 제시
    4. 개인 맞춤형 피드백: 주니어 기획자로서의 성장 포인트 강조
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