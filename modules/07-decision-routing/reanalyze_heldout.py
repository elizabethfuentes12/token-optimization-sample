"""Module 07 re-analysis of the held-out run under the updated evaluation standard.

    python reanalyze_heldout.py --source ../../docs/validation-results/module07_routing_gpt-4o-mini_eval_20261214T004022Z.json

What it does (and why it does not re-run everything):
* Re-grades the 72 saved answers with the fixed grader (heldout.grade v2: "overall" and "fewest_stops" must COMMIT to the
  right offer id). Only H32/small changed outcome, so the branch is not re-run for grading.
* Re-runs ONLY H06 (small and large model, 2 agent runs) and its LLM routing call, because the request text was changed
  after the first run (it never asked for an offer id the grader required). The record reports results with and without
  that change: "as_run" (original text, as graded), "h06_excluded" (35 requests) and "h06_fixed" (primary).
* Computes ALL pairwise comparisons (routers on agreement with labels; policies on correctness and tokens) with the
  standard's statistics, each request being its own cluster, plus the capability view: where the small model failed and
  the large one succeeded, which is the routing ground truth a label cannot give.

Budget: 2 agent runs + 1 routing call (about 2,000 tokens); everything else is recomputed from saved rows.
"""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "05-observability-and-cost"))

import heldout  # noqa: E402
from heldout import H06_ORIGINAL_TEXT, grade, heldout as heldout_items  # noqa: E402
from run_heldout import AlwaysLarge, LengthRule, route_all, router_stats, run_tier  # noqa: E402
from routers import LLMRouter, RuleRouter  # noqa: E402
from token_lab import resolve_config  # noqa: E402
from token_lab.bench import environment_info, round_floats, write_record  # noqa: E402
from token_lab.llm import load_env  # noqa: E402
from token_lab.stats import describe_tokens, paired, success_summary, verdict, wilson  # noqa: E402

ROUTERS = ("rule", "llm", "always_large", "length_rule")


def policy_rows(checkable, by, decisions, scenario):
    """One row per (policy, request). ``by[(id, tier)]`` is the graded run of that tier; the capability oracle sends a
    request to small when the small model got it right and to large otherwise (it needs the answers, so it is a bound)."""
    def cap(it):
        return "small" if by[(it["id"], "small")]["correct"] else "large"
    policies = {"always_small": lambda it: "small", "always_large": lambda it: "large", "oracle_label": lambda it: it["label"],
                "oracle_capability": cap}
    for nm in ("rule", "llm", "length_rule"):
        policies[f"routed_{nm}"] = (lambda n: lambda it: decisions[n][it["id"]]["pred"] or "large")(nm)
    rows = []
    for pname, pick in policies.items():
        for idx, it in enumerate(checkable):
            tier = pick(it)
            src = by[(it["id"], tier)]
            rows.append({"variant": pname, "seed": idx, "size": 0, "rep": 0, "id": it["id"], "tier": tier, "correct": src["correct"],
                         "total_tokens": src.get("total_tokens")})
    return policies, rows


def all_pairs(rows, names):
    out = {}
    for a, b in itertools.combinations(names, 2):
        c = paired(rows, a, b, cluster_field="seed")
        c["verdict"] = verdict(c)
        out[f"{a}->{b}"] = c
    return out


def policy_block(checkable, by, decisions, scenario):
    pols, prow = policy_rows(checkable, by, decisions, scenario)
    summ = {}
    for p in pols:
        pr = [r for r in prow if r["variant"] == p]
        summ[p] = {"success": success_summary(r["correct"] for r in pr), "answer_tokens": describe_tokens(r["total_tokens"] for r in pr if r["total_tokens"]),
                   "tokens_sum": sum(r["total_tokens"] or 0 for r in pr), "sent_to_large": sum(r["tier"] == "large" for r in pr)}
    return {"n_requests": len(checkable), "summary": summ, "paired": all_pairs(prow, list(pols)), "rows": prow}


def capability_view(checkable, by, decisions):
    """Routing ground truth from behaviour: did the small model fail where the large one succeeded?"""
    cells = {"both": 0, "only_small": 0, "only_large": 0, "neither": 0}
    ids = {"only_large": [], "only_small": [], "neither": []}
    for it in checkable:
        s, l = by[(it["id"], "small")]["correct"], by[(it["id"], "large")]["correct"]
        k = "both" if s and l else "only_small" if s else "only_large" if l else "neither"
        cells[k] += 1
        if k in ids:
            ids[k].append(it["id"])
    by_label = {}
    for lab in ("small", "large"):
        sub = [it for it in checkable if it["label"] == lab]
        by_label[lab] = {"n": len(sub),
                         "small_model_correct": success_summary(by[(it["id"], "small")]["correct"] for it in sub),
                         "large_model_correct": success_summary(by[(it["id"], "large")]["correct"] for it in sub)}
    needs_large = [it for it in checkable if not by[(it["id"], "small")]["correct"] and by[(it["id"], "large")]["correct"]]
    small_ok = [it for it in checkable if by[(it["id"], "small")]["correct"]]
    routers = {}
    for nm in ROUTERS:
        d = decisions[nm]
        prot = sum(d[it["id"]]["pred"] != "small" for it in needs_large)
        unneeded = sum(d[it["id"]]["pred"] != "small" for it in small_ok)
        routers[nm] = {"protected": {"k": prot, "n": len(needs_large), "ci95": list(wilson(prot, len(needs_large)))},
                       "sent_to_large_although_small_sufficed": {"k": unneeded, "n": len(small_ok), "ci95": list(wilson(unneeded, len(small_ok)))}}
    return {"small_vs_large_table": cells, "request_ids": ids, "by_label": by_label,
            "needs_large_ids": [it["id"] for it in needs_large],
            "routers_vs_capability": routers,
            "note": "capability is one temperature-0 pass per tier; 'needs large' means small wrong and large right on that pass"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--save", default=str(HERE.parent.parent / "docs" / "validation-results"))
    ap.add_argument("--small", default=None, help="default: the source record's small model")
    ap.add_argument("--large", default=None, help="default: the source record's large model")
    a = ap.parse_args()
    load_env()
    src = json.load(open(a.source))
    a.small = a.small or src["environment"]["small_model"]
    a.large = a.large or src["environment"]["large_model"]
    items = heldout_items()
    H = {x["id"]: x for x in items}
    checkable = [it for it in items if it["checkable"]]

    # 1. re-grade saved rows with the fixed grader
    rows, changed = [], []
    for r in src["rows"]:
        r = dict(r)
        r["correct_as_run"] = r["correct"]
        r["correct"] = bool(grade(H[r["id"]], r["answer"])) if r.get("answer") else False
        r["correct_v1_lenient"] = bool(grade(H[r["id"]], r["answer"], lenient=True)) if r.get("answer") else False
        if r["correct"] != r["correct_as_run"]:
            changed.append({"id": r["id"], "variant": r["variant"], "from": r["correct_as_run"], "to": r["correct"]})
        rows.append(r)
    by_run = {(r["id"], r["variant"]): r for r in rows}

    # 2. re-run H06 with the fixed text (2 agent runs) and its LLM routing call
    fixed_rows = []
    for tier, model_id in (("small", a.small), ("large", a.large)):
        answer, u = run_tier(model_id, H["H06"]["text"])
        fr = {"variant": tier, "model": model_id, "id": "H06", "label": "small", "kind": "cheapest", "seed": 5, "size": 0, "rep": 0,
              "text": H["H06"]["text"], "answer": answer, "correct": bool(grade(H["H06"], answer)), "total_tokens": u.get("totalTokens"),
              "input_tokens": u.get("inputTokens"), "output_tokens": u.get("outputTokens"), "cycles": u.get("cycles")}
        fixed_rows.append(fr)
        print("H06 fixed", tier, fr["correct"], fr["total_tokens"], flush=True)
    by_fixed = dict(by_run)
    for fr in fixed_rows:
        by_fixed[("H06", fr["variant"])] = fr

    # 3. routing decisions: reuse saved ones; recompute H06 (new text) for every router
    routers = {"rule": RuleRouter(), "llm": LLMRouter(), "always_large": AlwaysLarge(), "length_rule": LengthRule()}
    dec_as_run = {nm: {x["id"]: x for x in src["routers"][nm]["heldout_rows"]} for nm in ROUTERS}
    dec_fixed = {nm: dict(d) for nm, d in dec_as_run.items()}
    new_h06 = {"id": "H06", "label": "small", "text": H["H06"]["text"]}
    for nm, rt in routers.items():
        dec_fixed[nm]["H06"] = route_all(rt, [new_h06])[0]
    held_rows = {nm: list(dec_fixed[nm].values()) for nm in ROUTERS}
    router_summary = {nm: router_stats(held_rows[nm]) for nm in ROUTERS}

    acc_rows = [{"variant": nm, "seed": i, "size": 0, "rep": 0, "correct": d[i]["pred"] == d[i]["label"]}
                for nm, d in dec_fixed.items() for i in d if d[i].get("pred")]
    router_paired = all_pairs(acc_rows, list(ROUTERS))

    # 4. policy blocks under the three scenarios
    sc = {
        "as_run": policy_block(checkable, by_run_graded(by_run, rows, H, regrade=False), dec_as_run, "as_run"),
        "h06_excluded": policy_block([it for it in checkable if it["id"] != "H06"], by_run, dec_fixed, "h06_excluded"),
        "h06_fixed": policy_block(checkable, by_fixed, dec_fixed, "h06_fixed"),
    }
    for k in sc:
        sc[k]["paired"] = {p: {kk: vv for kk, vv in c.items()} for p, c in sc[k]["paired"].items()}
    cap = {"h06_fixed": capability_view(checkable, by_fixed, dec_fixed),
           "h06_excluded": capability_view([it for it in checkable if it["id"] != "H06"], by_run, dec_fixed)}

    # 5. extra descriptive facts the README quotes
    words = {it["id"]: len(it["text"].split()) for it in items}
    long_by_label = {lab: sum(words[it["id"]] > 15 for it in items if it["label"] == lab) for lab in ("small", "large")}

    env = environment_info(resolve_config(), 1)
    env.update({"small_model": a.small, "large_model": a.large, "length_rule_words": 15,
                "labels_written_by": "written for this tutorial, not independently labeled", "labels_reviewed_by_owner": False,
                "source_record": Path(a.source).name, "grader": "heldout.grade v2 (committing id check)"})
    record = {
        "scenario": "module07_routing", "file_tag": "eval2", "environment": env, "complete": True,
        "supersedes": Path(a.source).name,
        "notes": {
            "labels": "labels written for this tutorial, not independently labeled: router 'accuracy' is AGREEMENT WITH THESE LABELS, not capability",
            "always_large": "scores 24/48 on agreement by construction (24 of 48 labels are 'large')",
            "length_threshold": "15 words was fixed before the run but after the requests were written: NOT blind",
            "h06": {"original_text": H06_ORIGINAL_TEXT, "fixed_text": H["H06"]["text"],
                    "reason": "the grader required an offer id the original request never asked for; changed after seeing results, so scenarios as_run / h06_excluded / h06_fixed are all reported"},
            "grader_changes": changed,
            "grader_v2": "overall and fewest_stops must commit to the right offer id (candidate ids in the final paragraph == {winner}); H32/small passed in v1 by listing the cheapest offer of every route",
            "cluster": "each request is its own cluster (cluster_field=seed, unique per request)",
            "llm_routing_tokens": "not reported by this backend path",
        },
        "words_over_15_by_label": long_by_label,
        "router_summary_heldout": router_summary,
        "router_rows_heldout": held_rows,
        "router_paired_agreement": router_paired,
        "rows": rows,
        "rows_h06_fixed": fixed_rows,
        "scenarios": sc,
        "capability": cap,
    }
    path = write_record(record, a.save)
    print("saved", path)
    # mark the superseded record
    old = json.load(open(a.source))
    old["superseded_by"] = path.name
    Path(a.source).write_text(json.dumps(round_floats(old), indent=2) + "\n")
    print("marked superseded", a.source)


def by_run_graded(by_run, rows, H, regrade):
    """Rows keyed by (id, tier) graded as the first run graded them (the v1 grader and the original H06 request)."""
    out = {}
    for (i, t), r in by_run.items():
        r2 = dict(r)
        r2["correct"] = r["correct_as_run"]
        out[(i, t)] = r2
    return out


if __name__ == "__main__":
    main()
