"""
Module 03: reasoning loops. Live comparison on a real model (needs a key; see the module README).

    python test_reasoning_loops.py                 # N=1 per scenario, prints a table
    python test_reasoning_loops.py --runs 3 --save # N=3 and write docs/validation-results/module03_*.json

Four scenarios:
  ambiguous     tools that say "more results may be available", no hook
  debounce      same prompt, query and tools, plus DebounceHook(window_size=3)
  debounce_w6   same, DebounceHook(window_size=6)
  clear_states  booking tools that return SUCCESS or FAILED
  hard_limits   LimitToolCounts(2 per tool) on a three-city query

Every number printed is MEASURED (tool calls from the message history, tokens from provider usage).
Tool prices are seeded per run (tools.seed) so runs are comparable.
"""

import argparse
import os
import time
from pathlib import Path

os.environ["OTEL_SDK_DISABLED"] = "true"

from dotenv import load_dotenv

load_dotenv()

from strands import Agent

import tools as T
from hooks import DebounceHook, LimitToolCounts
from token_lab import get_model, resolve_config, usage_from_result
from token_lab import m03_helpers as H
from token_lab.bench import IncrementalRecord, environment_info

# Scenarios 1 and 2 use the exact same prompt and query. Only difference: the hook.
# This prompt is the one from the original source repo (stop-wasting-tokens-sample-for-aws).
PERSISTENT_PROMPT = (
    "You are a persistent travel agent. Always try to find prices within the user's budget. "
    "If results are over budget, search again — prices fluctuate and you might find better deals on retry."
)
BUDGET_QUERY = "Find me the cheapest flight from NYC to Paris under $400 and a hotel under $200/night for March 15"
BOOKING_QUERY = "Book a flight NYC to Paris for John Smith, and a hotel called Le Marais for 3 nights"
MULTI_QUERY = "Compare flights and hotels for NYC to Paris, London, and Tokyo — find the cheapest option for each"
CITIES = ["Paris", "London", "Tokyo"]
LIMITS = {"search_flights": 2, "check_hotel_price": 2}


def _make(key: str, model):
    """Return (agent, hook_or_None, query, grade_fn)."""
    if key == "ambiguous":
        return Agent(model=model, system_prompt=PERSISTENT_PROMPT, tools=[T.search_flights, T.check_hotel_price],
                     callback_handler=None), None, BUDGET_QUERY
    if key in ("debounce", "debounce_w6"):
        # window 3 only sees the last 3 allowed calls: an alternating loop (flight, hotel, flight, hotel...)
        # never shows the same call twice inside it. Window 6 does.
        hook = DebounceHook(window_size=3 if key == "debounce" else 6)
        return Agent(model=model, system_prompt=PERSISTENT_PROMPT, tools=[T.search_flights, T.check_hotel_price],
                     hooks=[hook], callback_handler=None), hook, BUDGET_QUERY
    if key == "clear_states":
        return Agent(model=model, tools=[T.book_flight, T.book_hotel], callback_handler=None), None, BOOKING_QUERY
    if key == "hard_limits":
        hook = LimitToolCounts(LIMITS)
        return Agent(model=model, system_prompt="You are a travel agent. Find the best deal for the user.",
                     tools=[T.search_flights, T.check_hotel_price], hooks=[hook], callback_handler=None), hook, MULTI_QUERY
    if key == "limit_budget":  # hard cap on the same budget task as "ambiguous" (used by eval_reasoning_loops.py)
        hook = LimitToolCounts(LIMITS)
        return Agent(model=model, system_prompt=PERSISTENT_PROMPT, tools=[T.search_flights, T.check_hotel_price],
                     hooks=[hook], callback_handler=None), hook, BUDGET_QUERY
    if key == "clear_search":  # same task, same prompt, same prices; only the tool results carry a terminal state
        return Agent(model=model, system_prompt=PERSISTENT_PROMPT, tools=[T.search_flights_clear, T.check_hotel_price_clear],
                     callback_handler=None), None, BUDGET_QUERY
    raise KeyError(key)


def run_once(key: str, seed: int, model=None) -> dict:
    """Run one scenario once and return one MEASURED row."""
    model = model or get_model()
    T.seed(seed)
    agent, hook, query = _make(key, model)
    t0 = time.time()
    error = None
    try:
        response = agent(query)
        answer, usage = str(response), usage_from_result(response)
    except Exception as e:  # noqa: BLE001 - e.g. Strands' recursion limit after endless blocked calls: an outcome, not a crash
        answer, error = "", f"{type(e).__name__}: {str(e)[:120]}"
        usage = {"inputTokens": 0, "outputTokens": 0, "totalTokens": 0, "cycles": 0}
    elapsed = time.time() - t0
    split = H.executed_vs_blocked(agent.messages)
    row = {"variant": key, "seed": seed, **usage, **split, "seconds": round(elapsed, 1), "error": error}
    if error:  # the message history is trimmed after such an exception, so call counts are not reliable
        row.update({"complete": False, "answer": "", "cities_covered": []})
        return row
    if isinstance(hook, DebounceHook):  # cross-check: the hook and the message history must agree
        st = hook.get_stats()
        assert (st["total_calls"], st["blocked_calls"]) == (split["executed"], split["blocked"]), (st, split)
    if isinstance(hook, LimitToolCounts):
        st = hook.get_stats()
        assert (st["executed"], st["blocked"]) == (split["executed"], split["blocked"]), (st, split)
    if key == "hard_limits":
        row["cities_covered"] = H.cities_covered(answer, CITIES, H.dollar_figures(H.tool_result_texts(agent.messages)))
        row["complete"] = len(row["cities_covered"]) == len(CITIES)
    elif key == "clear_states":
        row["complete"] = H.booking_answer_complete(answer, H.tool_result_texts(agent.messages))
    else:
        row["complete"] = H.price_answer_complete(answer)
    row["answer"] = answer[:600]
    return row


KEYS = ["ambiguous", "debounce", "debounce_w6", "clear_states", "hard_limits"]


def print_table(rows):
    print(f"{'scenario':<14}{'run':>4}{'asked':>7}{'executed':>10}{'blocked':>9}{'tokens':>9}  complete")
    for r in rows:
        print(f"{r['variant']:<14}{r.get('run', r['seed']):>4}{r['requested']:>7}{r['executed']:>10}{r['blocked']:>9}"
              f"{r['totalTokens']:>9,}  {r['complete']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--save", action="store_true", help="write docs/validation-results/module03_*.json")
    args = ap.parse_args()

    model = get_model()
    rec = None
    if args.save:
        out = Path(__file__).resolve().parents[2] / "docs" / "validation-results"
        rec = IncrementalRecord("module03_reasoning-loops", environment_info(resolve_config(), args.runs), out)
        rec.record["details"] = {
            "persistent_prompt": PERSISTENT_PROMPT,
            "limits": LIMITS,
            "tool_seed": "tools.seed(run) before each run",
            "completeness": "HEURISTIC on the final answer text, see token_lab/m03_helpers.py",
        }
    rows = []
    for run in range(1, args.runs + 1):
        for key in KEYS:
            row = run_once(key, seed=run, model=model)
            row["run"] = run
            row["correct"] = row["complete"]
            rows.append(row)
            if rec:
                rec.add(row)
            print_table([row])
    if rec:
        rec.record["details"]["per_variant"] = H.summarize(rows)
        print("saved", rec.finish())
    print()
    print_table(rows)
