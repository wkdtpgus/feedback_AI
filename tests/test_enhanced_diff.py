잡import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.models.feedback_generator.feedback_generator import (
    generate_diff, 
    _split_into_semantic_units,
    _calculate_similarity_threshold,
    _merge_consecutive_operations,
    _clean_diff_boundaries
)
from src.utils.schema import FeedbackOptimizationState


class TestEnhancedDiff:
    """향상된 diff 생성 기능을 테스트합니다."""
    
    def test_semantic_units_splitting(self):
        """의미론적 단위 분할 테스트"""
        text = "안녕하세요. 오늘 회의는 잘 진행되었습니다! 다음 주에 다시 만나요."
        units = _split_into_semantic_units(text)
        
        assert len(units) > 0
        assert any("안녕하세요." in unit for unit in units)
        assert any("진행되었습니다!" in unit for unit in units)
        print(f"✅ 분할된 의미 단위: {units}")
    
    def test_similarity_threshold_calculation(self):
        """동적 유사도 임계값 계산 테스트"""
        short_text = "짧은 텍스트"
        medium_text = "이것은 중간 길이의 텍스트입니다. 여러 문장으로 구성되어 있어서 테스트하기에 적절한 길이를 가지고 있습니다."
        long_text = "이것은 매우 긴 텍스트입니다. " * 20
        
        short_threshold = _calculate_similarity_threshold(short_text, short_text)
        medium_threshold = _calculate_similarity_threshold(medium_text, medium_text)
        long_threshold = _calculate_similarity_threshold(long_text, long_text)
        
        assert short_threshold > medium_threshold > long_threshold
        print(f"✅ 임계값: 짧은텍스트={short_threshold}, 중간텍스트={medium_threshold}, 긴텍스트={long_threshold}")
    
    def test_consecutive_operations_merge(self):
        """연속된 동일 operation 병합 테스트"""
        diff_result = [
            {"operation": "equal", "value": "안녕"},
            {"operation": "equal", "value": "하세요"},
            {"operation": "insert", "value": "!"},
            {"operation": "insert", "value": " 좋은"},
            {"operation": "equal", "value": " 하루"},
        ]
        
        merged = _merge_consecutive_operations(diff_result)
        
        assert len(merged) == 3  # equal, insert, equal로 병합됨
        assert merged[0]["value"] == "안녕하세요"
        assert merged[1]["value"] == "! 좋은"
        assert merged[2]["value"] == " 하루"
        print(f"✅ 병합 결과: {merged}")
    
    def test_diff_boundaries_cleaning(self):
        """diff 경계 정리 테스트"""
        diff_result = [
            {"operation": "equal", "value": "좋은 "},
            {"operation": "insert", "value": "  "},  # 공백만 있는 insert는 제거되어야 함
            {"operation": "insert", "value": "정말 "},
            {"operation": "equal", "value": "하루"},
        ]
        
        cleaned = _clean_diff_boundaries(diff_result)
        
        assert len(cleaned) == 3  # 공백 insert가 제거됨
        assert all(diff["value"].strip() for diff in cleaned if diff["operation"] in ["insert", "delete"])
        print(f"✅ 정리된 결과: {cleaned}")
    
    def test_enhanced_diff_generation_basic(self):
        """기본 향상된 diff 생성 테스트"""
        state: FeedbackOptimizationState = {
            "original": "안녕하세요. 오늘 회의는 좋았습니다.",
            "best_feedback": "안녕하세요. 오늘 회의는 정말 훌륭하고 생산적이었습니다."
        }
        
        result = generate_diff(state)
        comparison_result = result["comparison_result"]
        
        assert len(comparison_result) > 0
        assert any(diff["operation"] == "insert" for diff in comparison_result)
        assert any("정말 훌륭하고 생산적" in diff["value"] for diff in comparison_result if diff["operation"] == "insert")
        print(f"✅ 기본 diff 결과: {comparison_result}")
    
    def test_enhanced_diff_generation_complex(self):
        """복잡한 피드백 diff 생성 테스트"""
        state: FeedbackOptimizationState = {
            "original": """세현님께서 이번 프로젝트에서 보여주신 노력에 감사드립니다. 
            전반적으로 작업이 잘 진행되었다고 생각합니다.""",
            "best_feedback": """세현님께서 이번 프로젝트에서 보여주신 전문성과 책임감 있는 노력에 진심으로 감사드립니다. 
            특히 기획 단계에서의 세심한 준비와 실행 과정에서의 적극적인 문제 해결 능력이 인상깊었습니다. 
            전반적으로 작업이 매우 체계적이고 효율적으로 잘 진행되었다고 생각합니다."""
        }
        
        result = generate_diff(state)
        comparison_result = result["comparison_result"]
        
        # 의미있는 개선사항들이 포함되어야 함
        inserted_parts = [diff["value"] for diff in comparison_result if diff["operation"] == "insert"]
        
        assert len(inserted_parts) > 0
        assert any("전문성과 책임감" in part for part in inserted_parts)
        assert any("세심한 준비" in part for part in inserted_parts)
        print(f"✅ 복잡한 diff 결과 - 삽입된 부분: {inserted_parts}")
    
    def test_diff_no_changes(self):
        """변경사항이 없는 경우 테스트"""
        state: FeedbackOptimizationState = {
            "original": "동일한 피드백입니다.",
            "best_feedback": "동일한 피드백입니다."
        }
        
        result = generate_diff(state)
        comparison_result = result["comparison_result"]
        
        assert len(comparison_result) == 1
        assert comparison_result[0]["operation"] == "equal"
        assert comparison_result[0]["value"] == "동일한 피드백입니다."
        print(f"✅ 변경사항 없음 테스트 통과: {comparison_result}")
    
    def test_diff_empty_feedback(self):
        """빈 피드백 처리 테스트"""
        state: FeedbackOptimizationState = {
            "original": "원본 피드백",
            "best_feedback": ""
        }
        
        result = generate_diff(state)
        comparison_result = result["comparison_result"]
        
        assert len(comparison_result) == 1
        assert comparison_result[0]["operation"] == "equal"
        assert comparison_result[0]["value"] == "원본 피드백"
        print(f"✅ 빈 피드백 처리 테스트 통과: {comparison_result}")


if __name__ == "__main__":
    print("\n🧪 Enhanced Diff 테스트 실행")
    print("=" * 50)
    
    test_instance = TestEnhancedDiff()
    
    try:
        test_instance.test_semantic_units_splitting()
        test_instance.test_similarity_threshold_calculation()
        test_instance.test_consecutive_operations_merge()
        test_instance.test_diff_boundaries_cleaning()
        test_instance.test_enhanced_diff_generation_basic()
        test_instance.test_enhanced_diff_generation_complex()
        test_instance.test_diff_no_changes()
        test_instance.test_diff_empty_feedback()
        
        print(f"\n🎉 모든 테스트가 성공적으로 완료되었습니다!")
        
    except Exception as e:
        print(f"\n❌ 테스트 실패: {e}")
        raise