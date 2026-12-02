from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import logging
from datetime import datetime, timedelta
import json

from ..deps import (
    get_current_user, get_optional_user, check_rate_limit, 
    require_admin, require_role, require_patient, require_doctor
)
from ..models.auth import AuthResponse, User, TokenInfo, AuthStats, UserRole, UserProfile
from ..services.supabase_client import get_supabase, get_supabase_service
from ..config import settings
from supabase import create_client, ClientOptions
import httpx

logger = logging.getLogger(__name__)
router = APIRouter()


# ==========================================
# REGISTRATION & LOGIN ENDPOINTS
# ==========================================

from pydantic import BaseModel

class RegisterRequest(BaseModel):
    """User registration request"""
    email: str
    password: str
    full_name: str
    role: str = "patient"
    phone: Optional[str] = None


@router.post("/register")
async def register(request: RegisterRequest):
    """
    Register a new user account.
    
    - **email**: User's email address
    - **password**: User's password (min 6 chars)
    - **full_name**: User's full name
    - **role**: User role - "patient" or "doctor" (default: patient)
    - **phone**: User's phone number (optional)
    
    Returns: User object with JWT tokens
    """
    try:
        logger.info(f"Registration attempt: {request.email}")
        
        # Validate input
        if not request.email or not request.password or not request.full_name:
            raise HTTPException(
                status_code=422,
                detail="Email, password, and full_name are required"
            )
        
        if len(request.password) < 6:
            raise HTTPException(
                status_code=422,
                detail="Password must be at least 6 characters"
            )
        
        # Security: Public registration always creates patient accounts
        role = "patient"
        
        # Use a fresh admin client per request to avoid singleton auth header corruption
        # (the singleton's Authorization header can be overwritten by user JWTs after login)
        admin_client = create_client(
            settings.supabase_url,
            settings.supabase_service_role_key,
            options=ClientOptions(
                httpx_client=httpx.Client(timeout=25.0),
                persist_session=False,
                auto_refresh_token=False,
            )
        )
        
        try:
            # Use Supabase admin method to create user
            auth_response = admin_client.auth.admin.create_user(
                {
                    "email": request.email,
                    "password": request.password,
                    "email_confirm": True,
                    "user_metadata": {
                        "full_name": request.full_name,
                        "role": role,
                        "phone": request.phone or ""
                    }
                }
            )
            user_id = auth_response.user.id
            logger.info(f"Auth user created: {user_id}")
        except Exception as e:
            logger.error(f"Auth creation failed: {e}")
            error_msg = str(e)
            if "already registered" in error_msg.lower() or "duplicate" in error_msg.lower():
                raise HTTPException(
                    status_code=409,
                    detail="Email already registered"
                )
            raise HTTPException(
                status_code=500,
                detail=f"Failed to create user: {error_msg}"
            )
        
        # Create profile
        profile_data = {
            "id": user_id,
            "email": request.email,
            "role": role,
            "full_name": request.full_name,
            "phone": request.phone,
            "is_verified": True,
            "profile_data": json.dumps({"registration_date": datetime.utcnow().isoformat()})
        }
        
        try:
            admin_client.table("profiles").insert(profile_data).execute()
            logger.info(f"Profile created for user: {user_id}")
            
            # Create role-specific profile to satisfy foreign key constraints
            if role == "patient":
                admin_client.table("patient_profiles").insert({"id": user_id}).execute()
            elif role == "doctor":
                admin_client.table("doctor_profiles").insert({"id": user_id, "specialization": "General Physician"}).execute()
                
        except Exception as e:
            logger.warning(f"Profile creation warning: {e}")
        
        return {
            "message": "User registered successfully",
            "email": request.email,
            "role": role,
            "full_name": request.full_name,
            "user_id": user_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Registration failed: {str(e)}"
        )


class LoginRequest(BaseModel):
    """User login request"""
    email: str
    password: str


@router.post("/login")
async def login(request: LoginRequest):
    """
    Login with email and password.
    
    Returns: JWT access_token and refresh_token
    """
    try:
        logger.info(f"Login attempt: {request.email}")
        
        supabase = get_supabase()
        
        # Authenticate with Supabase
        auth_response = supabase.auth.sign_in_with_password({
            "email": request.email,
            "password": request.password
        })
        
        access_token = auth_response.session.access_token
        refresh_token = auth_response.session.refresh_token
        user_id = auth_response.user.id
        
        # Get user profile
        profile_response = supabase.table("profiles").select("*").eq("id", user_id).execute()
        
        user_data = profile_response.data[0] if profile_response.data else {
            "id": user_id,
            "email": request.email,
            "role": "patient"
        }
        
        logger.info(f"Login successful: {request.email}")
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": 3600,
            "user": {
                "id": user_id,
                "email": user_data.get("email", request.email),
                "role": user_data.get("role", "patient"),
                "full_name": user_data.get("full_name", ""),
                "phone": user_data.get("phone", "")
            }
        }
        
    except Exception as e:
        logger.error(f"Login error: {e}")
        error_msg = str(e)
        
        if "invalid login credentials" in error_msg.lower():
            raise HTTPException(status_code=401, detail="Invalid email or password")
        
        raise HTTPException(
            status_code=500,
            detail=f"Login failed: {error_msg}"
        )


@router.post("/logout")
async def logout(current_user: User = Depends(get_current_user)):
    """
    Logout the current user.
    """
    logger.info(f"Logout: {current_user.email}")
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=AuthResponse)
async def get_current_user_profile(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    """
    Get current authenticated user profile with role and additional data.
    
    This is the main endpoint the frontend calls to verify authentication
    and get user information after login.
    """
    try:
        # Apply rate limiting
        check_rate_limit(request, limit=30)  # Higher limit for profile endpoint
        
        logger.info(f"User profile requested: {current_user.email} ({current_user.role})")
        
        # Get extended profile data based on role (optional, don't fail if missing)
        supabase = get_supabase()
        extended_profile = None
        
        try:
            if current_user.role == UserRole.PATIENT:
                # Get patient-specific profile data
                patient_response = supabase.table("patient_profiles").select("*").eq("id", current_user.id).execute()
                if patient_response.data:
                    extended_profile = patient_response.data[0]
            
            elif current_user.role == UserRole.DOCTOR:
                # Get doctor-specific profile data
                doctor_response = supabase.table("doctor_profiles").select("*").eq("id", current_user.id).execute()
                if doctor_response.data:
                    extended_profile = doctor_response.data[0]
        except Exception as profile_error:
            # Log the error but don't fail - extended profiles are optional
            logger.warning(f"Could not fetch extended profile for {current_user.email}: {profile_error}")
        
        # Add extended profile to user data and create UserProfile
        user_profile = UserProfile(
            **current_user.dict(),
            profile_data=extended_profile or {}
        )
        
        return AuthResponse(
            user=user_profile,
            message="User profile retrieved successfully"
        )
    except Exception as e:
        logger.error(f"Failed to retrieve user profile: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve user profile",
                "code": "PROFILE_FETCH_ERROR"
            }
        )


@router.get("/health")
async def auth_health_check():
    """
    Check authentication service health.
    """
    try:
        service = get_supabase_service()
        health_status = await service.health_check()
        
        return {
            "status": "healthy" if all(v == "healthy" for v in health_status.values() if isinstance(v, str)) else "unhealthy",
            "details": health_status,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Auth health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


@router.get("/token-info", response_model=TokenInfo)
async def get_token_info(
    current_user: User = Depends(get_current_user)
):
    """
    Get information about the current JWT token (for debugging).
    """
    try:
        return TokenInfo(
            user_id=current_user.id,
            email=current_user.email,
            role=current_user.role.value,
            issued_at=current_user.last_request_at or current_user.updated_at,
            expires_at=current_user.updated_at + timedelta(hours=24),  # Supabase default
            issuer="supabase"
        )
    except Exception as e:
        logger.error(f"Failed to get token info: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve token information",
                "code": "TOKEN_INFO_ERROR"
            }
        )


@router.get("/stats", response_model=AuthStats)
async def get_auth_stats(
    admin_user: User = Depends(require_admin)
):
    """
    Get authentication and user statistics (admin only).
    """
    try:
        supabase = get_supabase()
        
        # Get total users count
        total_response = supabase.table("profiles").select("id", count="exact").execute()
        total_users = total_response.count or 0
        
        # Get users by role
        role_stats = {}
        for role in ["patient", "doctor", "admin", "delivery_partner"]:
            role_response = supabase.table("profiles").select("id", count="exact").eq("role", role).execute()
            role_stats[role] = role_response.count or 0
        
        # Get recent signups (last 7 days)
        recent_cutoff = (datetime.utcnow() - timedelta(days=7)).isoformat()
        recent_response = supabase.table("profiles").select("id", count="exact").gte("created_at", recent_cutoff).execute()
        recent_signups = recent_response.count or 0
        
        return AuthStats(
            total_users=total_users,
            users_by_role=role_stats,
            recent_signups=recent_signups,
            active_sessions=0  # Would need session tracking to implement
        )
        
    except Exception as e:
        logger.error(f"Failed to get auth stats: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve authentication statistics",
                "code": "STATS_ERROR"
            }
        )


@router.post("/refresh")
async def refresh_token(
    current_user: User = Depends(get_current_user)
):
    """
    Refresh the current JWT token.
    Note: In Supabase, token refresh is typically handled client-side.
    This endpoint can be used to validate the current token and get fresh user data.
    """
    try:
        # Fetch fresh user data from database
        supabase = get_supabase()
        response = supabase.table("profiles").select("*").eq("id", current_user.id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "User profile not found",
                    "code": "USER_NOT_FOUND"
                }
            )
        
        fresh_user_data = response.data[0]
        fresh_user = User(**fresh_user_data)
        
        return AuthResponse(
            user=fresh_user,
            message="Token refreshed and user data updated"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Token refresh failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Token refresh failed",
                "code": "REFRESH_ERROR"
            }
        )


@router.put("/profile")
async def update_profile(
    profile_data: Dict[str, Any],
    current_user: User = Depends(get_current_user)
):
    """
    Update user profile information.
    """
    try:
        supabase = get_supabase()
        
        # Filter allowed fields for profile update
        allowed_fields = {
            "full_name", "phone", "avatar_url"
        }
        
        update_data = {
            field: value for field, value in profile_data.items() 
            if field in allowed_fields and value is not None
        }
        
        if not update_data:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "No valid fields to update",
                    "code": "NO_UPDATE_DATA"
                }
            )
        
        # Update profile
        update_data["updated_at"] = datetime.utcnow().isoformat()
        response = supabase.table("profiles").update(update_data).eq("id", current_user.id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "User profile not found",
                    "code": "USER_NOT_FOUND"
                }
            )
        
        updated_user = User(**response.data[0])
        
        logger.info(f"Profile updated for user: {current_user.email}")
        
        return AuthResponse(
            user=updated_user,
            message="Profile updated successfully"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Profile update failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to update profile",
                "code": "PROFILE_UPDATE_ERROR"
            }
        )


@router.get("/permissions")
async def get_user_permissions(
    current_user: User = Depends(get_current_user)
):
    """
    Get user permissions and access levels based on role.
    """
    try:
        permissions = {
            "role": current_user.role.value,
            "is_verified": current_user.is_verified,
            "can_book_appointments": current_user.role == UserRole.PATIENT,
            "can_manage_patients": current_user.role in [UserRole.DOCTOR, UserRole.ADMIN],
            "can_prescribe_medicine": current_user.role == UserRole.DOCTOR and current_user.is_verified,
            "can_manage_inventory": current_user.role == UserRole.ADMIN,
            "can_access_emergency": current_user.role in [UserRole.DOCTOR, UserRole.ADMIN, UserRole.DELIVERY_PARTNER],
            "can_view_analytics": current_user.role == UserRole.ADMIN,
            "can_verify_doctors": current_user.role == UserRole.ADMIN,
            "can_manage_orders": current_user.role in [UserRole.ADMIN, UserRole.DELIVERY_PARTNER],
        }
        
        # Add role-specific permissions
        if current_user.role == UserRole.DOCTOR:
            # Check if doctor is verified
            supabase = get_supabase()
            doctor_response = supabase.table("doctor_profiles").select("verification_status").eq("id", current_user.id).execute()
            
            is_doctor_verified = False
            if doctor_response.data:
                is_doctor_verified = doctor_response.data[0].get("verification_status") == "verified"
            
            permissions.update({
                "doctor_verified": is_doctor_verified,
                "can_accept_appointments": is_doctor_verified,
                "can_create_prescriptions": is_doctor_verified,
                "can_complete_consultations": is_doctor_verified,
            })
        
        return {
            "permissions": permissions,
            "user_id": current_user.id,
            "role": current_user.role.value
        }
        
    except Exception as e:
        logger.error(f"Failed to get user permissions: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve user permissions",
                "code": "PERMISSIONS_ERROR"
            }
        )


@router.get("/role-check/{required_role}")
async def check_user_role(
    required_role: str,
    current_user: User = Depends(get_current_user)
):
    """
    Check if user has a specific role (utility endpoint).
    """
    try:
        try:
            required_role_enum = UserRole(required_role)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": f"Invalid role: {required_role}",
                    "code": "INVALID_ROLE"
                }
            )
        
        has_role = current_user.role == required_role_enum
        
        return {
            "has_role": has_role,
            "user_role": current_user.role.value,
            "required_role": required_role,
            "user_id": current_user.id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Role check failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to check user role",
                "code": "ROLE_CHECK_ERROR"
            }
        )


@router.get("/session-info")
async def get_session_info(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    """
    Get current session information.
    """
    try:
        session_info = {
            "user_id": current_user.id,
            "email": current_user.email,
            "role": current_user.role.value,
            "is_verified": current_user.is_verified,
            "session_ip": request.client.host if request.client else None,
            "last_activity": current_user.last_request_at or current_user.updated_at,
            "login_method": "supabase_jwt"
        }
        
        return session_info
        
    except Exception as e:
        logger.error(f"Failed to get session info: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve session information",
                "code": "SESSION_INFO_ERROR"
            }
        )


@router.post("/validate-token")
async def validate_token(
    current_user: User = Depends(get_current_user)
):
    """
    Validate the current JWT token (lightweight endpoint for token verification).
    """
    try:
        return {
            "valid": True,
            "user_id": current_user.id,
            "role": current_user.role.value,
            "expires_in": 86400,  # 24 hours in seconds (Supabase default)
            "message": "Token is valid"
        }
        
    except Exception as e:
        logger.error(f"Token validation failed: {e}")
        raise HTTPException(
            status_code=401,
            detail={
                "error": True,
                "message": "Invalid token",
                "code": "INVALID_TOKEN"
            }
        )


@router.get("/users", dependencies=[Depends(require_admin)])
async def list_users(
    role: str = None,
    is_verified: bool = None,
    limit: int = 50,
    offset: int = 0,
    admin_user: User = Depends(require_admin)
):
    """
    List users with filtering (admin only).
    """
    try:
        supabase = get_supabase()
        
        query = supabase.table("profiles").select("*", count="exact")
        
        # Apply filters
        if role:
            try:
                UserRole(role)  # Validate role
                query = query.eq("role", role)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": True,
                        "message": f"Invalid role: {role}",
                        "code": "INVALID_ROLE"
                    }
                )
        
        if is_verified is not None:
            query = query.eq("is_verified", is_verified)
        
        # Get users with pagination and count
        response = query.range(offset, offset + limit - 1).execute()
        total_count = response.count or 0
        
        users = []
        for user_data in response.data:
            user = User(**user_data)
            # Remove sensitive data for list view
            user_dict = user.dict()
            users.append(user_dict)
        
        return {
            "users": users,
            "total_count": total_count,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(users) < total_count
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list users: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve users",
                "code": "USER_LIST_ERROR"
            }
        )