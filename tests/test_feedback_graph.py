import asyncio
import json
from src.models.feedback_generator.feedback_graph import optimization_graph
from src.utils.schema import FeedbackOptimizationState
import logging
from langchain_teddynote.messages import astream_graph
from src.models.feedback_scorer.feedback_scorer import FeedbackScorer


# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def test_feedback_workflow_streaming():
    """Test the feedback optimization workflow with streaming"""
    
    # Test data
    original_feedback = """
세현님, 이번 주 기획회의 때 회의록 도입을 제안하고 직접 준비까지 해온 덕분에 회의가 정말 체계적으로 진행됐어요. 세현님이 만들어온 회의록 포맷이 실제 회의 상황에 꼭 맞아서 저도 무척 만족스러웠습니다. 주도적으로 좋은 의견을 내고 실행까지 하는 모습이 인상 깊었어요. 앞으로도 좋은 아이디어가 있다면 언제든 편하게 제안해주세요!
스코어링 파트도 잘 마무리되었네요. 이제 새로 시작할 '피드백 최적화' 부분에서도 개발적으로 어려운 점이 있다면 망설이지 말고 언제든지 물어보세요. 제가 드린 가이드 외에도 스스로 여러 가지를 찾아보고, '더 좋은 방법은 없을까?' 기획적으로 고민하거나 개발적으로 새롭게 도전하면서 많이 배우고 성장하는 기회로 삼았으면 좋겠습니다.
    """
    
    user_id = "jang_se_hyeon"
    
    # Mock profile data
    profile = {
        "name": "장세현",
        "team": "AI 개발팀",
        "role": "주니어 AI 개발자",
        "experience_level": "junior",
        "past_feedback_summary": [
            "회의록 도입으로 인한 효율성 향상",
            "주도적 도전과 체계적 실행 가치 강조",
            "다음 단계로 발전할 수 있는 구체적인 방향 제시",
            "AI 개발자로서의 성장 포인트 강조"
        ],
    }
    
    # Mock current tasks
    current_tasks = [
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "회의록 제안 준비", 
            "task_status": "진행중", 
            "priority": "높음", 
            "kpi": "업무 효율성 30% 향상 및 회의시간 단축", 
            "due_date": "", 
            "notes": "회의록 제안 준비"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "리뷰4", 
            "task_status": "완료", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "리뷰4"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "리뷰 준비", 
            "task_status": "완료", 
            "priority": "보통", 
            "kpi": "", 
            "due_date": "", 
            "notes": "리뷰 준비"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "피드백 반영 - 시스템/유저 프롬프트 분리", 
            "task_status": "완료", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "피드백 반영 - 시스템/유저 프롬프트 분리"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "피드백 반영 - 프롬프트 내 함수 위치 조정(utils로 빼거나 없애기)", 
            "task_status": "완료", 
            "priority": "보통", 
            "kpi": "", 
            "due_date": "", 
            "notes": "피드백 반영 - 프롬프트 내 함수 위치 조정(utils로 빼거나 없애기)"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "피드백 반영 - 프롬프트 내 함수 위치 조정(utils로 빼거나 없애기)", 
            "task_status": "완료", 
            "priority": "보통", 
            "kpi": "", 
            "due_date": "", 
            "notes": "피드백 반영 - 프롬프트 내 함수 위치 조정(utils로 빼거나 없애기)"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "피드백 반영 - 안쓰는 gpt, claude관련 파일/폴더 archive + app.py정리", 
            "task_status": "완료", 
            "priority": "낮음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "피드백 반영 - 안쓰는 gpt, claude관련 파일/폴더 archive + app.py정리"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "프롬프트 응답 안정화 테스트", 
            "task_status": "완료", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "프롬프트 응답 안정화 테스트"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "프롬프트 엔지니어링 - Inducing Change and Action, Subjective Improvement Induction, Self-directed Induction 디스크립션 디벨롭", 
            "task_status": "완료", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "프롬프트 엔지니어링 - Inducing Change and Action, Subjective Improvement Induction, Self-directed Induction 디스크립션 디벨롭"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "<피드백 개선> 관련 핵심 피처/형태 기획 초안 작성 ~ 공유(준희)", 
            "task_status": "진행중", 
            "priority": "매우 높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "<피드백 개선> 관련 핵심 피처/형태 기획 초안 작성 ~ 공유(준희)"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "프롬프트 엔지니어링 - Presenting Results/Performance with Data 수정",
            "task_status": "진행중", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "프롬프트 엔지니어링 - Presenting Results/Performance with Data 수정"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "깃허브 dev 브랜치 변경/정리", 
            "task_status": "완료", 
            "priority": "보통", 
            "kpi": "", 
            "due_date": "", 
            "notes": "깃허브 dev 브랜치 변경/정리"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "temperature 실험", 
            "task_status": "완료", 
            "priority": "보통", 
            "kpi": "", 
            "due_date": "", 
            "notes": "temperature 실험"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "제미나이 프롬프트 엔지니어링", 
            "task_status": "완료", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "제미나이 프롬프트 엔지니어링"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "셀렉한 모델 선정배경 설명", 
            "task_status": "완료", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "셀렉한 모델 선정배경 설명"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "모델선정", 
            "task_status": "완료", 
            "priority": "매우 높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "모델선정"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "테스트파일 및 스트림릿 실행 오류 해결", 
            "task_status": "완료", 
            "priority": "매우 높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "테스트파일 및 스트림릿 실행 오류 해결"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "스트림릿 실행파일 및 프롬프트 오류 해결", 
            "task_status": "완료", 
            "priority": "매우 높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "스트림릿 실행파일 및 프롬프트 오류 해결"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "제미나이 프롬프트엔지니어링", 
            "task_status": "미진행", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "제미나이 프롬프트엔지니어링"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "모델선정기준 확립", 
            "task_status": "미진행", 
            "priority": "보통", 
            "kpi": "", 
            "due_date": "", 
            "notes": "모델선정기준 확립"
        },
        {
            "project_name": "신제품 런칭 프로젝트", 
            "task_title": "모델별 아웃풋 정성 평가", 
            "task_status": "미진행", 
            "priority": "높음", 
            "kpi": "", 
            "due_date": "", 
            "notes": "모델별 아웃풋 정성 평가"
        }
    ]
    
    # Mock core values
    core_values = ["도전"]
    
    use_core_values = True
    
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