from fastapi import APIRouter, Depends, HTTPException
from typing import List, Optional
from datetime import datetime
import logging
import uuid

from ..deps import get_current_user, require_role
from ..models.auth import User, UserRole
from ..services.supabase_client import get_supabase

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/{appointment_id}/prescription")
async def create_prescription(
    appointment_id: str,
    prescription_data: dict,
    current_user: User = Depends(get_current_user)
):
    """
    Create a prescription for an appointment after consultation.
    
    Only doctors can create prescriptions. This ties to a specific appointment.
    """
    try:
        # Only doctors can create prescriptions
        if current_user.role != UserRole.DOCTOR:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "Only doctors can create prescriptions",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Verify appointment exists and belongs to this doctor
        appointment_response = supabase.table("appointments").select("*").eq("id", appointment_id).execute()
        
        if not appointment_response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Appointment not found",
                    "code": "APPOINTMENT_NOT_FOUND"
                }
            )
        
        appointment = appointment_response.data[0]
        
        if appointment.get("doctor_id") != current_user.id:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You can only create prescriptions for your own appointments",
                    "code": "FORBIDDEN"
                }
            )
        
        # Get patient info for prescription
        patient_response = supabase.table("profiles").select("*").eq("id", appointment.get("patient_id")).execute()
        if not patient_response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Patient not found",
                    "code": "PATIENT_NOT_FOUND"
                }
            )
        
        patient = patient_response.data[0]
        
        # Create prescription record
        prescription_id = str(uuid.uuid4())
        prescription_payload = {
            "id": prescription_id,
            "appointment_id": appointment_id,
            "patient_id": appointment.get("patient_id"),
            "doctor_id": current_user.id,
            "medications": prescription_data.get("medications", []),
            "instructions": prescription_data.get("instructions", ""),
            "diagnosis": prescription_data.get("diagnosis", ""),
            "notes": prescription_data.get("notes", ""),
            "status": "active",
            "created_at": datetime.utcnow().isoformat()
        }
        
        prescription_response = supabase.table("prescriptions").insert(prescription_payload).execute()
        
        if not prescription_response.data:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": True,
                    "message": "Failed to create prescription",
                    "code": "PRESCRIPTION_CREATE_ERROR"
                }
            )
        
        logger.info(f"Prescription created for appointment {appointment_id} by doctor {current_user.id}")
        
        return {
            "message": "Prescription created successfully",
            "prescription_id": prescription_id,
            "patient_name": patient.get("full_name"),
            "medications_count": len(prescription_data.get("medications", []))
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create prescription: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to create prescription",
                "code": "PRESCRIPTION_ERROR"
            }
        )


@router.get("/patient/{patient_id}/prescriptions")
async def get_patient_prescriptions(
    patient_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get all prescriptions for a patient.
    """
    try:
        # Authorization check
        if current_user.id != patient_id and current_user.role not in [UserRole.DOCTOR, UserRole.ADMIN]:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to view these prescriptions",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Get prescriptions
        response = supabase.table("prescriptions").select("*").eq("patient_id", patient_id).order("created_at", desc=True).execute()
        
        prescriptions = []
        for prescription in response.data:
            prescriptions.append({
                "id": prescription.get("id"),
                "appointment_id": prescription.get("appointment_id"),
                "doctor_id": prescription.get("doctor_id"),
                "medications": prescription.get("medications", []),
                "diagnosis": prescription.get("diagnosis"),
                "instructions": prescription.get("instructions"),
                "notes": prescription.get("notes"),
                "status": prescription.get("status"),
                "created_at": prescription.get("created_at")
            })
        
        logger.info(f"Retrieved {len(prescriptions)} prescriptions for patient {patient_id}")
        
        return {
            "prescriptions": prescriptions,
            "total_count": len(prescriptions)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get prescriptions: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve prescriptions",
                "code": "PRESCRIPTION_ERROR"
            }
        )


@router.get("/{prescription_id}")
async def get_prescription(
    prescription_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get a specific prescription.
    """
    try:
        supabase = get_supabase()
        
        # Get prescription
        response = supabase.table("prescriptions").select("*").eq("id", prescription_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Prescription not found",
                    "code": "PRESCRIPTION_NOT_FOUND"
                }
            )
        
        prescription = response.data[0]
        
        # Authorization check
        if (current_user.id != prescription.get("patient_id") and 
            current_user.id != prescription.get("doctor_id") and 
            current_user.role != UserRole.ADMIN):
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to view this prescription",
                    "code": "FORBIDDEN"
                }
            )
        
        return {
            "id": prescription.get("id"),
            "appointment_id": prescription.get("appointment_id"),
            "patient_id": prescription.get("patient_id"),
            "doctor_id": prescription.get("doctor_id"),
            "medications": prescription.get("medications", []),
            "diagnosis": prescription.get("diagnosis"),
            "instructions": prescription.get("instructions"),
            "notes": prescription.get("notes"),
            "status": prescription.get("status"),
            "created_at": prescription.get("created_at")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get prescription: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve prescription",
                "code": "PRESCRIPTION_ERROR"
            }
        )


@router.put("/{prescription_id}/cancel")
async def cancel_prescription(
    prescription_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Cancel a prescription.
    """
    try:
        supabase = get_supabase()
        
        # Get prescription
        response = supabase.table("prescriptions").select("*").eq("id", prescription_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Prescription not found",
                    "code": "PRESCRIPTION_NOT_FOUND"
                }
            )
        
        prescription = response.data[0]
        
        # Authorization check - only doctor or admin can cancel
        if current_user.id != prescription.get("doctor_id") and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to cancel this prescription",
                    "code": "FORBIDDEN"
                }
            )
        
        # Update status
        supabase.table("prescriptions").update({
            "status": "cancelled",
            "updated_at": datetime.utcnow().isoformat()
        }).eq("id", prescription_id).execute()
        
        logger.info(f"Prescription {prescription_id} cancelled by user {current_user.id}")
        
        return {
            "message": "Prescription cancelled successfully",
            "prescription_id": prescription_id,
            "status": "cancelled"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to cancel prescription: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to cancel prescription",
                "code": "CANCEL_ERROR"
            }
        )
