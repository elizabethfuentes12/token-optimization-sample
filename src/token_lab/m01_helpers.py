"""Module 01 helpers: ONE seeded log generator, ground truth, and an answer checker. Standard library only.

Every variant of module 01 (naive, manual pointer, native ContextOffloader, selective tool) and the offline
demo call ``generate_log_events`` with the same arguments, so they all see byte-identical data. The ground
truth is computed from that data in Python, so "correct" never depends on a model.
"""

from __future__ import annotations

import random
import re
from datetime import datetime, timedelta

DEFAULT_SEED = 7
LEVELS = ["INFO", "WARN", "ERROR", "DEBUG"]
SERVICES = ["api-gateway", "auth-service", "db-connector", "cache-layer"]
STATUS_CODES = [200, 201, 400, 404, 500, 503]
# Fixed clock: the data must not change between runs, so nothing here reads datetime.now().
BASE_TIME = datetime(2026, 1, 1, 0, 0, 0)


def generate_log_events(app_name: str, hours: int, include_trace: bool = True, seed: int = DEFAULT_SEED) -> list[dict]:
    """Synthetic log events, 100 per hour. Same (app_name, hours, include_trace, seed) gives the same list."""
    rng = random.Random(f"{seed}:{app_name}:{hours}")  # str seeds are hashed with sha512: stable across runs
    logs = []
    for i in range(hours * 100):
        level = rng.choice(LEVELS)
        service = rng.choice(SERVICES)
        event = {
            "timestamp": (BASE_TIME + timedelta(seconds=i)).isoformat(),
            "level": level,
            "service": service,
            "message": f"Event {i} from {service}",
            "request_id": f"req-{i:08d}",
            "duration_ms": rng.randint(10, 5000),
            "status_code": rng.choice(STATUS_CODES),
        }
        if include_trace and level == "ERROR":
            event["stack_trace"] = "\n".join(
                f"  at module{j}.function{j}(file{j}.py:{rng.randint(1, 100)})" for j in range(15)
            )
        logs.append(event)
    return logs


def ground_truth(logs: list[dict]) -> dict:
    """Facts computed in Python: total events, total ERROR events, ERROR count per service, top service(s)."""
    by_service: dict[str, int] = {}
    for e in logs:
        if e["level"] == "ERROR":
            by_service[e["service"]] = by_service.get(e["service"], 0) + 1
    top = max(by_service.values()) if by_service else 0
    return {
        "total_events": len(logs),
        "total_errors": sum(by_service.values()),
        "errors_by_service": by_service,
        "top_services": sorted(s for s, n in by_service.items() if n == top),
        "top_count": top,
    }


def answer_correct(answer: str, truth: dict) -> bool:
    """True when the answer contains the true total as a whole number AND names a top service.

    This is a substring check, not a grader: an answer that lists every service would also pass the second
    part, so the query asks for ONE service and the record keeps the raw answer for inspection."""
    text = answer.replace(",", "")
    has_total = re.search(rf"(?<![\d.]){truth['total_errors']}(?![\d.])", text) is not None
    has_top = any(s in answer for s in truth["top_services"])
    return has_total and has_top
