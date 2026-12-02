from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    PATIENT = "patient"
    DOCTOR = "doctor" 
    ADMIN = "admin"
    DELIVERY_PARTNER = "delivery_partner"


class User(BaseModel):
    id: str
    email: EmailStr
    role: UserRole
    full_name: str
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    is_verified: bool = False
    created_at: datetime
    updated_at: datetime
    
    # Runtime fields (not stored in DB)
    last_request_at: Optional[datetime] = None
    request_ip: Optional[str] = None
    
    class Config:
        from_attributes = True
        use_enum_values = True


class UserProfile(BaseModel):
    id: str
    email: EmailStr
    role: UserRole
    full_name: str
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    is_verified: bool = False
    profile_data: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        use_enum_values = True


class AuthResponse(BaseModel):
    user: UserProfile
    message: str = "Authentication successful"


class TokenInfo(BaseModel):
    """JWT token information for debugging/admin purposes."""
    user_id: str
    email: str
    role: str
    issued_at: datetime
    expires_at: datetime
    issuer: Optional[str] = None


class AuthStats(BaseModel):
    """Authentication statistics."""
    total_users: int
    users_by_role: Dict[str, int]
    recent_signups: int
    active_sessions: int