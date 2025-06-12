import os
import json
import re
import logging
from datetime import datetime
from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import load_prompt
from langchain.schema.runnable import RunnablePassthrough
from dotenv import load_dotenv

# 절대 경로 임포트 사용
from src.config.config import CLAUDE_MODEL, CLAUDE_TEMPERATURE, CLAUDE_TOKEN_LIMITS

# 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('claude_scorer')

# .env 파일 로드 - 프로그램 시작 시 한 번만 실행
load_dotenv()


def generate_optimized_feedback_scoring_prompt_binary(feedback):
    """
    피드백 텍스트를 분석하여 여러 카테고리에 대한 점수를 부여하는 프롬프트를 생성합니다.
    YAML 파일에서 로드한 템플릿을 사용하며, LangChain의 RunnablePassthrough를 활용합니다.

    Args:
        feedback (str): 평가할 피드백 텍스트

    Returns:
        str: 최적화된 피드백 스코어링 프롬프트
        
    Raises:
        ValueError: 프롬프트 생성 중 오류가 발생한 경우
    """
    try:
        # 상대 경로로 프롬프트 파일 로드
        prompt_path = "../../../prompts/scoring/claude/claude_prompts.yaml"
        
        # YAML 파일에서 프롬프트 로드
        prompt = load_prompt(prompt_path, encoding="utf-8")
        logger.info("프롬프트 템플릿을 성공적으로 로드했습니다.")
        
        # 피드백 데이터를 사용하여 프롬프트 포맷팅
        formatted_prompt = prompt.format(feedback=feedback)
        
        # 디버깅을 위해 최종 프롬프트 길이 출력
        logger.info(f"최종 프롬프트 길이: {len(str(formatted_prompt))} 문자")
        
        return formatted_prompt
    except Exception as e:
        error_msg = f"프롬프트 생성 중 오류 발생: {e}"
        logger.error(error_msg)
        raise ValueError(error_msg)


class ClaudeFeedbackScorer:
    """
    Claude API를 사용하여 피드백 텍스트를 평가하는 클래스
    """

    # CLAUDE_TOKEN_LIMITS는 config.py에서 import 함
    # 클래스 내부에서 사용하기 위해 클래스 변수로 다시 할당
    TOKEN_LIMITS = CLAUDE_TOKEN_LIMITS

    def __init__(self, model_name=CLAUDE_MODEL, max_tokens=None):
        """
        초기화 함수

        Args:
            model_name (str): 사용할 Claude 모델 이름
            max_tokens (int): 최대 토큰 수 (None인 경우 모델 기본값 사용)
        """
        # 환경 변수 로드
        load_dotenv()

        # LangSmith 추적 비활성화 (403 Forbidden 에러 방지)
        #os.environ["LANGSMITH_TRACING"] = "false"

        # 모델 및 토큰 설정 초기화
        self._initialize_model_settings(model_name, max_tokens)
        
        # 저장 경로 설정 및 생성
        self._setup_save_directory()
        
    def _initialize_model_settings(self, model_name, max_tokens):
        """
        모델 설정 및 토큰 제한을 초기화합니다.
        
        Args:
            model_name (str): 사용할 Claude 모델 이름
            max_tokens (int): 최대 토큰 수 (None인 경우 모델 기본값 사용)
        """
        # 모델에 맞는 최대 토큰 설정
        if max_tokens is None:
            max_tokens = self.TOKEN_LIMITS.get(model_name, 4000)
        else:
            # 사용자 지정 토큰이 모델 제한을 초과하는 경우 조정
            model_limit = self.TOKEN_LIMITS.get(model_name, 4000)
            if max_tokens > model_limit:
                print(f"경고: 지정한 max_tokens({max_tokens})가 {model_name}의 제한({model_limit})을 초과하여 {model_limit}으로 조정됩니다.")
                max_tokens = model_limit

        # Claude API 설정
        self.llm = ChatAnthropic(
            model_name=model_name, 
            max_tokens=max_tokens, 
            temperature=CLAUDE_TEMPERATURE
        )
        print(f"모델 초기화 완료: {model_name}, max_tokens={max_tokens}, temperature={CLAUDE_TEMPERATURE}")
        
    def _setup_save_directory(self):
        """
        결과 저장을 위한 디렉토리를 설정하고 생성합니다.
        """
        # 상대 경로를 사용하여 저장 경로 설정
        self.save_dir = os.path.abspath(os.path.join(
            os.path.dirname(__file__), 
            "../../../../data/feedback_scores_log"
        ))
        
        # 디렉토리가 없으면 생성
        os.makedirs(self.save_dir, exist_ok=True)
        print(f"결과 저장 경로: {self.save_dir}")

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
                            json_str = json_match_alt.group(1).strip()
                            result = json.loads(json_str)
                        else:
                            # JSON을 찾을 수 없는 경우
                            return self._create_error_result(
                                "응답에서 JSON 형식을 찾을 수 없습니다."
                            )

                # 결과 저장
                return self._save_result(result, feedback_text)

            except json.JSONDecodeError as e:
                # JSON 파싱 오류
                return self._create_error_result(f"JSON 파싱 오류: {str(e)}")

        except Exception as e:
            # 기타 오류
            return self._create_error_result(f"피드백 평가 중 오류 발생: {str(e)}")

    def _parse_response(self, response_text):
        """
        LLM 응답에서 JSON 부분을 추출하고 파싱합니다.

        Args:
            response_text (str): LLM 응답 텍스트

        Returns:
            dict: 파싱된 JSON 결과
        """
        # JSON 부분 추출 (마크다운 코드 블록 또는 직접 JSON)
        json_pattern = r"```(?:json)?\s*({[\s\S]*?})\s*```"
        json_match = re.search(json_pattern, response_text)

        if json_match:
            # JSON 문자열 추출
            json_str = json_match.group(1).strip()
            # JSON 파싱
            return json.loads(json_str)
        else:
            # 코드 블록 없이 응답이 직접 JSON 형태인 경우
            return json.loads(response_text)

    def _save_result(self, result, feedback_text):
        """
        평가 결과를 JSON 파일로 저장합니다.

        Args:
            result (dict): 평가 결과
            feedback_text (str): 원본 피드백 텍스트

        Returns:
            dict: 저장 결과 정보
        """
        try:
            # 타임스탬프 생성
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # 저장할 데이터 구성
            data = {"timestamp": timestamp, "feedback": feedback_text, "scores": result}

            # 파일명 생성
            filename = f"feedback_score_{timestamp}.json"
            file_path = os.path.join(self.save_dir, filename)

            # JSON 파일로 저장
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            # 성공 결과 반환
            return {"success": True, "file_path": file_path, "scores": result}

        except Exception as e:
            # 저장 중 오류 발생
            return self._create_error_result(f"결과 저장 중 오류 발생: {str(e)}")

    def _create_error_result(self, error_message):
        """
        오류 결과를 생성합니다.

        Args:
            error_message (str): 오류 메시지

        Returns:
            dict: 오류 정보
        """
        return {"success": False, "error": error_message}
