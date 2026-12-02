from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, List
from datetime import datetime, date, timedelta
import logging
import re

from ..deps import get_current_user, require_role, require_admin, require_doctor
from ..models.auth import User, UserRole
from ..models.doctor import (
    DoctorProfile, DoctorListItem, DoctorSearchFilters, 
    DoctorAvailabilitySlot, DoctorAvailabilityUpdate, DoctorSlotCreate, VerificationStatus
)
from ..services.supabase_client import get_supabase

logger = logging.getLogger(__name__)
router = APIRouter()

DEFAULT_SLOT_TIMES = ["10:00", "11:00", "14:00", "15:00", "16:00"]


def ensure_doctor_upcoming_slots(supabase, doctor_id: str, days: int = 7) -> None:
    """Create default upcoming 7-day slots if a doctor currently has zero upcoming slots."""
    today = datetime.now().date()
    end_date = today + timedelta(days=days)
    existing = (
        supabase.table("doctor_availability")
        .select("id")
        .eq("doctor_id", doctor_id)
        .gte("available_date", today.isoformat())
        .lte("available_date", end_date.isoformat())
        .limit(1)
        .execute()
    )
    if existing.data:
        return

    rows = []
    for day_offset in range(days):
        slot_date = (today + timedelta(days=day_offset)).isoformat()
        for time_slot in DEFAULT_SLOT_TIMES:
            rows.append({
                "doctor_id": doctor_id,
                "available_date": slot_date,
                "time_slot": time_slot,
                "is_available": True,
                "current_appointments": 0,
                "max_appointments": 1,
            })
    if rows:
        supabase.table("doctor_availability").insert(rows).execute()
        logger.info(f"Auto-generated {len(rows)} default upcoming slots for doctor {doctor_id}")

DEFAULT_DOCTOR_LOCATIONS = [
    "Mumbai, Maharashtra",
    "Bengaluru, Karnataka",
    "Delhi, NCR",
    "Hyderabad, Telangana",
    "Chennai, Tamil Nadu",
    "Kolkata, West Bengal",
    "Pune, Maharashtra",
    "Ahmedabad, Gujarat",
    "Jaipur, Rajasthan",
    "Kochi, Kerala",
    "Chandigarh, Punjab",
    "Lucknow, Uttar Pradesh",
    "Indore, Madhya Pradesh",
    "Bhopal, Madhya Pradesh",
    "Coimbatore, Tamil Nadu",
]

def format_doctor_location(raw_loc: Optional[str], idx: int = 0) -> str:
    if not raw_loc or "POINT" in raw_loc.upper():
        return DEFAULT_DOCTOR_LOCATIONS[idx % len(DEFAULT_DOCTOR_LOCATIONS)]
    return raw_loc


@router.get("/list", response_model=List[DoctorListItem])
async def search_doctors(
    specialty: Optional[str] = Query(None),
    location: Optional[str] = Query(None),
    rating: Optional[float] = Query(None, ge=0, le=5),
    availability: Optional[bool] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user)
):
    """
    Search for doctors with optional filters.
    
    Filters:
    - specialty: Medical specialty (e.g., cardiology, dermatology)
    - location: City or location name
    - rating: Minimum rating (0-5)
    - availability: Only show available doctors
    """
    try:
        supabase = get_supabase()
        
        # Build query
        query = supabase.table("doctor_profiles").select("*", count="exact")
        
        # Apply filters
        if specialty:
            query = query.eq("specialization", specialty)
        
        if location:
            query = query.ilike("clinic_address", f"%{location}%")
        
        if rating is not None:
            query = query.gte("average_rating", rating)
        
        if availability:
            query = query.eq("is_available", True)
        
        # Get doctors with pagination
        response = query.range(offset, offset + limit - 1).execute()
        total_count = response.count or 0
        
        doctors = []
        for idx, doc_data in enumerate(response.data):
            # Fetch profile for each doctor
            profile_resp = supabase.table("profiles").select("full_name, email, avatar_url, is_verified").eq("id", doc_data.get("id")).execute()
            profile_data = profile_resp.data[0] if profile_resp.data else {}
            
            # Only show verified doctors (aligned with get_doctor_details / slots / booking)
            if doc_data.get("verification_status", "verified") != "verified":
                continue
                
            clean_location = format_doctor_location(doc_data.get("clinic_address"), idx)

            doctor = DoctorListItem(
                id=str(doc_data.get("id")),
                user_id=str(doc_data.get("id")),
                full_name=str(profile_data.get("full_name") or "Doctor"),
                specialty=str(doc_data.get("specialization") or "General Physician"),
                years_experience=int(doc_data.get("experience_years") or 0),
                consultation_fee=float(doc_data.get("consultation_fee") or 0.0),
                rating=float(doc_data.get("average_rating") or 0.0),
                total_reviews=int(doc_data.get("total_reviews") or 0),
                avatar_url=profile_data.get("avatar_url") or "",
                city=clean_location,
                state="",
                location=clean_location,
                is_available_online=bool(doc_data.get("is_available", False)),
                is_available_in_person=bool(doc_data.get("is_available", False)),
            )
            doctors.append(doctor)
        
        logger.info(f"Doctor search completed: found {len(doctors)} doctors")
        return doctors
        
    except Exception as e:
        logger.exception(f"Doctor search failed: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to search doctors",
                "code": "DOCTOR_SEARCH_ERROR"
            }
        )


@router.get("/{doctor_id}", response_model=DoctorProfile)
async def get_doctor_details(
    doctor_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get detailed information about a specific doctor.
    """
    try:
        supabase = get_supabase()
        
        # Get doctor profile
        response = supabase.table("doctor_profiles").select("*").eq("id", doctor_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Doctor not found",
                    "code": "DOCTOR_NOT_FOUND"
                }
            )
        
        doctor_data = response.data[0]
        if not isinstance(doctor_data, dict):
            raise HTTPException(status_code=500, detail="Invalid doctor profile data")
        
        # Only show verified doctors unless admin or the doctor themselves
        if (doctor_data.get("verification_status") != "verified" and 
            current_user.id != doctor_id and 
            current_user.role != UserRole.ADMIN):
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Doctor not found or not verified",
                    "code": "DOCTOR_NOT_FOUND"
                }
            )
        
        # Fetch profile for doctor's name, email, avatar
        profile_resp = supabase.table("profiles").select("full_name, email, avatar_url").eq("id", doctor_id).execute()
        profile_data = profile_resp.data[0] if (profile_resp.data and isinstance(profile_resp.data[0], dict)) else {}

        clean_location = format_doctor_location(doctor_data.get("clinic_address"))

        return DoctorProfile(
            id=str(doctor_data.get("id", doctor_id)),
            user_id=str(doctor_data.get("id", doctor_id)),
            full_name=profile_data.get("full_name", ""),
            email=profile_data.get("email", ""),
            avatar_url=profile_data.get("avatar_url", ""),
            specialty=str(doctor_data.get("specialization") or "General Physician"),
            license_number=str(doctor_data.get("license_number") or ""),
            years_experience=int(doctor_data.get("experience_years") or 0),
            consultation_fee=float(doctor_data.get("consultation_fee") or 0.0),
            bio=doctor_data.get("bio") or "",
            clinic_address=clean_location,
            location=clean_location,
            city=clean_location,
            state="",
            rating=float(doctor_data.get("average_rating") or 0.0),
            total_reviews=int(doctor_data.get("total_reviews") or 0),
            is_available_online=bool(doctor_data.get("is_available", True)),
            is_available_in_person=bool(doctor_data.get("is_available", True)),
            verification_status=str(doctor_data.get("verification_status", "verified")),
            created_at=doctor_data.get("created_at"),
            updated_at=doctor_data.get("updated_at"),
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get doctor details: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve doctor details",
                "code": "DOCTOR_DETAIL_ERROR"
            }
        )


@router.get("/{doctor_id}/slots", response_model=List[DoctorAvailabilitySlot])
async def get_doctor_slots(
    doctor_id: str,
    date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format"),
    include_unavailable: bool = Query(False, description="Include disabled/full slots (doctor/admin only)"),
    current_user: User = Depends(get_current_user)
):
    """
    Get available appointment slots for a doctor on a specific date.
    
    If no date is provided, returns slots for the next 7 days.
    """
    try:
        supabase = get_supabase()
        
        # Verify doctor exists and is verified
        doctor_response = supabase.table("doctor_profiles").select("verification_status, is_available").eq("id", doctor_id).execute()
        
        if not doctor_response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Doctor not found",
                    "code": "DOCTOR_NOT_FOUND"
                }
            )
        
        doc_info = doctor_response.data[0] if (doctor_response.data and isinstance(doctor_response.data[0], dict)) else {}
        is_owner_or_admin = (current_user.id == doctor_id or current_user.role == UserRole.ADMIN)
        if doc_info.get("verification_status") != "verified" and not is_owner_or_admin:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Doctor is not verified",
                    "code": "DOCTOR_NOT_VERIFIED"
                }
            )
        
        # Parse date or use default range
        if date:
            try:
                target_date = datetime.strptime(date, "%Y-%m-%d").date()
                start_date = target_date
                end_date = target_date
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": True,
                        "message": "Invalid date format. Use YYYY-MM-DD",
                        "code": "INVALID_DATE_FORMAT"
                    }
                )
        else:
            start_date = datetime.now().date()
            end_date = start_date + timedelta(days=7)

        # Ensure upcoming default slots exist if doctor has no upcoming rows at all
        if doc_info.get("verification_status") == "verified" and doc_info.get("is_available", True) and end_date >= datetime.now().date():
            ensure_doctor_upcoming_slots(supabase, doctor_id, days=7)
        
        # Get availability slots
        query = (
            supabase.table("doctor_availability")
            .select("*")
            .eq("doctor_id", doctor_id)
            .gte("available_date", start_date.isoformat())
            .lte("available_date", end_date.isoformat())
        )
        show_all = include_unavailable and is_owner_or_admin
        if not show_all:
            query = query.eq("is_available", True)
        response = query.order("available_date", desc=False).order("time_slot", desc=False).execute()
        
        slots = []
        for slot_data in (response.data or []):
            if not isinstance(slot_data, dict):
                continue
            current_apts = int(slot_data.get("current_appointments") or 0)
            max_apts = int(slot_data.get("max_appointments") or 1)
            # Check if slot still has capacity (unless doctor/admin requested all slots)
            if show_all or current_apts < max_apts:
                slot = DoctorAvailabilitySlot(
                    id=str(slot_data.get("id")),
                    doctor_id=str(slot_data.get("doctor_id")),
                    available_date=slot_data.get("available_date"),
                    time_slot=str(slot_data.get("time_slot")),
                    is_available=bool(slot_data.get("is_available", True)),
                    current_appointments=current_apts,
                    max_appointments=max_apts,
                    created_at=slot_data.get("created_at"),
                )
                slots.append(slot)
        
        logger.info(f"Retrieved {len(slots)} available slots for doctor {doctor_id}")
        return slots
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get doctor slots: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve availability slots",
                "code": "SLOTS_FETCH_ERROR"
            }
        )


@router.post("/{doctor_id}/slots", response_model=DoctorAvailabilitySlot, dependencies=[Depends(require_doctor)])
async def create_doctor_slot(
    doctor_id: str,
    slot_data: DoctorSlotCreate,
    current_user: User = Depends(require_doctor)
):
    """
    Create a new availability slot for a doctor (doctors only, own profile).
    """
    try:
        if current_user.id != doctor_id:
            raise HTTPException(
                status_code=403,
                detail={"error": True, "message": "You can only manage your own slots", "code": "FORBIDDEN"}
            )

        if not re.match(r"^\d{2}:\d{2}$", slot_data.time_slot):
            raise HTTPException(
                status_code=400,
                detail={"error": True, "message": "time_slot must be in HH:MM format (e.g. 10:30)", "code": "INVALID_TIME_SLOT"}
            )

        supabase = get_supabase()
        date_str = slot_data.available_date.isoformat()

        existing = (
            supabase.table("doctor_availability")
            .select("*")
            .eq("doctor_id", doctor_id)
            .eq("available_date", date_str)
            .eq("time_slot", slot_data.time_slot)
            .execute()
        )
        if existing.data:
            row = existing.data[0]
            # Re-enable existing slot if it already exists
            updated = (
                supabase.table("doctor_availability")
                .update({"is_available": True, "max_appointments": max(1, slot_data.max_appointments)})
                .eq("id", row["id"])
                .execute()
            )
            row = updated.data[0] if updated.data else row
        else:
            inserted = (
                supabase.table("doctor_availability")
                .insert({
                    "doctor_id": doctor_id,
                    "available_date": date_str,
                    "time_slot": slot_data.time_slot,
                    "is_available": True,
                    "current_appointments": 0,
                    "max_appointments": max(1, slot_data.max_appointments),
                })
                .execute()
            )
            row = inserted.data[0]

        return DoctorAvailabilitySlot(
            id=str(row.get("id")),
            doctor_id=str(row.get("doctor_id")),
            available_date=row.get("available_date"),
            time_slot=str(row.get("time_slot")),
            is_available=bool(row.get("is_available", True)),
            current_appointments=int(row.get("current_appointments") or 0),
            max_appointments=int(row.get("max_appointments") or 1),
            created_at=row.get("created_at"),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create doctor slot: {e}")
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to create slot", "code": "SLOT_CREATE_ERROR"}
        )


@router.put("/{doctor_id}/availability", dependencies=[Depends(require_doctor)])
async def update_doctor_availability(
    doctor_id: str,
    update_data: DoctorAvailabilityUpdate,
    current_user: User = Depends(require_doctor)
):
    """
    Update doctor availability slots (doctors only, can only update own).
    """
    try:
        # Verify doctor is updating their own availability
        if current_user.id != doctor_id:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You can only update your own availability",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Verify doctor exists
        doctor_response = supabase.table("doctor_profiles").select("id").eq("id", doctor_id).execute()
        if not doctor_response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Doctor profile not found",
                    "code": "DOCTOR_NOT_FOUND"
                }
            )
        
        # Update availability slots (only columns present in doctor_availability table)
        for slot in update_data.slots:
            slot_id = slot.get("id")
            if not slot_id:
                continue
            update_payload = {
                "is_available": bool(slot.get("is_available", True)),
            }
            if slot.get("max_appointments") is not None:
                update_payload["max_appointments"] = int(slot["max_appointments"])
            
            # Update slot
            supabase.table("doctor_availability").update(update_payload).eq("id", slot_id).eq("doctor_id", doctor_id).execute()
        
        logger.info(f"Updated {len(update_data.slots)} availability slots for doctor {doctor_id}")
        
        return {
            "message": "Availability updated successfully",
            "slots_updated": len(update_data.slots)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update doctor availability: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to update availability",
                "code": "AVAILABILITY_UPDATE_ERROR"
            }
        )


@router.post("/{doctor_id}/verify", dependencies=[Depends(require_admin)])
async def verify_doctor(
    doctor_id: str,
    verification_data: dict,
    admin_user: User = Depends(require_admin)
):
    """
    Verify or reject a doctor's profile (admin only).
    """
    try:
        status = verification_data.get("status")
        rejection_reason = verification_data.get("rejection_reason")
        
        # Validate status
        if status not in ["verified", "rejected"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Invalid verification status",
                    "code": "INVALID_STATUS"
                }
            )
        
        if status == "rejected" and not rejection_reason:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Rejection reason is required",
                    "code": "MISSING_REASON"
                }
            )
        
        supabase = get_supabase()
        
        # Update doctor verification status
        update_data = {
            "verification_status": status,
            "verified_at": datetime.utcnow().isoformat() if status == "verified" else None,
            "verified_by": admin_user.id if status == "verified" else None,
            "rejection_reason": rejection_reason if status == "rejected" else None,
            "updated_at": datetime.utcnow().isoformat()
        }
        
        response = supabase.table("doctor_profiles").update(update_data).eq("id", doctor_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Doctor not found",
                    "code": "DOCTOR_NOT_FOUND"
                }
            )
        
        logger.info(f"Doctor {doctor_id} verification status changed to {status} by admin {admin_user.id}")
        
        return {
            "message": f"Doctor verification status updated to {status}",
            "doctor_id": doctor_id,
            "status": status
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to verify doctor: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to verify doctor",
                "code": "VERIFICATION_ERROR"
            }
        )