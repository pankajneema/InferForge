from typing import Any

from app.core.supabase import fetch_one, get_supabase_client
from app.services.common import insert_audit_log, utcnow
from app.tasks.training_tasks import run_training_job


def create_training_run(user_id: str, model_id: str, trigger_type: str, config: dict[str, Any]) -> dict[str, Any]:
    supabase = get_supabase_client()
    result = supabase.table("training_runs").insert(
        {
            "model_id": model_id,
            "user_id": user_id,
            "status": "queued",
            "trigger_type": trigger_type,
            "config": config,
            "progress": 0,
            "logs": "[queued] Training job accepted.",
            "created_at": utcnow().isoformat(),
        }
    ).execute()
    run = fetch_one(result)
    if run:
        insert_audit_log(
            user_id,
            action="training_run.created",
            resource_type="training_run",
            resource_id=run["id"],
            detail={"model_id": model_id, "trigger_type": trigger_type},
        )
    return run or {}


def enqueue_training(run_id: str, model_id: str) -> None:
    try:
        run_training_job.delay(run_id, model_id)
    except Exception:
        # Keep the run queued if Celery/Redis is not reachable yet.
        return
