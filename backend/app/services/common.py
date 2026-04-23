from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status

from app.core.supabase import fetch_one, fetch_rows, get_supabase_client


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_owned(table: str, user_id: str, resource_id: str) -> dict[str, Any]:
    supabase = get_supabase_client()
    record = fetch_one(
        supabase.table(table).select("*").eq("id", resource_id).eq("user_id", user_id).limit(1).execute()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{table[:-1].title()} not found.")
    return record


def insert_audit_log(user_id: str, action: str, resource_type: str, resource_id: str | None, detail: dict[str, Any]) -> None:
    supabase = get_supabase_client()
    supabase.table("audit_logs").insert(
        {
            "user_id": user_id,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "detail": detail,
            "timestamp": utcnow().isoformat(),
        }
    ).execute()


def create_notification(user_id: str, title: str, message: str, notification_type: str = "info") -> None:
    supabase = get_supabase_client()
    supabase.table("notifications").insert(
        {
            "user_id": user_id,
            "title": title,
            "message": message,
            "type": notification_type,
        }
    ).execute()


def list_recent_activity(user_id: str, limit: int = 8) -> list[dict[str, Any]]:
    supabase = get_supabase_client()
    return fetch_rows(
        supabase.table("audit_logs")
        .select("*")
        .eq("user_id", user_id)
        .order("timestamp", desc=True)
        .limit(limit)
        .execute()
    )


def iso_or_none(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def week_ago() -> str:
    return (utcnow() - timedelta(days=7)).isoformat()
