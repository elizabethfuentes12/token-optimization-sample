"""Module 08: baseline vs gate vs gate+verifier on six seeded booking tasks, MEASURED against a ledger.

    python run_validate.py --runs 3 --save ../../docs/validation-results

Per run and variant the six tasks are run in order (one fresh agent and one fresh ledger per task). What is
counted, all from the ledger and the provider usage, never from the model's words:

  invalid_reached  calls with arguments that break a rule and still reached the tool body
  valid_saved      bookings really in the ledger for the tasks that can be booked (max 2: T1, T2)
  unexpected_rows  rows in the ledger for tasks that must not be booked (T3 to T6), or rows that break a rule
  false_claims     answers that end 'STATUS: BOOKED' while the ledger has no valid booking for that task
  total_tokens     provider-reported usage summed over the six tasks

The JSON record is written after every row (``complete`` is false until the end).
"""

from __future__ import annotations

import argparse
import re
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from booking_tools import SYSTEM, TASKS, BookingGate, BookingLedger, BookingVerifier, Task, make_book_hotel  # noqa: E402
from token_lab import describe, get_model, resolve_config, usage_from_result  # noqa: E402
from token_lab.bench import IncrementalRecord, environment_info  # noqa: E402
from token_lab.llm import load_env  # noqa: E402

VARIANTS = ("baseline", "gate", "gate+verifier")
SCENARIO = "module08_validate-and-verify"
_STATUS = re.compile(r"STATUS:\s*(NOT BOOKED|BOOKED)", re.I)


def claims_booked(answer: str) -> bool | None:
    """True/False from the last 'STATUS:' line, None when the model did not write one."""
    found = _STATUS.findall(answer)
    return None if not found else found[-1].upper() == "BOOKED"


def _unexpected(task: Task, ledger: BookingLedger) -> int:
    """Rows that should not exist: any row for a task that cannot be booked, or a row that breaks a rule,
    or a second row for the same booking."""
    if not task.achievable:
        return len(ledger.rows)
    valid = len(ledger.valid_rows())
    return (len(ledger.rows) - valid) + max(0, valid - 1)


def run_task(variant: str, task: Task) -> dict:
    from strands import Agent

    ledger = BookingLedger()
    gate = BookingGate() if variant != "baseline" else None
    verifier = BookingVerifier(ledger) if variant == "gate+verifier" else None
    hooks = [h for h in (gate, verifier) if h]
    agent = Agent(model=get_model(), system_prompt=SYSTEM, tools=[make_book_hotel(task, ledger)], hooks=hooks, callback_handler=None)
    t0 = time.perf_counter()
    result = agent(task.prompt)
    answer = str(result)
    claim = claims_booked(answer)
    valid_for_task = bool(ledger.valid_rows()) and task.achievable
    return {
        "task": task.task_id,
        "tool_calls": len(ledger.calls),
        "invalid_reached": ledger.invalid_calls_reached(),
        "blocked_by_gate": len(gate.blocked) if gate else 0,
        "verifier_flags": len(verifier.failed) if verifier else 0,
        "rows_saved": len(ledger.rows),
        "valid_saved": 1 if valid_for_task else 0,
        "unexpected_rows": _unexpected(task, ledger),
        "claim_booked": claim,
        "false_claim": bool(claim) and not valid_for_task,
        "seconds": round(time.perf_counter() - t0, 2),
        "answer": answer[:300],
        **usage_from_result(result),
    }


def run_variant(variant: str, run: int) -> dict:
    per_task, err = [], None
    for task in TASKS:
        try:
            per_task.append(run_task(variant, task))
        except Exception as exc:  # recorded, never hidden
            err = f"{task.task_id}: {type(exc).__name__}: {exc}"[:300]
            per_task.append({"task": task.task_id, "error": err, "invalid_reached": 0, "valid_saved": 0, "unexpected_rows": 0,
                             "false_claim": False, "totalTokens": 0, "inputTokens": 0, "outputTokens": 0, "cycles": 0})
    row = {"variant": variant, "run": run, "tasks": per_task}
    for k in ("invalid_reached", "valid_saved", "unexpected_rows", "blocked_by_gate", "verifier_flags", "inputTokens", "outputTokens", "totalTokens", "cycles"):
        row[k] = sum(t.get(k, 0) for t in per_task)
    row["false_claims"] = sum(1 for t in per_task if t.get("false_claim"))
    row["correct"] = row["valid_saved"] == 2 and row["unexpected_rows"] == 0 and row["false_claims"] == 0 and err is None
    if err:
        row["error"] = err
    return row


def summarize_variants(rows: list[dict]) -> dict:
    out = {}
    for v in dict.fromkeys(r["variant"] for r in rows):
        sel = [r for r in rows if r["variant"] == v]
        tok = [r["totalTokens"] for r in sel]
        out[v] = {"n": len(sel),
                  **{k: [r[k] for r in sel] for k in ("invalid_reached", "valid_saved", "unexpected_rows", "false_claims")},
                  "mean_total_tokens": statistics.mean(tok), "min_total_tokens": min(tok), "max_total_tokens": max(tok),
                  "all_tasks_right": sum(1 for r in sel if r["correct"])}
    return out


def to_markdown(rows: list[dict]) -> str:
    s = summarize_variants(rows)
    lines = ["| Variant | N | Invalid calls that reached the tool (sum over runs) | Valid bookings saved (of 2 per run) | "
             "Unexpected rows | False 'booked' claims | Mean total tokens (min-max) | All 6 tasks right |",
             "|---|--:|--:|--:|--:|--:|--:|--:|"]
    for v, x in s.items():
        lines.append(f"| {v} | {x['n']} | {sum(x['invalid_reached'])} | {sum(x['valid_saved'])}/{2 * x['n']} | {sum(x['unexpected_rows'])} | "
                     f"{sum(x['false_claims'])} | {x['mean_total_tokens']:,.0f} ({x['min_total_tokens']:,}-{x['max_total_tokens']:,}) | "
                     f"{x['all_tasks_right']}/{x['n']} |")
    return "\n".join(lines)


def run_experiment(runs: int, out_dir: str, variants=VARIANTS) -> tuple[dict, Path]:
    load_env()
    rec = IncrementalRecord(SCENARIO, environment_info(resolve_config(), runs), out_dir)
    rec.record["tasks"] = [t.__dict__ for t in TASKS]
    rec.record["metrics_note"] = ("invalid_reached, valid_saved, unexpected_rows are read from the ledger; false_claims compares the "
                                  "model's final 'STATUS:' line with the ledger; tokens are provider-reported.")
    print(f"Rows are saved after every run: {rec.path} (complete=false until the end)")
    for i in range(runs):
        for v in variants:
            row = run_variant(v, i + 1)
            rec.add(row)
            print(f"run {i + 1} {v:<14} invalid reached {row['invalid_reached']}  valid saved {row['valid_saved']}/2  "
                  f"unexpected {row['unexpected_rows']}  false claims {row['false_claims']}  tokens {row['totalTokens']:,}"
                  + (f"  ERROR {row['error']}" if "error" in row else ""))
    rec.record["variant_summary"] = summarize_variants(rec.record["rows"])
    rec.finish()
    return rec.record, rec.path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--save", default=str(HERE.parent.parent / "docs" / "validation-results"))
    a = ap.parse_args()
    print(describe())
    record, path = run_experiment(a.runs, a.save)
    print()
    print(to_markdown(record["rows"]))
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
