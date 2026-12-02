from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from datetime import datetime
import logging

from ..deps import get_current_user
from ..models.auth import User
from ..services.supabase_client import get_supabase

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("")
async def get_notifications(
    unread_only: bool = Query(False),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user)
):
    """
    Get notifications for the current user.
    """
    try:
        supabase = get_supabase()
        
        # Build query for count
        count_query = supabase.table("notifications").select("id", count="exact").eq("recipient_id", current_user.id)
        
        if unread_only:
            count_query = count_query.eq("read_at", None)
        
        # Get total count
        count_response = count_query.execute()
        total_count = count_response.count or 0
        
        # Build query for data
        data_query = supabase.table("notifications").select("*").eq("recipient_id", current_user.id)
        
        if unread_only:
            data_query = data_query.eq("read_at", None)
            
        # Get notifications with pagination, ordered by newest first
        response = data_query.order("created_at", desc=True).range(offset, offset + limit - 1).execute()
        
        notifications = []
        for notif in response.data:
            notifications.append({
                "id": notif.get("id"),
                "type": notif.get("notification_type"),
                "title": notif.get("title"),
                "message": notif.get("message"),
                "action_url": notif.get("action_url"),
                "read": notif.get("read_at") is not None,
                "read_at": notif.get("read_at"),
                "created_at": notif.get("created_at")
            })
        
        unread_count = len([n for n in notifications if not n["read"]])
        
        logger.info(f"Retrieved {len(notifications)} notifications for user {current_user.id}")
        
        return {
            "notifications": notifications,
            "total_count": total_count,
            "unread_count": unread_count,
            "has_more": offset + len(notifications) < total_count
        }
        
    except Exception as e:
        logger.error(f"Failed to get notifications: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve notifications",
                "code": "NOTIFICATION_ERROR"
            }
        )


@router.put("/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Mark a notification as read.
    """
    try:
        supabase = get_supabase()
        
        # Verify notification belongs to user
        response = supabase.table("notifications").select("*").eq("id", notification_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Notification not found",
                    "code": "NOT_FOUND"
                }
            )
        
        notif = response.data[0]
        
        if notif.get("recipient_id") != current_user.id:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to modify this notification",
                    "code": "FORBIDDEN"
                }
            )
        
        # Mark as read
        supabase.table("notifications").update({
            "read_at": datetime.utcnow().isoformat()
        }).eq("id", notification_id).execute()
        
        logger.info(f"Notification {notification_id} marked as read by user {current_user.id}")
        
        return {
            "message": "Notification marked as read",
            "notification_id": notification_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to mark notification as read: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to update notification",
                "code": "UPDATE_ERROR"
            }
        )


@router.put("/read-all")
async def mark_all_notifications_read(
    current_user: User = Depends(get_current_user)
):
    """
    Mark all notifications as read for the current user.
    """
    try:
        supabase = get_supabase()
        
        # Get unread notifications count
        unread_response = supabase.table("notifications").select("id").eq("recipient_id", current_user.id).eq("read_at", None).execute()
        
        if not unread_response.data:
            return {
                "message": "No unread notifications",
                "marked_read": 0
            }
        
        # Mark all unread notifications as read
        for notif in unread_response.data:
            supabase.table("notifications").update({
                "read_at": datetime.utcnow().isoformat()
            }).eq("id", notif.get("id")).execute()
        
        marked_count = len(unread_response.data)
        logger.info(f"Marked {marked_count} notifications as read for user {current_user.id}")
        
        return {
            "message": f"Marked {marked_count} notifications as read",
            "marked_read": marked_count
        }
        
    except Exception as e:
        logger.error(f"Failed to mark all notifications as read: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to update notifications",
                "code": "UPDATE_ERROR"
            }
        )


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Delete a notification.
    """
    try:
        supabase = get_supabase()
        
        # Verify notification belongs to user
        response = supabase.table("notifications").select("*").eq("id", notification_id).execute()
        
        if not response.data:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": True,
                    "message": "Notification not found",
                    "code": "NOT_FOUND"
                }
            )
        
        notif = response.data[0]
        
        if notif.get("recipient_id") != current_user.id:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": True,
                    "message": "You don't have permission to delete this notification",
                    "code": "FORBIDDEN"
                }
            )
        
        # Delete notification
        supabase.table("notifications").delete().eq("id", notification_id).execute()
        
        logger.info(f"Notification {notification_id} deleted by user {current_user.id}")
        
        return {
            "message": "Notification deleted successfully",
            "notification_id": notification_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete notification: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to delete notification",
                "code": "DELETE_ERROR"
            }
        )


@router.get("/count/unread")
async def get_unread_notification_count(
    current_user: User = Depends(get_current_user)
):
    """
    Get count of unread notifications for the current user.
    """
    try:
        supabase = get_supabase()
        
        # Count unread notifications
        response = supabase.table("notifications").select("id", count="exact").eq("recipient_id", current_user.id).eq("read_at", None).execute()
        
        unread_count = response.count or 0
        
        return {
            "unread_count": unread_count
        }
        
    except Exception as e:
        logger.error(f"Failed to get unread notification count: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "error": True,
                "message": "Failed to retrieve unread count",
                "code": "COUNT_ERROR"
            }
        )
