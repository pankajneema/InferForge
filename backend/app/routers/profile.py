from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, get_supabase_client
from app.schemas.entities import ProfileOut, ProfileUpdate


router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=ProfileOut)
def get_profile(user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    profile = fetch_one(supabase.table("profiles").select("*").eq("id", user_id).limit(1).execute())
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    profile["email"] = None
    return profile


@router.put("", response_model=ProfileOut)
def update_profile(payload: ProfileUpdate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    profile = fetch_one(
        supabase.table("profiles").update(payload.model_dump(exclude_none=True)).eq("id", user_id).execute()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return profile
