"""Module 01 DETERMINISM (docs/evaluation-standard.md rule 9): same input, several repetitions, temperature > 0.

    LLM_TEMPERATURE=0.7 python run_determinism.py --seeds 10 --reps 5 --size 200 --variants naive,pointer,selective

Per variant it reports the share of seeds whose graded outcome is identical in every repetition (Wilson
interval over seeds), the share right in every repetition, and how many distinct ERROR totals the answers
reported. Run from inside this folder. Token budget: about 1.5 to 2 million (naive is ~90% of it).
Use ``--naive-size 100`` to shrink the naive variant (then naive is NOT paired with the others on size).
"""

from __future__ import annotations

import argparse
import os
import pathlib

os.environ.setdefault("OTEL_SDK_DISABLED", "true")
from dotenv import load_dotenv

load_dotenv()

from token_lab import resolve_config
from token_lab.bench import IncrementalRecord, environment_info
from token_lab.consistency import consistency_summary
from token_lab.m01_helpers import reported_total

RESULTS = pathlib.Path(__file__).resolve().parents[2] / "docs" / "validation-results"


def summarize_determinism(rows, variants):
    return consistency_summary(rows, variants, min_reps=5, cell_fields=("seed", "size"),
                               value_of=lambda r: reported_total(r.get("answer") or ""))


def recompute(path):
    """Re-derive ``reported_total`` and the consistency summary from the raw answers (no model calls)."""
    import json
    from token_lab.bench import round_floats

    p = pathlib.Path(path)
    rec = json.loads(p.read_text())
    for r in rec["rows"]:
        r["reported_total"] = reported_total(r["answer"])
    rec["determinism"] = summarize_determinism(rec["rows"], rec["environment"]["variants"])
    p.write_text(json.dumps(round_floats(rec), indent=2) + "\n")
    print("recomputed", p.name)


def main():
    import variants as V

    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--size", type=int, default=200)
    ap.add_argument("--naive-size", type=int, default=None)
    ap.add_argument("--variants", default="naive,pointer,selective")
    ap.add_argument("--token-budget", type=int, default=None)
    ap.add_argument("--recompute", default=None, help="record to re-summarize from its raw rows (no model calls)")
    ap.add_argument("--save", default=str(RESULTS))
    a = ap.parse_args()
    if a.recompute:
        return recompute(a.recompute)
    cfg = resolve_config()
    if cfg["temperature"] <= 0:
        raise SystemExit("determinism needs temperature > 0: set LLM_TEMPERATURE=0.7")
    names, seeds = a.variants.split(","), list(range(1, a.seeds + 1))
    env = environment_info(cfg, len(seeds) * a.reps)
    env.update({"seeds": seeds, "reps": a.reps, "size": a.size, "naive_size": a.naive_size or a.size,
                "variants": names, "app": V.APP, "grader": "token_lab.m01_helpers.grade_answer",
                "value_extractor": "token_lab.m01_helpers.reported_total (heuristic, not used for grading)",
                "design": "same (seed, size) repeated; unit of independence = seed"})
    rec = IncrementalRecord("module01_determinism", env, a.save)
    print("saving to", rec.path)
    spent = 0
    for seed in seeds:
        for rep in range(1, a.reps + 1):
            for name in names:
                if a.token_budget and spent >= a.token_budget:
                    print("token budget reached; record stays incomplete")
                    return
                size = a.naive_size if (name == "naive" and a.naive_size) else a.size
                row = V.run_variant(name, seed=seed, size=size)
                row["rep"] = rep
                row["reported_total"] = reported_total(row["answer"])
                spent += row["totalTokens"]
                rec.add(row)
                print(f"seed={seed:<3}rep={rep} {name:<10}{row['totalTokens']:>8,} tok correct={row['correct']!s:<5} "
                      f"total={row['reported_total']} truth={row['truth']['total_errors']} cum={spent:,}", flush=True)
    rec.record["determinism"] = summarize_determinism(rec.record["rows"], names)
    rec.finish()
    print("saved", rec.path)


if __name__ == "__main__":
    main()
