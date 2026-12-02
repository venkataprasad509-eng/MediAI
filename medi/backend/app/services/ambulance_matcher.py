"""
Ambulance matching service for emergency dispatch.

This service provides intelligent ambulance matching based on:
- Geographic proximity (Haversine distance)
- Equipment type requirements
- Ambulance availability
- Response time optimization
"""

import logging
import math
from typing import Dict, List, Tuple
from datetime import datetime

from ..models.ai import AmbulanceMatch, AmbulanceMatchResult
from .supabase_client import get_supabase

logger = logging.getLogger(__name__)

# Constants
EARTH_RADIUS_KM = 6371
DEFAULT_SEARCH_RADIUS_KM = 15
MAX_AMBULANCES_TO_DISPATCH = 3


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


async def find_nearest_ambulances(
    latitude: float,
    longitude: float,
    emergency_type: str = "medical",
    search_radius_km: float = DEFAULT_SEARCH_RADIUS_KM
) -> AmbulanceMatchResult:
    """
    Find and match nearest available ambulances to emergency location.
    
    Args:
        latitude: Emergency location latitude
        longitude: Emergency location longitude
        emergency_type: Type of emergency (medical, trauma, etc.)
        search_radius_km: Search radius in kilometers
        
    Returns:
        AmbulanceMatchResult with matched ambulances sorted by distance
    """
    try:
        supabase = get_supabase()
        
        # Get all available ambulances
        ambulances_response = supabase.table("ambulances").select("*").eq("status", "available").execute()
        
        if not ambulances_response.data:
            logger.warning(f"No available ambulances found near ({latitude}, {longitude})")
            return AmbulanceMatchResult(
                matches=[],
                emergency_id="unknown",
                estimated_response_time=0
            )
        
        # Calculate distances and filter
        candidates = []
        
        for ambulance in ambulances_response.data:
            ambulance_lat = float(ambulance.get("latitude", 0))
            ambulance_lng = float(ambulance.get("longitude", 0))
            
            distance = haversine_distance(latitude, longitude, ambulance_lat, ambulance_lng)
            
            # Filter by search radius
            if distance > search_radius_km:
                continue
            
            eta = estimate_eta(distance)
            
            candidates.append({
                "ambulance_id": ambulance.get("id"),
                "distance_km": distance,
                "eta_minutes": eta,
                "hospital_name": ambulance.get("assigned_hospital", "Nearby Hospital"),
                "availability_status": "available",
                "priority_score": calculate_priority_score(ambulance, distance, emergency_type)
            })
        
        # Sort by priority score and distance
        candidates.sort(key=lambda x: (x["priority_score"], x["distance_km"]))
        
        # Select top matches
        best_matches = candidates[:MAX_AMBULANCES_TO_DISPATCH]
        
        # Convert to AmbulanceMatch objects
        matches = [
            AmbulanceMatch(
                ambulance_id=match["ambulance_id"],
                eta_minutes=match["eta_minutes"],
                distance_km=match["distance_km"],
                hospital_name=match["hospital_name"],
                availability_status=match["availability_status"]
            )
            for match in best_matches
        ]
        
        # Calculate minimum ETA
        min_eta = min([m.eta_minutes for m in matches]) if matches else 0
        
        logger.info(f"Found {len(matches)} matching ambulances (min ETA: {min_eta} min)")
        
        return AmbulanceMatchResult(
            matches=matches,
            emergency_id="temp-id",  # Will be set by caller
            estimated_response_time=min_eta
        )
        
    except Exception as e:
        logger.error(f"Ambulance matching failed: {e}")
        raise


def calculate_priority_score(ambulance: Dict, distance_km: float, emergency_type: str) -> float:
    """
    Calculate priority score for ambulance matching.
    
    Lower score = higher priority (better match)
    
    Factors:
    - Distance (primary)
    - Equipment type match
    - Ambulance response tier
    """
    score = distance_km * 10  # Base distance score
    
    # Equipment type bonus
    equipment_type = ambulance.get("equipment_type", "basic")
    if emergency_type == "trauma" and equipment_type == "advanced":
        score -= 5  # Boost advanced ambulances for trauma
    elif equipment_type == "advanced":
        score -= 2  # Slight boost for advanced
    
    # Ambulance tier bonus
    tier = ambulance.get("tier", "standard")
    if tier == "premium":
        score -= 3
    elif tier == "standard":
        score += 1
    
    # Recent response time bonus (historical data)
    avg_response_time = ambulance.get("avg_response_time_minutes", 8)
    if avg_response_time < 6:
        score -= 2  # Fast responder
    elif avg_response_time > 10:
        score += 2  # Slow responder
    
    return score


async def dispatch_ambulances(
    emergency_id: str,
    latitude: float,
    longitude: float,
    emergency_type: str = "medical"
) -> Dict:
    """
    Dispatch ambulances to an emergency location.
    
    Creates dispatch logs and updates ambulance status.
    """
    try:
        supabase = get_supabase()
        
        # Find matching ambulances
        match_result = await find_nearest_ambulances(
            latitude=latitude,
            longitude=longitude,
            emergency_type=emergency_type
        )
        
        if not match_result.matches:
            logger.warning(f"No ambulances available for emergency {emergency_id}")
            return {
                "success": False,
                "message": "No ambulances available",
                "dispatched_count": 0
            }
        
        # Create dispatch logs for matched ambulances
        dispatched_ambulances = []
        
        for match in match_result.matches:
            dispatch_data = {
                "emergency_id": emergency_id,
                "ambulance_id": match.ambulance_id,
                "distance_km": match.distance_km,
                "eta_minutes": match.eta_minutes,
                "status": "dispatched",
                "dispatched_at": datetime.utcnow().isoformat()
            }
            
            dispatch_response = supabase.table("dispatch_logs").insert(dispatch_data).execute()
            
            if dispatch_response.data:
                dispatched_ambulances.append({
                    "ambulance_id": match.ambulance_id,
                    "distance_km": match.distance_km,
                    "eta_minutes": match.eta_minutes
                })
                
                # Update ambulance status to dispatched
                supabase.table("ambulances").update({
                    "status": "dispatched",
                    "current_emergency_id": emergency_id
                }).eq("id", match.ambulance_id).execute()
        
        logger.info(f"Dispatched {len(dispatched_ambulances)} ambulances for emergency {emergency_id}")
        
        return {
            "success": True,
            "message": f"Dispatched {len(dispatched_ambulances)} ambulances",
            "dispatched_count": len(dispatched_ambulances),
            "ambulances": dispatched_ambulances,
            "estimated_response_time": match_result.estimated_response_time
        }
        
    except Exception as e:
        logger.error(f"Ambulance dispatch failed: {e}")
        return {
            "success": False,
            "message": f"Dispatch failed: {str(e)}",
            "dispatched_count": 0
        }


async def update_ambulance_location(
    ambulance_id: str,
    latitude: float,
    longitude: float
) -> bool:
    """
    Update ambulance real-time location (from GPS tracker).
    """
    try:
        supabase = get_supabase()
        
        supabase.table("ambulances").update({
            "latitude": latitude,
            "longitude": longitude,
            "last_location_update": datetime.utcnow().isoformat()
        }).eq("id", ambulance_id).execute()
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to update ambulance location: {e}")
        return False


async def mark_ambulance_arrived(
    dispatch_log_id: str,
    ambulance_id: str
) -> bool:
    """
    Mark ambulance as arrived at emergency location.
    """
    try:
        supabase = get_supabase()
        
        now = datetime.utcnow().isoformat()
        
        # Update dispatch log
        supabase.table("dispatch_logs").update({
            "status": "arrived",
            "arrived_at": now
        }).eq("id", dispatch_log_id).execute()
        
        logger.info(f"Ambulance {ambulance_id} marked as arrived")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to mark ambulance arrived: {e}")
        return False


async def complete_dispatch(
    emergency_id: str,
    ambulance_id: str
) -> bool:
    """
    Complete emergency dispatch (patient transported to hospital).
    """
    try:
        supabase = get_supabase()
        
        # Update ambulance status back to available
        supabase.table("ambulances").update({
            "status": "available",
            "current_emergency_id": None
        }).eq("id", ambulance_id).execute()
        
        # Update dispatch log
        supabase.table("dispatch_logs").update({
            "status": "completed",
            "completed_at": datetime.utcnow().isoformat()
        }).eq("emergency_id", emergency_id).eq("ambulance_id", ambulance_id).execute()
        
        logger.info(f"Dispatch completed for emergency {emergency_id}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to complete dispatch: {e}")
        return False
