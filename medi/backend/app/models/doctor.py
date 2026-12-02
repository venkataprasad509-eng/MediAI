from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime, date, time
from enum import Enum


class DoctorSpecialty(str, Enum):
    GENERAL_MEDICINE = "general_medicine"
    CARDIOLOGY = "cardiology"
    DERMATOLOGY = "dermatology"
    NEUROLOGY = "neurology"
    ORTHOPEDICS = "orthopedics"
    PEDIATRICS = "pediatrics"
    PSYCHIATRY = "psychiatry"
    RADIOLOGY = "radiology"
    SURGERY = "surgery"
    GYNECOLOGY = "gynecology"
    UROLOGY = "urology"
    ONCOLOGY = "oncology"
    OPHTHALMOLOGY = "ophthalmology"
    ENT = "ent"
    ANESTHESIOLOGY = "anesthesiology"


class VerificationStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class DoctorProfile(BaseModel):
    id: str
    user_id: str
    full_name: Optional[str] = ""
    email: Optional[str] = ""
    specialty: str
    license_number: str
    years_experience: int = 0
    education: List[str] = []
    certifications: List[str] = []
    hospital_affiliations: List[str] = []
    consultation_fee: float = 0.0
    bio: Optional[str] = None
    languages: List[str] = []
    address: Optional[str] = None
    clinic_address: Optional[str] = None
    location: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    rating: float = 0.0
    total_reviews: int = 0
    total_consultations: int = 0
    avatar_url: Optional[str] = None
    verification_status: str = "verified"
    verification_documents: List[str] = []
    is_available_online: bool = True
    is_available_in_person: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class DoctorSearchFilters(BaseModel):
    specialty: Optional[DoctorSpecialty] = None
    location: Optional[str] = None
    rating: Optional[float] = None
    availability: Optional[bool] = None
    consultation_type: Optional[str] = None  # "online" or "in_person"


class DoctorListItem(BaseModel):
    id: str
    user_id: str
    full_name: str
    specialty: str
    years_experience: int
    consultation_fee: float
    rating: float
    total_reviews: int
    avatar_url: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    location: Optional[str] = None
    is_available_online: bool
    is_available_in_person: bool
    next_available_slot: Optional[datetime] = None


class DoctorAvailabilitySlot(BaseModel):
    id: str
    doctor_id: str
    available_date: date
    time_slot: str
    is_available: bool = True
    current_appointments: int = 0
    max_appointments: int = 1
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class DoctorSlotCreate(BaseModel):
    available_date: date
    time_slot: str
    max_appointments: int = 1


class DoctorAvailabilityUpdate(BaseModel):
    slots: List[Dict[str, Any]]  # Array of slot updates


class DoctorVerificationRequest(BaseModel):
    doctor_id: str
    status: VerificationStatus
    rejection_reason: Optional[str] = None