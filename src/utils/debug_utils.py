import json
from datetime import datetime
from typing import Dict, Any

class Debugger:
    """
    LangGraph 실행 중 각 노드의 상태를 터미널에 실시간으로 출력하여 디버깅을 돕는 유틸리티 클래스.
    """
    def __init__(self, enabled: bool = False):
        self.is_enabled = enabled
        if self.is_enabled:
            print(f"[DEBUG] 디버거가 활성화되었습니다. 노드 활동이 터미널에 출력됩니다.")

    def _safe_default(self, o):
        """JSON 직렬화가 불가능한 객체를 안전하게 변환합니다."""
        if isinstance(o, datetime):
            return o.isoformat()
        try:
            return str(o)
        except Exception:
            return f"<Unserializable: {type(o).__name__}>"

    def log_node_activity(self, node_name: str, data: Dict[str, Any]):
        """
        노드의 핵심 활동을 터미널에 한 줄로 요약하여 출력합니다.
        """
        if not self.is_enabled:
            return

        # 공통: 노드 이름 헤더 출력
        print(f"\n▶️ [ {node_name} ]")
        
        # 노드별로 핵심 정보만 간추려서 출력
        try:
            if "score_feedback" in node_name:
                iteration = data.get("iteration", 0)
                scores = data.get("output_scores", {})
                final_score = scores.get("final_score", "N/A")
                feedback_text = data.get("input_feedback", "N/A")

                print(f"  - 실행 횟수: {iteration} | 평가 점수 획득 -> {final_score}점")
                print("  " + "-"*30)
                print(f"  [평가 대상 피드백 원문]\n  {feedback_text}")

            elif "analyze_scores" in node_name:
                scores = data.get("input_scores", {})
                final_score = scores.get("final_score", "N/A")
                summary = scores.get("summary", "N/A")
                needs_rewrite = "✅ Yes" if data.get('output_needs_rewrite') else "❌ No"

                print(f"  - 분석 대상 점수: {final_score}점 | 재작성 필요 여부 -> {needs_rewrite}")
                print("  " + "-"*30)
                print(f"  [피드백 개선점 요약]\n  {summary}")

            elif "rewrite_feedback" in node_name:
                improved_feedback = data.get("output_improved_feedback", "")
                print("  - 피드백 재작성 완료")
                print("  " + "-"*30)
                print(f"  [새로 작성된 피드백]\n  {improved_feedback}")
            
            elif "generate_diff" in node_name:
                print("  - 최종 결과 비교 작업 시작...")

            else:
                # 기타 노드는 기본 정보 출력
                print(f"  - Executing node with keys: {list(data.keys())}")

        except Exception as e:
            print(f"  - 로깅 중 오류 발생: {e}")

    def log_final_result(self, data: Dict[str, Any]):
        """그래프의 최종 실행 결과를 터미널에 출력합니다."""
        if not self.is_enabled:
            return
            
        print("\n" + "#"*20 + " [ 최종 결과 ] " + "#"*20)
        
        # 최종 점수는 None일 수 있으므로 안전하게 처리
        original_scores = data.get("original_scores") or {}
        optimized_scores = data.get("optimized_scores") or {}

        summary_data = {
            "status": data.get("status"),
            "iterations": data.get("iterations"),
            "original_feedback": f'{(data.get("original_feedback") or "")[:100]}...',
            "optimized_feedback": f'{(data.get("optimized_feedback") or "")[:100]}...',
            "original_score": original_scores.get("final_score"),
            "optimized_score": optimized_scores.get("final_score"),
        }
        
        print(json.dumps(summary_data, indent=2, ensure_ascii=False, default=self._safe_default))
        print("#" * 55) 