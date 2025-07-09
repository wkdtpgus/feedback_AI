import os
import json
from datetime import datetime
from typing import Dict, Any

class Debugger:
    """
    LangGraph 실행 중 각 노드의 상태를 파일로 저장하여 디버깅을 돕는 유틸리티 클래스.
    데이터를 있는 그대로 담은 JSON 파일과, 사람이 읽기 쉽게 요약한 Markdown 리포트를 생성합니다.
    """
    def __init__(self, debug_mode: bool = False, base_dir: str = "data/feedback_generator_debug_runs"):
        self.is_enabled = debug_mode
        self.run_dir = None
        if self.is_enabled:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            self.run_dir = os.path.join(base_dir, f"run_{timestamp}")
            os.makedirs(self.run_dir, exist_ok=True)
            print(f"[DEBUG] 디버그 실행 디렉토리가 생성되었습니다: {self.run_dir}")

    def _safe_default(self, o):
        """JSON 직렬화가 불가능한 객체를 안전하게 변환합니다."""
        if isinstance(o, datetime):
            return o.isoformat()
        try:
            return str(o)
        except Exception:
            return f"<Unserializable: {type(o).__name__}>"

    def _save_json(self, file_path: str, data: Dict[str, Any]):
        """주어진 데이터를 JSON 파일로 저장합니다."""
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=self._safe_default)
        except Exception as e:
            print(f"[DEBUG] JSON 파일 저장 실패 ({os.path.basename(file_path)}): {e}")

    def _save_markdown(self, file_path: str, content: str):
        """주어진 텍스트 내용을 Markdown 파일로 저장합니다."""
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
        except Exception as e:
            print(f"[DEBUG] Markdown 파일 저장 실패 ({os.path.basename(file_path)}): {e}")

    def _format_score_report(self, data: Dict[str, Any], title: str) -> str:
        """점수 평가 결과 데이터를 Markdown 리포트 형식으로 변환합니다."""
        scores = data.get("output_scores", {})
        categories = scores.get("categories", [])
        
        report = f"# {title}\n\n"
        report += f"## 입력 피드백\n> {data.get('input_feedback', 'N/A')}\n\n---\n\n"
        report += "## 평가 결과\n\n"
        report += f"**최종 점수: {scores.get('final_score', 'N/A')} / 30**\n\n"
        report += f"**요약:**\n> {scores.get('summary', 'N/A')}\n\n"
        report += "### 항목별 점수:\n"
        for category in categories:
            report += f"- **{category.get('category', 'Unknown Category')}**: {category.get('total_score', 'N/A')} / 5\n"
        return report

    def _format_analyze_report(self, data: Dict[str, Any]) -> str:
        """점수 분석 결과 데이터를 Markdown 리포트 형식으로 변환합니다."""
        scores = data.get("input_scores", {})
        report = f"# 점수 분석\n\n"
        report += "## 입력\n"
        report += f"- **최종 점수:** {scores.get('final_score', 'N/A')}\n"
        report += f"- **반복 횟수:** {data.get('iteration', 'N/A')}\n\n---\n\n"
        report += "## 분석 결과\n"
        needs_rewrite = "✅ 예" if data.get('output_needs_rewrite') else "❌ 아니오"
        report += f"- **피드백 재작성 필요 여부:** {needs_rewrite}\n\n"
        report += f"### 개선 계획:\n> {data.get('output_improvement_plan', 'N/A')}\n"
        return report

    def _format_rewrite_report(self, data: Dict[str, Any]) -> str:
        """피드백 재작성 결과 데이터를 Markdown 리포트 형식으로 변환합니다."""
        report = f"# 피드백 재작성\n\n"
        report += "## 입력\n"
        report += f"### 원본 피드백:\n> {data.get('input_original', 'N/A')}\n\n"
        report += f"### 개선 계획:\n> {data.get('input_improvement_plan', 'N/A')}\n\n"
        
        core_values = data.get('input_core_values')
        if core_values:
            report += "### 핵심 가치:\n"
            for value in core_values:
                report += f"- {value}\n"
        report += "\n---\n\n"
        report += "## 출력: 개선된 피드백\n"
        report += f"> {data.get('output_improved_feedback', 'N/A')}\n"
        return report

    def _format_compare_report(self, data: Dict[str, Any]) -> str:
        """피드백 비교 결과 데이터를 Markdown 리포트 형식으로 변환합니다."""
        report = f"# 최종 피드백 비교\n\n"
        report += "## 원본 피드백\n"
        report += f"> {data.get('input_original', 'N/A')}\n\n"
        report += "## 개선된 피드백\n"
        report += f"> {data.get('input_improved', 'N/A')}\n\n---\n\n"
        report += "## 변경점 (JSON)\n"
        diff_json = json.dumps(data.get('output_comparison', []), indent=2, ensure_ascii=False)
        report += f"```json\n{diff_json}\n```\n"
        return report

    def _format_report(self, node_name: str, data: Dict[str, Any]) -> str:
        """노드 이름에 따라 적절한 리포트 포맷 함수를 호출합니다."""
        if "score_feedback" in node_name:
            return self._format_score_report(data, "피드백 초기 평가")
        if "rescore_feedback" in node_name:
            return self._format_score_report(data, "개선된 피드백 재평가")
        elif "analyze_scores" in node_name:
            return self._format_analyze_report(data)
        elif "rewrite_feedback" in node_name:
            return self._format_rewrite_report(data)
        elif "compare_highlight" in node_name:
            return self._format_compare_report(data)
        else:
            pretty_json = json.dumps(data, indent=2, ensure_ascii=False, default=self._safe_default)
            return f"# {node_name} 리포트\n\n```json\n{pretty_json}\n```"

    def log_node_activity(self, node_name: str, data: Dict[str, Any]):
        """
        노드의 활동을 기록합니다. JSON 데이터와 Markdown 리포트를 모두 저장합니다.
        """
        if not self.is_enabled or not self.run_dir:
            return

        # 1. 원본 데이터는 JSON으로 저장
        json_path = os.path.join(self.run_dir, f"{node_name}_data.json")
        self._save_json(json_path, data)

        # 2. 사람이 읽기 좋은 리포트는 Markdown으로 저장
        report_content = self._format_report(node_name, data)
        md_path = os.path.join(self.run_dir, f"{node_name}_report.md")
        self._save_markdown(md_path, report_content) 