import logging
import os
import json
from typing import Optional
from textwrap import dedent

# LangChain 관련 임포트
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_vertexai import ChatVertexAI
from vertexai.preview.generative_models import GenerationConfig

# 프로젝트 내부 임포트
from src.config.config import GEMINI_MODEL, GEMINI_TEMPERATURE, MAX_TOKENS
from src.prompts import feedback_scorer_prompts as prompts
from src.utils.utils import setup_save_directory, save_result
from src.utils.schema import FeedbackEvaluation

# MockDB 클래스를 임포트합니다.
# 순환 참조를 피하기 위해 try-except 블록을 사용할 수 있습니다.
try:
    from src.utils.mock_db import MockDB
except ImportError:
    MockDB = None

# 로거 설정
logger = logging.getLogger("gemini_scorer")

class GeminiFeedbackScorer:
    """LangChain을 활용한 Gemini 피드백 스코어링 클래스 (컨텍스트 미사용)"""

    def __init__(
        self,
        model_name: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        save_results: bool = True,
    ):
        # 모델 설정
        self.model_name = model_name or GEMINI_MODEL
        self.temperature = (
            temperature if temperature is not None else GEMINI_TEMPERATURE
        )
        self.max_tokens = max_tokens if max_tokens is not None else MAX_TOKENS
        self.save_results = save_results

        # 환경 설정
        project_id, _ = self._setup_credentials()
        if not project_id:
            raise RuntimeError("Gemini 인증 설정 실패")

        # LangChain ChatVertexAI 초기화 - 프로젝트 ID 명시적 설정
        try:
            self.llm = ChatVertexAI(
                model_name=self.model_name,
                temperature=self.temperature,
                max_output_tokens=self.max_tokens,
                project=project_id,  # 환경변수에서 가져온 프로젝트 ID 명시적 설정
                location="us-central1",
            )

            evaluation_criteria = "\n".join([
                prompts.GOAL_FOCUS_CRITERIA,
                prompts.TONE_MANNER_CRITERIA,
                prompts.SPECIFICITY_CRITERIA,
                prompts.CLARITY_CRITERIA,
                prompts.RECIPIENT_ADAPTATION_STATIC,
                prompts.FUTURE_ACTIONABILITY_CRITERIA,
                prompts.EXPECTED_JSON_FORMAT
            ])
            
            human_template = dedent(f"""\
                ### Feedback to evaluate:
                ```
                {{feedback}}
                ```

                ### Evaluation criteria:
                {evaluation_criteria}
            """)
            prompt = ChatPromptTemplate.from_messages(
                [
                    ("system", prompts.SYSTEM_INSTRUCTION),
                    ("human", human_template),
                ]
            )

            self.structured_llm_chain = prompt | self.llm.with_structured_output(
                FeedbackEvaluation
            )

            logger.info(
                f"LangChain Gemini 모델 초기화 완료: {self.model_name}, "
                f"project={project_id}, max_tokens={self.max_tokens}, temperature={self.temperature}"
            )
        except Exception as e:
            logger.error(f"ChatVertexAI 초기화 실패: {e}")
            raise RuntimeError(f"Gemini 모델 초기화 실패: {e}")

        # 저장 경로 설정
        if self.save_results:
            self.save_dir = setup_save_directory("gemini")
            logger.info(f"결과 저장 디렉토리 설정: {self.save_dir}")

    def _setup_credentials(self) -> tuple[Optional[str], Optional[str]]:
        """Gemini 인증 설정"""
        try:
            # Google Application Credentials 확인
            credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
            if not credentials_path:
                logger.error("환경변수가 설정되지 않았습니다.")
                return None, None

            # 자격 증명 파일 존재 확인 #로그 제거?
            if not os.path.exists(credentials_path):
                # 상대 경로인 경우 절대 경로로 변환 시도
                abs_path = os.path.abspath(credentials_path)
                if os.path.exists(abs_path):
                    credentials_path = abs_path
                    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = abs_path
                    logger.info(
                        f"자격 증명 파일 경로를 절대 경로로 업데이트: {abs_path}"
                    )
                else:
                    logger.error(
                        f"자격 증명 파일을 찾을 수 없습니다: {credentials_path}"
                    )
                    return None, None

            # Google Cloud Project ID 확인
            project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
            if not project_id:
                logger.error("환경변수가 설정되지 않았습니다.")
                return None, None

            logger.info(
                f"Gemini 인증 설정 완료 - Project: {project_id}, Credentials: {credentials_path}"
            )
            return project_id, credentials_path

        except Exception as e:
            logger.error(f"Gemini 인증 설정 실패: {e}")
            return None, None

    def score_feedback(self, feedback: str) -> Optional[FeedbackEvaluation]:
        """
        피드백을 평가하고 스코어링 결과를 반환

        Args:
            feedback: 평가할 피드백 텍스트

        Returns:
            피드백 스코어링 결과 또는 None (에러 시)
        """
        try:
            logger.info("LangChain Gemini 피드백 평가 시작")

            # LangChain을 통한 구조화된 출력 호출
            logger.info("LangChain LCEL 체인 호출")
            raw_result = self.structured_llm_chain.invoke({"feedback": feedback})
            result = FeedbackEvaluation.model_validate(raw_result)

            logger.info("LangChain API 호출 성공 - 구조화된 출력 수신")

            # 결과 저장 (storage_utils에서 자동으로 Claude 형식으로 변환됨)
            if self.save_results and result:
                save_result(result, "gemini", self.save_dir, self.model_name, feedback)

            return result

        except Exception as e:
            logger.error(f"LangChain Gemini 피드백 평가 오류: {e}")
            return self._create_error_response(feedback, str(e))

    def _create_error_response(
        self, feedback: str, error_message: str
    ) -> FeedbackEvaluation:
        """에러 응답 생성"""
        logger.error(f"LangChain Gemini 평가 에러: {error_message}")

        # FeedbackEvaluation 구조로 빈 결과 생성
        from src.utils.schema import BaseCategoryScore, BaseItemScore

        empty_categories = [
            BaseCategoryScore(
                category=name, 
                items=[],  # reason 필드가 제거된 BaseItemScore를 사용하므로 items는 비워둡니다.
                total_score=0
            )
            for name in [
                "Goal and Outcome Focus", "Tone and Manner", "Specificity and Concreteness",
                "Clarity and Structure", "Recipient Adaptation", "Future Orientation and Actionability"
            ]
        ]

        error_summary = f"피드백 평가 중 오류가 발생했습니다: {error_message}"
        return FeedbackEvaluation(
            final_score=0, 
            categories=empty_categories,
            summary=error_summary
        )

class ContextualGeminiFeedbackScorer(GeminiFeedbackScorer):
    """동적 컨텍스트를 활용하여 피드백을 평가하는 Gemini 스코어링 클래스"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        evaluation_criteria = "\n".join([
            prompts.GOAL_FOCUS_CRITERIA,
            prompts.TONE_MANNER_CRITERIA,
            prompts.SPECIFICITY_CRITERIA,
            prompts.CLARITY_CRITERIA,
            prompts.RECIPIENT_ADAPTATION_CONTEXTUAL,
            prompts.FUTURE_ACTIONABILITY_CRITERIA,
            prompts.EXPECTED_JSON_FORMAT
        ])

        human_template = dedent(f"""\
            ### Feedback to evaluate:
            ```
            {{feedback}}
            ```

            {evaluation_criteria}
        """)
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", prompts.SYSTEM_INSTRUCTION),
                ("human", human_template),
            ]
        )

        self.structured_llm_chain = prompt | self.llm.with_structured_output(
            FeedbackEvaluation
        )
        logger.info("스코어러 초기화 완료: 컨텍스트용 프롬프트 사용")

    def _get_recipient_context(self, recipient_id: str, db_conn) -> str:
        """
        수신자의 컨텍스트 정보를 DB에서 조회합니다.
        db_conn이 MockDB 인스턴스인 경우, 해당 목업 DB를 사용합니다.
        """
        context_data = {}
        # MockDB 인스턴스가 제공되었는지 확인합니다.
        if MockDB and isinstance(db_conn, MockDB):
            context_data = db_conn.get_user_context(recipient_id)
        elif db_conn is None:
            logger.warning(f"실제 DB 연결이 구현되지 않았습니다. 수신자 ID '{recipient_id}'에 대해 빈 컨텍스트를 반환합니다.")
            return ""
        else:
            # TODO: 실제 데이터베이스(예: PostgreSQL) 연결 및 조회 로직 구현
            logger.warning(f"'{type(db_conn).__name__}' 타입의 DB 연결은 아직 지원되지 않습니다.")
            pass

        if not context_data:
            logger.warning(f"수신자 ID '{recipient_id}'에 대한 컨텍스트를 찾을 수 없습니다.")
            return ""

        return json.dumps(context_data, ensure_ascii=False, indent=2)

    def score_feedback(
        self,
        feedback: str,
        recipient_id: str,
        db_conn=None
    ) -> Optional[FeedbackEvaluation]:
        try:
            logger.info(f"ContextualGeminiFeedbackScorer 평가 시작 (수신자: {recipient_id})")
            
            context_data_str = self._get_recipient_context(recipient_id, db_conn)

            raw_result = self.structured_llm_chain.invoke({
                "feedback": feedback,
                "context_data": context_data_str
            })
            result = FeedbackEvaluation.model_validate(raw_result)
            
            if self.save_results and result:
                save_result(result, "gemini", self.save_dir, self.model_name, feedback)

            return result

        except Exception as e:
            logger.error(f"ContextualGeminiFeedbackScorer 평가 오류: {e}")
            return self._create_error_response(feedback, str(e))
