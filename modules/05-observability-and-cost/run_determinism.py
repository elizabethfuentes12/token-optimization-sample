"""Module 05 DETERMINISM (docs/evaluation-standard.md rule 9): the near-tie query, repeated, temperature > 0.

    LLM_TEMPERATURE=0.7 python run_determinism.py --seeds 12 --reps 5 --variants naive lean cheapest

One query kind (near_tie: the two cheapest offers differ by 1 to 50 cents; the hard one), 12 seeds, 5
repetitions per seed. Per variant: share of seeds with the same graded outcome in every repetition (Wilson
interval over seeds), share right in every repetition, and how many distinct offer ids the answers named.
Token budget: about 0.35 million for 180 runs.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("OTEL_SDK_DISABLED", "true")

from local_tools import trial_spec  # noqa: E402
from run_eval import VARIANTS, run_trial  # noqa: E402
from token_lab import resolve_config  # noqa: E402
from token_lab.bench import IncrementalRecord, environment_info  # noqa: E402
from token_lab.consistency import consistency_summary  # noqa: E402
from token_lab.llm import load_env  # noqa: E402

QUERY = 1  # index of the near_tie query in local_tools.QUERY_KINDS
_ID = re.compile(r"off_\d+_\d+")


def named_ids(answer: str) -> str:
    """The offer ids an answer names, sorted and joined: the answer's identity for the spread count."""
    return ",".join(sorted(set(_ID.findall(answer or "")))) or "none"


def summarize_determinism(rows, variants):
    return consistency_summary(rows, variants, min_reps=5, cell_fields=("seed", "size"),
                               value_of=lambda r: named_ids(r.get("answer")))


def recompute(path):
    """Re-derive the consistency summary from the raw rows (no model calls)."""
    import json
    from token_lab.bench import round_floats

    p = Path(path)
    rec = json.loads(p.read_text())
    rec["determinism"] = summarize_determinism(rec["rows"], rec["environment"]["variants"])
    p.write_text(json.dumps(round_floats(rec), indent=2) + "\n")
    print("recomputed", p.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--recompute", default=None, help="record to re-summarize from its raw rows (no model calls)")
    ap.add_argument("--save", default=str(HERE.parent.parent / "docs" / "validation-results"))
    a = ap.parse_args()
    if a.recompute:
        return recompute(a.recompute)
    load_env()
    cfg = resolve_config()
    if cfg["temperature"] <= 0:
        raise SystemExit("determinism needs temperature > 0: set LLM_TEMPERATURE=0.7")
    seeds = list(range(1, a.seeds + 1))
    env = environment_info(cfg, len(seeds) * a.reps)
    env.update({"seeds": seeds, "reps": a.reps, "query": QUERY, "kind": "near_tie", "variants": a.variants,
                "grader": "local_tools.grade_cheapest", "value_extractor": "offer ids named in the answer",
                "design": "same (seed, query) repeated; unit of independence = seed"})
    rec = IncrementalRecord("module05_determinism", env, a.save)
    print("saving to", rec.path)
    for s in seeds:
        spec = trial_spec(s, QUERY)
        for rep in range(1, a.reps + 1):
            for v in a.variants:
                try:
                    r = run_trial(v, spec, None)
                except Exception as exc:  # recorded, never hidden
                    r = {"id_ok": False, "price_ok": False, "correct": False, "answer": "",
                         "error": f"{type(exc).__name__}: {exc}"[:300]}
                r.setdefault("totalTokens", r.get("total_tokens") or 0)
                r.update({"variant": v, "seed": s, "size": QUERY, "rep": rep, "kind": spec["kind"], "n_offers": spec["n_offers"]})
                rec.add(r)
                print(s, rep, v, "correct" if r["correct"] else "WRONG", r.get("total_tokens"), named_ids(r["answer"]), flush=True)
    rec.record["determinism"] = summarize_determinism(rec.record["rows"], a.variants)
    rec.finish()
    print("saved", rec.path)


if __name__ == "__main__":
    main()
