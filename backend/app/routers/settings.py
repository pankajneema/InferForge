from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, fetch_rows, get_supabase_client
from app.schemas.entities import (
    NotificationSettingsOut,
    NotificationSettingsUpdate,
    TeamMemberCreate,
    TeamMemberOut,
    TeamMemberUpdate,
)


router = APIRouter(tags=["settings"])


def _ensure_owner_member(user_id: str) -> None:
    supabase = get_supabase_client()
    profile = fetch_one(supabase.table("profiles").select("*").eq("id", user_id).limit(1).execute())
    if not profile:
        return
    existing = fetch_one(
        supabase.table("team_members").select("*").eq("user_id", user_id).eq("email", f"{user_id[:8]}@inferforge.local").limit(1).execute()
    )
    if existing:
        return
    supabase.table("team_members").insert(
        {
            "user_id": user_id,
            "name": profile.get("full_name") or "Workspace Owner",
            "email": f"{user_id[:8]}@inferforge.local",
            "role": "Owner",
            "status": "active",
        }
    ).execute()


@router.get("/api/team-members", response_model=list[TeamMemberOut])
def get_team_members(user_id: str = Depends(get_current_user)) -> list[dict]:
    _ensure_owner_member(user_id)
    supabase = get_supabase_client()
    return fetch_rows(
        supabase.table("team_members").select("*").eq("user_id", user_id).order("created_at", desc=False).execute()
    )


@router.post("/api/team-members", response_model=TeamMemberOut, status_code=status.HTTP_201_CREATED)
def create_team_member(payload: TeamMemberCreate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    member = fetch_one(
        supabase.table("team_members")
        .upsert(
            {
                "user_id": user_id,
                "name": payload.name,
                "email": payload.email,
                "role": payload.role,
                "status": "pending",
            }
        )
        .execute()
    )
    if not member:
        raise HTTPException(status_code=500, detail="Unable to invite team member.")
    return member


@router.put("/api/team-members/{member_id}", response_model=TeamMemberOut)
def update_team_member(member_id: str, payload: TeamMemberUpdate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    member = fetch_one(
        supabase.table("team_members")
        .update(payload.model_dump(exclude_none=True))
        .eq("id", member_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Team member not found.")
    return member


@router.delete("/api/team-members/{member_id}", response_model=TeamMemberOut)
def delete_team_member(member_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    member = fetch_one(
        supabase.table("team_members").select("*").eq("id", member_id).eq("user_id", user_id).limit(1).execute()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Team member not found.")
    if member.get("role") == "Owner":
        raise HTTPException(status_code=400, detail="Owner cannot be removed.")
    supabase.table("team_members").delete().eq("id", member_id).eq("user_id", user_id).execute()
    return member


@router.get("/api/settings/notifications", response_model=NotificationSettingsOut)
def get_notification_settings(user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    settings = fetch_one(
        supabase.table("notification_settings").select("*").eq("user_id", user_id).limit(1).execute()
    )
    if settings:
        return settings
    defaults = {
        "user_id": user_id,
        "destinations": {
            "email": "",
            "slack": "",
            "whatsapp": "",
        },
        "matrix": {
            "Training completed": {"email": True, "slack": False, "whatsapp": False},
            "Quality gate failed": {"email": True, "slack": True, "whatsapp": True},
            "Drift detected": {"email": True, "slack": True, "whatsapp": False},
            "Deployment live": {"email": True, "slack": False, "whatsapp": False},
            "Pipeline failed": {"email": True, "slack": True, "whatsapp": True},
        },
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    created = fetch_one(supabase.table("notification_settings").insert(defaults).execute())
    return created or defaults


@router.put("/api/settings/notifications", response_model=NotificationSettingsOut)
def update_notification_settings(
    payload: NotificationSettingsUpdate, user_id: str = Depends(get_current_user)
) -> dict:
    supabase = get_supabase_client()
    existing = fetch_one(
        supabase.table("notification_settings").select("*").eq("user_id", user_id).limit(1).execute()
    )
    if existing:
        updated = fetch_one(
            supabase.table("notification_settings")
            .update(
                {
                    "destinations": payload.destinations,
                    "matrix": payload.matrix,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            .eq("user_id", user_id)
            .execute()
        )
        if not updated:
            raise HTTPException(status_code=500, detail="Notification settings update failed.")
        return updated
    created = fetch_one(
        supabase.table("notification_settings")
        .insert(
            {
                "user_id": user_id,
                "destinations": payload.destinations,
                "matrix": payload.matrix,
            }
        )
        .execute()
    )
    if not created:
        raise HTTPException(status_code=500, detail="Notification settings creation failed.")
    return created
