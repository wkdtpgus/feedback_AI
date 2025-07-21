from fastapi import FastAPI

app = FastAPI(
    title="Feedback Optimization API",
    description="피드백을 평가하고 최적화하는 API입니다.",
    version="0.1.0",
)

@app.get("/")
async def read_root():
    """
    API 서버의 상태를 확인하는 기본 엔드포인트입니다.
    """
    return {"message": "Welcome to the Feedback Optimization API"} 