import hashlib
from datetime import datetime, timedelta, timezone


def _seed(*parts: str) -> int:
    raw = "::".join(parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:8], 16)


def generate_series(deployment_id: str, metric: str, points: int) -> list[dict[str, float | str]]:
    now = datetime.now(timezone.utc)
    base = _seed(deployment_id, metric)
    series = []
    for idx in range(points):
        minute = now - timedelta(minutes=(points - idx) * 15)
        wobble = ((base + idx * 17) % 23) / 10
        if metric == "requests_per_minute":
            value = 120 + ((base + idx * 11) % 180)
        elif metric == "latency_p50":
            value = 28 + wobble
        elif metric == "latency_p95":
            value = 65 + wobble * 2
        elif metric == "latency_p99":
            value = 110 + wobble * 3
        elif metric == "error_rate":
            value = round(0.2 + (((base + idx * 5) % 8) / 10), 2)
        else:
            value = round(0.08 + (((base + idx * 7) % 16) / 100), 3)
        series.append({"timestamp": minute.isoformat(), "value": round(value, 3)})
    return series


def latest_drift_score(deployment_id: str) -> float:
    return generate_series(deployment_id, "drift_score", 1)[0]["value"]  # type: ignore[index]
