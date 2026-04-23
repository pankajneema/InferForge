from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, fetch_rows, get_supabase_client
from app.schemas.entities import ProjectCreate, ProjectOut, ProjectUpdate
from app.services.common import ensure_owned, insert_audit_log


router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def get_projects(user_id: str = Depends(get_current_user)) -> list[dict]:
    supabase = get_supabase_client()
    return fetch_rows(
        supabase.table("projects")
        .select("*")
        .eq("user_id", user_id)
        .neq("status", "deleted")
        .order("created_at", desc=True)
        .execute()
    )


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    project = fetch_one(
        supabase.table("projects")
        .insert({"user_id": user_id, "name": payload.name, "description": payload.description})
        .execute()
    )
    if not project:
        raise HTTPException(status_code=500, detail="Project creation failed.")
    insert_audit_log(user_id, "project.created", "project", project["id"], payload.model_dump())
    return project


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: str, user_id: str = Depends(get_current_user)) -> dict:
    return ensure_owned("projects", user_id, project_id)


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(project_id: str, payload: ProjectUpdate, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("projects", user_id, project_id)
    project = fetch_one(
        supabase.table("projects")
        .update(payload.model_dump(exclude_none=True))
        .eq("id", project_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


@router.delete("/{project_id}", response_model=ProjectOut)
def delete_project(project_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    ensure_owned("projects", user_id, project_id)
    project = fetch_one(
        supabase.table("projects").update({"status": "deleted"}).eq("id", project_id).eq("user_id", user_id).execute()
    )
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project
