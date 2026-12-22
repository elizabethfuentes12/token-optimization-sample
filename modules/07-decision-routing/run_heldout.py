"""Module 07 EVALUATION on the HELD-OUT set (docs/evaluation-standard.md). Nothing is tuned after seeing it.

    python run_heldout.py --small gpt-6-luna --large gpt-6.2-sol --save ../../docs/validation-results

Part 1, routing decisions (no answer needed): rule router, LLM router (uncertainty on, uncertain goes to large),
"always large" and "length rule" (more than 15 words means large; the threshold was fixed before the run but AFTER the requests were written: not blind) on the
48 held-out requests. The 24 tuned labels are scored separately and are never the quoted numbers.

Part 2, real branch: the 36 checkable held-out requests are run once on the small and once on the large model with
the module 05 lean flight tool; answers are graded in code. A policy picks the tier per request, so its correctness
and MEASURED answer tokens are those of the tier it picked. The routing call's own tokens are reported only if the
backend returned usage, otherwise "not reported".

Token budget: 72 agent runs (about 54,000 provider-reported answer tokens) plus 72 routing calls (48 held-out, 24 tuned; usage not reported).
The fixed grader and the all-pairs analysis live in reanalyze_heldout.py (the quoted record is the *_eval2_* one).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "05-observability-and-cost"))

from heldout import grade, heldout  # noqa: E402
from routers import LLMRouter, RuleRouter  # noqa: E402
from scenarios import LABELED  # noqa: E402
from token_lab import get_model, resolve_config, usage_from_result  # noqa: E402
from token_lab.bench import IncrementalRecord, environment_info  # noqa: E402
from token_lab.llm import load_env  # noqa: E402
from token_lab.stats import describe_tokens, paired, success_summary, verdict, wilson  # noqa: E402

LENGTH_WORDS = 15  # fixed before the run, but after the held-out requests were written: NOT a blind threshold
SYSTEM = "You are a travel assistant. Use the tool as many times as needed, then answer concisely."


class AlwaysLarge:
    name = "always_large"

    def route(self, text):
        return "large", 0, 0.0, {}


class LengthRule:
    name = "length_rule"

    def route(self, text):
        return ("large" if len(text.split()) > LENGTH_WORDS else "small"), 0, 0.0, {}


def route_all(router, items: list[dict]) -> list[dict]:
    rows = []
    for it in items:
        try:
            pred, toks, secs, extra = router.route(it["text"])
            rows.append({"id": it["id"], "label": it["label"], "pred": pred, "routing_tokens": toks, "uncertain": bool(extra.get("uncertain")),
                         "seconds": round(secs, 3)})
        except Exception as exc:  # recorded, never hidden
            rows.append({"id": it["id"], "label": it["label"], "pred": None, "error": f"{type(exc).__name__}: {exc}"[:200]})
    return rows


def router_stats(rows: list[dict]) -> dict:
    ok = [r for r in rows if r.get("pred")]
    n = len(ok)
    large = [r for r in ok if r["label"] == "large"]
    small = [r for r in ok if r["label"] == "small"]
    under = sum(r["pred"] == "small" for r in large)
    over = sum(r["pred"] == "large" for r in small)
    reported = [r["routing_tokens"] for r in ok if r.get("routing_tokens") is not None]
    return {
        "n": n, "errors": len(rows) - n,
        "accuracy": success_summary(r["pred"] == r["label"] for r in ok),
        "under_routed": {"k": under, "n": len(large), "rate": under / len(large) if large else None, "ci95": list(wilson(under, len(large)))},
        "over_routed": {"k": over, "n": len(small), "rate": over / len(small) if small else None, "ci95": list(wilson(over, len(small)))},
        "uncertain": {"k": sum(r.get("uncertain", False) for r in ok), "n": n,
                      "ci95": list(wilson(sum(r.get("uncertain", False) for r in ok), n))},
        "routing_tokens": ("not reported" if not reported else {"total": sum(reported), "reported_for": f"{len(reported)}/{n}"}),
    }


def run_tier(model_id: str, text: str) -> dict:
    from local_tools import search_flights_lean
    from strands import Agent

    agent = Agent(model=get_model(model=model_id), system_prompt=SYSTEM, tools=[search_flights_lean], callback_handler=None)
    result = agent(text)
    return str(result), usage_from_result(result)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--small", default="gpt-6-luna")
    ap.add_argument("--large", default="gpt-6.2-sol")
    ap.add_argument("--save", default=str(HERE.parent.parent / "docs" / "validation-results"))
    ap.add_argument("--skip-branch", action="store_true")
    a = ap.parse_args()
    load_env()
    items = heldout()
    tuned = [{"id": f"T{i + 1:02d}", "label": lab, "text": text} for i, (_, text, lab) in enumerate(LABELED)]
    env = environment_info(resolve_config(), 1)
    env.update({"small_model": a.small, "large_model": a.large, "length_rule_words": LENGTH_WORDS,
                "labels_written_by": "written for this tutorial, not independently labeled", "labels_reviewed_by_owner": False})
    rec = IncrementalRecord("module07_routing", env, a.save, file_tag="eval")
    rec.record["heldout_requests"] = [{k: v for k, v in it.items()} for it in items]

    routers = [RuleRouter(), LLMRouter(), AlwaysLarge(), LengthRule()]
    decisions, rec.record["routers"] = {}, {}
    for r in routers:
        held, tun = route_all(r, items), route_all(r, tuned)
        decisions[r.name] = {x["id"]: x for x in held}
        rec.record["routers"][r.name] = {"heldout_rows": held, "heldout": router_stats(held), "tuned_rows": tun, "tuned_set_not_quoted": router_stats(tun),
                                         "tuned_on_the_24_labels": bool(getattr(r, "tuned_on_labels", False))}
        s = rec.record["routers"][r.name]["heldout"]
        print(f"{r.name:13s} held-out accuracy {s['accuracy']['successes']}/{s['n']} under {s['under_routed']['k']}/{s['under_routed']['n']} "
              f"over {s['over_routed']['k']}/{s['over_routed']['n']} uncertain {s['uncertain']['k']}  tokens {s['routing_tokens']}", flush=True)
        rec._write()
    # paired accuracy comparison on the held-out set
    acc_rows = [{"variant": n, "seed": i, "size": 0, "rep": 0, "correct": d[i]["pred"] == d[i]["label"]} for n, d in decisions.items() for i in d if d[i].get("pred")]
    rec.record["router_paired_accuracy"] = {}
    for x, y in (("always_large", "rule"), ("always_large", "llm"), ("length_rule", "rule"), ("length_rule", "llm"), ("rule", "llm")):
        c = paired(acc_rows, x, y)
        c["verdict"] = verdict(c)
        rec.record["router_paired_accuracy"][f"{x}->{y}"] = c
    rec._write()
    if a.skip_branch:
        rec.finish()
        print("saved", rec.path)
        return

    checkable = [it for it in items if it["checkable"]]
    for idx, it in enumerate(checkable):
        for tier, model_id in (("small", a.small), ("large", a.large)):
            try:
                answer, u = run_tier(model_id, it["text"])
                row = {"variant": tier, "model": model_id, "id": it["id"], "label": it["label"], "kind": it["kind"], "seed": idx, "size": 0, "rep": 0,
                       "correct": bool(grade(it, answer)), "answer": answer, "total_tokens": u.get("totalTokens"),
                       "input_tokens": u.get("inputTokens"), "output_tokens": u.get("outputTokens"), "cycles": u.get("cycles")}
            except Exception as exc:
                row = {"variant": tier, "model": model_id, "id": it["id"], "label": it["label"], "kind": it["kind"], "seed": idx, "size": 0, "rep": 0,
                       "correct": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
            row["totalTokens"] = row.get("total_tokens") or 0
            rec.add(row)
            print(it["id"], tier, model_id, "correct" if row["correct"] else "WRONG", row.get("total_tokens"), row.get("error", ""), flush=True)

    by = {(r["id"], r["variant"]): r for r in rec.record["rows"]}
    policies = {"always_small": lambda it: "small", "always_large": lambda it: "large", "oracle_label": lambda it: it["label"]}
    for name in ("rule", "llm", "length_rule"):
        policies[f"routed_{name}"] = (lambda nm: lambda it: decisions[nm][it["id"]]["pred"] or "large")(name)
    prow = []
    for pname, pick in policies.items():
        for idx, it in enumerate(checkable):
            src = by[(it["id"], pick(it))]
            prow.append({"variant": pname, "seed": idx, "size": 0, "rep": 0, "id": it["id"], "tier": pick(it), "correct": src["correct"],
                         "total_tokens": src.get("total_tokens")})
    rec.record["policy_rows"] = prow
    summ = {}
    for pname in policies:
        pr = [r for r in prow if r["variant"] == pname]
        summ[pname] = {"success": success_summary(r["correct"] for r in pr), "answer_tokens": describe_tokens(r["total_tokens"] for r in pr if r["total_tokens"]),
                       "sent_to_large": sum(r["tier"] == "large" for r in pr)}
    llm_tok = rec.record["routers"]["llm"]["heldout"]["routing_tokens"]
    rec.record["policy_summary"] = {"policies": summ, "routing_call_tokens_llm_router": llm_tok,
                                    "note": "answer tokens only; routing-call tokens of the LLM router are in routing_call_tokens_llm_router; tokens of two models are not prices"}
    rec.record["policy_paired"] = {}
    for x, y in (("always_small", "always_large"), ("always_large", "routed_rule"), ("always_large", "routed_llm"), ("always_small", "routed_rule"),
                 ("always_small", "routed_llm"), ("always_large", "routed_length_rule")):
        c = paired(prow, x, y)
        c["verdict"] = verdict(c)
        rec.record["policy_paired"][f"{x}->{y}"] = c
    rec.finish()
    print("saved", rec.path)


if __name__ == "__main__":
    main()
