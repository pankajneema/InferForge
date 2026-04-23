from fastapi import APIRouter, Depends, Query

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, get_supabase_client
from app.services.common import create_notification, ensure_owned
from app.services.drift_service import generate_series, latest_drift_score


router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])


@router.get("/deployments/{deployment_id}/metrics")
def get_deployment_metrics(
    deployment_id: str,
    range_value: str = Query(default="30d", alias="range"),
    user_id: str = Depends(get_current_user),
) -> dict:
    ensure_owned("deployments", user_id, deployment_id)
    points = {"7d": 28, "30d": 40, "90d": 60}.get(range_value, 40)
    return {
        "requests_per_minute": generate_series(deployment_id, "requests_per_minute", points),
        "latency_p50": generate_series(deployment_id, "latency_p50", points),
        "latency_p95": generate_series(deployment_id, "latency_p95", points),
        "latency_p99": generate_series(deployment_id, "latency_p99", points),
        "error_rate": generate_series(deployment_id, "error_rate", points),
        "drift_score": generate_series(deployment_id, "drift_score", points),
    }


@router.get("/deployments/{deployment_id}/drift")
def get_latest_drift(deployment_id: str, user_id: str = Depends(get_current_user)) -> dict:
    deployment = ensure_owned("deployments", user_id, deployment_id)
    supabase = get_supabase_client()
    report = fetch_one(
        supabase.table("drift_reports")
        .select("*")
        .eq("deployment_id", deployment_id)
        .order("detected_at", desc=True)
        .limit(1)
        .execute()
    )
    if report:
        if report.get("threshold_breached"):
            create_notification(
                user_id,
                "Drift threshold breached",
                f"Deployment {deployment_id} exceeded its drift threshold.",
                "drift",
            )
        return report

    score = latest_drift_score(deployment_id)
    threshold_breached = score > 0.2
    report = fetch_one(
        supabase.table("drift_reports")
        .insert(
            {
                "deployment_id": deployment_id,
                "drift_score": score,
                "report_data": {"deployment_type": deployment["deployment_type"]},
                "threshold_breached": threshold_breached,
            }
        )
        .execute()
    )
    if threshold_breached:
        create_notification(
            user_id,
            "Drift threshold breached",
            f"Deployment {deployment_id} has drift score {score:.3f}.",
            "drift",
        )
    return report or {}
