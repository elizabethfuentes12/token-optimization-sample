"""Route to a real branch: small request -> cheap model, large request -> big model, with MEASURED tokens and a checked answer.

    LLM_PROVIDER=openai python route_and_run.py --small gpt-6-luna --large gpt-6.2-sol --runs 3 --save ../../docs/validation-results

Six requests with answers that code can check (the flight data of module 05): 3 labeled small, 3 labeled large.
Every request is run on both models, N times. The router (``LLMRouter``, one closed question) decides which model
a request WOULD go to; the "routed" row is assembled from the measured runs of the model the router picked.
Three policies are compared: always small model, always large model, routed.

Caveats written into the record: (1) the routing call's own tokens are not counted because the decision call
reports no usage on this backend; (2) tokens of two different models are not prices, convert with your own price list
(``scripts/tokens_to_cost.py``); (3) six requests is a smoke test, not a benchmark.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "05-observability-and-cost"))

from local_tools import _offers, search_flights_lean  # noqa: E402
from token_lab import describe, get_model, resolve_config, usage_from_result  # noqa: E402
from token_lab.bench import environment_info, write_record  # noqa: E402
from token_lab.llm import load_env  # noqa: E402

R1, R2, R3 = ("JFK", "MIA", "2030-01-15"), ("JFK", "LAX", "2030-02-20"), ("ORD", "SEA", "2030-03-05")


def _cheapest(route):
    return min(_offers(*route), key=lambda o: o["price_usd"])


def _fewest_stops_of_three(route):
    three = sorted(_offers(*route), key=lambda o: o["price_usd"])[:3]
    return min(three, key=lambda o: (o["stops"], o["price_usd"]))


def _has_price(text: str, price: float) -> bool:
    import re
    return any(abs(float(x) - price) < 0.005 for x in re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def _fmt(route):
    return f"{route[0]} to {route[1]} on {route[2]}"


# (id, label, request text, checker(answer) -> bool)
REQUESTS = [
    ("S1", "small", f"Find the cheapest flight {_fmt(R1)} and give me its offer_id and price.",
     lambda a: _cheapest(R1)["offer_id"] in a and _has_price(a, _cheapest(R1)["price_usd"])),
    ("S2", "small", f"Find the cheapest flight {_fmt(R2)} and give me its offer_id and price.",
     lambda a: _cheapest(R2)["offer_id"] in a and _has_price(a, _cheapest(R2)["price_usd"])),
    ("S3", "small", f"Find the cheapest flight {_fmt(R3)} and give me its offer_id and price.",
     lambda a: _cheapest(R3)["offer_id"] in a and _has_price(a, _cheapest(R3)["price_usd"])),
    ("L1", "large", f"Find the cheapest flight {_fmt(R1)} and the cheapest flight {_fmt(R2)}. Give both offer_ids and the total of the two prices.",
     lambda a: _cheapest(R1)["offer_id"] in a and _cheapest(R2)["offer_id"] in a
     and _has_price(a, round(_cheapest(R1)["price_usd"] + _cheapest(R2)["price_usd"], 2))),
    ("L2", "large", f"Compare the three cheapest offers {_fmt(R1)} by number of stops, pick the one with the fewest stops (ties go to the cheaper), "
     "explain the trade-off and give its offer_id.",
     lambda a: _fewest_stops_of_three(R1)["offer_id"] in a),
    ("L3", "large", f"Compare the cheapest flights on three routes ({_fmt(R1)}; {_fmt(R2)}; {_fmt(R3)}), rank the routes by cheapest price "
     "and give the offer_id of the overall cheapest one.",
     lambda a: min((_cheapest(r) for r in (R1, R2, R3)), key=lambda o: o["price_usd"])["offer_id"] in a),
]

SYSTEM = "You are a travel assistant. Use the tool as many times as needed, then answer concisely."


def run_request(model_id: str, text: str):
    from strands import Agent

    agent = Agent(model=get_model(model=model_id), system_prompt=SYSTEM, tools=[search_flights_lean], callback_handler=None)
    result = agent(text)
    return str(result), usage_from_result(result)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--small", default="gpt-6-luna")
    ap.add_argument("--large", default="gpt-6.2-sol")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--save", help="directory for the JSON record")
    a = ap.parse_args()
    load_env()
    print(describe(), f"| small={a.small} large={a.large}")

    from routers import LLMRouter

    router = LLMRouter()
    decisions = {}
    for rid, label, text, _ in REQUESTS:
        pred, _, _, extra = router.route(text)
        decisions[rid] = {"label": label, "routed_to": pred, "uncertain": extra["uncertain"]}
    print("router decisions:", {k: v["routed_to"] for k, v in decisions.items()})

    rows = []
    for run in range(1, a.runs + 1):
        for rid, label, text, check in REQUESTS:
            for tier, model_id in (("small", a.small), ("large", a.large)):
                try:
                    answer, u = run_request(model_id, text)
                    row = {"request": rid, "label": label, "run": run, "tier": tier, "model": model_id, "correct": bool(check(answer)),
                           "answer": answer[:300], **u}
                except Exception as exc:
                    row = {"request": rid, "label": label, "run": run, "tier": tier, "model": model_id, "correct": False,
                           "totalTokens": 0, "error": f"{type(exc).__name__}: {exc}"[:300]}
                rows.append(row)
                print(f"run {run} {rid} {tier:<5} {model_id:<12} correct={row['correct']} tokens={row['totalTokens']:,}")

    def policy(pick):
        sel = [r for r in rows if r["tier"] == pick(r)]
        return {"correct": sum(r["correct"] for r in sel), "n": len(sel), "total_tokens": sum(r["totalTokens"] for r in sel),
                "tokens_by_model": {m: sum(r["totalTokens"] for r in sel if r["model"] == m) for m in dict.fromkeys(r["model"] for r in sel)}}

    summary = {"always_small": policy(lambda r: "small"), "always_large": policy(lambda r: "large"),
               "routed": policy(lambda r: decisions[r["request"]]["routed_to"])}
    for k, v in summary.items():
        print(f"{k:13s} correct {v['correct']}/{v['n']}  tokens {v['total_tokens']:,}  by model {v['tokens_by_model']}")

    record = {"scenario": "module07_routing-branch", "environment": environment_info(resolve_config(), a.runs),
              "small_model": a.small, "large_model": a.large, "decisions": decisions, "rows": rows, "summary": summary, "complete": True,
              "caveats": ["routing call tokens not counted: the decision call reports no usage on this backend",
                          "tokens of two models are not prices", "six requests: a smoke test, not a benchmark",
                          "routed row assembled from the measured runs of the model the router picked"]}
    if a.save:
        print("saved", write_record(record, a.save))


if __name__ == "__main__":
    main()
