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
from src.prompts import feedback_scorer_prompts as prompts_with_summary
from src.prompts import feedback_scorer_prompts_no_summary as prompts_no_summary
from src.utils.utils import setup_save_directory, save_result
from src.utils.schema import FeedbackEvaluation, SimpleCategoryScore

# MockDB 클래스를 임포트합니다.
# 순환 참조를 피하기 위해 try-except 블록을 사용할 수 있습니다.
try:
    from src.utils.mock_db import MockDB
except ImportError:
    MockDB = None

# 로거 설정
logger = logging.getLogger("feedback_scorer")

class FeedbackScorer:
    """LangChain을 활용한 피드백 스코어링 클래스"""

    def __init__(
        self,
        model_name: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        save_results: bool = True,
        use_context: bool = False,
    ):
        # 모델 설정
        self.model_name = model_name or GEMINI_MODEL
        self.temperature = (
            temperature if temperature is not None else GEMINI_TEMPERATURE
        )
        self.max_tokens = max_tokens if max_tokens is not None else MAX_TOKENS
        self.save_results = save_results
        self.use_context = use_context

        # 환경 설정
        project_id, _ = self._setup_credentials()
        if not project_id:
            raise RuntimeError("Gemini 인증 설정 실패")

        # LangChain ChatVertexAI 초기화
        try:
            self.llm = ChatVertexAI(
                model_name=self.model_name,
                temperature=self.temperature,
                max_output_tokens=self.max_tokens,
                project=project_id,
                location="us-central1",
            )

            # --- 두 가지 버전의 프롬프트 및 체인 구성 ---
            
            # 1. 요약 포함 체인 (기존 로직)
            self.chain_with_summary = self._create_chain(prompts_with_summary)
            
            # 2. 요약 미포함 체인
            self.chain_no_summary = self._create_chain(prompts_no_summary)

            logger.info(
                f"LangChain Gemini 모델 초기화 완료: {self.model_name}, "
                f"project={project_id}, max_tokens={self.max_tokens}, temperature={self.temperature}, "
                f"use_context={self.use_context}"
            )
        except Exception as e:
            logger.error(f"ChatVertexAI 초기화 실패: {e}")
            raise RuntimeError(f"Gemini 모델 초기화 실패: {e}")

        # 저장 경로 설정
        if self.save_results:
            self.save_dir = setup_save_directory("gemini")
            logger.info(f"결과 저장 디렉토리 설정: {self.save_dir}")

    def _create_chain(self, prompts_module):
        """주어진 프롬프트 모듈로 LangChain 실행 체인을 생성합니다."""
        evaluation_criteria_parts = [
            prompts_module.GOAL_FOCUS_CRITERIA,
            prompts_module.TONE_MANNER_CRITERIA,
            prompts_module.SPECIFICITY_CRITERIA,
            prompts_module.CLARITY_CRITERIA,
            prompts_module.RECIPIENT_ADAPTATION,
            prompts_module.FUTURE_ACTIONABILITY_CRITERIA,
            prompts_module.EXPECTED_JSON_FORMAT
        ]
        evaluation_criteria = "\\n".join(evaluation_criteria_parts)

        human_template = dedent(f"""\\
            ### Feedback to evaluate:
            ```
            {{feedback}}
            ```
            {evaluation_criteria}
        """)
        
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", prompts_module.SYSTEM_INSTRUCTION),
                ("human", human_template),
            ]
        ).partial(context_data="")

        return prompt | self.llm.with_structured_output(FeedbackEvaluation)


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
        recipient_id: Optional[str] = None,
        db_conn=None,
        with_summary: bool = True
    ) -> Optional[FeedbackEvaluation]:
        """
        피드백을 평가하고 스코어와 요약을 포함한 결과를 반환합니다.

        Args:
            feedback: 평가할 피드백 텍스트
            recipient_id: (선택 사항) 피드백 수신자의 ID. use_context가 True일 때 사용됩니다.
            db_conn: (선택 사항) DB 연결 객체 (MockDB 인스턴스 등). use_context가 True일 때 사용됩니다.
            with_summary: (선택 사항) True이면 개선 요약을, False이면 요약 없이 점수만 반환합니다.

        Returns:
            피드백 스코어링 결과 또는 None (에러 시)
        """
        try:
            log_msg = "피드백 평가 시작 (점수 및 요약 포함)" if with_summary else "피드백 평가 시작 (점수만)"
            logger.info(log_msg)

            input_data = {"feedback": feedback}
            context_data_str = ""

            if self.use_context:
                if recipient_id is None or db_conn is None:
                    logger.warning("use_context가 True이지만 recipient_id 또는 db_conn이 제공되지 않았습니다. 컨텍스트 없이 평가를 진행합니다.")
                else:
                    logger.info(f"컨텍스트 정보를 가져오는 중 (수신자: {recipient_id})")
                    context_data_str = self._get_recipient_context(recipient_id, db_conn)
            
            input_data["context_data"] = context_data_str

            # with_summary 값에 따라 적절한 체인 선택
            chain = self.chain_with_summary if with_summary else self.chain_no_summary

            logger.info("LangChain LCEL 체인 호출")
            raw_result = chain.invoke(input_data)
            
            # Pydantic 모델로 유효성 검사 및 변환
            result = FeedbackEvaluation.model_validate(raw_result)

            # [수정] 결과 객체에 원본 피드백 텍스트 추가
            result.feedback_text = feedback

            logger.info("LangChain API 호출 성공 - 구조화된 출력 수신")

            # 결과 저장
            if self.save_results and result:
                save_result(result, "gemini", self.save_dir, self.model_name, feedback)

            return result

        except Exception as e:
            logger.error(f"피드백 평가 오류: {e}")
            return self._create_error_response(feedback, str(e))

    def _create_error_response(
        self, feedback: str, error_message: str
    ) -> FeedbackEvaluation:
        """에러 응답 생성"""
        logger.error(f"Gemini 평가 에러: {error_message}")

        # FeedbackEvaluation 구조로 빈 결과 생성
        empty_categories = [
            SimpleCategoryScore(
                category=name,
                scores=[0, 0, 0, 0, 0],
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

# ContextualGeminiFeedbackScorer 클래스는 제거됩니다.
