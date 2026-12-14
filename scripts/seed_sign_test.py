"""Seed-level sign test for the README correctness rows (evaluation standard, rule 8).

    python scripts/seed_sign_test.py

Primary (the one docs/evaluation-standard.md rule 8 uses): per seed (or per question or request when that is the
cluster) take the NET number of right trials, right trials of b minus right trials of a. b is better when the net is
above 0, a is better when it is below 0, and it is a tie when it is 0. Ties are dropped and the exact two-sided sign
test (the same binomial as McNemar) runs on the rest. The net keeps within-seed differences (naive right 2/3 and lean
right 3/3 on a seed is a real gain). Also printed, labelled "majority (informational)": the same test where each variant
is "right" on a seed only when right in more than half of its trials there. It discards within-seed differences and is
not the rule.
Reads saved records only, makes no model calls.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from token_lab.stats import mcnemar_exact  # noqa: E402

R = ROOT / "docs" / "validation-results"


def per_cluster(rows, variant, field):
    g = defaultdict(list)
    for r in rows:
        if r["variant"] == variant:
            g[r[field]].append(bool(r["correct"]))
    return g


def _count(da, db):
    keys = da.keys() & db.keys()
    b_better = sum(db[k] > da[k] for k in keys)
    a_better = sum(da[k] > db[k] for k in keys)
    return {"clusters": len(keys), "b_better": b_better, "a_better": a_better, "tie": len(keys) - b_better - a_better,
            "p": mcnemar_exact(a_better, b_better)}


def net_test(ga, gb):
    """Primary: per cluster, net right trials (b minus a), via counts of right trials."""
    return _count({k: sum(v) for k, v in ga.items()}, {k: sum(v) for k, v in gb.items()})


def majority_test(ga, gb):
    """Informational only: per cluster, right when right in more than half of the trials."""
    return _count({k: sum(v) * 2 > len(v) for k, v in ga.items()}, {k: sum(v) * 2 > len(v) for k, v in gb.items()})


def sign(rows, a, b, field="seed"):
    ga, gb = per_cluster(rows, a, field), per_cluster(rows, b, field)
    res = net_test(ga, gb)
    res["majority"] = majority_test(ga, gb)
    return res


def load(name):
    return json.load(open(R / name))


def main():
    out = {}
    d = load("module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json")
    for v in ("pointer", "selective"):
        out[f"01 {v}"] = sign(d["rows"], "naive", v)
    d = load("module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json")
    for v in ("hook3", "hook5"):
        out[f"02 {v}"] = sign([r for r in d["rows"] if r["set"] == "held_out"], "all", v, "question")
    for nm, f in (("05", "module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json"),
                  ("06 mini 0.7", "module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json"),
                  ("06 gpt-4o", "module06_second-model_gpt-4o_eval_20261214T004212Z.json")):
        d = load(f)
        for v in ("lean", "cheapest"):
            out[f"{nm} {v}"] = sign(d["rows"], "naive", v)
    d = load("module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json")
    for a, b in (("baseline", "gate"), ("baseline", "verifier"), ("baseline", "gate+verifier"), ("baseline", "baseline_with_rules"),
                 ("baseline_with_rules", "gate+verifier"), ("gate+verifier", "rules+gate+verifier")):
        out[f"08 {a}->{b}"] = sign(d["rows"], a, b)
    d = load("module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json")
    acc = [{"variant": nm, "id": x["id"], "correct": x.get("pred") == x["label"]}
           for nm, rs in d["router_rows_heldout"].items() for x in rs if x.get("pred")]
    out["07 always_large->length_rule"] = sign(acc, "always_large", "length_rule", "id")
    m09 = sorted(R.glob("module09_graph-instead-of-guessing_gpt-4o-mini_eval_*.json"))
    if m09:                                   # module 09: 12 seeds x 6 questions, the seed is the cluster
        d = json.load(open(m09[-1]))
        for a, b in (("vector", "graph"), ("vector_k20", "graph"), ("vector", "vector_k20"), ("graph", "graph_cypher"), ("vector", "graph_cypher")):
            out[f"09 {a}->{b}"] = sign(d["rows"], a, b)
    for k, v in out.items():
        print(f"{k:34s} clusters={v['clusters']:3d} b_better={v['b_better']:3d} a_better={v['a_better']:3d} tie={v['tie']:3d} p={v['p']:.4g}   majority (informational): {v['majority']['b_better']}/{v['majority']['a_better']}/{v['majority']['tie']}, p={v['majority']['p']:.4g}")


if __name__ == "__main__":
    main()
