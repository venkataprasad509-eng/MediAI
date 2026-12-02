from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from datetime import datetime, timedelta
import logging

from ..deps import get_current_user, require_patient
from ..models.auth import User, UserRole
from ..models.patient import PatientProfile, PatientProfileUpdate, PatientDashboardSummary, UserAddress, UserAddressCreate
from ..services.supabase_client import get_supabase

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/{patient_id}/profile", response_model=PatientProfile)
async def get_patient_profile(
    patient_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get patient profile (patient can view own, doctor can view their patients, admin can view all).
    """
    try:
        # Authorization check
        if (current_user.id != patient_id and 
            current_user.role not in [UserRole.ADMIN, UserRole.DOCTOR]):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to view this profile",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Get patient profile
        response = supabase.table("patient_profiles").select("*").eq("id", patient_id).execute()
        
        if not response.data:
            # Create default profile if it doesn't exist
            default_profile = {
                "id": patient_id
            }
            create_response = supabase.table("patient_profiles").insert(default_profile).execute()
            
            if create_response.data:
                return PatientProfile(**create_response.data[0])
            
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Patient profile not found",
                    "code": "PROFILE_NOT_FOUND"
                }
            )
        
        return PatientProfile(**response.data[0])
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get patient profile: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve patient profile",
                "code": "PROFILE_ERROR"
            }
        )


@router.put("/{patient_id}/profile", response_model=PatientProfile)
async def update_patient_profile(
    patient_id: str,
    profile_update: PatientProfileUpdate,
    current_user: User = Depends(get_current_user)
):
    """
    Update patient profile (patient can update own, admin can update any).
    """
    try:
        # Authorization check
        if current_user.id != patient_id and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You can only update your own profile",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Prepare update data (exclude None values)
        update_data = {
            k: v for k, v in profile_update.dict().items() 
            if v is not None
        }
        
        if not update_data:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "No fields to update",
                    "code": "NO_UPDATE_DATA"
                }
            )
        
        update_data["updated_at"] = datetime.utcnow().isoformat()
        
        # Update profile
        response = supabase.table("patient_profiles").update(update_data).eq("id", patient_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Patient profile not found",
                    "code": "PROFILE_NOT_FOUND"
                }
            )
        
        logger.info(f"Patient profile updated for {patient_id}")
        
        return PatientProfile(**response.data[0])
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update patient profile: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to update patient profile",
                "code": "UPDATE_ERROR"
            }
        )


@router.get("/{patient_id}/dashboard-summary", response_model=PatientDashboardSummary)
async def get_patient_dashboard_summary(
    patient_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get patient dashboard summary with upcoming appointments, recent prescriptions, and health metrics.
    """
    try:
        # Authorization check
        if current_user.id != patient_id and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You can only view your own dashboard",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Get upcoming appointments count
        upcoming_response = supabase.table("appointments").select("id", count="exact").eq("patient_id", patient_id).gte("scheduled_date", datetime.now().date().isoformat()).in_("status", ["scheduled", "confirmed"]).execute()
        upcoming_count = upcoming_response.count or 0
        
        # Get recent prescriptions count (last 30 days)
        thirty_days_ago = (datetime.now() - timedelta(days=30)).isoformat()
        recent_rx_response = supabase.table("prescriptions").select("id", count="exact").eq("patient_id", patient_id).gte("created_at", thirty_days_ago).execute()
        recent_rx_count = recent_rx_response.count or 0
        
        # Get next appointment details
        next_apt_response = supabase.table("appointments").select("*").eq("patient_id", patient_id).gte("scheduled_date", datetime.now().date().isoformat()).in_("status", ["scheduled", "confirmed"]).order("scheduled_date", desc=False).limit(1).execute()
        
        next_appointment = None
        if next_apt_response.data:
            apt = next_apt_response.data[0]
            # Get doctor details
            doctor_response = supabase.table("profiles").select("full_name").eq("id", apt.get("doctor_id")).execute()
            doctor_name = doctor_response.data[0].get("full_name") if doctor_response.data else "Unknown"
            
            next_appointment = {
                "id": apt.get("id"),
                "doctor_name": doctor_name,
                "date": apt.get("scheduled_date"),
                "time": apt.get("scheduled_time"),
                "type": apt.get("consultation_type")
            }
        
        # Get recent orders count
        recent_orders_response = supabase.table("orders").select("id", count="exact").eq("customer_id", patient_id).gte("created_at", thirty_days_ago).execute()
        recent_orders = recent_orders_response.count or 0
        
        # TODO: Get last risk score from ML predictions (when risk model is implemented)
        last_risk_score = None
        last_risk_category = None
        
        return PatientDashboardSummary(
            upcoming_appointments=upcoming_count,
            recent_prescriptions=recent_rx_count,
            last_risk_score=last_risk_score,
            last_risk_category=last_risk_category,
            next_appointment=next_appointment,
            recent_orders=recent_orders
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get patient dashboard summary: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve dashboard summary",
                "code": "DASHBOARD_ERROR"
            }
        )

# ==========================================
# ADDRESS MANAGEMENT
# ==========================================

@router.get("/{patient_id}/addresses")
async def get_patient_addresses(
    patient_id: str,
    current_user: User = Depends(get_current_user)
):
    try:
        if current_user.id != patient_id and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={"error": True, "message": "Forbidden", "code": "FORBIDDEN"}
            )
        
        supabase = get_supabase()
        response = supabase.table("user_addresses").select("*").eq("user_id", patient_id).execute()
        return response.data
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get addresses: {e}")
        raise HTTPException(status_code=500, detail={"error": True, "message": "Server error"})

@router.post("/{patient_id}/addresses")
async def add_patient_address(
    patient_id: str,
    address: UserAddressCreate,
    current_user: User = Depends(get_current_user)
):
    try:
        if current_user.id != patient_id and current_user.role != UserRole.ADMIN:
            raise HTTPException(status_code=403, detail={"error": True, "message": "Forbidden"})
            
        supabase = get_supabase()
        address_dict = address.dict()
        address_dict["user_id"] = patient_id
        
        if address_dict.get("is_default"):
            # Update all others to not default
            supabase.table("user_addresses").update({"is_default": False}).eq("user_id", patient_id).execute()
            
        response = supabase.table("user_addresses").insert(address_dict).execute()
        if not response.data:
            raise HTTPException(status_code=500, detail={"error": True, "message": "Failed to add address"})
            
        return response.data[0]
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to add address: {e}")
        raise HTTPException(status_code=500, detail={"error": True, "message": "Server error"})

@router.put("/{patient_id}/addresses/{address_id}")
async def update_patient_address(
    patient_id: str,
    address_id: str,
    address: UserAddressCreate,
    current_user: User = Depends(get_current_user)
):
    try:
        if current_user.id != patient_id and current_user.role != UserRole.ADMIN:
            raise HTTPException(status_code=403, detail={"error": True, "message": "Forbidden"})
            
        supabase = get_supabase()
        address_dict = address.dict()
        address_dict["updated_at"] = datetime.utcnow().isoformat()
        
        if address_dict.get("is_default"):
            supabase.table("user_addresses").update({"is_default": False}).eq("user_id", patient_id).execute()
            
        response = supabase.table("user_addresses").update(address_dict).eq("id", address_id).eq("user_id", patient_id).execute()
        if not response.data:
            raise HTTPException(status_code=404, detail={"error": True, "message": "Address not found"})
            
        return response.data[0]
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update address: {e}")
        raise HTTPException(status_code=500, detail={"error": True, "message": "Server error"})

@router.delete("/{patient_id}/addresses/{address_id}")
async def delete_patient_address(
    patient_id: str,
    address_id: str,
    current_user: User = Depends(get_current_user)
):
    try:
        if current_user.id != patient_id and current_user.role != UserRole.ADMIN:
            raise HTTPException(status_code=403, detail={"error": True, "message": "Forbidden"})
            
        supabase = get_supabase()
        response = supabase.table("user_addresses").delete().eq("id", address_id).eq("user_id", patient_id).execute()
        
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete address: {e}")
        raise HTTPException(status_code=500, detail={"error": True, "message": "Server error"})