import base64
import hashlib
import json
from typing import Any

from app.core.config import settings


def _keystream(length: int) -> bytes:
    seed = hashlib.sha256(settings.supabase_service_key.encode("utf-8")).digest()
    blocks = []
    counter = 0
    while sum(len(block) for block in blocks) < length:
        blocks.append(hashlib.sha256(seed + counter.to_bytes(4, "big")).digest())
        counter += 1
    return b"".join(blocks)[:length]


def encrypt_config(payload: dict[str, Any]) -> dict[str, str]:
    raw = json.dumps(payload).encode("utf-8")
    key = _keystream(len(raw))
    cipher = bytes(a ^ b for a, b in zip(raw, key))
    return {"ciphertext": base64.urlsafe_b64encode(cipher).decode("utf-8")}
