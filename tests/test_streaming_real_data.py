"""
실제 데이터를 사용한 StreamingFeedbackOptimizer 테스트
"""

import asyncio
import os
import sys
import json
from typing import Dict, Any, List
from dotenv import load_dotenv

# 프로젝트 루트 디렉토리를 Python 경로에 추가
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer
from src.models.feedback_scorer.feedback_scorer import FeedbackScorer
from src.utils.mock_db import MockDB

# 환경 변수 로드
load_dotenv()

# 테스트 피드백 원문
SAMPLE_FEEDBACK = """
준희님, 이번 주 드디어 Gemini 연동 배포까지 성공적으로 마무리했네요! 정말 고생 많았어요. 하나의 사이클을 완벽하게 끝낸 중요한 경험이 되었을 거예요.

특히 요즘 회의에 적극적으로 참여하고, 피그마에 구체적인 의견을 남겨주는 모습에서 팀에 완전히 적응하고 자기 의견을 내는 데 편안함을 느끼는 것 같아 보기 좋았어요. 이런 주도적인 태도가 정말 인상 깊었습니다.

이제 '피드백 최적화'라는 새로운 파트를 시작하게 될 텐데요. 지금까지 주어진 업무를 묵묵하고 안정적으로 잘 수행해 주었다면, 이번 파트에서는 준희님이 조금 더 욕심을 내고 '도전'해 봤으면 좋겠어요. 제가 드리는 조언 외에도 '어떻게 하면 더 개선할 수 있을까?' 스스로 고민하며 새로운 아이디어를 마음껏 제안해 주세요. 개발적으로나 기획적으로 다양한 것들을 직접 알아보고 도입해보는 경험이 준희님을 더 크게 성장시킬 거라고 확신합니다.

남은 기간 동안 저와 다른 팀원분들과도 더 가까워지면서 즐겁게 일해요! 이번 주도 파이팅 넘치게 시작해 봅시다!
"""

# 사용자 ID 설정
USER_ID = "kim_joon_hee"

async def test_streaming_optimization_with_real_data():
    """실제 데이터를 사용한 FeedbackOptimizer 스트리밍 테스트"""
    print("==== 실제 데이터를 사용한 FeedbackOptimizer 스트리밍 테스트 시작 ====")
    
    # 최적화기 초기화 (내부적으로 스코어러 포함)
    optimizer = FeedbackOptimizer(debug_mode=True)
    
    # MockDB에서 사용자 컨텍스트 가져오기
    mock_db = MockDB()
    user_context = mock_db.get_user_context(USER_ID)
    
    # 프로필, 작업 컨텍스트, 핵심 값 추출
    profile = user_context.get("recipient_profile", {})
    current_tasks = user_context.get("current_tasks", [])
    core_values = profile.get("core_values", [])
    
    # 1. 스코어링 워크플로우를 위한 초기 상태 구성
    # FeedbackOptimizer의 _prepare_initial_state와 유사하게 상태 구성
    scoring_initial_state = {
        "original": SAMPLE_FEEDBACK,
        "profile": profile,
        "current_tasks": current_tasks,
        "core_values": core_values,
        "iteration": 0,
    }

    # 2. 스코어링 워크플로우 직접 실행
    scoring_result_state = optimizer.scoring_graph.invoke(scoring_initial_state)

    if not scoring_result_state or "scores" not in scoring_result_state:
        print("스코어링 실패 또는 결과에 'scores' 객체가 없습니다.")
        assert False, "스코어링 워크플로우 실행에 실패했습니다."

    final_score = scoring_result_state["scores"].final_score
    print(f"초기 피드백 점수: {final_score:.2f}")

    # 스트리밍 최적화 실행
    stream = optimizer.optimize_feedback(
        user_id=USER_ID,
        scoring_result_state=scoring_result_state, 
        stream=True
    )
    
    # 스트리밍 이벤트 처리
    iteration_scores = {}
    async for event in stream:
        status = event.get("status", "")
        
        if status == "iteration_start":
            iteration = event.get("iteration", 0)
            max_iterations = event.get("max_iterations", 0)
            print(f"\n[반복 {iteration}/{max_iterations} 시작]")
            
        elif status == "streaming":
            # 실제 토큰을 출력
            chunk = event.get("optimized_feedback_chunk", "")
            if chunk:
                print(chunk, end="", flush=True)
            
        elif status == "score_improved":
            iteration = event.get("iteration", 0)
            previous_score = event.get("previous_score", 0)
            new_score = event.get("new_score", 0)
            print(f"\n[점수 향상] {previous_score:.2f} → {new_score:.2f} (+{new_score - previous_score:.2f})")
            iteration_scores[iteration] = new_score
            
        elif status == "threshold_reached":
            threshold = event.get("threshold", 0)
            score = event.get("score", 0)
            print(f"\n[임계점 도달] 점수 {score:.2f}가 임계점 {threshold:.2f} 이상에 도달")
            
        elif status == "iteration_complete":
            iteration = event.get("iteration", 0)
            print(f"\n[반복 {iteration} 완료]")
            
        elif status == "optimized":
            final_score = event.get("final_score", 0)
            iterations = event.get("iterations_completed", 0)
            optimized_feedback = event.get("optimized_feedback", "")
            
            print(f"\n==== 최적화 완료 ({iterations}번 반복) ====")
            print(f"최종 점수: {final_score:.2f}")
            print("\n최적화된 피드백:")
            print("-" * 80)
            print(optimized_feedback)
            print("-" * 80)
            
        elif status == "error":
            error_msg = event.get("error", "알 수 없는 오류")
            print(f"\n[오류 발생] {error_msg}")
            
    print("\n최종 점수 요약:")
    for iter_num, score in sorted(iteration_scores.items()):
        print(f"반복 {iter_num}: {score:.2f}")

if __name__ == "__main__":
    asyncio.run(test_streaming_optimization_with_real_data())
