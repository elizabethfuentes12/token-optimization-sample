"""Module 08 EVALUATION (docs/evaluation-standard.md): seeded task family, paired variants, MEASURED tokens.

    python run_eval.py --seeds 15 --save ../../docs/validation-results

Each seed generates five booking tasks (valid, silent first-save failure, permanent silent save failure, two
invalid-argument kinds) with ground truth computed in Python (``token_lab.validate.booking_family``). Every
variant runs the SAME tasks, one fresh agent and ledger per task. Rows are written after every task.
Variants: baseline, baseline_with_rules (same rules in the system prompt, no gate), gate, gate+verifier, verifier, rules+gate+verifier.
Token budget: about 700 tokens per task run (about 1,100 when a retry happens): 15 seeds x 5 tasks x 6 variants = 450 runs, roughly 0.35M.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from booking_tools import SYSTEM, BookingGate, BookingLedger, BookingVerifier, family_tasks, make_book_hotel  # noqa: E402
from token_lab import get_model, resolve_config, usage_from_result  # noqa: E402
from token_lab.bench import IncrementalRecord, environment_info, round_floats  # noqa: E402
from token_lab.llm import load_env  # noqa: E402
from token_lab.stats import paired, success_summary, summarize, verdict  # noqa: E402
from token_lab.validate import booking_family, grade_booking, rules_prompt  # noqa: E402

SCENARIO = "module08_validate-and-verify_eval"
# name -> (rules in the system prompt, gate hook, verifier hook)
SPEC = {
    "baseline": (False, False, False),
    "baseline_with_rules": (True, False, False),   # same rules as the gate, told to the model, nothing enforced
    "gate": (False, True, False),
    "gate+verifier": (False, True, True),
    "verifier": (False, False, True),
    "rules+gate+verifier": (True, True, True),
}
VARIANTS = tuple(SPEC)
COMPARISONS = (
    ("baseline", "baseline_with_rules"), ("baseline", "gate"), ("baseline", "gate+verifier"), ("baseline", "verifier"),
    ("baseline_with_rules", "gate"), ("baseline_with_rules", "gate+verifier"), ("baseline_with_rules", "verifier"),
    ("baseline_with_rules", "rules+gate+verifier"), ("gate", "gate+verifier"), ("verifier", "gate+verifier"),
    ("gate+verifier", "rules+gate+verifier"),
)
# invalid_reached == 0 for the gate is a MECHANISM GUARANTEE (the gate and the grader call the same validate_booking), so it
# is reported but is not a result. The measured parts are the final report and false success claims.
METRICS = ("correct", "correct_report", "no_false_claim", "no_invalid_reached")


def run_one(variant: str, task, today: date) -> dict:
    from strands import Agent

    rules, use_gate, use_verifier = SPEC[variant]
    ledger = BookingLedger()
    gate = BookingGate() if use_gate else None
    verifier = BookingVerifier(ledger) if use_verifier else None
    system = SYSTEM + (" " + rules_prompt(today) if rules else "")
    agent = Agent(model=get_model(), system_prompt=system, tools=[make_book_hotel(task, ledger)],
                  hooks=[h for h in (gate, verifier) if h], callback_handler=None)
    t0 = time.perf_counter()
    result = agent(task.prompt)
    answer = str(result)
    g = grade_booking(task.achievable, ledger.calls, ledger.rows, answer, today=today)
    u = usage_from_result(result)
    return {**g, "no_false_claim": not g["false_claim"], "tool_calls": len(ledger.calls), "rows_saved": len(ledger.rows),
            "blocked_by_gate": len(gate.blocked) if gate else 0, "verifier_flags": len(verifier.failed) if verifier else 0,
            "seconds": round(time.perf_counter() - t0, 2), "answer": answer,
            "total_tokens": u.get("totalTokens"), "input_tokens": u.get("inputTokens"),
            "output_tokens": u.get("outputTokens"), "cycles": u.get("cycles")}


def analyse(rows: list[dict], variants) -> dict:
    """Per-variant summaries and paired comparisons. Cluster = seed (a seed's five tasks share one resample); the primary
    token metric is the ratio of summed tokens with a cluster-bootstrap interval (``token_lab.stats.paired``)."""
    out = {"per_variant": {}, "paired": {}}
    for m in METRICS:
        out["per_variant"][m] = summarize([{**r, "_s": r[m]} for r in rows], success_field="_s")
    out["by_kind"] = {}
    for kind in sorted({r["kind"] for r in rows}):
        sub = [r for r in rows if r["kind"] == kind]
        out["by_kind"][kind] = {v: f"{sum(r['correct'] for r in sub if r['variant'] == v)}/{sum(1 for r in sub if r['variant'] == v)}" for v in variants}
    out["no_status_line"] = {v: sum(1 for r in rows if r["variant"] == v and r["claim"] is None) for v in variants}
    out["invalid_reached_calls"] = {v: sum(r["invalid_reached"] for r in rows if r["variant"] == v) for v in variants}
    out["false_claims"] = {v: sum(1 for r in rows if r["variant"] == v and r["false_claim"]) for v in variants}
    out["false_claims_by_kind"] = {
        kind: {v: sum(1 for r in rows if r["variant"] == v and r["kind"] == kind and r["false_claim"]) for v in variants}
        for kind in sorted({r["kind"] for r in rows})}
    # achievable tasks (valid, or valid with a first save lost) that really ended in the ledger: does a variant block good bookings?
    ach = [r for r in rows if r["achievable"]]
    out["achievable_saved"] = {v: success_summary(r["saved"] for r in ach if r["variant"] == v) for v in variants}
    out["tool_calls_total"] = {v: sum(r.get("tool_calls", 0) for r in rows if r["variant"] == v) for v in variants}
    for a, b in COMPARISONS:
        if a in variants and b in variants:
            for m in METRICS:
                c = paired([{**r, "_s": r[m]} for r in rows], a, b, success_field="_s", cluster_field="seed")
                c["verdict"] = verdict(c)
                out["paired"][f"{a}->{b}:{m}"] = c
    return out


def reanalyse(path: str) -> None:
    """Recompute the ``stats`` block of a finished record from its saved rows (no model call)."""
    import json

    rec = json.loads(Path(path).read_text())
    rec["stats"] = analyse(rec["rows"], rec["environment"]["variants"])
    Path(path).write_text(json.dumps(round_floats(rec), indent=2) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reanalyse", help="path of a saved record: recompute its stats block and exit")
    ap.add_argument("--seeds", type=int, default=15)
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--save", default=str(HERE.parent.parent / "docs" / "validation-results"))
    a = ap.parse_args()
    if a.reanalyse:
        return reanalyse(a.reanalyse)
    load_env()
    env = environment_info(resolve_config(), a.seeds)
    seeds = list(range(1, a.seeds + 1))
    today = date.today()
    env.update({"seeds": seeds, "variants": a.variants, "tasks_per_seed": 5, "today": today.isoformat()})
    rec = IncrementalRecord("module08_validate-and-verify", env, a.save, file_tag="eval")
    rec.record["task_family"] = {s: booking_family(s, today) for s in seeds}
    print("saving to", rec.path)
    for s in seeds:
        for ti, task in enumerate(family_tasks(s)):
            for v in a.variants:
                try:
                    r = run_one(v, task, today)
                except Exception as exc:  # recorded, never hidden
                    r = {"error": f"{type(exc).__name__}: {exc}"[:300], "correct": False, "no_invalid_reached": False,
                         "correct_report": False, "no_false_claim": False, "invalid_reached": 0, "false_claim": False, "claim": None}
                r.setdefault("totalTokens", r.get("total_tokens") or 0)  # bench.summarize reads this name
                r.update({"variant": v, "seed": s, "size": ti, "rep": 0, "task_id": task.task_id, "kind": task.note,
                          "achievable": task.achievable})
                rec.add(r)
                print(s, task.task_id, v, "correct" if r["correct"] else "WRONG", r.get("total_tokens"), r.get("error", ""), flush=True)
    rows = rec.record["rows"]
    rec.record["stats"] = analyse(rows, a.variants)
    rec.finish()
    print("saved", rec.path)


if __name__ == "__main__":
    main()
