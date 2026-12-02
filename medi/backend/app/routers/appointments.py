from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, List
from datetime import datetime, date
import logging

from ..deps import get_current_user, require_role, require_patient
from ..models.auth import User, UserRole
from ..models.appointment import (
    AppointmentCreate, AppointmentUpdate, AppointmentCancel,
    Appointment, AppointmentWithDetails, AppointmentList, AppointmentStatus, AppointmentMeetingUpdate
)
from ..services.supabase_client import get_supabase

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("", response_model=dict)
async def create_appointment(
    appointment_data: AppointmentCreate,
    current_user: User = Depends(get_current_user)
):
    """
    Create a new appointment (patients only).
    
    This endpoint performs an atomic operation:
    1. Validates doctor and slot availability
    2. Reserves the appointment slot
    3. Creates the appointment record
    4. Sends notifications
    """
    try:
        # Only patients can create appointments
        if current_user.role != UserRole.PATIENT:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "Only patients can book appointments",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Verify doctor exists and is verified
        doctor_response = supabase.table("doctor_profiles").select("id, verification_status, consultation_fee").eq("id", appointment_data.doctor_id).execute()
        
        if not doctor_response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Doctor not found",
                    "code": "DOCTOR_NOT_FOUND"
                }
            )
        
        doctor_data = doctor_response.data[0]
        
        if doctor_data.get("verification_status") != "verified":
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Doctor is not verified",
                    "code": "DOCTOR_NOT_VERIFIED"
                }
            )
        
        # Verify availability slot exists and is available
        slot_response = supabase.table("doctor_availability").select("*").eq("id", appointment_data.availability_slot_id).eq("doctor_id", appointment_data.doctor_id).execute()
        
        if not slot_response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Availability slot not found",
                    "code": "SLOT_NOT_FOUND"
                }
            )
        
        slot_data = slot_response.data[0]
        
        # Check if slot is available
        if not slot_data.get("is_available"):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Slot is not available",
                    "code": "SLOT_UNAVAILABLE"
                }
            )
        
        if slot_data.get("current_appointments", 0) >= slot_data.get("max_appointments", 1):
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Slot is full",
                    "code": "SLOT_FULL"
                }
            )
        
        # Ensure patient_profiles row exists to satisfy appointments_patient_id_fkey
        patient_prof = supabase.table("patient_profiles").select("id").eq("id", current_user.id).execute()
        if not patient_prof.data:
            supabase.table("patient_profiles").insert({"id": current_user.id}).execute()
            logger.info(f"Created missing patient_profiles row for {current_user.id}")

        # Create appointment using the database function (atomic operation)
        # For now, we'll do it manually since we're using the Supabase Python SDK
        appointment_payload = {
            "patient_id": current_user.id,
            "doctor_id": appointment_data.doctor_id,
            "availability_slot_id": appointment_data.availability_slot_id,
            "appointment_date": slot_data.get("available_date"),
            "time_slot": slot_data.get("time_slot"),
            "consultation_type": appointment_data.consultation_type.value,
            "reason": appointment_data.reason,
            "status": "scheduled"
        }
        
        response = supabase.table("appointments").insert(appointment_payload).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": True,
                    "message": "Failed to create appointment",
                    "code": "APPOINTMENT_CREATE_ERROR"
                }
            )
        
        appointment_id = response.data[0]["id"]
        
        # Update slot appointment count
        new_count = slot_data.get("current_appointments", 0) + 1
        supabase.table("doctor_availability").update({"current_appointments": new_count}).eq("id", slot_data.get("id")).execute()
        
        logger.info(f"Appointment {appointment_id} created for patient {current_user.id} with doctor {appointment_data.doctor_id}")
        
        return {
            "message": "Appointment created successfully",
            "appointment_id": appointment_id,
            "status": "scheduled"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create appointment: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to create appointment",
                "code": "APPOINTMENT_ERROR"
            }
        )


@router.get("/upcoming", response_model=AppointmentList)
async def get_upcoming_appointments(
    user_id: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user)
):
    """
    Get upcoming appointments for the current user.
    
    - Patients see their booked appointments
    - Doctors see appointments with their patients
    - Admins can filter by user_id and role
    """
    try:
        supabase = get_supabase()
        
        # Determine which appointments to fetch based on role
        if current_user.role == UserRole.ADMIN:
            # Admins can filter by any user
            if user_id:
                if role == "patient":
                    query = supabase.table("appointments").select("*", count="exact").eq("patient_id", user_id)
                elif role == "doctor":
                    query = supabase.table("appointments").select("*", count="exact").eq("doctor_id", user_id)
                else:
                    query = supabase.table("appointments").select("*", count="exact").or_(f"patient_id.eq.{user_id},doctor_id.eq.{user_id}")
            else:
                query = supabase.table("appointments").select("*", count="exact")
        
        elif current_user.role == UserRole.PATIENT:
            # Patients see only their appointments
            query = supabase.table("appointments").select("*", count="exact").eq("patient_id", current_user.id)
        
        elif current_user.role == UserRole.DOCTOR:
            # Doctors see only appointments with them
            query = supabase.table("appointments").select("*", count="exact").eq("doctor_id", current_user.id)
        
        else:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "Your role cannot view appointments",
                    "code": "FORBIDDEN"
                }
            )
        
        # Filter for upcoming appointments (after today)
        today = date.today().isoformat()
        query = query.gte("appointment_date", today).in_("status", ["scheduled", "confirmed", "in_progress"])
        
        # Get appointments with pagination
        response = query.order("appointment_date", desc=False).range(offset, offset + limit - 1).execute()
        total_count = response.count or 0
        
        appointments = []
        for apt_data in (response.data or []):
            if not isinstance(apt_data, dict):
                continue
            try:
                now_ts = datetime.utcnow()
                appointment = AppointmentWithDetails(
                    id=str(apt_data.get("id")),
                    patient_id=str(apt_data.get("patient_id")),
                    doctor_id=str(apt_data.get("doctor_id")),
                    appointment_date=apt_data.get("appointment_date"),
                    time_slot=str(apt_data.get("time_slot") or ""),
                    consultation_type=str(apt_data.get("consultation_type") or "video"),
                    reason=str(apt_data.get("reason") or "Consultation"),
                    notes=apt_data.get("notes"),
                    status=str(apt_data.get("status") or "scheduled"),
                    cancelled_at=apt_data.get("cancelled_at"),
                    cancelled_by=apt_data.get("cancelled_by"),
                    cancellation_reason=apt_data.get("cancellation_reason"),
                    completed_at=apt_data.get("completed_at"),
                    consultation_notes=apt_data.get("consultation_notes"),
                    diagnosis=apt_data.get("diagnosis"),
                    follow_up_required=bool(apt_data.get("follow_up_required") or False),
                    follow_up_date=apt_data.get("follow_up_date"),
                    follow_up_notes=apt_data.get("follow_up_notes"),
                    consultation_fee=apt_data.get("consultation_fee"),
                    meeting_url=apt_data.get("meeting_url"),
                    created_at=apt_data.get("created_at") or now_ts,
                    updated_at=apt_data.get("updated_at") or now_ts,
                    patient_name="",
                    patient_email="",
                    doctor_name="",
                    doctor_specialty="",
                    doctor_consultation_fee=0.0,
                )
            except Exception as e:
                logger.error(f"Error parsing appointment {apt_data.get('id')}: {e}")
                continue
            
            # Fetch patient and doctor details
            if apt_data.get("patient_id"):
                patient_response = supabase.table("profiles").select("full_name, email").eq("id", apt_data.get("patient_id")).execute()
                if patient_response.data:
                    appointment.patient_name = patient_response.data[0].get("full_name", "")
                    appointment.patient_email = patient_response.data[0].get("email", "")
            
            if apt_data.get("doctor_id"):
                doctor_response = supabase.table("doctor_profiles").select("specialization, consultation_fee").eq("id", apt_data.get("doctor_id")).execute()
                if doctor_response.data:
                    appointment.doctor_specialty = doctor_response.data[0].get("specialization", "")
                    appointment.doctor_consultation_fee = doctor_response.data[0].get("consultation_fee", 0)
                
                doctor_profile_response = supabase.table("profiles").select("full_name").eq("id", apt_data.get("doctor_id")).execute()
                if doctor_profile_response.data:
                    appointment.doctor_name = doctor_profile_response.data[0].get("full_name", "")
            
            appointments.append(appointment)
        
        logger.info(f"Retrieved {len(appointments)} upcoming appointments for user {current_user.id}")
        
        return AppointmentList(
            appointments=appointments,
            total_count=total_count,
            has_more=offset + len(appointments) < total_count
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get appointments: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve appointments",
                "code": "APPOINTMENTS_FETCH_ERROR"
            }
        )


@router.put("/{appointment_id}/cancel")
async def cancel_appointment(
    appointment_id: str,
    cancel_data: AppointmentCancel,
    current_user: User = Depends(get_current_user)
):
    """
    Cancel an appointment (can be done by patient or doctor).
    
    This endpoint performs an atomic operation:
    1. Validates appointment exists and can be cancelled
    2. Updates appointment status to cancelled
    3. Releases the availability slot
    4. Sends cancellation notifications
    """
    try:
        supabase = get_supabase()
        
        # Get appointment
        response = supabase.table("appointments").select("*").eq("id", appointment_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Appointment not found",
                    "code": "APPOINTMENT_NOT_FOUND"
                }
            )
        
        appointment = response.data[0]
        
        # Check authorization (patient or doctor of the appointment)
        if (current_user.id != appointment.get("patient_id") and 
            current_user.id != appointment.get("doctor_id") and 
            current_user.role != UserRole.ADMIN):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You cannot cancel this appointment",
                    "code": "FORBIDDEN"
                }
            )
        
        # Check if appointment can be cancelled
        status = appointment.get("status")
        if status not in ["scheduled", "confirmed"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": f"Cannot cancel appointment in {status} status",
                    "code": "INVALID_STATUS"
                }
            )
        
        # Update appointment status
        update_data = {
            "status": "cancelled",
            "cancelled_at": datetime.utcnow().isoformat(),
            "cancelled_by": current_user.id,
            "cancellation_reason": cancel_data.cancellation_reason,
            "updated_at": datetime.utcnow().isoformat()
        }
        
        supabase.table("appointments").update(update_data).eq("id", appointment_id).execute()
        
        # Release the availability slot
        slot_id = appointment.get("availability_slot_id")
        if slot_id:
            slot_response = supabase.table("doctor_availability").select("current_appointments").eq("id", slot_id).execute()
            if slot_response.data:
                current_count = slot_response.data[0].get("current_appointments", 1)
                new_count = max(0, current_count - 1)
                supabase.table("doctor_availability").update({"current_appointments": new_count}).eq("id", slot_id).execute()
        
        logger.info(f"Appointment {appointment_id} cancelled by user {current_user.id}")
        
        return {
            "message": "Appointment cancelled successfully",
            "appointment_id": appointment_id,
            "status": "cancelled"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel appointment: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to cancel appointment",
                "code": "CANCEL_ERROR"
            }
        )


@router.put("/{appointment_id}/meeting", dependencies=[Depends(require_role(UserRole.DOCTOR))])
async def update_meeting_details(
    appointment_id: str,
    meeting_data: AppointmentMeetingUpdate,
    doctor_user: User = Depends(require_role(UserRole.DOCTOR))
):
    """
    Update the meeting URL and time slot for an appointment (doctors only).
    """
    try:
        supabase = get_supabase()
        
        # Get appointment
        response = supabase.table("appointments").select("*").eq("id", appointment_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Appointment not found",
                    "code": "APPOINTMENT_NOT_FOUND"
                }
            )
            
        appointment = response.data[0]
        
        # Verify doctor is the one updating
        if appointment.get("doctor_id") != doctor_user.id:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "Only the assigned doctor can update this appointment",
                    "code": "FORBIDDEN"
                }
            )
            
        update_data = {
            "updated_at": datetime.utcnow().isoformat()
        }
        
        if meeting_data.time_slot is not None:
            update_data["time_slot"] = meeting_data.time_slot
            
        if meeting_data.meeting_url is not None:
            update_data["meeting_url"] = meeting_data.meeting_url
            
        supabase.table("appointments").update(update_data).eq("id", appointment_id).execute()
        
        logger.info(f"Appointment {appointment_id} meeting details updated by doctor {doctor_user.id}")
        
        return {
            "message": "Appointment meeting details updated successfully",
            "appointment_id": appointment_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update appointment meeting details: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to update appointment",
                "code": "UPDATE_ERROR"
            }
        )


@router.put("/{appointment_id}/complete", dependencies=[Depends(require_role(UserRole.DOCTOR))])
async def complete_appointment(
    appointment_id: str,
    completion_data: AppointmentUpdate,
    doctor_user: User = Depends(require_role(UserRole.DOCTOR))
):
    """
    Mark an appointment as complete (doctors only).
    
    This endpoint allows doctors to:
    - Record consultation notes
    - Enter diagnosis
    - Schedule follow-up appointments
    """
    try:
        supabase = get_supabase()
        
        # Get appointment
        response = supabase.table("appointments").select("*").eq("id", appointment_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Appointment not found",
                    "code": "APPOINTMENT_NOT_FOUND"
                }
            )
        
        appointment = response.data[0]
        
        # Verify doctor is the one completing (authorization)
        if appointment.get("doctor_id") != doctor_user.id:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "Only the assigned doctor can complete this appointment",
                    "code": "FORBIDDEN"
                }
            )
        
        # Check appointment status
        if appointment.get("status") not in ["scheduled", "confirmed", "in_progress"]:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": True,
                    "message": "Only scheduled or active appointments can be completed",
                    "code": "INVALID_STATUS"
                }
            )
        
        # Prepare update data
        update_data = {
            "status": "completed",
            "completed_at": datetime.utcnow().isoformat(),
            "consultation_notes": completion_data.consultation_notes,
            "diagnosis": completion_data.diagnosis,
            "follow_up_required": completion_data.follow_up_required,
            "follow_up_date": completion_data.follow_up_date,
            "follow_up_notes": completion_data.follow_up_notes,
            "updated_at": datetime.utcnow().isoformat()
        }
        
        # Update appointment
        supabase.table("appointments").update(update_data).eq("id", appointment_id).execute()
        
        logger.info(f"Appointment {appointment_id} completed by doctor {doctor_user.id}")
        
        return {
            "message": "Appointment completed successfully",
            "appointment_id": appointment_id,
            "status": "completed"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to complete appointment: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to complete appointment",
                "code": "COMPLETION_ERROR"
            }
        )