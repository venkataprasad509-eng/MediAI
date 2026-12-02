from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from typing import Dict, Any
import uuid
import logging

from ..deps import get_current_user, check_rate_limit, require_role
from ..models.auth import User
from ..models.ai import (
    SymptomCheckRequest, SymptomCheckResult, FollowUpRequest,
    RiskPredictionRequest, RiskPredictionResult,
    AmbulanceMatchRequest, AmbulanceMatchResult
)
from ..chains.symptom_check_chain import run_symptom_check, validate_symptom_input
from ..chains.follow_up_chain import (
    run_follow_up_assessment, create_session, get_session, cleanup_expired_sessions
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/symptom-check", response_model=SymptomCheckResult)
async def symptom_check(
    request: SymptomCheckRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    """
    AI-powered symptom checking with optional follow-up conversation.
    
    - Uses LangChain + Groq for medical triage
    - Returns urgency level and possible conditions
    - Can start follow-up conversation if session_id provided
    """
    try:
        # Validate input
        validation = validate_symptom_input(request.symptoms, request.duration, request.severity)
        if not validation["valid"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Invalid input parameters",
                    "code": "VALIDATION_ERROR",
                    "details": validation["errors"]
                }
            )
        
        # Check for emergency symptoms
        if validation["has_emergency_symptom"]:
            logger.warning(f"Emergency symptoms detected for user {current_user.id}")
            return SymptomCheckResult(
                urgency="emergency",
                possible_conditions=["Potential emergency condition detected"],
                suggested_specialty="Emergency Medicine",
                follow_up_questions=[],
                disclaimer="EMERGENCY: These symptoms may require immediate medical attention. "
                          "Please call emergency services or go to the nearest emergency room.",
                confidence_level="high"
            )
        
        # Prepare patient context
        patient_context = request.patient_context or "none provided"
        
        # Create or get session for follow-up
        session_id = request.session_id
        if session_id:
            session = get_session(session_id)
            if not session:
                # Create new session
                session = create_session(session_id, {
                    "symptoms": request.symptoms,
                    "duration": request.duration,
                    "severity": request.severity,
                    "patient_context": patient_context
                })
        else:
            # Generate new session ID
            session_id = str(uuid.uuid4())
            session = create_session(session_id, {
                "symptoms": request.symptoms,
                "duration": request.duration,
                "severity": request.severity,
                "patient_context": patient_context
            })
        
        # Run symptom check
        result = await run_symptom_check(
            symptoms=request.symptoms,
            duration=request.duration,
            severity=request.severity,
            patient_context=patient_context,
            language=request.language
        )
        
        # Schedule cleanup of expired sessions
        background_tasks.add_task(cleanup_expired_sessions)
        
        logger.info(f"Symptom check completed for user {current_user.id} with urgency: {result.urgency}")
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Symptom check failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to process symptom check",
                "code": "SYMPTOM_CHECK_ERROR"
            }
        )


@router.post("/symptom-follow-up", response_model=SymptomCheckResult)
async def symptom_follow_up(
    request: FollowUpRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Continue symptom checking conversation with follow-up answers.
    """
    try:
        if not request.answers or len(request.answers) == 0:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Follow-up answers are required",
                    "code": "MISSING_ANSWERS"
                }
            )
        
        # Run follow-up assessment
        result = await run_follow_up_assessment(
            session_id=request.session_id,
            follow_up_answers=request.answers
        )
        
        logger.info(f"Follow-up assessment completed for session {request.session_id}")
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Follow-up assessment failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to process follow-up assessment",
                "code": "FOLLOW_UP_ERROR"
            }
        )


@router.post("/risk-predict", response_model=RiskPredictionResult)
async def risk_prediction(
    request: RiskPredictionRequest,
    current_user: User = Depends(get_current_user)
):
    """
    ML-powered health risk prediction using scikit-learn model.
    """
    try:
        # Import here to avoid startup issues if model not found
        from ..services.risk_model import predict_health_risk
        
        # Validate input ranges
        if request.systolic_bp <= request.diastolic_bp:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Systolic BP must be higher than diastolic BP",
                    "code": "INVALID_BP"
                }
            )
        
        # Prepare features for ML model
        features = {
            "age": request.age,
            "systolic_bp": request.systolic_bp,
            "diastolic_bp": request.diastolic_bp,
            "blood_sugar": request.blood_sugar,
            "bmi": request.bmi,
            "smoker": int(request.smoker),
            "family_history": int(request.family_history)
        }
        
        # Run risk prediction
        result = predict_health_risk(features)
        
        logger.info(f"Risk prediction completed for user {current_user.id}: {result.risk_category}")
        
        return result
        
    except HTTPException:
        raise
    except ImportError:
        logger.error("Risk prediction model not available")
        raise HTTPException(
            status_code=503,
            detail={
                "error": True,
                "message": "Risk prediction service unavailable",
                "code": "MODEL_UNAVAILABLE"
            }
        )
    except Exception as e:
        logger.error(f"Risk prediction failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to process risk prediction",
                "code": "RISK_PREDICTION_ERROR"
            }
        )


@router.post("/ambulance-match", response_model=AmbulanceMatchResult)
async def ambulance_matching(
    request: AmbulanceMatchRequest,
    current_user: User = Depends(get_current_user)
):
    """
    ML-powered ambulance matching based on location and availability.
    """
    try:
        # Import here to avoid startup issues if service not available
        from ..services.ambulance_matcher import find_nearest_ambulances
        
        # Validate coordinates
        if not (-90 <= request.lat <= 90) or not (-180 <= request.lng <= 180):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Invalid coordinates",
                    "code": "INVALID_COORDINATES"
                }
            )
        
        # Find nearest ambulances
        result = await find_nearest_ambulances(
            latitude=request.lat,
            longitude=request.lng,
            emergency_type=request.emergency_type
        )
        
        logger.info(f"Ambulance matching completed for user {current_user.id}: {len(result.matches)} matches")
        
        return result
        
    except HTTPException:
        raise
    except ImportError:
        logger.error("Ambulance matching service not available")
        raise HTTPException(
            status_code=503,
            detail={
                "error": True,
                "message": "Ambulance matching service unavailable",
                "code": "SERVICE_UNAVAILABLE"
            }
        )
    except Exception as e:
        logger.error(f"Ambulance matching failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to process ambulance matching",
                "code": "AMBULANCE_MATCH_ERROR"
            }
        )


@router.get("/session/{session_id}")
async def get_conversation_session(
    session_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get conversation session details for follow-up.
    """
    try:
        session = get_session(session_id)
        if not session:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Session not found or expired",
                    "code": "SESSION_NOT_FOUND"
                }
            )
        
        return {
            "session_id": session.session_id,
            "status": session.status,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
            "message_count": len(session.messages)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get session: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve session",
                "code": "SESSION_ERROR"
            }
        )