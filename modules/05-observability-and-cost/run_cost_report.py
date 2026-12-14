"""Capstone: the same task with three tool outputs (naive, lean, cheapest), with MEASURED tokens.

    python run_cost_report.py                       # one run per variant
    python run_cost_report.py --runs 3 --save ../../docs/validation-results
    python run_cost_report.py --runs 5 --temperature 0.7   # sampling on, so runs differ (spread > 0)

What it shows: the model, prompt and task are identical. Only the size of the tool result changes.
Tool results are re-sent as input on every following reasoning cycle, so trimming them cuts input tokens.
The check compares BOTH the offer id AND the stated price with the seeded data, so a cheaper run that
picks the wrong flight, or states the wrong price, does not count as a win.

The deterministic part: in `lean` and `cheapest` the tool picks the offers in Python (sorted / min).
In `naive` the model has to find the minimum itself in 12 verbose offers.
"""

import argparse
import os
import statistics

from strands import Agent

from local_tools import VARIANTS, check_answer
from token_lab import TokenLedger, describe, get_model, resolve_config, usage_from_result
from token_lab.bench import IncrementalRecord, environment_info, to_markdown
from token_lab.llm import load_env

ROUTE = ("JFK", "MIA", "2030-01-15")
PROMPT = (
    f"Find flights from {ROUTE[0]} to {ROUTE[1]} on {ROUTE[2]} and tell me the offer_id of the "
    "cheapest one and its price. Answer in one sentence."
)
SYSTEM = "You are a travel assistant. Use the tool, then answer concisely."
SCENARIO = "module05_cost-report"


def run_once(tool_fn, temperature=None):
    agent = Agent(model=get_model(temperature=temperature), system_prompt=SYSTEM, tools=[tool_fn], callback_handler=None)
    result = agent(PROMPT)
    return result, check_answer(str(result), ROUTE)


def run_comparison(runs: int, out_dir: str | None = None, variants=tuple(VARIANTS), temperature: float | None = None,
                   scenario: str = SCENARIO, verbose: bool = True):
    """Run every variant ``runs`` times. With ``out_dir`` the record is written after EVERY row."""
    load_env()
    env = environment_info(resolve_config(), runs)
    if temperature is not None:
        env["temperature"] = temperature
    rec = IncrementalRecord(scenario, env, out_dir) if out_dir else None
    if rec and verbose:
        print(f"Rows are saved after every run: {rec.path} (complete=false until the end)")
    rows = []
    for i in range(runs):
        for variant in variants:
            row = {"variant": variant, "run": i + 1}
            try:
                result, chk = run_once(VARIANTS[variant], temperature)
                row.update(usage_from_result(result), **chk)
            except Exception as exc:  # record failures, never hide them
                row.update(inputTokens=0, outputTokens=0, totalTokens=0, cycles=0, id_ok=False, price_ok=False, correct=False,
                           error=f"{type(exc).__name__}: {exc}"[:300])
            rows.append(row)
            if rec:
                rec.add(row)
            if verbose:
                print(f"{variant:<9} run {i + 1}: {row['totalTokens']:>6,} tokens, {row['cycles']} cycles, id_ok={row['id_ok']} "
                      f"price_ok={row['price_ok']}" + (f"  ERROR {row['error']}" if "error" in row else ""))
    if rec:
        rec.finish()
    return rows, rec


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
    ap.add_argument("--temperature", type=float, default=None, help="override LLM_TEMPERATURE (default 0: runs barely differ)")
    ap.add_argument("--save", help="directory for the JSON record")
    args = ap.parse_args()
    print(describe())

    rows, rec = run_comparison(args.runs, args.save, temperature=args.temperature)
    ledger = TokenLedger()
    for r in rows:
        ledger.rows.append({"label": f"{r['variant']} run {r['run']}", **{k: r[k] for k in ("inputTokens", "outputTokens", "totalTokens", "cycles")},
                            "correct": r["correct"]})
    print()
    print(ledger.table(baseline="naive run 1"))
    print()
    from token_lab.bench import summarize
    print(to_markdown({"environment": (rec.record["environment"] if rec else environment_info(resolve_config(), args.runs)),
                       "summary": summarize(rows)}))
    if args.runs > 1:
        for v in VARIANTS:
            vals = [r["totalTokens"] for r in rows if r["variant"] == v]
            print(f"{v}: mean {statistics.mean(vals):,.0f}  stdev {statistics.pstdev(vals):,.1f}  min {min(vals):,}  max {max(vals):,}")
    first = {r["variant"]: r for r in rows if r["run"] == 1}
    n, l = cost_usd(first["naive"]), cost_usd(first["lean"])
    if n is not None and l is not None:
        print(f"\nCost of the MEASURED tokens at your PRICE_* env vars (run 1): naive ${n:.5f}, lean ${l:.5f}")
    else:
        print("\nSet PRICE_IN_PER_MTOK and PRICE_OUT_PER_MTOK (USD per million tokens, from your provider's pricing page) "
              "to convert these measured tokens to dollars for a metered model.")
    if rec:
        print(f"\nSaved {rec.path}")


if __name__ == "__main__":
    main()
