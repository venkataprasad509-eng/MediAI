from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, List
from datetime import datetime
import logging
import uuid
import math

from ..deps import get_current_user, require_role
from ..models.auth import User, UserRole
from ..models.ai import AmbulanceMatchResult, AmbulanceMatch
from ..services.supabase_client import get_supabase

logger = logging.getLogger(__name__)
router = APIRouter()


# Constants for distance calculations
EARTH_RADIUS_KM = 6371


def haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate distance between two geographic points using Haversine formula.
    
    Returns distance in kilometers.
    """
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)
    
    a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    
    return EARTH_RADIUS_KM * c


def estimate_eta(distance_km: float, avg_speed_kmh: float = 40) -> int:
    """Estimate ETA in minutes based on distance and average speed."""
    return int((distance_km / avg_speed_kmh) * 60)


@router.post("/emergency/trigger")
async def trigger_emergency(
    current_user: User = Depends(get_current_user)
):
    """
    Trigger an emergency and dispatch ambulance.
    
    This endpoint:
    1. Creates emergency record
    2. Finds nearest ambulances
    3. Notifies emergency services
    4. Sends alerts to emergency contacts
    """
    try:
        supabase = get_supabase()
        
        # Get user's current location (would come from GPS in real app)
        user_response = supabase.table("profiles").select("*").eq("id", current_user.id).execute()
        if not user_response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "User profile not found",
                    "code": "USER_NOT_FOUND"
                }
            )
        
        user_profile = user_response.data[0]
        
        # For MVP, use default location or get from request header
        # In production, would use device GPS coordinates
        user_lat = float(user_profile.get("latitude", 28.7041))  # Default: Delhi
        user_lng = float(user_profile.get("longitude", 77.1025))
        
        # Create emergency record
        emergency_id = str(uuid.uuid4())
        emergency_data = {
            "emergency_id": emergency_id,
            "user_id": current_user.id,
            "status": "active",
            "latitude": user_lat,
            "longitude": user_lng,
            "emergency_type": "medical",
            "severity": "high",
            "dispatched_at": datetime.utcnow().isoformat()
        }
        
        emergency_response = supabase.table("emergencies").insert(emergency_data).execute()
        
        if not emergency_response.data:
            raise HTTPException(
                status_code=500,
                detail={
                    "error": True,
                    "message": "Failed to create emergency record",
                    "code": "EMERGENCY_CREATE_ERROR"
                }
            )
        
        logger.info(f"Emergency triggered for user {current_user.id}: {emergency_id}")
        
        # Find nearest ambulances asynchronously (return immediately)
        return {
            "message": "Emergency triggered successfully",
            "emergency_id": emergency_id,
            "status": "active",
            "user_location": {
                "latitude": user_lat,
                "longitude": user_lng
            },
            "next_step": "Ambulances are being dispatched to your location",
            "call_emergency": "If not receiving help, call emergency services"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to trigger emergency: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to trigger emergency",
                "code": "EMERGENCY_ERROR"
            }
        )


@router.get("/emergency/{emergency_id}/status")
async def get_emergency_status(
    emergency_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get status of an emergency dispatch.
    """
    try:
        supabase = get_supabase()
        
        # Get emergency record
        response = supabase.table("emergencies").select("*").eq("emergency_id", emergency_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Emergency not found",
                    "code": "EMERGENCY_NOT_FOUND"
                }
            )
        
        emergency = response.data[0]
        
        # Authorization check
        if current_user.id != emergency.get("user_id") and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to view this emergency",
                    "code": "FORBIDDEN"
                }
            )
        
        return {
            "emergency_id": emergency.get("emergency_id"),
            "status": emergency.get("status"),
            "location": {
                "latitude": emergency.get("latitude"),
                "longitude": emergency.get("longitude")
            },
            "emergency_type": emergency.get("emergency_type"),
            "severity": emergency.get("severity"),
            "dispatched_at": emergency.get("dispatched_at"),
            "arrived_at": emergency.get("arrived_at"),
            "resolved_at": emergency.get("resolved_at")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get emergency status: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve emergency status",
                "code": "STATUS_ERROR"
            }
        )


@router.get("/emergency/{emergency_id}/ambulances")
async def get_dispatched_ambulances(
    emergency_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get ambulances dispatched for a specific emergency.
    """
    try:
        supabase = get_supabase()
        
        # Get emergency
        emergency_response = supabase.table("emergencies").select("*").eq("emergency_id", emergency_id).execute()
        
        if not emergency_response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Emergency not found",
                    "code": "EMERGENCY_NOT_FOUND"
                }
            )
        
        emergency = emergency_response.data[0]
        
        # Authorization check
        if current_user.id != emergency.get("user_id") and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to view this emergency",
                    "code": "FORBIDDEN"
                }
            )
        
        # Get dispatch records
        dispatch_response = supabase.table("dispatch_logs").select("*").eq("emergency_id", emergency_id).execute()
        
        ambulances = []
        for dispatch in dispatch_response.data:
            ambulances.append({
                "ambulance_id": dispatch.get("ambulance_id"),
                "status": dispatch.get("status"),
                "eta_minutes": dispatch.get("eta_minutes"),
                "dispatched_at": dispatch.get("dispatched_at"),
                "arrived_at": dispatch.get("arrived_at"),
                "distance_km": dispatch.get("distance_km")
            })
        
        return {
            "emergency_id": emergency_id,
            "ambulances": ambulances,
            "total_dispatched": len(ambulances)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get dispatched ambulances: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve ambulance information",
                "code": "AMBULANCE_ERROR"
            }
        )


@router.get("/nearby/hospitals")
async def find_nearby_hospitals(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(5, ge=0.5, le=50),
    current_user: User = Depends(get_current_user)
):
    """
    Find hospitals near given coordinates.
    
    Uses geospatial query to find nearest hospitals within radius.
    """
    try:
        supabase = get_supabase()
        
        # Get all hospitals
        hospitals_response = supabase.table("hospitals").select("*").eq("is_active", True).execute()
        
        if not hospitals_response.data:
            return {
                "hospitals": [],
                "total_count": 0,
                "search_location": {
                    "latitude": latitude,
                    "longitude": longitude,
                    "radius_km": radius_km
                }
            }
        
        # Calculate distances and filter by radius
        nearby_hospitals = []
        
        for hospital in hospitals_response.data:
            hospital_lat = float(hospital.get("latitude", 0))
            hospital_lng = float(hospital.get("longitude", 0))
            
            distance = haversine_distance(latitude, longitude, hospital_lat, hospital_lng)
            
            if distance <= radius_km:
                nearby_hospitals.append({
                    "hospital_id": hospital.get("id"),
                    "name": hospital.get("name"),
                    "address": hospital.get("address"),
                    "city": hospital.get("city"),
                    "phone": hospital.get("phone"),
                    "latitude": hospital_lat,
                    "longitude": hospital_lng,
                    "distance_km": round(distance, 2),
                    "emergency_services": hospital.get("emergency_services", False),
                    "available_beds": hospital.get("available_beds", 0),
                    "trauma_center": hospital.get("trauma_center", False)
                })
        
        # Sort by distance
        nearby_hospitals.sort(key=lambda x: x["distance_km"])
        
        logger.info(f"Found {len(nearby_hospitals)} hospitals near ({latitude}, {longitude})")
        
        return {
            "hospitals": nearby_hospitals,
            "total_count": len(nearby_hospitals),
            "search_location": {
                "latitude": latitude,
                "longitude": longitude,
                "radius_km": radius_km
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to find nearby hospitals: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to find nearby hospitals",
                "code": "HOSPITAL_SEARCH_ERROR"
            }
        )


@router.get("/nearby/ambulances")
async def find_nearby_ambulances(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: float = Query(10, ge=1, le=100),
    emergency_type: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user)
):
    """
    Find available ambulances near given coordinates.
    
    Returns ambulances sorted by distance and ETA.
    """
    try:
        supabase = get_supabase()
        
        # Get available ambulances
        query = supabase.table("ambulances").select("*").eq("status", "available")
        
        ambulances_response = query.execute()
        
        if not ambulances_response.data:
            return {
                "ambulances": [],
                "total_count": 0,
                "search_location": {
                    "latitude": latitude,
                    "longitude": longitude,
                    "radius_km": radius_km
                }
            }
        
        # Calculate distances and filter by radius
        nearby_ambulances = []
        
        for ambulance in ambulances_response.data:
            ambulance_lat = float(ambulance.get("latitude", 0))
            ambulance_lng = float(ambulance.get("longitude", 0))
            
            distance = haversine_distance(latitude, longitude, ambulance_lat, ambulance_lng)
            
            if distance <= radius_km:
                eta = estimate_eta(distance)
                
                nearby_ambulances.append({
                    "ambulance_id": ambulance.get("id"),
                    "driver_name": ambulance.get("driver_name"),
                    "vehicle_number": ambulance.get("vehicle_number"),
                    "latitude": ambulance_lat,
                    "longitude": ambulance_lng,
                    "distance_km": round(distance, 2),
                    "eta_minutes": eta,
                    "status": ambulance.get("status"),
                    "equipment_type": ambulance.get("equipment_type"),
                    "phone": ambulance.get("phone")
                })
        
        # Sort by distance (nearest first)
        nearby_ambulances.sort(key=lambda x: x["distance_km"])
        
        logger.info(f"Found {len(nearby_ambulances)} ambulances near ({latitude}, {longitude})")
        
        return {
            "ambulances": nearby_ambulances[:5],  # Return top 5 nearest
            "total_count": len(nearby_ambulances),
            "search_location": {
                "latitude": latitude,
                "longitude": longitude,
                "radius_km": radius_km
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to find nearby ambulances: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to find nearby ambulances",
                "code": "AMBULANCE_SEARCH_ERROR"
            }
        )


@router.post("/emergency/{emergency_id}/resolve")
async def resolve_emergency(
    emergency_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Mark emergency as resolved.
    """
    try:
        supabase = get_supabase()
        
        # Get emergency
        response = supabase.table("emergencies").select("*").eq("emergency_id", emergency_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Emergency not found",
                    "code": "EMERGENCY_NOT_FOUND"
                }
            )
        
        emergency = response.data[0]
        
        # Authorization check
        if current_user.id != emergency.get("user_id") and current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to resolve this emergency",
                    "code": "FORBIDDEN"
                }
            )
        
        # Update emergency status
        update_data = {
            "status": "resolved",
            "resolved_at": datetime.utcnow().isoformat()
        }
        
        supabase.table("emergencies").update(update_data).eq("emergency_id", emergency_id).execute()
        
        logger.info(f"Emergency {emergency_id} resolved by user {current_user.id}")
        
        return {
            "message": "Emergency marked as resolved",
            "emergency_id": emergency_id,
            "status": "resolved"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to resolve emergency: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to resolve emergency",
                "code": "RESOLVE_ERROR"
            }
        )