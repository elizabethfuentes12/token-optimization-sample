"""Module 01 helpers: ONE seeded log generator, ground truth, and an answer checker. Standard library only.

Every variant of module 01 (naive, manual pointer, native ContextOffloader, context_manager, selective tool) and
the offline demo call ``generate_log_events`` with the same arguments, so they all see byte-identical data. The ground
truth is computed from that data in Python, so "correct" never depends on a model.
"""

from __future__ import annotations

import random
import re
from datetime import datetime, timedelta

DEFAULT_SEED = 7
APP = "payments"  # evaluation app name: it is NOT one of SERVICES, so an answer that repeats it cannot be mistaken for a service
EVENTS_PER_HOUR = 100
_ACTIVE_SEED = DEFAULT_SEED  # seed the live tools read; set per trial by set_active_seed(), default keeps old callers unchanged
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


def set_active_seed(seed: int) -> None:
    """Seed that the live tools (module 01 tools.py, native_tools.py, variants.py) use for their data."""
    global _ACTIVE_SEED
    _ACTIVE_SEED = seed


def active_seed() -> int:
    return _ACTIVE_SEED


def trial_truth(seed: int, size: int, app_name: str = APP) -> dict:
    """Ground truth of one trial (seed, size in events), computed in Python from the generator."""
    return ground_truth(generate_log_events(app_name, size // EVENTS_PER_HOUR, True, seed=seed))


_MARKERS = ("most", "highest", "top", "largest", "greatest", "worst")
_SERVICE_RE = re.compile("|".join(re.escape(s) for s in SERVICES))


def _services_after_marker(answer: str) -> list[str]:
    """For each line that states a 'service with the most errors' claim, the service it names.

    The claimed service is the first one named after the marker word on that line; if none follows, the last
    one before it; if the line names none (a heading), the same rule on the next non-empty line."""
    lines = answer.splitlines()
    picks = []
    for i, line in enumerate(lines):
        low = line.lower()
        pos = [low.find(m) for m in _MARKERS if m in low]
        if not pos or "service" not in low and not _SERVICE_RE.search(line):
            continue
        text, mpos = line, min(pos)
        if not _SERVICE_RE.search(text):
            nxt = next((l for l in lines[i + 1:] if l.strip()), "")
            text, mpos = nxt, -1
        found = [(m.start(), m.group()) for m in _SERVICE_RE.finditer(text)]
        if not found:
            continue
        after = [name for st, name in found if st > mpos]
        picks.append(after[0] if after else found[-1][1])
    return picks


def grade_answer(answer: str, truth: dict) -> dict:
    """Deterministic grader. Correct = the true ERROR total appears as a whole number AND the service the
    answer names as having the most ERROR events is a true top service (ties: any of them).

    Known limits: the total is a whole-number match (a wrong answer that mentions the true total in passing
    would pass; the raw answers are kept in the record), and the service is read from lines that say
    'most/highest/top'. An answer that names no such service, or names a wrong one on any such line, fails.
    """
    text = answer.replace(",", "")
    has_total = re.search(rf"(?<![\d.]){truth['total_errors']}(?![\d.])", text) is not None
    picks = _services_after_marker(answer)
    if not picks:  # no explicit claim: accept only an answer that names exactly one service
        named = set(_SERVICE_RE.findall(answer))
        picks = list(named) if len(named) == 1 else []
    top_ok = bool(picks) and all(p in truth["top_services"] for p in picks)
    return {"correct": has_total and top_ok, "has_total": has_total, "top_ok": top_ok, "named_top": sorted(set(picks))}


def answer_correct(answer: str, truth: dict) -> bool:
    """True when ``grade_answer`` says the total and the top service are both right."""
    return grade_answer(answer, truth)["correct"]


_AFTER_LABEL = re.compile(r"^[^\d\n]{0,25}errors?[^\d\n]{0,25}[:\-]\s*\**\s*(\d+)(?![\d.])", re.I)
_BEFORE_ERROR = re.compile(r"(?<![\w.])(\d+)\**\s+(?:were\s+|was\s+)?errors?\b", re.I)


def reported_total(answer: str) -> int | None:
    """The ERROR total an answer states, read from the first line that mentions both 'total' and 'error'.

    On that line: a number after a label ('Total ERROR events: 38'), else the number written right before
    'ERROR' ('a total of 54 ERROR events', 'of which 48 were ERROR events'; '200 events' is skipped).
    If the line is a heading with no number, the next non-empty line is read the same way, then by its first
    number. HEURISTIC, used only to count how many distinct totals were reported across repetitions; it never
    decides whether an answer is correct (``grade_answer`` does)."""
    lines = answer.replace(",", "").splitlines()
    for i, line in enumerate(lines):
        low = line.lower()
        if "total" in low and "error" in low:
            text = line[low.index("total") + 5:]
            m = _AFTER_LABEL.match(text) or _BEFORE_ERROR.search(text)
            if m:
                return int(m.group(1))
            nxt = next((l for l in lines[i + 1:] if l.strip()), "")
            m = _BEFORE_ERROR.search(nxt) or re.search(r"(?<![\w.])(\d+)(?![\d.])", nxt)
            if m:
                return int(m.group(1))
    return None
