from pydantic import BaseModel, Field
from typing import Literal, List, Optional
from datetime import datetime


class SymptomCheckRequest(BaseModel):
    symptoms: List[str] = Field(..., description="List of symptoms reported by patient")
    duration: str = Field(..., description="How long symptoms have been present")
    severity: int = Field(..., ge=1, le=10, description="Self-reported severity (1-10)")
    session_id: Optional[str] = Field(None, description="Session ID for follow-up conversations")
    patient_context: Optional[str] = Field(None, description="Additional patient context")
    language: Optional[str] = Field("English", description="Preferred language for AI response")


class SymptomCheckResult(BaseModel):
    urgency: Literal["low", "medium", "high", "emergency"] = Field(
        description="Triage urgency level. Err toward higher urgency if uncertain.")
    possible_conditions: List[str] = Field(description="Non-diagnostic possibilities, 2-4 items")
    suggested_specialty: str = Field(description="e.g. Cardiologist, General Physician")
    follow_up_questions: List[str] = Field(description="1-3 clarifying questions if urgency is unclear")
    disclaimer: str = Field(description="Always: 'This is not a medical diagnosis...' style notice")
    confidence_level: Optional[str] = Field(None, description="How confident the assessment is")


class FollowUpRequest(BaseModel):
    session_id: str = Field(..., description="Session ID to continue conversation")
    answers: List[str] = Field(..., description="Patient's answers to follow-up questions")


class RiskPredictionRequest(BaseModel):
    age: int = Field(..., ge=0, le=120)
    systolic_bp: int = Field(..., ge=50, le=300)
    diastolic_bp: int = Field(..., ge=30, le=200)
    blood_sugar: float = Field(..., ge=0)
    bmi: float = Field(..., ge=10, le=80)
    smoker: bool = Field(...)
    family_history: bool = Field(...)


class RiskPredictionResult(BaseModel):
    risk_score: float = Field(..., ge=0, le=100, description="Risk score from 0-100")
    risk_category: Literal["low", "moderate", "high"] = Field(description="Risk category")
    top_factors: List[str] = Field(description="Top 3 contributing factors")
    recommendations: List[str] = Field(description="Health recommendations")


class AmbulanceMatchRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lng: float = Field(..., ge=-180, le=180)
    emergency_type: Optional[str] = Field(None, description="Type of emergency")


class AmbulanceMatch(BaseModel):
    ambulance_id: str
    eta_minutes: int
    distance_km: float
    hospital_name: str
    availability_status: str


class AmbulanceMatchResult(BaseModel):
    matches: List[AmbulanceMatch]
    emergency_id: str
    estimated_response_time: int


class PrescriptionSummary(BaseModel):
    plain_summary: str = Field(description="1-2 sentence plain-language summary for the patient")
    key_instructions: List[str] = Field(description="Bullet list: how/when to take each medication")
    warnings: List[str] = Field(description="Interactions or side effects to watch for, if any")
    medication_schedule: Optional[List[str]] = Field(None, description="When to take medications")


class RecordSummary(BaseModel):
    summary: str = Field(description="Plain-language summary of the medical visit/record")
    key_findings: List[str] = Field(description="Important findings or diagnoses")
    follow_up_instructions: List[str] = Field(description="Next steps or follow-up care")
    medications_prescribed: List[str] = Field(description="Any new medications prescribed")


class ConversationSession(BaseModel):
    session_id: str
    messages: List[dict]
    created_at: datetime
    updated_at: datetime
    status: Literal["active", "completed", "expired"]