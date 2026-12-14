"""Solution, module 06 exercise: is the saving larger than the run-to-run variation, and are the answers repeatable?

Two kinds of record:

* a determinism record (``module0*_determinism_*.json``: several repetitions of each seed at temperature > 0):
  per variant, the seeds right in EVERY repetition and the seeds with the same graded outcome in every
  repetition, each with a 95% Wilson interval over seeds (standard rule 9);
* an ordinary eval record (one run per trial): the summed token ratio of every variant against the first
  one, and the min to max range of tokens per variant.

    python solutions/06_spread_report.py docs/validation-results/module05_determinism_gpt-4o-mini_*.json
    python solutions/06_spread_report.py docs/validation-results/module06_second-model_gpt-4o_eval_*.json

The min/max helpers (``spread``, ``cheaper_beyond_spread``) are kept: "A is cheaper than B in every run" is
only a statement about the runs you made. A claim needs the paired interval from ``token_lab.stats``.
"""

import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from token_lab.consistency import consistency_summary  # noqa: E402


def spread(rows: list[dict]) -> dict:
    out = {}
    for v in dict.fromkeys(r["variant"] for r in rows):
        t = [r["totalTokens"] for r in rows if r["variant"] == v]
        out[v] = {"n": len(t), "mean": statistics.mean(t), "stdev": statistics.pstdev(t), "min": min(t), "max": max(t)}
    return out


def cheaper_beyond_spread(sp: dict, a: str, b: str) -> bool:
    """True when variant ``a`` is cheaper than ``b`` in EVERY run (ranges do not overlap)."""
    return sp[a]["max"] < sp[b]["min"]


def ratio(sp: dict, a: str, b: str) -> float:
    return sp[b]["mean"] / sp[a]["mean"]


def sum_ratio(rows: list[dict], a: str, b: str) -> float:
    """sum(tokens of b) / sum(tokens of a) over the trials both variants ran (the primary token metric)."""
    ta = {(r["seed"], r["size"], r.get("rep")): r["totalTokens"] for r in rows if r["variant"] == a}
    tb = {(r["seed"], r["size"], r.get("rep")): r["totalTokens"] for r in rows if r["variant"] == b}
    shared = ta.keys() & tb.keys()
    return sum(tb[k] for k in shared) / sum(ta[k] for k in shared)


def consistency_report(rows: list[dict], min_reps: int = 5) -> dict:
    """Per variant: seeds with the same graded outcome in every repetition, and seeds right in every repetition."""
    variants = list(dict.fromkeys(r["variant"] for r in rows))
    return consistency_summary(rows, variants, min_reps=min_reps)["per_variant"]


def _pct(ci):
    return f"{ci[0] * 100:.0f}% to {ci[1] * 100:.0f}%"


if __name__ == "__main__":
    rec = json.load(open(sys.argv[1]))
    rows = rec["rows"]
    if "determinism" in rec or "determinism" in Path(sys.argv[1]).name:
        for v, x in consistency_report(rows).items():
            c, a = x["consistent"], x["all_correct"]
            print(f"{v:<10} seeds {x['seeds']}  same outcome in every rep {c['k']}/{c['n']} ({_pct(c['ci95'])})  "
                  f"right in every rep {a['k']}/{a['n']} ({_pct(a['ci95'])})  wrong in every rep {x['all_wrong']['k']}")
    else:
        sp = spread(rows)
        names = list(sp)
        for v, x in sp.items():
            print(f"{v:<9} n={x['n']} mean {x['mean']:,.0f} stdev {x['stdev']:.1f} range {x['min']:,}-{x['max']:,}")
        for b in names[1:]:
            print(f"sum token ratio {b}/{names[0]}: {sum_ratio(rows, names[0], b):.3f}")
