"""Live comparison, module 01: naive vs manual pointer vs native ContextOffloader vs selective tool.

Same seeded data, same query, ground truth computed in Python. Tokens are MEASURED (server-reported).

    python test_context_overflow.py                 # N=3 per variant, saves a JSON record
    python test_context_overflow.py --runs 1 --no-save --variants naive,selective

The record goes to docs/validation-results/module01_context-overflow_<model>_<UTC timestamp>.json.
Run from inside this folder.
"""

import argparse
import os
import pathlib

os.environ.setdefault("OTEL_SDK_DISABLED", "true")
import logging
import warnings

logging.getLogger("opentelemetry").setLevel(logging.CRITICAL)
warnings.filterwarnings("ignore", message="Failed to detach context")

from dotenv import load_dotenv

load_dotenv()

from token_lab import describe, resolve_config
from token_lab.bench import IncrementalRecord, environment_info, summarize

import variants as V

RESULTS = pathlib.Path(__file__).resolve().parents[2] / "docs" / "validation-results"


def run_all(names, runs, save=True):
    """Run every variant ``runs`` times. Returns (rows, record_path or None)."""
    rec = None
    if save:
        env = environment_info(resolve_config(), runs)
        env["query"] = V.QUERY
        env["seed"] = V.DEFAULT_SEED
        env["ground_truth"] = V.truth()
        rec = IncrementalRecord("module01_context-overflow", env, RESULTS)
    rows = []
    for name in names:
        for i in range(runs):
            row = V.run_variant(name)
            row["run"] = i + 1
            rows.append(row)
            if rec:
                rec.add(row)
            print(f"  {name:<10} run {i + 1}: {row['totalTokens']:>7,} tokens, {row['cycles']} cycles, "
                  f"correct={row['correct']}, tools={row['tool_calls']}", flush=True)
    return rows, (rec.finish() if rec else None)


def print_table(rows):
    s = summarize(rows)
    cyc = {v: sum(r["cycles"] for r in rows if r["variant"] == v) / s[v]["n"] for v in s}
    err = {v: sum(1 for r in rows if r["variant"] == v and r.get("error")) for v in s}
    print(f"\n{'Variant':<34}{'N':>3}{'Mean total tokens':>19}{'Min':>9}{'Max':>9}{'Cycles':>8}{'Correct':>9}{'Crashed':>9}")
    for v, x in s.items():
        print(f"{V.LABELS[v]:<34}{x['n']:>3}{x['mean_total_tokens']:>19,.0f}{x['min_total_tokens']:>9,}"
              f"{x['max_total_tokens']:>9,}{cyc[v]:>8.1f}{x['correct']:>6}/{x['n']}{err[v]:>9}")
    print("Crashed = the agent call raised (e.g. MaxTokensReachedException); counted as not correct, usage kept.")
    print("Tokens: MEASURED, server-reported (input + output, all cycles).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--variants", default=",".join(V.VARIANTS))
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    print(describe())
    t = V.truth()
    print(f"Seed {V.DEFAULT_SEED}. Ground truth (Python): {t['total_errors']} ERROR events of {t['total_events']}; "
          f"by service {t['errors_by_service']}; top {t['top_services']}\n")
    rows, path = run_all(a.variants.split(","), a.runs, save=not a.no_save)
    print_table(rows)
    if path:
        print(f"\nSaved {path}")
