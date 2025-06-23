import logging
import os
from dotenv import load_dotenv
from google import genai
from google.genai.types import HttpOptions
import json  # added to parse service account JSON

# 환경변수 로드
load_dotenv()

# 로그 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

service_account_json = os.getenv("SERVICE_ACCOUNT_JSON")

if service_account_json:
    if not os.path.isfile(service_account_json):
        raise FileNotFoundError(
            f"Service account JSON not found: {service_account_json}"
        )
    # Activate Application Default Credentials
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = service_account_json
    try:
        with open(service_account_json, "r", encoding="utf-8") as f:
            sa_info = json.load(f)
            os.environ["GOOGLE_CLOUD_PROJECT"] = sa_info.get("project_id", "")
    except Exception as exc:
        logger.warning(f"Failed to parse service account JSON: {exc}")

# Fallback to explicit env vars set in .env or shell
os.environ["GOOGLE_CLOUD_PROJECT"] = os.getenv(
    "GOOGLE_CLOUD_PROJECT", os.environ.get("GOOGLE_CLOUD_PROJECT", "")
)

# Mandatory validation
if not os.environ.get("GOOGLE_CLOUD_PROJECT"):
    raise EnvironmentError(
        "GOOGLE_CLOUD_PROJECT is not set. "
        "Set it via .env or via SERVICE_ACCOUNT_JSON."
    )

# Other optional vars
os.environ.setdefault(
    "GOOGLE_GENAI_USE_VERTEXAI", os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "True")
)
os.environ.setdefault(
    "GOOGLE_CLOUD_LOCATION", os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
)
# ----------------------------------------------------------------

# Genai 클라이언트 초기화 (Vertex AI 사용)
client = genai.Client(http_options=HttpOptions(api_version="v1"))


# Safety 설정은 새로운 클라이언트에서 다르게 처리됩니다


def get_gemini_client():
    """Gemini 클라이언트 반환"""
    try:
        logger.info("Google Gemini 클라이언트를 사용합니다.")
        return client
    except Exception as e:
        logger.error(f"Google Gemini 클라이언트 초기화 실패: {e}")
        return None


def test_gemini_model():
    """Gemini 모델 테스트 함수"""
    models_to_test = ["gemini-2.5-pro", "gemini-2.5-flash"]

    for model_name in models_to_test:
        try:
            logger.info(f"{model_name} 모델 테스트를 시작합니다.")
            gemini_client = get_gemini_client()

            if gemini_client:
                test_prompt = "안녕하세요. 간단한 테스트 메시지입니다."
                response = gemini_client.models.generate_content(
                    model=model_name,
                    contents=test_prompt,
                )
                logger.info(f"{model_name} 테스트 성공: {response.text[:100]}...")
                return True
            else:
                logger.error("클라이언트 초기화 실패")

        except Exception as e:
            logger.error(f"{model_name} 테스트 실패: {e}")
            continue

    return False


if __name__ == "__main__":
    """테스트 실행"""
    logger.info("Gemini 모델 테스트를 실행합니다.")
    success = test_gemini_model()

    if success:
        logger.info("모든 테스트 완료!")
    else:
        logger.error("테스트 실패")
