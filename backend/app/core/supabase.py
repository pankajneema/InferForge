from functools import lru_cache
from typing import Any

from supabase import Client, create_client

from app.core.config import settings


@lru_cache(maxsize=1)
def get_supabase_client() -> Client:
    if not settings.supabase_url or not settings.supabase_service_key:
        raise RuntimeError("Supabase credentials are not configured.")
    return create_client(settings.supabase_url, settings.supabase_service_key)


def fetch_rows(result: Any) -> list[dict[str, Any]]:
    return getattr(result, "data", None) or []


def fetch_one(result: Any) -> dict[str, Any] | None:
    rows = fetch_rows(result)
    return rows[0] if rows else None
