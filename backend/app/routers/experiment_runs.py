from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, get_supabase_client
from app.routers.experiments import _build_run


router = APIRouter(prefix="/api/experiment-runs", tags=["experiment-runs"])


@router.get("/{run_id}")
def get_experiment_run(run_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    run = fetch_one(
        supabase.table("training_runs").select("*").eq("id", run_id).eq("user_id", user_id).limit(1).execute()
    )
    if not run:
        raise HTTPException(status_code=404, detail="Experiment run not found.")
    model = fetch_one(
        supabase.table("models").select("*").eq("id", run["model_id"]).eq("user_id", user_id).limit(1).execute()
    )
    if not model:
        raise HTTPException(status_code=404, detail="Experiment run model not found.")
    return _build_run(model, run)
