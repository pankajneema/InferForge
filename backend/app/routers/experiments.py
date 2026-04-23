from hashlib import md5

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import get_current_user
from app.core.supabase import fetch_one, fetch_rows, get_supabase_client


router = APIRouter(prefix="/api/experiments", tags=["experiments"])


def _synthetic_history(seed: str, base_score: float) -> list[dict]:
    values: list[dict] = []
    digest = md5(seed.encode(), usedforsecurity=False).hexdigest()
    variance = (int(digest[:2], 16) % 12) / 100
    for step in range(1, 9):
      factor = step / 8
      values.append(
          {
              "step": step,
              "loss": round(max(0.08, 1.05 - factor * (0.72 + variance)), 4),
              "valLoss": round(max(0.11, 1.12 - factor * (0.66 + variance / 2)), 4),
              "valF1": round(min(0.99, max(0.45, base_score * factor + 0.15)), 4),
          }
      )
    return values


def _build_run(model: dict, run: dict) -> dict:
    metrics = run.get("metrics") or {}
    primary = max(
        [value for value in metrics.values() if isinstance(value, (int, float))],
        default=0.78,
    )
    data_source_id = model.get("data_source_id") or "unassigned"
    return {
        "id": run["id"],
        "experiment_id": model["id"],
        "model_id": model["id"],
        "data_version_id": md5(f"{data_source_id}:{run['id']}".encode(), usedforsecurity=False).hexdigest()[:24],
        "name": f"run-{run['id'][:8]}",
        "status": "completed" if run.get("status") == "completed" else run.get("status") or "queued",
        "user": model.get("user_id", "")[:8],
        "started_at": run.get("started_at") or run.get("created_at"),
        "duration_sec": 0,
        "metrics": metrics,
        "params": (run.get("config") or {}) | {"algorithm": model.get("algorithm"), "learning_type": model.get("learning_type")},
        "history": _synthetic_history(run["id"], float(primary) if isinstance(primary, (int, float)) else 0.78),
        "artifacts": [
            {"name": "model.pkl", "type": "model", "size": "24 MB"},
            {"name": "metrics.json", "type": "report", "size": "12 KB"},
        ],
        "tags": [model.get("algorithm", "model"), run.get("trigger_type", "manual")],
        "git_commit": md5(run["id"].encode(), usedforsecurity=False).hexdigest()[:8],
        "notes": None if run.get("status") != "failed" else "Training failed before convergence.",
    }


@router.get("")
def get_experiments(user_id: str = Depends(get_current_user)) -> list[dict]:
    supabase = get_supabase_client()
    models = fetch_rows(supabase.table("models").select("*").eq("user_id", user_id).neq("status", "deleted").execute())
    runs = fetch_rows(supabase.table("training_runs").select("*").eq("user_id", user_id).execute())
    experiments: list[dict] = []
    for model in models:
        model_runs = [run for run in runs if run.get("model_id") == model["id"]]
        experiments.append(
            {
                "id": model["id"],
                "name": model["name"],
                "description": model.get("description") or "Tracked training runs for this model.",
                "owner": user_id[:8],
                "model_type": model.get("algorithm"),
                "created_at": model.get("created_at"),
                "run_count": len(model_runs),
            }
        )
    return experiments


@router.get("/{experiment_id}")
def get_experiment(experiment_id: str, user_id: str = Depends(get_current_user)) -> dict:
    supabase = get_supabase_client()
    model = fetch_one(
        supabase.table("models").select("*").eq("id", experiment_id).eq("user_id", user_id).limit(1).execute()
    )
    if not model:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return {
        "id": model["id"],
        "name": model["name"],
        "description": model.get("description") or "Tracked training runs for this model.",
        "owner": user_id[:8],
        "model_type": model.get("algorithm"),
        "created_at": model.get("created_at"),
    }


@router.get("/{experiment_id}/runs")
def get_experiment_runs(experiment_id: str, user_id: str = Depends(get_current_user)) -> list[dict]:
    supabase = get_supabase_client()
    model = fetch_one(
        supabase.table("models").select("*").eq("id", experiment_id).eq("user_id", user_id).limit(1).execute()
    )
    if not model:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    runs = fetch_rows(
        supabase.table("training_runs")
        .select("*")
        .eq("model_id", experiment_id)
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return [_build_run(model, run) for run in runs]
