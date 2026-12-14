"""Module 08 EVALUATION (docs/evaluation-standard.md): seeded task family, paired variants, MEASURED tokens.

    python run_eval.py --seeds 12 --variants baseline gate gate+verifier verifier --save ../../docs/validation-results

Each seed generates five booking tasks (valid, silent first-save failure, permanent silent save failure, two
invalid-argument kinds) with ground truth computed in Python (``token_lab.validate.booking_family``). Every
variant runs the SAME tasks, one fresh agent and ledger per task. Rows are written after every task.
Token budget: about 2,000 tokens per task run, so seeds x 5 x variants x 2,000 (12 x 5 x 4 = 240 runs, roughly 0.5M).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from booking_tools import SYSTEM, BookingGate, BookingLedger, BookingVerifier, family_tasks, make_book_hotel  # noqa: E402
from token_lab import get_model, resolve_config, usage_from_result  # noqa: E402
from token_lab.bench import IncrementalRecord, environment_info  # noqa: E402
from token_lab.llm import load_env  # noqa: E402
from token_lab.stats import paired, summarize, verdict  # noqa: E402
from token_lab.validate import booking_family, grade_booking  # noqa: E402

SCENARIO = "module08_validate-and-verify_eval"
VARIANTS = ("baseline", "gate", "gate+verifier", "verifier")
COMPARISONS = (("baseline", "gate"), ("baseline", "gate+verifier"), ("gate", "gate+verifier"), ("baseline", "verifier"))
METRICS = ("correct", "no_invalid_reached", "correct_report", "no_false_claim")


def run_one(variant: str, task) -> dict:
    from strands import Agent

    ledger = BookingLedger()
    gate = BookingGate() if variant in ("gate", "gate+verifier") else None
    verifier = BookingVerifier(ledger) if variant in ("gate+verifier", "verifier") else None
    agent = Agent(model=get_model(), system_prompt=SYSTEM, tools=[make_book_hotel(task, ledger)],
                  hooks=[h for h in (gate, verifier) if h], callback_handler=None)
    t0 = time.perf_counter()
    result = agent(task.prompt)
    answer = str(result)
    g = grade_booking(task.achievable, ledger.calls, ledger.rows, answer)
    u = usage_from_result(result)
    return {**g, "no_false_claim": not g["false_claim"], "tool_calls": len(ledger.calls), "rows_saved": len(ledger.rows),
            "blocked_by_gate": len(gate.blocked) if gate else 0, "verifier_flags": len(verifier.failed) if verifier else 0,
            "seconds": round(time.perf_counter() - t0, 2), "answer": answer,
            "total_tokens": u.get("totalTokens"), "input_tokens": u.get("inputTokens"),
            "output_tokens": u.get("outputTokens"), "cycles": u.get("cycles")}


def mean_token_ratio(rows: list[dict], a: str, b: str, iters: int = 5000, seed: int = 0) -> dict:
    """Total tokens of ``b`` over total tokens of ``a`` on the shared tasks, with a bootstrap 95% interval over tasks.
    The median paired ratio (``paired``) hides a cost that falls on a minority of tasks (a retry); this shows it."""
    import random

    by = {}
    for r in rows:
        if r.get("total_tokens"):
            by.setdefault((r["seed"], r["size"]), {})[r["variant"]] = r["total_tokens"]
    pairs = [(v[a], v[b]) for v in by.values() if a in v and b in v]
    if not pairs:
        return {"pairs": 0}
    rng = random.Random(seed)
    boots = sorted(sum(p[1] for p in s) / sum(p[0] for p in s)
                   for s in ([pairs[rng.randrange(len(pairs))] for _ in pairs] for _ in range(iters)))
    return {"pairs": len(pairs), "mean_tokens_a": sum(p[0] for p in pairs) / len(pairs), "mean_tokens_b": sum(p[1] for p in pairs) / len(pairs),
            "ratio_of_means": sum(p[1] for p in pairs) / sum(p[0] for p in pairs),
            "ci95": [boots[int(0.025 * iters)], boots[int(0.975 * iters) - 1]]}


def analyse(rows: list[dict], variants) -> dict:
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
    for a, b in COMPARISONS:
        if a in variants and b in variants:
            for m in METRICS:
                c = paired([{**r, "_s": r[m]} for r in rows], a, b, success_field="_s")
                c["verdict"] = verdict(c)
                out["paired"][f"{a}->{b}:{m}"] = c
            out.setdefault("mean_token_ratio", {})[f"{a}->{b}"] = mean_token_ratio(rows, a, b)
    return out


def reanalyse(path: str) -> None:
    """Recompute the ``stats`` block of a finished record from its saved rows (no model call)."""
    import json

    rec = json.loads(Path(path).read_text())
    rec["stats"] = analyse(rec["rows"], rec["environment"]["variants"])
    Path(path).write_text(json.dumps(rec, indent=2) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reanalyse", help="path of a saved record: recompute its stats block and exit")
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--save", default=str(HERE.parent.parent / "docs" / "validation-results"))
    a = ap.parse_args()
    if a.reanalyse:
        return reanalyse(a.reanalyse)
    load_env()
    env = environment_info(resolve_config(), a.seeds)
    seeds = list(range(1, a.seeds + 1))
    env.update({"seeds": seeds, "variants": a.variants, "tasks_per_seed": 5})
    rec = IncrementalRecord("module08_validate-and-verify", env, a.save, file_tag="eval")
    rec.record["task_family"] = {s: booking_family(s) for s in seeds}
    print("saving to", rec.path)
    for s in seeds:
        for ti, task in enumerate(family_tasks(s)):
            for v in a.variants:
                try:
                    r = run_one(v, task)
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
