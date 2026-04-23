from datetime import timedelta
from typing import Any

from app.core.supabase import fetch_one, get_supabase_client
from app.services.common import insert_audit_log, utcnow


def compute_next_run(schedule_config: dict[str, Any]) -> str | None:
    if not schedule_config:
        return None
    every_minutes = int(schedule_config.get("every_minutes") or 0)
    cron = schedule_config.get("cron")
    if every_minutes > 0:
        return (utcnow() + timedelta(minutes=every_minutes)).isoformat()
    if cron:
        return (utcnow() + timedelta(days=1)).isoformat()
    return None


def create_flow_run(user_id: str, flow_id: str, trigger_type: str = "manual") -> dict[str, Any]:
    supabase = get_supabase_client()
    result = supabase.table("flow_runs").insert(
        {
            "flow_id": flow_id,
            "user_id": user_id,
            "status": "running",
            "trigger_type": trigger_type,
            "node_states": {},
            "started_at": utcnow().isoformat(),
        }
    ).execute()
    flow_run = fetch_one(result) or {}
    if flow_run:
        insert_audit_log(
            user_id,
            action="flow_run.created",
            resource_type="flow_run",
            resource_id=flow_run["id"],
            detail={"flow_id": flow_id, "trigger_type": trigger_type},
        )
    return flow_run


def enqueue_flow_run(flow_run_id: str, flow_id: str) -> None:
    try:
        from app.tasks.training_tasks import run_flow_job

        run_flow_job.delay(flow_run_id, flow_id)
    except Exception:
        return
