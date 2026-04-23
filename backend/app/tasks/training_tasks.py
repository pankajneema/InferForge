import random
import time
from typing import Any

from app.core.supabase import fetch_one, get_supabase_client
from app.services.common import create_notification, insert_audit_log, utcnow
from app.services.flow_service import compute_next_run
from app.tasks.celery_app import celery_app


def _append_log(existing: str | None, line: str) -> str:
    prefix = existing + "\n" if existing else ""
    return prefix + line


@celery_app.task(name="app.tasks.training_tasks.run_training_job")
def run_training_job(run_id: str, model_id: str) -> None:
    supabase = get_supabase_client()
    run = fetch_one(supabase.table("training_runs").select("*").eq("id", run_id).limit(1).execute())
    model = fetch_one(supabase.table("models").select("*").eq("id", model_id).limit(1).execute())
    if not run or not model:
        return

    steps = [
        ("Data loading", 20),
        ("Preprocessing", 40),
        ("Training", 80),
        ("Evaluation", 95),
        ("Saving model", 100),
    ]

    supabase.table("training_runs").update(
        {"status": "running", "progress": 0, "started_at": utcnow().isoformat(), "logs": "[running] Job started."}
    ).eq("id", run_id).execute()
    supabase.table("models").update({"status": "training"}).eq("id", model_id).execute()

    current_logs = "[running] Job started."
    for label, progress in steps:
        time.sleep(1)
        current_logs = _append_log(current_logs, f"[step] {label} complete ({progress}%).")
        supabase.table("training_runs").update({"progress": progress, "logs": current_logs}).eq("id", run_id).execute()

    metric_name = model.get("quality_gate", {}).get("metric", "accuracy")
    score = round(0.78 + random.random() * 0.18, 4)
    threshold = float(model.get("quality_gate", {}).get("threshold", 0.85) or 0.85)
    metrics: dict[str, Any] = {
        metric_name: score,
        "accuracy": round(min(score + 0.03, 0.99), 4),
        "f1": round(max(score - 0.01, 0.0), 4),
        "precision": round(min(score + 0.01, 0.99), 4),
        "recall": round(max(score - 0.02, 0.0), 4),
    }
    passed = score >= threshold
    status = "completed" if passed else "quality_gate_failed"
    current_logs = _append_log(
        current_logs,
        f"[complete] Evaluation finished. {metric_name}={score:.4f}, threshold={threshold:.4f}, passed={passed}.",
    )

    supabase.table("training_runs").update(
        {
            "status": "completed" if passed else "failed",
            "metrics": metrics,
            "progress": 100,
            "logs": current_logs,
            "completed_at": utcnow().isoformat(),
        }
    ).eq("id", run_id).execute()
    supabase.table("models").update({"status": status, "metrics": metrics}).eq("id", model_id).execute()

    create_notification(
        run["user_id"],
        "Training finished",
        f"{model['name']} finished with {metric_name}={score:.4f}.",
        "training" if passed else "failure",
    )
    insert_audit_log(
        run["user_id"],
        action="training_run.completed",
        resource_type="training_run",
        resource_id=run_id,
        detail={"model_id": model_id, "passed_quality_gate": passed, "metrics": metrics},
    )


@celery_app.task(name="app.tasks.training_tasks.run_flow_job")
def run_flow_job(flow_run_id: str, flow_id: str) -> None:
    supabase = get_supabase_client()
    flow_run = fetch_one(supabase.table("flow_runs").select("*").eq("id", flow_run_id).limit(1).execute())
    flow = fetch_one(supabase.table("flows").select("*").eq("id", flow_id).limit(1).execute())
    if not flow_run or not flow:
        return

    canvas = flow.get("canvas_json") or {}
    nodes = canvas.get("nodes") or []
    node_states: dict[str, Any] = {}
    failed = False

    for idx, node in enumerate(nodes):
        time.sleep(1)
        node_id = node.get("id") or f"node-{idx}"
        node_kind = (node.get("data") or {}).get("kind") or node.get("type") or "node"
        state = {"status": "completed", "completed_at": utcnow().isoformat(), "type": node_kind}

        if node_kind == "testing":
            quality_gate = (node.get("data") or {}).get("quality_gate") or {}
            threshold = float(quality_gate.get("threshold", 0.85))
            score = round(0.75 + random.random() * 0.2, 4)
            if score < threshold:
                state["status"] = "failed"
                state["detail"] = {"score": score, "threshold": threshold}
                failed = True
        elif node_kind == "deploy":
            state["detail"] = {"deployment": "triggered"}

        node_states[node_id] = state
        supabase.table("flow_runs").update({"node_states": node_states}).eq("id", flow_run_id).execute()

        if failed:
            create_notification(
                flow_run["user_id"],
                "Flow stopped at quality gate",
                f"{flow['name']} halted because the testing node failed its threshold.",
                "failure",
            )
            break

    final_status = "failed" if failed else "completed"
    next_run_at = compute_next_run(flow.get("schedule_config") or {})
    supabase.table("flow_runs").update(
        {"status": final_status, "node_states": node_states, "completed_at": utcnow().isoformat()}
    ).eq("id", flow_run_id).execute()
    supabase.table("flows").update(
        {"last_run_at": utcnow().isoformat(), "next_run_at": next_run_at, "status": flow.get("status", "draft")}
    ).eq("id", flow_id).execute()
    insert_audit_log(
        flow_run["user_id"],
        action="flow_run.completed",
        resource_type="flow_run",
        resource_id=flow_run_id,
        detail={"flow_id": flow_id, "status": final_status},
    )
