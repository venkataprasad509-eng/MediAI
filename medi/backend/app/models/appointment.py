from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, date, time
from enum import Enum

from .auth import UserRole


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class ConsultationType(str, Enum):
    VIDEO = "video"
    AUDIO = "audio"
    IN_PERSON = "in-person"


class PaymentStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    REFUNDED = "refunded"


class AppointmentCreate(BaseModel):
    doctor_id: str = Field(..., description="UUID of the doctor")
    availability_slot_id: str = Field(..., description="UUID of the availability slot")
    reason: str = Field(..., min_length=1, max_length=500, description="Reason for consultation")
    consultation_type: ConsultationType = Field(..., description="Type of consultation")
    symptoms: Optional[List[str]] = Field(default=[], description="List of symptoms")


class AppointmentUpdate(BaseModel):
    status: Optional[AppointmentStatus] = None
    consultation_notes: Optional[str] = None
    diagnosis: Optional[str] = None
    follow_up_required: Optional[bool] = None
    follow_up_date: Optional[date] = None
    follow_up_notes: Optional[str] = None


class AppointmentCancel(BaseModel):
    cancellation_reason: str = Field(..., min_length=1, max_length=200)


class AppointmentMeetingUpdate(BaseModel):
    time_slot: Optional[str] = None
    meeting_url: Optional[str] = None

class Appointment(BaseModel):
    id: str
    patient_id: str
    doctor_id: str
    appointment_date: date
    time_slot: str
    consultation_type: str
    reason: str
    notes: Optional[str] = None
    status: str
    
    # Cancellation details
    cancelled_at: Optional[datetime] = None
    cancelled_by: Optional[str] = None
    cancellation_reason: Optional[str] = None
    
    # Completion details
    completed_at: Optional[datetime] = None
    consultation_notes: Optional[str] = None
    diagnosis: Optional[str] = None
    
    # Follow-up information
    follow_up_required: bool = False
    follow_up_date: Optional[date] = None
    follow_up_notes: Optional[str] = None
    
    # Payment information
    consultation_fee: Optional[float] = None
    payment_status: PaymentStatus = PaymentStatus.PENDING
    payment_id: Optional[str] = None
    
    # Telemedicine details
    meeting_url: Optional[str] = None
    
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AppointmentWithDetails(Appointment):
    """Appointment with patient and doctor details."""
    patient_name: str
    patient_email: str
    doctor_name: str
    doctor_specialty: str
    doctor_consultation_fee: float


class UpcomingAppointmentsQuery(BaseModel):
    user_id: Optional[str] = None
    role: Optional[UserRole] = None
    limit: int = Field(default=10, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class AppointmentList(BaseModel):
    appointments: List[AppointmentWithDetails]
    total_count: int
    has_more: bool