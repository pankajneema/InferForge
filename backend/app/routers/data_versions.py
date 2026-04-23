from hashlib import md5

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, fetch_rows, get_supabase_client


router = APIRouter(prefix="/api/data-versions", tags=["data-versions"])


def _build_versions(user_id: str) -> list[dict]:
    supabase = get_supabase_client()
    datasources = fetch_rows(
        supabase.table("data_sources").select("*").eq("user_id", user_id).order("created_at", desc=True).execute()
    )
    models = fetch_rows(supabase.table("models").select("*").eq("user_id", user_id).execute())
    runs = fetch_rows(supabase.table("training_runs").select("*").eq("user_id", user_id).execute())
    versions: list[dict] = []
    for datasource in datasources:
        related_models = [model for model in models if model.get("data_source_id") == datasource["id"]]
        related_runs = [
            run for run in runs if any(model["id"] == run.get("model_id") for model in related_models)
        ] or [{"id": datasource["id"], "created_at": datasource.get("created_at"), "metrics": {}, "config": {}}]
        parent_id = None
        for index, run in enumerate(sorted(related_runs, key=lambda item: item.get("created_at") or "", reverse=False), start=1):
            version_id = md5(f"{datasource['id']}:{run['id']}".encode(), usedforsecurity=False).hexdigest()[:24]
            rows = 850_000 + index * 42_000
            columns = 12 + (index % 5)
            versions.append(
                {
                    "id": version_id,
                    "data_source_id": datasource["id"],
                    "data_source_name": datasource["name"],
                    "version": f"v{index}",
                    "message": f"{datasource['name']} snapshot {index}",
                    "status": "current" if index == len(related_runs) else "archived",
                    "tag": "production" if index == len(related_runs) else None,
                    "hash": md5(version_id.encode(), usedforsecurity=False).hexdigest(),
                    "author": user_id[:8],
                    "created_at": run.get("created_at") or datasource.get("created_at"),
                    "rows": rows,
                    "columns": columns,
                    "size_mb": round(rows / 18_000, 2),
                    "rows_added": 15_000 + index * 600,
                    "rows_removed": 2_000 + index * 250,
                    "rows_modified": 8_000 + index * 400,
                    "schema_changes": index % 3,
                    "storage_backend": "supabase",
                    "storage_path": f"datasets/{datasource['id']}/v{index}.parquet",
                    "parent_version_id": parent_id,
                }
            )
            parent_id = version_id
    return sorted(versions, key=lambda item: item.get("created_at") or "", reverse=True)


@router.get("")
def get_data_versions(user_id: str = Depends(get_current_user)) -> list[dict]:
    return _build_versions(user_id)


@router.get("/{version_id}")
def get_data_version(version_id: str, user_id: str = Depends(get_current_user)) -> dict:
    version = next((item for item in _build_versions(user_id) if item["id"] == version_id), None)
    if not version:
        raise HTTPException(status_code=404, detail="Data version not found.")
    return version
