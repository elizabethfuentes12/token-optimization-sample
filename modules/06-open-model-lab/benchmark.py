"""Second-model and sampling exercise (EXPLORATORY: one route, repeated runs; the claims come from run_eval.py records): run the module 05 comparison on ANOTHER model or with sampling on.

    # another model (local open model or another OpenAI model id):
    LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:3b python benchmark.py --runs 5
    LLM_MODEL=gpt-6.2-sol python benchmark.py --runs 3
    # same model, sampling on, so the runs can differ (this is not the determinism measurement, see module 05 run_determinism.py):
    python benchmark.py --runs 5 --temperature 0.7

This file adds no scenario of its own. It calls ``run_comparison`` from module 05 (same tools, same prompt,
same id AND price check) and changes only the model or the temperature, so the numbers are comparable.
The record is written after EVERY run (a stopped run keeps its rows, "complete": false).
"""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "05-observability-and-cost"))

from token_lab import describe  # noqa: E402
from token_lab.bench import to_markdown  # noqa: E402

SCENARIO = "module06_second-model-spread"


def run_benchmark(runs: int, out_dir: str | None = None, temperature: float | None = None, variants=("naive", "lean")):
    from run_cost_report import run_comparison

    rows, rec = run_comparison(runs, out_dir or str(HERE / "results"), temperature=temperature, scenario=SCENARIO,
                              variants=tuple(variants))
    return rec.record, rec.path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5, help="runs per variant (default 5)")
    ap.add_argument("--temperature", type=float, default=None, help="sampling temperature; default is LLM_TEMPERATURE (0)")
    ap.add_argument("--variants", default="naive,lean", help="comma list from naive, lean, cheapest (default naive,lean)")
    ap.add_argument("--out", default=str(HERE / "results"))
    args = ap.parse_args()
    print(describe())
    record, path = run_benchmark(args.runs, args.out, args.temperature, args.variants.split(","))
    print()
    print(to_markdown(record))
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
