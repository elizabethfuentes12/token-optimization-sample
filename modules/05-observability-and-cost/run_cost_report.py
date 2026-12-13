"""Capstone: the same task twice, naive tool output vs lean tool output, with MEASURED tokens.

    python run_cost_report.py            # runs both agents with the provider from .env
    python run_cost_report.py --runs 3   # repeat to see run-to-run variance

What it shows: the model, prompt and task are identical. Only the size of the tool result changes.
Because tool results are re-sent as input on every following reasoning cycle, trimming them
cuts input tokens. The script also checks correctness against a ground truth so a cheaper run
that picks the wrong flight does not count as a win.
"""

import argparse
import os
import re
import statistics

from strands import Agent

from local_tools import cheapest_offer_id, search_flights_lean, search_flights_naive
from token_lab import TokenLedger, cost_usd as tokens_to_usd, describe, get_model, usage_from_result

ROUTE = ("JFK", "MIA", "2030-01-15")
PROMPT = (
    f"Find flights from {ROUTE[0]} to {ROUTE[1]} on {ROUTE[2]} and tell me the offer_id of the "
    "cheapest one and its price. Answer in one sentence."
)
SYSTEM = "You are a travel assistant. Use the tool, then answer concisely."


def run_once(tool_fn):
    agent = Agent(model=get_model(), system_prompt=SYSTEM, tools=[tool_fn], callback_handler=None)
    result = agent(PROMPT)
    answer = str(result)
    correct = cheapest_offer_id(*ROUTE) in answer
    return result, correct


def cost_usd(row):
    """Optional: set PRICE_IN_PER_MTOK and PRICE_OUT_PER_MTOK (USD per million tokens) from your
    provider's pricing page. The repository does not hard-code prices because they change."""
    pin, pout = os.getenv("PRICE_IN_PER_MTOK"), os.getenv("PRICE_OUT_PER_MTOK")
    if not (pin and pout):
        return None
    return (row["inputTokens"] * float(pin) + row["outputTokens"] * float(pout)) / 1e6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1)
    args = ap.parse_args()
    print(describe())

    ledger = TokenLedger()
    totals = {"naive": [], "lean": []}
    for i in range(args.runs):
        for label, fn in (("naive", search_flights_naive), ("lean", search_flights_lean)):
            result, ok = run_once(fn)
            row = ledger.add(f"{label} run {i + 1}", result, correct=ok)
            totals[label].append(row["totalTokens"])
            print(f"{label:<6} run {i + 1}: {row['totalTokens']:>6,} tokens, {row['cycles']} cycles, correct={ok}")

    print()
    print(ledger.table(baseline="naive run 1"))
    if args.runs > 1:
        for label, vals in totals.items():
            print(f"{label}: mean {statistics.mean(vals):,.0f}  min {min(vals):,}  max {max(vals):,}")
    rows_by = {r["label"]: r for r in ledger.rows}
    naive, lean = cost_usd(rows_by["naive run 1"]), cost_usd(rows_by["lean run 1"])
    if naive is not None and lean is not None:
        print(f"\nCost of the MEASURED tokens at your PRICE_* env vars (run 1): naive ${naive:.5f}, lean ${lean:.5f}")
        print("Only meaningful for a metered API. A local open model has no per-token price; the token counts "
              "still tell you the context and latency you saved.")
    else:
        print("\nSet PRICE_IN_PER_MTOK and PRICE_OUT_PER_MTOK (USD per million tokens, from your provider's pricing page) "
              "to convert these measured tokens to dollars for a metered model.")


if __name__ == "__main__":
    main()
