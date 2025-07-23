import os
import logging
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from contextlib import asynccontextmanager

# Import project modules
from src.models.feedback_generator.langgraph_optimizer import FeedbackOptimizer
from src.models.feedback_generator.core_value_recommender import recommend_core_values_for_recipient
from src.utils.mock_db import MockDB

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("feedback_api")

# Initialize global services
feedback_optimizer = None
mock_db = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize services on startup and cleanup on shutdown"""
    global feedback_optimizer, mock_db
    
    # Startup
    try:
        # Initialize FeedbackOptimizer
        feedback_optimizer = FeedbackOptimizer(debug_mode=False)
        logger.info("FeedbackOptimizer initialized successfully")
        
        # Initialize MockDB
        mock_db = MockDB()
        logger.info("MockDB initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down services...")

# Initialize FastAPI app
app = FastAPI(
    title="Feedback Scoring API",
    description="API for feedback scoring and optimization using LangGraph workflows",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request/Response models
class FeedbackScoreRequest(BaseModel):
    feedback_text: str
    recipient_id: Optional[str] = "default_user"

class FeedbackScoreResponse(BaseModel):
    final_score: int
    categories: list
    summary: Optional[str] = None
    status: str = "success"

class FeedbackOptimizeRequest(BaseModel):
    feedback_text: str
    recipient_id: Optional[str] = "default_user"

class FeedbackOptimizeResponse(BaseModel):
    original_feedback: str
    original_score: int
    optimized_feedback: str
    optimized_score: int
    comparison: list
    iterations: int
    status: str = "success"

class CoreValueRecommendRequest(BaseModel):
    feedback_text: str
    recipient_id: Optional[str] = "default_user"

class CoreValueRecommendResponse(BaseModel):
    strengths: list[str]
    improvements: list[str]
    status: str = "success"

# API Endpoints
@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Feedback Scoring API is running", "status": "healthy"}

@app.post("/api/score-feedback", response_model=FeedbackScoreResponse)
async def score_feedback(request: FeedbackScoreRequest):
    """
    Score feedback using the LangGraph scoring workflow
    """
    try:
        # Validate input
        if not request.feedback_text or len(request.feedback_text.strip()) < 10:
            raise HTTPException(
                status_code=400, 
                detail="Feedback text must be at least 10 characters long"
            )
        
        # Prepare initial state for scoring workflow
        initial_state = {
            "original": request.feedback_text.strip(),
            "feedback": request.feedback_text.strip(),
            "iteration": 0,
            "status": "initialized"
        }
        
        # Execute scoring workflow
        logger.info(f"Starting feedback scoring for recipient: {request.recipient_id}")
        response = feedback_optimizer.scoring_graph.invoke(initial_state)
        
        if response and response.get("status") == "completed":
            scores_obj = response.get("scores")
            summary = response.get("summary", "")
            
            # Convert categories to serializable format
            categories = []
            total_final_score = 0
            if scores_obj and hasattr(scores_obj, 'categories'):
                for category in scores_obj.categories:
                    category_total = sum(category.scores)
                    categories.append({
                        "category": category.category,
                        "scores": category.scores,
                        "total_score": category_total
                    })
                    total_final_score += category_total
            
            # Use calculated final score instead of response final_score
            final_score = total_final_score
            
            logger.info(f"Scoring completed successfully. Final score: {final_score}")
            
            return FeedbackScoreResponse(
                final_score=final_score,
                categories=categories,
                summary=summary,
                status="success"
            )
        else:
            logger.error("Scoring workflow failed or returned incomplete response")
            raise HTTPException(
                status_code=500,
                detail="Feedback scoring failed"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in score_feedback: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.post("/api/optimize-feedback", response_model=FeedbackOptimizeResponse)
async def optimize_feedback(request: FeedbackOptimizeRequest):
    """
    Optimize feedback using the LangGraph optimization workflow
    """
    try:
        # Validate input
        if not request.feedback_text or len(request.feedback_text.strip()) < 10:
            raise HTTPException(
                status_code=400,
                detail="Feedback text must be at least 10 characters long"
            )
        
        # First, score the feedback
        scoring_state = {
            "original": request.feedback_text.strip(),
            "feedback": request.feedback_text.strip(),
            "iteration": 0,
            "status": "initialized"
        }
        
        scoring_response = feedback_optimizer.scoring_graph.invoke(scoring_state)
        
        if not scoring_response or scoring_response.get("status") != "completed":
            raise HTTPException(
                status_code=500,
                detail="Initial feedback scoring failed"
            )
        
        # Then optimize if needed
        logger.info(f"Starting feedback optimization for recipient: {request.recipient_id}")
        optimization_result = feedback_optimizer.optimize_feedback(
            user_id=request.recipient_id,
            scoring_result_state=scoring_response
        )
        
        if optimization_result.get("status") == "error":
            raise HTTPException(
                status_code=500,
                detail=optimization_result.get("error", "Optimization failed")
            )
        
        logger.info("Optimization completed successfully")
        
        return FeedbackOptimizeResponse(
            original_feedback=optimization_result.get("original_feedback", ""),
            original_score=optimization_result.get("original_score", 0),
            optimized_feedback=optimization_result.get("optimized_feedback", ""),
            optimized_score=optimization_result.get("optimized_score", 0),
            comparison=optimization_result.get("comparison", []),
            iterations=optimization_result.get("iterations", 0),
            status="success"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in optimize_feedback: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.post("/api/recommend-core-values", response_model=CoreValueRecommendResponse)
async def recommend_core_values(request: CoreValueRecommendRequest):
    """
    Recommend core values based on feedback content using AI analysis
    """
    try:
        # Validate input
        if not request.feedback_text or len(request.feedback_text.strip()) < 10:
            raise HTTPException(
                status_code=400,
                detail="Feedback text must be at least 10 characters long"
            )
        
        # Get user context from mock database
        user_context = mock_db.get_user_context(request.recipient_id)
        current_tasks = user_context.get("current_tasks", []) if user_context else []
        
        logger.info(f"Starting core value recommendation for recipient: {request.recipient_id}")
        
        # Call the AI recommendation function
        recommendation_result = recommend_core_values_for_recipient(
            feedback_text=request.feedback_text.strip(),
            current_tasks=current_tasks
        )
        
        # Extract strengths and improvements from the result
        strengths = recommendation_result.get("positive", [])
        improvements = recommendation_result.get("negative", [])
        
        logger.info(f"Core value recommendation completed. Strengths: {strengths}, Improvements: {improvements}")
        
        return CoreValueRecommendResponse(
            strengths=strengths,
            improvements=improvements,
            status="success"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in recommend_core_values: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.get("/api/user-context/{user_id}")
async def get_user_context(user_id: str):
    """
    Get user context from mock database
    """
    try:
        context = mock_db.get_user_context(user_id)
        if context:
            return {"user_id": user_id, "context": context, "status": "success"}
        else:
            raise HTTPException(
                status_code=404,
                detail=f"User context not found for ID: {user_id}"
            )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in get_user_context: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

if __name__ == "__main__":
    import uvicorn
    
    # Check required environment variables for Vertex AI
    required_vars = [
        "GOOGLE_CLOUD_PROJECT",
        "GOOGLE_CLOUD_LOCATION", 
        "GOOGLE_APPLICATION_CREDENTIALS"
    ]
    
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        logger.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        logger.error("Please check your .env file and ensure all Google Cloud variables are set")
        exit(1)
    
    # Run the server
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )