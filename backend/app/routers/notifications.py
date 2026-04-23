from fastapi import APIRouter, Depends, Query

from app.core.auth import get_current_user
from app.core.supabase import fetch_rows, get_supabase_client
from app.schemas.entities import NotificationOut


router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def get_notifications(
    read: bool | None = Query(default=None),
    user_id: str = Depends(get_current_user),
) -> list[dict]:
    supabase = get_supabase_client()
    query = supabase.table("notifications").select("*").eq("user_id", user_id).order("created_at", desc=True)
    if read is not None:
        query = query.eq("read", read)
    return fetch_rows(query.execute())


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(notification_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    result = supabase.table("notifications").update({"read": True}).eq("id", notification_id).eq("user_id", user_id).execute()
    return fetch_rows(result)[0]


@router.post("/read-all")
def mark_all_notifications_read(user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    supabase.table("notifications").update({"read": True}).eq("user_id", user_id).execute()
    return {"success": True}
