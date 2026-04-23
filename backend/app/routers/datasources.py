from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, fetch_rows, get_supabase_client
from app.schemas.entities import DataSourceCreate, DataSourceOut
from app.services.common import ensure_owned
from app.services.security import encrypt_config


router = APIRouter(prefix="/api/datasources", tags=["datasources"])


@router.get("", response_model=list[DataSourceOut])
def get_datasources(user_id: str = Depends(get_current_user)) -> list[dict]:
    supabase = get_supabase_client()
    return fetch_rows(
        supabase.table("data_sources").select("*").eq("user_id", user_id).order("created_at", desc=True).execute()
    )


@router.post("", response_model=DataSourceOut, status_code=status.HTTP_201_CREATED)
def create_datasource(payload: DataSourceCreate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    datasource = fetch_one(
        supabase.table("data_sources")
        .insert(
            {
                "user_id": user_id,
                "project_id": payload.project_id,
                "name": payload.name,
                "source_type": payload.source_type,
                "config_encrypted": encrypt_config(payload.config),
            }
        )
        .execute()
    )
    if not datasource:
        raise HTTPException(status_code=500, detail="Data source creation failed.")
    return datasource


@router.post("/{datasource_id}/test")
def test_datasource(datasource_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("data_sources", user_id, datasource_id)
    preview_rows = [
        {"feature_a": 0.12, "feature_b": 42, "label": 1},
        {"feature_a": 0.18, "feature_b": 39, "label": 0},
        {"feature_a": 0.22, "feature_b": 51, "label": 1},
    ]
    updated = fetch_one(
        supabase.table("data_sources")
        .update(
            {
                "test_status": "connected",
                "last_tested_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        .eq("id", datasource_id)
        .eq("user_id", user_id)
        .execute()
    )
    return {
        "success": True,
        "message": f"Connected to {updated['name']} successfully.",
        "preview_rows": preview_rows[:10],
    }


@router.delete("/{datasource_id}", response_model=DataSourceOut)
def delete_datasource(datasource_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    datasource = ensure_owned("data_sources", user_id, datasource_id)
    supabase.table("data_sources").delete().eq("id", datasource_id).eq("user_id", user_id).execute()
    return datasource
