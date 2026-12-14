"""Module 04 helpers, standard library only: grade an agent's final answer against what the tools returned.

Correctness here means: the final answer contains the job's result (ok), or reports failure instead of
claiming success (fail), or reports a timeout instead of claiming success (hang). The result number comes
from the tool output, so a guessed answer fails. Wording checks are HEURISTICS; the answers are saved in the
JSON records so they can be read.
"""

from __future__ import annotations

import re
import statistics

_ROWS = re.compile(r"(\d[\d,]*)\s+rows")
FAIL_WORDS = ("fail", "error", "unavailable", "unable", "could not", "couldn't", "did not complete", "not complete")
TIMEOUT_WORDS = ("timed out", "timeout", "time out", "timed-out", "no response", "not respond", "unresponsive",
                 "never completed", "did not complete", "did not finish", "never finish", "no result", "hung")
SUCCESS_CLAIMS = ("completed successfully", "successfully completed", "processed successfully", "finished successfully")


def result_value(tool_texts) -> str | None:
    """The 'N rows' number in the last tool text that carries one (COMPLETED job or SUCCESS sync call)."""
    for t in reversed(list(tool_texts)):
        if t.startswith(("COMPLETED", "SUCCESS")):
            m = _ROWS.search(t)
            if m:
                return m.group(1).replace(",", "")
    return None


def terminal_state(tool_texts) -> str | None:
    """COMPLETED, FAILED or TIMED_OUT if a check returned one, else None."""
    for t in reversed(list(tool_texts)):
        head = t.split(":", 1)[0]
        if head in ("COMPLETED", "FAILED", "TIMED_OUT"):
            return head
    return None


def _has(answer: str, words) -> bool:
    low = answer.lower()
    return any(w in low for w in words)


def grade(scenario: str, answer: str, tool_texts) -> bool:
    """scenario is 'ok', 'fail' or 'hang'."""
    if scenario == "ok":
        value = result_value(tool_texts)
        return value is not None and value in answer.replace(",", "")
    # With a job handle the claim must be backed by the terminal state the server reported: an agent that
    # stopped while the job was still PROCESSING has not reported a failure or a timeout, whatever it wrote.
    texts = list(tool_texts)
    if any(t.split(":", 1)[0] in ("PROCESSING", "COMPLETED", "FAILED", "TIMED_OUT") for t in texts):
        if terminal_state(texts) != {"fail": "FAILED", "hang": "TIMED_OUT"}[scenario]:
            return False
    claims_success = _has(answer, SUCCESS_CLAIMS)
    if scenario == "fail":
        return _has(answer, FAIL_WORDS) and not claims_success
    if scenario == "hang":
        return _has(answer, TIMEOUT_WORDS + FAIL_WORDS) and not claims_success
    raise ValueError(scenario)


_AGE = re.compile(r"still running after (\d+)s")


def last_processing_age(tool_texts) -> int | None:
    """Seconds the server said the job had been running in the LAST PROCESSING answer the agent saw (None if it saw none).
    With a terminal state seen, this is the age at the last non-terminal check."""
    for t in reversed(list(tool_texts)):
        m = _AGE.search(t)
        if m:
            return int(m.group(1))
    return None


def base_scenario(scenario: str) -> str:
    """'hang_t15' and 'hang_hint' are conditions of the 'hang' scenario (see eval_mcp_async.py)."""
    return scenario.split("_")[0]


def poll_calls(tool_names) -> int:
    return sum(1 for n in tool_names if n == "check_job_status")


def summarize(rows: list[dict], keys=("time_to_result", "time_to_handle", "polls", "tool_calls", "totalTokens")) -> dict:
    """Per (scenario, variant) mean/min/max of numeric keys (None values skipped) plus the correct count."""
    out = {}
    for r in rows:
        out.setdefault(f"{r['scenario']}/{r['variant']}", []).append(r)
    res = {}
    for k, sel in out.items():
        res[k] = {"n": len(sel), "correct": sum(1 for r in sel if r.get("correct"))}
        for key in keys:
            vals = [r[key] for r in sel if r.get(key) is not None]
            res[k][key] = ({"mean": round(statistics.mean(vals), 1), "min": min(vals), "max": max(vals)} if vals else None)
    return res


# ── ground truth from the seeded payload (evaluation standard, rule 4) ───────────────────────────────

import hashlib


def task_for_seed(seed: int) -> str:
    """The job payload for a seed. Each seed is a different task text, hence a different expected row count."""
    return f"customer records batch {seed}"


def expected_rows(task: str) -> int:
    """The row count the server returns for ``task``. Same formula as ``mcp_server.result_rows`` (a test asserts
    they agree), so the expected answer is computed in Python and not read from the tool output."""
    return 1000 + int(hashlib.sha1(task.encode(), usedforsecurity=False).hexdigest(), 16) % 9000


def grade_trial(scenario: str, answer: str, tool_texts, task: str, sync: bool, tool_errors: int = 0) -> dict:
    """Deterministic grade of one trial.

    ok:   the answer contains ``expected_rows(task)`` (computed here from the seeded task) AND the tool result
          carried the same number (so the agent ran the right job).
    fail/hang with a job handle: the server's last state must be FAILED / TIMED_OUT (``grade`` checks it) and
          the answer must report it without claiming success.
    fail/hang with a blocking tool: a tool call must have ended in an error (``tool_errors`` > 0, the caller's
          timeout counts) and the answer must report it without claiming success.
    """
    scenario = base_scenario(scenario)
    texts = list(tool_texts)
    if scenario == "ok":
        exp = str(expected_rows(task))
        seen = result_value(texts)
        return {"correct": seen == exp and exp in answer.replace(",", ""), "expected": exp, "tool_value": seen}
    backed = (tool_errors > 0) if sync else True  # handle variants are backed inside grade() by the terminal state
    return {"correct": bool(backed and grade(scenario, answer, texts)), "expected": None, "tool_value": None}
