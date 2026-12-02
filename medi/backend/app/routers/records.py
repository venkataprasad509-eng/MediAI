from fastapi import APIRouter, Depends, HTTPException, File, UploadFile
from typing import List, Optional
from datetime import datetime
import logging
import uuid

from ..deps import get_current_user, require_role
from ..models.auth import User, UserRole
from ..services.supabase_client import get_supabase

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/records/{patient_id}/create")
async def create_medical_record(
    patient_id: str,
    record_data: dict,
    current_user: User = Depends(get_current_user)
):
    """
    Create a medical record for a patient.
    
    Only doctors and admins can create records.
    """
    try:
        # Only doctors and admins can create records
        if current_user.role not in [UserRole.DOCTOR, UserRole.ADMIN]:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "Only doctors and admins can create medical records",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Verify patient exists
        patient_response = supabase.table("profiles").select("*").eq("id", patient_id).execute()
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
        
        # Create medical record
        record_id = str(uuid.uuid4())
        record_payload = {
            "record_id": record_id,
            "patient_id": patient_id,
            "created_by": current_user.id,
            "record_type": record_data.get("record_type", "consultation"),  # consultation, lab, imaging, etc.
            "title": record_data.get("title", ""),
            "summary": record_data.get("summary", ""),
            "visibility": record_data.get("visibility", "private"),  # private, family, public
            "created_at": datetime.utcnow().isoformat()
        }
        
        record_response = supabase.table("medical_records").insert(record_payload).execute()
        
        if not record_response.data:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": True,
                    "message": "Failed to create medical record",
                    "code": "RECORD_CREATE_ERROR"
                }
            )
        
        logger.info(f"Medical record created for patient {patient_id} by user {current_user.id}")
        
        return {
            "message": "Medical record created successfully",
            "record_id": record_id,
            "patient_name": patient.get("full_name"),
            "record_type": record_data.get("record_type", "consultation")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create medical record: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to create medical record",
                "code": "RECORD_ERROR"
            }
        )


@router.get("/records/{patient_id}")
async def get_patient_records(
    patient_id: str,
    record_type: Optional[str] = None,
    current_user: User = Depends(get_current_user)
):
    """
    Get all medical records for a patient.
    """
    try:
        # Authorization check
        if current_user.id != patient_id and current_user.role not in [UserRole.DOCTOR, UserRole.ADMIN]:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to view these records",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Build query
        query = supabase.table("medical_records").select("*").eq("patient_id", patient_id)
        
        if record_type:
            query = query.eq("record_type", record_type)
        
        response = query.order("created_at", desc=True).execute()
        
        records = []
        for record in response.data:
            records.append({
                "record_id": record.get("record_id"),
                "record_type": record.get("record_type"),
                "title": record.get("title"),
                "summary": record.get("summary"),
                "created_by": record.get("created_by"),
                "created_at": record.get("created_at"),
                "visibility": record.get("visibility")
            })
        
        logger.info(f"Retrieved {len(records)} medical records for patient {patient_id}")
        
        return {
            "records": records,
            "total_count": len(records)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get medical records: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve medical records",
                "code": "RECORD_ERROR"
            }
        )


@router.get("/records/{patient_id}/{record_id}")
async def get_medical_record(
    patient_id: str,
    record_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get a specific medical record.
    """
    try:
        # Authorization check
        if current_user.id != patient_id and current_user.role not in [UserRole.DOCTOR, UserRole.ADMIN]:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to view this record",
                    "code": "FORBIDDEN"
                }
            )
        
        supabase = get_supabase()
        
        # Get record
        response = supabase.table("medical_records").select("*").eq("record_id", record_id).eq("patient_id", patient_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Medical record not found",
                    "code": "RECORD_NOT_FOUND"
                }
            )
        
        record = response.data[0]
        
        return {
            "record_id": record.get("record_id"),
            "patient_id": record.get("patient_id"),
            "created_by": record.get("created_by"),
            "record_type": record.get("record_type"),
            "title": record.get("title"),
            "summary": record.get("summary"),
            "visibility": record.get("visibility"),
            "created_at": record.get("created_at")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get medical record: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve medical record",
                "code": "RECORD_ERROR"
            }
        )


@router.put("/records/{patient_id}/{record_id}")
async def update_medical_record(
    patient_id: str,
    record_id: str,
    record_data: dict,
    current_user: User = Depends(get_current_user)
):
    """
    Update a medical record.
    """
    try:
        supabase = get_supabase()
        
        # Get record to verify ownership
        response = supabase.table("medical_records").select("*").eq("record_id", record_id).eq("patient_id", patient_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Medical record not found",
                    "code": "RECORD_NOT_FOUND"
                }
            )
        
        record = response.data[0]
        
        # Authorization check - only creator or admin can edit
        if current_user.id != record.get("created_by") and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to edit this record",
                    "code": "FORBIDDEN"
                }
            )
        
        # Update record
        update_data = {}
        for field in ["title", "summary", "visibility"]:
            if field in record_data:
                update_data[field] = record_data[field]
        
        update_data["updated_at"] = datetime.utcnow().isoformat()
        
        supabase.table("medical_records").update(update_data).eq("record_id", record_id).execute()
        
        logger.info(f"Medical record {record_id} updated by user {current_user.id}")
        
        return {
            "message": "Medical record updated successfully",
            "record_id": record_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update medical record: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to update medical record",
                "code": "UPDATE_ERROR"
            }
        )


@router.delete("/records/{patient_id}/{record_id}")
async def delete_medical_record(
    patient_id: str,
    record_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Delete (soft delete) a medical record.
    """
    try:
        supabase = get_supabase()
        
        # Get record to verify ownership
        response = supabase.table("medical_records").select("*").eq("record_id", record_id).eq("patient_id", patient_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Medical record not found",
                    "code": "RECORD_NOT_FOUND"
                }
            )
        
        record = response.data[0]
        
        # Authorization check - only creator or admin can delete
        if current_user.id != record.get("created_by") and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to delete this record",
                    "code": "FORBIDDEN"
                }
            )
        
        # Soft delete (mark as archived)
        supabase.table("medical_records").update({
            "status": "archived",
            "updated_at": datetime.utcnow().isoformat()
        }).eq("record_id", record_id).execute()
        
        logger.info(f"Medical record {record_id} deleted (archived) by user {current_user.id}")
        
        return {
            "message": "Medical record deleted successfully",
            "record_id": record_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete medical record: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to delete medical record",
                "code": "DELETE_ERROR"
            }
        )


@router.post("/records/{patient_id}/{record_id}/upload")
async def upload_record_attachment(
    patient_id: str,
    record_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """
    Upload an attachment to a medical record.
    """
    try:
        supabase = get_supabase()
        
        # Get record
        response = supabase.table("medical_records").select("*").eq("record_id", record_id).eq("patient_id", patient_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Medical record not found",
                    "code": "RECORD_NOT_FOUND"
                }
            )
        
        record = response.data[0]
        
        # Authorization check
        if current_user.id != record.get("created_by") and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to modify this record",
                    "code": "FORBIDDEN"
                }
            )
        
        # Upload file to Supabase storage
        file_content = await file.read()
        file_path = f"records/{patient_id}/{record_id}/{file.filename}"
        
        try:
            supabase.storage.from_("medical-records").upload(
                file_path,
                file_content,
                {"cacheControl": "3600"}
            )
        except Exception as e:
            logger.error(f"File upload failed: {e}")
            raise HTTPException(
                status_code=500,
                detail={
                    "error": True,
                    "message": "Failed to upload file",
                    "code": "UPLOAD_ERROR"
                }
            )
        
        # Get public URL
        public_url = supabase.storage.from_("medical-records").get_public_url(file_path)
        
        # Add to attachments list
        current_attachments = record.get("attachments", [])
        current_attachments.append({
            "filename": file.filename,
            "url": public_url,
            "uploaded_at": datetime.utcnow().isoformat(),
            "uploaded_by": current_user.id
        })
        
        # Update record
        supabase.table("medical_records").update({
            "attachments": current_attachments,
            "updated_at": datetime.utcnow().isoformat()
        }).eq("record_id", record_id).execute()
        
        logger.info(f"File {file.filename} uploaded to record {record_id}")
        
        return {
            "message": "File uploaded successfully",
            "filename": file.filename,
            "url": public_url
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to upload attachment: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to upload attachment",
                "code": "UPLOAD_ERROR"
            }
        )
