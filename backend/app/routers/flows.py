from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, fetch_rows, get_supabase_client
from app.schemas.entities import FlowCreate, FlowOut, FlowRunOut, FlowUpdate
from app.services.common import ensure_owned
from app.services.flow_service import compute_next_run, create_flow_run, enqueue_flow_run


router = APIRouter(prefix="/api/flows", tags=["flows"])


@router.get("", response_model=list[FlowOut])
def get_flows(user_id: str = Depends(get_current_user)) -> list[dict]:
    supabase = get_supabase_client()
    return fetch_rows(
        supabase.table("flows").select("*").eq("user_id", user_id).order("updated_at", desc=True).execute()
    )


@router.post("", response_model=FlowOut, status_code=status.HTTP_201_CREATED)
def create_flow(payload: FlowCreate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    flow = fetch_one(
        supabase.table("flows")
        .insert(
            {
                "project_id": payload.project_id,
                "user_id": user_id,
                "name": payload.name,
                "canvas_json": payload.canvas_json,
                "schedule_config": payload.schedule_config,
                "status": "draft",
                "next_run_at": compute_next_run(payload.schedule_config),
            }
        )
        .execute()
    )
    if not flow:
        raise HTTPException(status_code=500, detail="Flow creation failed.")
    return flow


@router.get("/{flow_id}", response_model=FlowOut)
def get_flow(flow_id: str, user_id: str = Depends(get_current_user)) -> dict:
    return ensure_owned("flows", user_id, flow_id)


@router.put("/{flow_id}", response_model=FlowOut)
def update_flow(flow_id: str, payload: FlowUpdate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("flows", user_id, flow_id)
    update_payload = payload.model_dump(exclude_none=True)
    if payload.schedule_config is not None:
        update_payload["next_run_at"] = compute_next_run(payload.schedule_config)
    flow = fetch_one(
        supabase.table("flows").update(update_payload).eq("id", flow_id).eq("user_id", user_id).execute()
    )
    if not flow:
        raise HTTPException(status_code=404, detail="Flow not found.")
    return flow


@router.delete("/{flow_id}", response_model=FlowOut)
def delete_flow(flow_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("flows", user_id, flow_id)
    flow = fetch_one(
        supabase.table("flows").update({"status": "deleted"}).eq("id", flow_id).eq("user_id", user_id).execute()
    )
    if not flow:
        raise HTTPException(status_code=404, detail="Flow not found.")
    return flow


@router.post("/{flow_id}/run", response_model=FlowRunOut, status_code=status.HTTP_202_ACCEPTED)
def run_flow(flow_id: str, user_id: str = Depends(get_current_user)) -> dict:
    ensure_owned("flows", user_id, flow_id)
    flow_run = create_flow_run(user_id, flow_id)
    enqueue_flow_run(flow_run["id"], flow_id)
    return flow_run


@router.post("/{flow_id}/pause", response_model=FlowOut)
def pause_flow(flow_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("flows", user_id, flow_id)
    flow = fetch_one(
        supabase.table("flows").update({"status": "paused"}).eq("id", flow_id).eq("user_id", user_id).execute()
    )
    if not flow:
        raise HTTPException(status_code=404, detail="Flow not found.")
    return flow


@router.post("/{flow_id}/activate", response_model=FlowOut)
def activate_flow(flow_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    flow = ensure_owned("flows", user_id, flow_id)
    next_run_at = compute_next_run(flow.get("schedule_config") or {})
    updated = fetch_one(
        supabase.table("flows")
        .update({"status": "active", "next_run_at": next_run_at})
        .eq("id", flow_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Flow not found.")
    return updated


@router.get("/{flow_id}/runs", response_model=list[FlowRunOut])
def get_flow_runs(flow_id: str, user_id: str = Depends(get_current_user)) -> list[dict]:
    ensure_owned("flows", user_id, flow_id)
    supabase = get_supabase_client()
    return fetch_rows(
        supabase.table("flow_runs")
        .select("*")
        .eq("flow_id", flow_id)
        .eq("user_id", user_id)
        .order("started_at", desc=True)
        .execute()
    )
