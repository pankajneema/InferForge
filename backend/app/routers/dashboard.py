from fastapi import APIRouter, Depends

from app.core.auth import get_current_user
from app.core.supabase import fetch_rows, get_supabase_client
from app.schemas.entities import DashboardStats
from app.services.common import list_recent_activity, week_ago


router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    models = fetch_rows(supabase.table("models").select("*").eq("user_id", user_id).neq("status", "deleted").execute())
    deployments = fetch_rows(
        supabase.table("deployments").select("*").eq("user_id", user_id).eq("status", "active").execute()
    )
    flows = fetch_rows(
        supabase.table("flows").select("*").eq("user_id", user_id).in_("status", ["active", "paused", "draft"]).execute()
    )
    deployment_ids = [deployment["id"] for deployment in deployments]
    drift_reports = (
        fetch_rows(
            supabase.table("drift_reports")
            .select("*")
            .in_("deployment_id", deployment_ids)
            .gte("detected_at", week_ago())
            .execute()
        )
        if deployment_ids
        else []
    )
    return {
        "total_models": len(models),
        "active_deployments": len(deployments),
        "running_flows": len([flow for flow in flows if flow.get("status") == "active"]),
        "drift_alerts_this_week": len([report for report in drift_reports if report.get("threshold_breached")]),
        "recent_activity": list_recent_activity(user_id),
        "active_flows": flows[:5],
        "models_overview": models[:8],
    }
