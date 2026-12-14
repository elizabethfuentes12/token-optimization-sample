"""Solution, module 06 exercise: is the saving larger than the run-to-run spread?

Reads a record written by modules/05-observability-and-cost/run_cost_report.py --save or
modules/06-open-model-lab/benchmark.py and says, per pair of variants, whether the ranges overlap.
A claim "A is cheaper than B" counts only when max(A) < min(B) across the runs.

    python solutions/06_spread_report.py docs/validation-results/module06_second-model-spread_gpt-4o-mini_*.json
"""

import json
import statistics
import sys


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


if __name__ == "__main__":
    rows = json.load(open(sys.argv[1]))["rows"]
    sp = spread(rows)
    for v, x in sp.items():
        print(f"{v:<9} n={x['n']} mean {x['mean']:,.0f} stdev {x['stdev']:.1f} range {x['min']:,}-{x['max']:,}")
    names = list(sp)
    for a in names:
        for b in names:
            if a != b and cheaper_beyond_spread(sp, a, b):
                print(f"{a} is cheaper than {b} in every run ({ratio(sp, a, b):.1f}x on the means)")
