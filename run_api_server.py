#!/usr/bin/env python3
"""
Script to run the FastAPI server
"""

import os
import sys
import uvicorn
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def main():
    # Check required environment variables for Vertex AI
    required_vars = [
        "GOOGLE_CLOUD_PROJECT",
        "GOOGLE_CLOUD_LOCATION", 
        "GOOGLE_APPLICATION_CREDENTIALS"
    ]
    
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        print(f"❌ Missing required environment variables: {', '.join(missing_vars)}")
        print("Please check your .env file and ensure all Google Cloud variables are set:")
        print("- GOOGLE_CLOUD_PROJECT: Your Google Cloud project ID")
        print("- GOOGLE_CLOUD_LOCATION: Location (e.g., us-central1)")
        print("- GOOGLE_APPLICATION_CREDENTIALS: Path to service account JSON file")
        sys.exit(1)
    
    print("🚀 Starting Feedback Scoring API server...")
    print("📝 API Documentation will be available at: http://localhost:8000/docs")
    print("🌐 Frontend should connect to: http://localhost:8000")
    print()
    
    # Run the server
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

if __name__ == "__main__":
    main()