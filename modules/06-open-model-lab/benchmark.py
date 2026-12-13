"""Open-model validation lab: run the module 05 comparison N times and record what really happened.

    # 1. start a local OpenAI-compatible server, for example:  ollama pull qwen2.5:3b
    # 2. in .env:  LLM_PROVIDER=ollama   LLM_MODEL=qwen2.5:3b
    python benchmark.py --runs 5

Writes results/<scenario>_<model>_<timestamp>.json after EVERY run (a stopped run keeps its rows,
"complete": false) and prints a markdown table. Paste the table
into docs/validation-plan.md. Do not edit numbers by hand: if a run fails, record the failure.
"""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "05-observability-and-cost"))

from token_lab import describe, resolve_config  # noqa: E402
from token_lab.bench import IncrementalRecord, environment_info, to_markdown  # noqa: E402
from token_lab.llm import load_env  # noqa: E402

SCENARIO = "flight-search-naive-vs-lean"


def run_benchmark(runs: int, out_dir: str | None = None) -> tuple[dict, Path]:
    from strands import Agent

    load_env()

    from local_tools import cheapest_offer_id, search_flights_lean, search_flights_naive
    from token_lab import get_model, usage_from_result

    route = ("JFK", "MIA", "2030-01-15")
    prompt = (
        f"Find flights from {route[0]} to {route[1]} on {route[2]} and tell me the offer_id of the "
        "cheapest one and its price. Answer in one sentence."
    )
    rec = IncrementalRecord(SCENARIO, environment_info(resolve_config(), runs), out_dir or str(HERE / "results"))
    print(f"Rows are saved after every run: {rec.path} (complete=false until the end)")
    for i in range(runs):
        for variant, fn in (("naive", search_flights_naive), ("lean", search_flights_lean)):
            row = {"variant": variant, "run": i + 1}
            try:
                agent = Agent(model=get_model(), system_prompt="You are a travel assistant. Use the tool, then answer concisely.",
                              tools=[fn], callback_handler=None)
                result = agent(prompt)
                row.update(usage_from_result(result))
                row["correct"] = cheapest_offer_id(*route) in str(result)
            except Exception as exc:  # record failures, never hide them
                row.update(inputTokens=0, outputTokens=0, totalTokens=0, cycles=0, correct=False,
                           error=f"{type(exc).__name__}: {exc}"[:300])
            rec.add(row)
            print(f"{variant:<6} run {i + 1}: {row['totalTokens']:>6,} tokens, correct={row['correct']}"
                  + (f"  ERROR {row['error']}" if "error" in row else ""))
    rec.finish()
    return rec.record, rec.path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5, help="runs per variant (default 5)")
    ap.add_argument("--out", default=str(HERE / "results"))
    args = ap.parse_args()
    print(describe())
    record, path = run_benchmark(args.runs, args.out)
    print()
    print(to_markdown(record))
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
