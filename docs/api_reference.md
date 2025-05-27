# API Reference

## Overview
The AI Feedback System API provides endpoints for processing feedback, retrieving MBTI rules, and managing feedback history.

## Base URL
```
http://localhost:8000
```

## Authentication
Currently, the API does not require authentication. This will be implemented in future versions.

## Endpoints

### Health Check
```
GET /
```
Returns the status of the API.

**Response**
```json
{
  "status": "ok",
  "message": "Feedback Scoring MBTI AI API is running"
}
```

### Process Feedback
```
POST /api/feedback
```
Process feedback through the pipeline.

**Request Body**
```json
{
  "original_feedback": "Your presentation was good, but you need to improve your communication skills.",
  "context": "Weekly team meeting presentation review",
  "mbti_type": "INTJ"
}
```

**Response**
```json
{
  "feedback_id": "feedback_20250527123456",
  "original": {
    "feedback": "Your presentation was good, but you need to improve your communication skills.",
    "score": {
      "specificity": 4,
      "balance": 5,
      "growth_orientation": 5,
      "clarity": 6,
      "empathy": 4,
      "overall": 5,
      "strengths": ["Provides some positive feedback", "Identifies an area for improvement"],
      "improvement_areas": ["Lacks specific examples", "Could be more empathetic", "Needs more actionable suggestions"]
    }
  },
  "improved": {
    "feedback": "I appreciated the clear structure of your presentation on the project status. Your slides were well-organized and the data visualizations effectively communicated the key metrics. To further enhance your impact, I'd suggest practicing your delivery to speak more confidently and make more eye contact with the audience. Perhaps we could schedule a practice session before your next presentation? Your technical knowledge is strong, and with these communication improvements, your presentations will be even more effective.",
    "score": {
      "specificity": 8,
      "balance": 9,
      "growth_orientation": 8,
      "clarity": 9,
      "empathy": 8,
      "overall": 8,
      "strengths": ["Specific positive feedback", "Balanced approach", "Actionable suggestions", "Offers support"],
      "improvement_areas": ["Could include more context-specific examples"]
    }
  },
  "adapted": {
    "feedback": "Your presentation demonstrated logical structure and effective data organization. The analysis of project metrics was thorough and your conclusions were sound. To optimize your communication effectiveness, consider implementing these specific improvements: 1) Maintain more consistent eye contact with key stakeholders, 2) Allocate 10% more time to addressing potential questions, and 3) Provide a one-page summary of key points for reference. I value your analytical approach and believe these adjustments will enhance the impact of your already strong technical content.",
    "score": {
      "specificity": 9,
      "balance": 8,
      "growth_orientation": 9,
      "clarity": 9,
      "empathy": 7,
      "overall": 8,
      "strengths": ["Highly specific feedback", "Logical structure", "Clear action items", "Acknowledges strengths"],
      "improvement_areas": ["Could be slightly warmer in tone"]
    },
    "mbti_type": "INTJ"
  }
}
```

### Get Feedback by ID
```
GET /api/feedback/{feedback_id}
```
Retrieve feedback by ID.

**Parameters**
- `feedback_id` (path): The ID of the feedback to retrieve

**Response**
Same as the response from the Process Feedback endpoint.

### List Feedback
```
GET /api/feedback
```
List all feedback entries.

**Response**
```json
{
  "feedback_entries": [
    {
      "feedback_id": "feedback_20250527123456",
      "timestamp": "2025-05-27T12:34:56",
      "mbti_type": "INTJ",
      "overall_score": 8
    },
    {
      "feedback_id": "feedback_20250526154321",
      "timestamp": "2025-05-26T15:43:21",
      "mbti_type": "ENFP",
      "overall_score": 7
    }
  ]
}
```

### Get MBTI Rules
```
GET /api/mbti/rules/{mbti_type}
```
Get communication rules for a specific MBTI type.

**Parameters**
- `mbti_type` (path): The MBTI type to get rules for

**Response**
```json
{
  "communication_style": "Direct and logical",
  "do": [
    "Focus on logic and reasoning",
    "Be concise and to the point",
    "Provide clear action items"
  ],
  "avoid": [
    "Excessive small talk",
    "Emotional appeals without logical backing",
    "Vague or ambiguous feedback"
  ],
  "phrases_to_use": [
    "Let's analyze this logically",
    "Here are the specific steps to improve",
    "The data suggests that..."
  ]
}
```

### List MBTI Types
```
GET /api/mbti/types
```
List all supported MBTI types.

**Response**
```json
{
  "mbti_types": [
    "INTJ", "INTP", "ENTJ", "ENTP",
    "INFJ", "INFP", "ENFJ", "ENFP",
    "ISTJ", "ISFJ", "ESTJ", "ESFJ",
    "ISTP", "ISFP", "ESTP", "ESFP"
  ]
}
```

## Error Responses
The API returns standard HTTP status codes to indicate success or failure:

- `200 OK`: The request was successful
- `400 Bad Request`: The request was invalid (e.g., invalid MBTI type)
- `404 Not Found`: The requested resource was not found
- `422 Unprocessable Entity`: Validation error
- `500 Internal Server Error`: An error occurred on the server

Error response body:
```json
{
  "error": "Error message",
  "details": "Additional error details"
}
```
