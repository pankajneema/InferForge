import asyncio

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.core.auth import get_current_user, verify_token
from app.core.supabase import fetch_one, get_supabase_client
from app.schemas.entities import TrainingRunOut
from app.services.common import ensure_owned


router = APIRouter(prefix="/api/runs", tags=["training"])


@router.get("/{run_id}", response_model=TrainingRunOut)
def get_run(run_id: str, user_id: str = Depends(get_current_user)) -> dict:
    return ensure_owned("training_runs", user_id, run_id)


@router.get("/{run_id}/logs")
async def stream_logs(
    run_id: str,
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
):
    bearer = authorization.removeprefix("Bearer ").strip() if authorization else None
    raw_token = token or bearer
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing authentication token.")
    user_id = verify_token(raw_token)
    ensure_owned("training_runs", user_id, run_id)

    async def event_stream():
        supabase = get_supabase_client()
        sent_length = 0
        while True:
            run = fetch_one(
                supabase.table("training_runs").select("logs,status").eq("id", run_id).limit(1).execute()
            )
            if not run:
                break

            logs = run.get("logs") or ""
            if len(logs) > sent_length:
                chunk = logs[sent_length:]
                sent_length = len(logs)
                for line in chunk.splitlines():
                    yield f"data: {line}\n\n"

            if run.get("status") in {"completed", "failed"}:
                yield f"event: done\ndata: {run.get('status')}\n\n"
                break

            await asyncio.sleep(1)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
