from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from pydantic import BaseModel, EmailStr
from datetime import datetime, timedelta
import logging

from supabase import create_client, ClientOptions
import httpx

from ..deps import require_admin
from ..models.auth import User, UserRole
from ..services.supabase_client import get_supabase
from ..config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


class DoctorCreateRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    specialization: str = "General Physician"
    phone: Optional[str] = None
    location: Optional[str] = None
    clinic_address: Optional[str] = None

@router.post("/doctors")
async def create_doctor(
    request: DoctorCreateRequest,
    admin_user: User = Depends(require_admin)
):
    """
    Admin-only endpoint to create a new doctor account.
    """
    try:
        # Use a fresh admin client per request to avoid singleton auth header corruption
        admin_client = create_client(
            settings.supabase_url,
            settings.supabase_service_role_key,
            options=ClientOptions(
                httpx_client=httpx.Client(timeout=25.0),
                persist_session=False,
                auto_refresh_token=False,
            )
        )
        supabase = get_supabase()
        
        # Create Supabase auth user
        try:
            auth_response = admin_client.auth.admin.create_user({
                "email": request.email,
                "password": request.password,
                "email_confirm": True,
                "user_metadata": {
                    "full_name": request.full_name,
                    "role": "doctor",
                    "phone": request.phone or ""
                }
            })
            user_id = auth_response.user.id
            logger.info(f"Doctor auth user created: {user_id} by admin {admin_user.id}")
        except Exception as e:
            logger.error(f"Doctor auth creation failed: {e}")
            error_msg = str(e)
            if "already registered" in error_msg.lower() or "duplicate" in error_msg.lower():
                raise HTTPException(status_code=409, detail="Email already registered")
            raise HTTPException(status_code=500, detail=f"Failed to create user: {error_msg}")
        
        import json
        # Create profile
        profile_data = {
            "id": user_id,
            "email": request.email,
            "role": "doctor",
            "full_name": request.full_name,
            "phone": request.phone,
            "is_verified": True,
            "profile_data": json.dumps({"registration_date": datetime.utcnow().isoformat()})
        }
        
        try:
            import random
            from .doctors import ensure_doctor_upcoming_slots
            supabase.table("profiles").insert(profile_data).execute()
            doctor_loc = request.clinic_address or request.location or "Mumbai, Maharashtra"
            supabase.table("doctor_profiles").insert({
                "id": user_id, 
                "specialization": request.specialization,
                "license_number": f"LIC-{random.randint(10000, 99999)}",
                "experience_years": 1,
                "consultation_fee": 500,
                "bio": f"Experienced {request.specialization} dedicated to quality patient care.",
                "verification_status": "verified",
                "clinic_address": doctor_loc,
                "is_available": True
            }).execute()
            ensure_doctor_upcoming_slots(supabase, user_id, days=7)
        except Exception as e:
            logger.warning(f"Profile creation warning: {e}")
            
        return {
            "message": "Doctor created successfully",
            "user_id": user_id,
            "email": request.email
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create doctor: {e}")
        raise HTTPException(
            status_code=500,
            detail={"error": True, "message": "Failed to create doctor"}
        )

@router.get("/dashboard")
async def get_admin_dashboard(
    admin_user: User = Depends(require_admin)
):
    """
    Get admin dashboard summary with key metrics.
    """
    try:
        supabase = get_supabase()
        
        # Get key metrics
        # Total users
        users_response = supabase.table("profiles").select("id", count="exact").execute()
        total_users = users_response.count or 0
        
        # Total appointments (last 30 days)
        thirty_days_ago = (datetime.utcnow() - timedelta(days=30)).isoformat()
        appointments_response = supabase.table("appointments").select("id", count="exact").gte("appointment_date", thirty_days_ago).execute()
        recent_appointments = appointments_response.count or 0
        
        # Total orders (last 30 days)
        orders_response = supabase.table("orders").select("id", count="exact").gte("created_at", thirty_days_ago).execute()
        recent_orders = orders_response.count or 0
        
        # Revenue (orders amount in last 30 days)
        orders_detail = supabase.table("orders").select("total_amount").gte("created_at", thirty_days_ago).execute()
        total_revenue = sum([float(o.get("total_amount", 0)) for o in orders_detail.data])
        
        # Active appointments (today)
        today = datetime.utcnow().date()
        today_start = datetime.combine(today, datetime.min.time()).isoformat()
        today_end = datetime.combine(today, datetime.max.time()).isoformat()
        today_appointments = supabase.table("appointments").select("id", count="exact").gte("appointment_date", today_start).lte("appointment_date", today_end).execute()
        appointments_today = today_appointments.count or 0
        
        logger.info(f"Admin dashboard accessed by {admin_user.id}")
        
        return {
            "dashboard": {
                "total_users": total_users,
                "appointments_last_30_days": recent_appointments,
                "appointments_today": appointments_today,
                "orders_last_30_days": recent_orders,
                "revenue_last_30_days": round(total_revenue, 2),
                "period": "Last 30 days"
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get admin dashboard: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve dashboard data",
                "code": "DASHBOARD_ERROR"
            }
        )


@router.get("/users")
async def get_users_analytics(
    limit: int = Query(50, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    admin_user: User = Depends(require_admin)
):
    """
    Get user analytics and listing.
    """
    try:
        supabase = get_supabase()
        
        # Get total count
        count_response = supabase.table("profiles").select("id", count="exact").execute()
        total_count = count_response.count or 0
        
        # Get users
        response = supabase.table("profiles").select("id, email, full_name, role, created_at").range(offset, offset + limit - 1).execute()
        
        users = []
        for user in response.data:
            users.append({
                "id": user.get("id"),
                "email": user.get("email"),
                "name": user.get("full_name"),
                "role": user.get("role"),
                "joined_at": user.get("created_at")
            })
        
        # Count by role
        doctors_response = supabase.table("profiles").select("id", count="exact").eq("role", "doctor").execute()
        patients_response = supabase.table("profiles").select("id", count="exact").eq("role", "patient").execute()
        admins_response = supabase.table("profiles").select("id", count="exact").eq("role", "admin").execute()
        
        logger.info(f"User analytics accessed by {admin_user.id}")
        
        return {
            "users": users,
            "total_count": total_count,
            "role_breakdown": {
                "doctors": doctors_response.count or 0,
                "patients": patients_response.count or 0,
                "admins": admins_response.count or 0
            },
            "has_more": offset + len(users) < total_count
        }
        
    except Exception as e:
        logger.error(f"Failed to get users analytics: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve user analytics",
                "code": "ANALYTICS_ERROR"
            }
        )


@router.get("/appointments")
async def get_appointments_analytics(
    days: int = Query(30, ge=1, le=365),
    admin_user: User = Depends(require_admin)
):
    """
    Get appointment analytics.
    """
    try:
        supabase = get_supabase()
        
        start_date = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        # Total appointments in period
        total_response = supabase.table("appointments").select("id", count="exact").gte("appointment_date", start_date).execute()
        total_appointments = total_response.count or 0
        
        # Appointments by status
        completed_response = supabase.table("appointments").select("id", count="exact").gte("appointment_date", start_date).eq("status", "completed").execute()
        cancelled_response = supabase.table("appointments").select("id", count="exact").gte("appointment_date", start_date).eq("status", "cancelled").execute()
        scheduled_response = supabase.table("appointments").select("id", count="exact").gte("appointment_date", start_date).eq("status", "scheduled").execute()
        
        # Get completion rate
        completion_rate = (completed_response.count or 0) / (total_appointments) * 100 if total_appointments > 0 else 0
        
        logger.info(f"Appointments analytics accessed by {admin_user.id}")
        
        return {
            "analytics": {
                "period_days": days,
                "total_appointments": total_appointments,
                "completed": completed_response.count or 0,
                "cancelled": cancelled_response.count or 0,
                "scheduled": scheduled_response.count or 0,
                "completion_rate": round(completion_rate, 2)
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get appointments analytics: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve appointment analytics",
                "code": "ANALYTICS_ERROR"
            }
        )


@router.get("/pharmacy")
async def get_pharmacy_analytics(
    admin_user: User = Depends(require_admin)
):
    """
    Get pharmacy and inventory analytics.
    """
    try:
        supabase = get_supabase()
        
        # Total medicines
        medicines_response = supabase.table("medicines").select("id, stock_qty, reorder_threshold").execute()
        total_medicines = len(medicines_response.data)
        
        # Calculate low stock
        low_stock_count = 0
        total_stock_value = 0
        
        for med in medicines_response.data:
            stock = med.get("stock_qty", 0)
            threshold = med.get("reorder_threshold", 0)
            if stock <= threshold:
                low_stock_count += 1
        
        # Total orders (last 30 days)
        thirty_days_ago = (datetime.utcnow() - timedelta(days=30)).isoformat()
        orders_response = supabase.table("orders").select("total_amount, status").gte("created_at", thirty_days_ago).execute()
        
        total_orders = len(orders_response.data)
        completed_orders = len([o for o in orders_response.data if o.get("status") == "completed"])
        total_revenue = sum([float(o.get("total_amount", 0)) for o in orders_response.data])
        
        logger.info(f"Pharmacy analytics accessed by {admin_user.id}")
        
        return {
            "analytics": {
                "total_medicines": total_medicines,
                "low_stock_count": low_stock_count,
                "orders_last_30_days": total_orders,
                "completed_orders": completed_orders,
                "revenue_last_30_days": round(total_revenue, 2)
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get pharmacy analytics: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve pharmacy analytics",
                "code": "ANALYTICS_ERROR"
            }
        )


@router.get("/emergency")
async def get_emergency_analytics(
    days: int = Query(30, ge=1, le=365),
    admin_user: User = Depends(require_admin)
):
    """
    Get emergency services analytics.
    """
    try:
        supabase = get_supabase()
        
        start_date = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        # Total incidents
        incidents_response = supabase.table("emergency_incidents").select("id, status, severity_level").gte("reported_at", start_date).execute()
        total_incidents = len(incidents_response.data)
        
        # Count by status
        completed = len([i for i in incidents_response.data if i.get("status") == "completed"])
        critical = len([i for i in incidents_response.data if i.get("severity_level") == "critical"])
        
        # Average response time (in minutes)
        incidents_with_time = [i for i in incidents_response.data if i.get("response_time_minutes")]
        avg_response_time = sum([i.get("response_time_minutes", 0) for i in incidents_with_time]) / len(incidents_with_time) if incidents_with_time else 0
        
        logger.info(f"Emergency analytics accessed by {admin_user.id}")
        
        return {
            "analytics": {
                "period_days": days,
                "total_incidents": total_incidents,
                "completed_incidents": completed,
                "critical_incidents": critical,
                "average_response_time_minutes": round(avg_response_time, 2)
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get emergency analytics: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve emergency analytics",
                "code": "ANALYTICS_ERROR"
            }
        )


@router.get("/reports/user-growth")
async def get_user_growth_report(
    days: int = Query(30, ge=1, le=365),
    admin_user: User = Depends(require_admin)
):
    """
    Get user growth report over time.
    """
    try:
        supabase = get_supabase()
        
        start_date = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        # Get users created in period
        response = supabase.table("profiles").select("created_at, role").gte("created_at", start_date).execute()
        
        # Group by date
        daily_counts = {}
        for user in response.data:
            date_str = user.get("created_at", "").split("T")[0]
            if date_str not in daily_counts:
                daily_counts[date_str] = {"total": 0, "doctors": 0, "patients": 0}
            
            daily_counts[date_str]["total"] += 1
            if user.get("role") == "doctor":
                daily_counts[date_str]["doctors"] += 1
            elif user.get("role") == "patient":
                daily_counts[date_str]["patients"] += 1
        
        # Sort by date
        sorted_dates = sorted(daily_counts.keys())
        
        growth_data = []
        cumulative_total = 0
        cumulative_doctors = 0
        cumulative_patients = 0
        
        for date in sorted_dates:
            cumulative_total += daily_counts[date]["total"]
            cumulative_doctors += daily_counts[date]["doctors"]
            cumulative_patients += daily_counts[date]["patients"]
            
            growth_data.append({
                "date": date,
                "new_users": daily_counts[date]["total"],
                "cumulative_total": cumulative_total,
                "cumulative_doctors": cumulative_doctors,
                "cumulative_patients": cumulative_patients
            })
        
        logger.info(f"User growth report accessed by {admin_user.id}")
        
        return {
            "report": growth_data,
            "period_days": days
        }
        
    except Exception as e:
        logger.error(f"Failed to get user growth report: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve user growth report",
                "code": "REPORT_ERROR"
            }
        )


@router.get("/health")
async def get_system_health(
    admin_user: User = Depends(require_admin)
):
    """
    Get system health and status checks.
    """
    try:
        supabase = get_supabase()
        
        # Test database connection
        try:
            response = supabase.table("profiles").select("id").limit(1).execute()
            db_status = "healthy"
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            db_status = "error"
        
        # Get response time on a simple query
        import time
        start = time.time()
        supabase.table("profiles").select("id").limit(1).execute()
        response_time = (time.time() - start) * 1000  # Convert to ms
        
        logger.info(f"System health checked by {admin_user.id}")
        
        return {
            "health": {
                "status": "healthy" if db_status == "healthy" else "degraded",
                "database": db_status,
                "response_time_ms": round(response_time, 2),
                "timestamp": datetime.utcnow().isoformat()
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get system health: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve system health",
                "code": "HEALTH_CHECK_ERROR"
            }
        )
