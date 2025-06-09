import os
import json
import re
import yaml
from string import Template
from datetime import datetime
from langchain_anthropic import ChatAnthropic
from dotenv import load_dotenv
from langchain_teddynote import logging

# 프롬프트 임포트
import os
import sys

# YAML 파일 불러오기
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, "../.."))
prompt_path = os.path.join(project_root, "src/prompts/scoring/claude/claude_prompts.yaml")

with open(prompt_path, 'r', encoding='utf-8') as f:
    prompts = yaml.safe_load(f)

# 프롬프트 템플릿 가져오기
prompt_template = prompts['generate_optimized_feedback_scoring_prompt_binary']['template']

# 템플릿을 사용하는 함수 정의
def generate_optimized_feedback_scoring_prompt_binary(feedback):
    """
    피드백 텍스트를 분석하여 여러 카테고리에 대한 점수를 부여하는 프롬프트를 생성합니다.
    YAML 파일에서 로드한 템플릿을 사용합니다.
    
    Args:
        feedback (str): 평가할 피드백 텍스트
        
    Returns:
        str: 최적화된 피드백 스코어링 프롬프트
    """
    # 템플릿에 변수 적용 ({{feedback}} -> ${feedback} 형식으로 변환)
    template_str = prompt_template.replace('{{feedback}}', '${feedback}')
    template_obj = Template(template_str)
    
    return template_obj.substitute(feedback=feedback)

# .env 파일 로드
load_dotenv()

# LangSmith 추적 설정
logging.langsmith("scorer-llm")


class ClaudeFeedbackScorer:
    """
    Claude API를 사용하여 피드백을 분석하고 점수를 매기는 클래스
    """

    def __init__(self, model_name="claude-3-haiku-20240307", max_tokens=5000):
        """
        ClaudeFeedbackScorer 초기화

        Args:
            model_name (str): 사용할 Claude 모델 이름
            max_tokens (int): 최대 토큰 수
        """
        self.model_name = model_name
        self.max_tokens = max_tokens

        # API 키는 LangChain이 자동으로 환경 변수에서 가져옴
        # LLM 모델 초기화
        self.llm = ChatAnthropic(
            model=model_name,
            temperature=0,
            max_tokens=max_tokens,
        )

    def score_feedback(self, feedback_text):
        """
        피드백 텍스트를 분석하여 점수를 매깁니다.

        Args:
            feedback_text (str): 평가할 피드백 텍스트

        Returns:
            dict: 피드백 점수 및 분석 결과
        """
        try:
            # 빈 피드백 체크
            if not feedback_text or not feedback_text.strip():
                return {"success": False, "error": "피드백이 비어 있습니다."}

            # 피드백 길이 체크
            if len(feedback_text) < 10:
                return {"success": False, "error": "피드백이 너무 짧습니다."}

            # 프롬프트 생성
            scoring_prompt = generate_optimized_feedback_scoring_prompt_binary(
                feedback_text
            )

            # LLM 호출 (LangChain 방식)
            response = self.llm.invoke(scoring_prompt)

            # 응답 텍스트 추출
            content_text = response.content
            
            # JSON 부분 추출 및 파싱
            try:
                # 시나리오 1: 마크다운 코드 블록에서 JSON 추출 (```json ... ```)
                json_pattern = r"```(?:json)?\s*({[\s\S]*?})\s*```"
                json_match = re.search(json_pattern, content_text)
                
                if json_match:
                    # JSON 문자열 추출
                    json_str = json_match.group(1).strip()
                    # JSON 파싱
                    result = json.loads(json_str)
                else:
                    # 시나리오 2: 코드 블록 없이 응답이 직접 JSON 형태인 경우
                    try:
                        # 전체 응답이 JSON인지 확인
                        result = json.loads(content_text)
                    except json.JSONDecodeError:
                        # 시나리오 3: 응답 중 JSON 부분만 추출 시도
                        json_pattern_alt = r"({\s*\"\w+\"\s*:.*})"
                        json_match_alt = re.search(json_pattern_alt, content_text)
                        
                        if json_match_alt:
                            try:
                                json_str = json_match_alt.group(1).strip()
                                result = json.loads(json_str)
                            except json.JSONDecodeError:
                                # 시나리오 4: 원본 응답 사용
                                result = {"raw_response": content_text}
                        else:
                            # JSON을 찾을 수 없는 경우 원본 응답 사용
                            result = {"raw_response": content_text}
            except json.JSONDecodeError:
                # JSON 파싱 실패 시 원본 응답 사용
                result = {"raw_response": content_text}
            
            # 결과 저장
            file_path = self._save_result(result)

            return {"success": True, "result": result, "file_path": file_path}

        except Exception as e:
            return {"success": False, "error": f"오류 발생: {str(e)}"}

    def _save_result(self, result):
        """
        결과를 JSON 파일로 저장합니다.

        Args:
            result (dict): 저장할 결과 객체

        Returns:
            str: 저장된 파일 경로
        """
        os.makedirs('data/feedback_scores', exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        file_path = f'data/feedback_scores/feedback_score_{timestamp}.json'
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        return file_path
