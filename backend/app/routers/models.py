from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, fetch_rows, get_supabase_client
from app.schemas.entities import ModelCreate, ModelOut, ModelUpdate, TrainingRunOut
from app.services.common import ensure_owned, insert_audit_log
from app.services.training_service import create_training_run, enqueue_training


router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("", response_model=list[ModelOut])
def get_models(
    project_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    learning_type: str | None = Query(default=None),
    user_id: str = Depends(get_current_user),
) -> list[dict]:
    supabase = get_supabase_client()
    query = supabase.table("models").select("*").eq("user_id", user_id).order("created_at", desc=True)
    if project_id:
        query = query.eq("project_id", project_id)
    if status_filter:
        query = query.eq("status", status_filter)
    if learning_type:
        query = query.eq("learning_type", learning_type)
    return fetch_rows(query.execute())


@router.post("", response_model=ModelOut, status_code=status.HTTP_201_CREATED)
def create_model(payload: ModelCreate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    model = fetch_one(
        supabase.table("models")
        .insert(
            {
                "project_id": payload.project_id,
                "user_id": user_id,
                "data_source_id": payload.data_source_id,
                "name": payload.name,
                "description": payload.description,
                "learning_type": payload.learning_type,
                "algorithm": payload.algorithm,
                "status": "queued",
                "config": payload.config,
                "quality_gate": payload.quality_gate,
            }
        )
        .execute()
    )
    if not model:
        raise HTTPException(status_code=500, detail="Model creation failed.")

    run = create_training_run(user_id, model["id"], "manual", payload.config)
    enqueue_training(run["id"], model["id"])
    insert_audit_log(user_id, "model.created", "model", model["id"], payload.model_dump())
    model["latest_run"] = run
    return model


@router.get("/{model_id}", response_model=ModelOut)
def get_model(model_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    model = ensure_owned("models", user_id, model_id)
    latest_run = fetch_one(
        supabase.table("training_runs")
        .select("*")
        .eq("model_id", model_id)
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    model["latest_run"] = latest_run
    return model


@router.put("/{model_id}", response_model=ModelOut)
def update_model(model_id: str, payload: ModelUpdate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("models", user_id, model_id)
    model = fetch_one(
        supabase.table("models")
        .update(payload.model_dump(exclude_none=True))
        .eq("id", model_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not model:
        raise HTTPException(status_code=404, detail="Model not found.")
    return model


@router.delete("/{model_id}", response_model=ModelOut)
def delete_model(model_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("models", user_id, model_id)
    model = fetch_one(
        supabase.table("models").update({"status": "deleted"}).eq("id", model_id).eq("user_id", user_id).execute()
    )
    if not model:
        raise HTTPException(status_code=404, detail="Model not found.")
    return model


@router.get("/{model_id}/runs", response_model=list[TrainingRunOut])
def get_model_runs(model_id: str, user_id: str = Depends(get_current_user)) -> list[dict]:
    ensure_owned("models", user_id, model_id)
    supabase = get_supabase_client()
    return fetch_rows(
        supabase.table("training_runs")
        .select("*")
        .eq("model_id", model_id)
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )


@router.post("/{model_id}/retrain", response_model=TrainingRunOut, status_code=status.HTTP_202_ACCEPTED)
def retrain_model(model_id: str, user_id: str = Depends(get_current_user)) -> dict:
    model = ensure_owned("models", user_id, model_id)
    run = create_training_run(user_id, model_id, "manual", model.get("config") or {})
    enqueue_training(run["id"], model_id)
    return run
