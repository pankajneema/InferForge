from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, fetch_rows, get_supabase_client
from app.schemas.entities import DeploymentCreate, DeploymentOut
from app.services.common import ensure_owned


router = APIRouter(prefix="/api/deployments", tags=["deployments"])


@router.get("", response_model=list[DeploymentOut])
def get_deployments(user_id: str = Depends(get_current_user)) -> list[dict]:
    supabase = get_supabase_client()
    return fetch_rows(
        supabase.table("deployments").select("*").eq("user_id", user_id).order("created_at", desc=True).execute()
    )


@router.post("", response_model=DeploymentOut, status_code=status.HTTP_201_CREATED)
def create_deployment(payload: DeploymentCreate, user_id: str = Depends(get_current_user)) -> dict:
    ensure_owned("models", user_id, payload.model_id)
    supabase = get_supabase_client()
    deployment = fetch_one(
        supabase.table("deployments")
        .insert(
            {
                "model_id": payload.model_id,
                "user_id": user_id,
                "deployment_type": payload.deployment_type,
                "config": payload.config,
                "endpoint_url": f"https://api.inferforge.local/deployments/{payload.model_id}/predict",
                "status": "active",
            }
        )
        .execute()
    )
    if not deployment:
        raise HTTPException(status_code=500, detail="Deployment creation failed.")
    supabase.table("models").update({"status": "deployed"}).eq("id", payload.model_id).eq("user_id", user_id).execute()
    return deployment


@router.get("/{deployment_id}", response_model=DeploymentOut)
def get_deployment(deployment_id: str, user_id: str = Depends(get_current_user)) -> dict:
    return ensure_owned("deployments", user_id, deployment_id)


@router.delete("/{deployment_id}", response_model=DeploymentOut)
def delete_deployment(deployment_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("deployments", user_id, deployment_id)
    deployment = fetch_one(
        supabase.table("deployments")
        .update({"status": "inactive"})
        .eq("id", deployment_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not deployment:
        raise HTTPException(status_code=404, detail="Deployment not found.")
    return deployment
