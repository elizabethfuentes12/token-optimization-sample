"""Live evaluation, module 01: naive vs manual pointer vs native ContextOffloader vs context_manager vs selective tool.

Standard: docs/evaluation-standard.md. A trial is (seed, size, rep). Every variant runs on EVERY trial
(paired design). The correct answer is computed in Python from the seeded generator and graded by
token_lab.m01_helpers.grade_answer. Tokens are MEASURED (server-reported, input + output, all cycles).

    python test_context_overflow.py                          # 10 seeds x sizes 100,200,600 x 1 rep x 5 variants
    python test_context_overflow.py --seeds 1 --sizes 600 --variants naive --no-save   # cost probe
    python test_context_overflow.py --naive-sizes 100,200    # smaller sizes for naive only (budget)

Budget (gpt-4o-mini, measured in the saved record): see the README of this module.
The record goes to docs/validation-results/module01_context-overflow_<model>_eval_<UTC timestamp>.json
and is rewritten after every row, so an interrupted run keeps its data (``complete`` stays false).
Run from inside this folder.
"""

import argparse
import json
import os
import pathlib
import sys
from datetime import datetime, timezone

os.environ.setdefault("OTEL_SDK_DISABLED", "true")
import logging
import warnings

logging.getLogger("opentelemetry").setLevel(logging.CRITICAL)
warnings.filterwarnings("ignore", message="Failed to detach context")

from dotenv import load_dotenv

load_dotenv()

from token_lab import describe, resolve_config
from token_lab.bench import environment_info
from token_lab.stats import paired, summarize, verdict

RESULTS = pathlib.Path(__file__).resolve().parents[2] / "docs" / "validation-results"
DEFAULT_SIZES = "100,200,600"
COMPARISONS = [("naive", "pointer"), ("naive", "selective"), ("naive", "native"), ("pointer", "selective"),
               ("naive", "context_manager"), ("native", "context_manager")]
LABELS = {
    "naive": "naive (full JSON in context)",
    "pointer": "manual pointer (agent.state)",
    "native": "native ContextOffloader",
    "context_manager": "context_manager Offload.truncate",
    "selective": "selective tool (Python counts)",
}


def build_summary(rows: list[dict]) -> dict:
    """Per variant (overall and per size) success/tokens/errors, and the paired comparisons with verdicts."""
    sizes = sorted({r["size"] for r in rows})
    out = {"by_variant": summarize(rows), "by_size": {}, "comparisons": {}, "comparisons_by_size": {}}
    for sz in sizes:
        out["by_size"][str(sz)] = summarize([r for r in rows if r["size"] == sz])
    present = {r["variant"] for r in rows}
    for a, b in COMPARISONS:
        if a in present and b in present:
            c = paired(rows, a, b)
            c["verdict"] = verdict(c)
            out["comparisons"][f"{a}->{b}"] = c
            for sz in sizes:
                sub = [r for r in rows if r["size"] == sz]
                cs = paired(sub, a, b)
                if cs.get("pairs"):
                    cs["verdict"] = verdict(cs)
                    out["comparisons_by_size"].setdefault(str(sz), {})[f"{a}->{b}"] = cs
    out["stops_max_tokens"] = {
        v: sum(1 for r in rows if r["variant"] == v and "MaxTokens" in (r.get("error") or "")) for v in present
    }
    return out


def _f(x, nd=0):
    return "n/a" if x is None else f"{x:,.{nd}f}"


def print_summary(summary: dict) -> None:
    """Plain-text tables from ``build_summary`` output (same numbers the README quotes)."""
    def table(title, by_variant):
        print(f"\n{title}")
        print(f"{'Variant':<32}{'right k/n':>10}{'95% Wilson CI':>18}{'median tok':>12}{'IQR':>20}{'min':>9}{'max':>9}{'errors':>7}")
        for v, x in by_variant.items():
            s, t = x["success"], x["tokens"]
            ci = f"[{s['ci95'][0]:.2f}, {s['ci95'][1]:.2f}]"
            iqr = f"{_f(t.get('p25'))}-{_f(t.get('p75'))}" if t.get("n") else "n/a"
            print(f"{LABELS.get(v, v):<32}{s['successes']:>5}/{s['n']:<4}{ci:>18}{_f(t.get('median')):>12}{iqr:>20}"
                  f"{_f(t.get('min')):>9}{_f(t.get('max')):>9}{x['errors']:>7}")
    table("All trials", summary["by_variant"])
    for sz, bv in summary["by_size"].items():
        table(f"Size {sz} events", bv)
    print("\nPaired comparisons (all shared trials): b vs a. Unit = seed (cluster bootstrap); McNemar exact on discordant pairs")
    for k, c in summary["comparisons"].items():
        st = c["success_table"]
        tr = (f"sum token ratio {c['token_ratio_sum']:.3f} CI [{c['token_ratio_sum_ci95'][0]:.3f}, {c['token_ratio_sum_ci95'][1]:.3f}]"
              if "token_ratio_sum" in c else "no token ratio")
        print(f"  {k}: pairs={c['pairs']} seeds={c.get('clusters')} table={st} diff={c['success_diff_mean']:+.3f} "
              f"CI [{c['success_diff_ci95'][0]:+.3f}, {c['success_diff_ci95'][1]:+.3f}] McNemar p={c['mcnemar_p']:.3g}; {tr}\n      -> {c['verdict']}")
    print("Tokens: MEASURED (server-reported). errors = agent call raised (e.g. MaxTokensReachedException), counted as not correct.")


def summary_v2(rec: dict) -> dict:
    """The record's summary with per-variant and paired numbers taken from ``stats_v2`` (scripts/restat.py:
    cluster bootstrap by seed, exact McNemar, sum token ratio) when the record has it."""
    s = dict(rec["summary"])
    v2 = rec.get("stats_v2")
    if v2:
        s["by_variant"], s["comparisons"] = v2["by_variant"], v2["paired"]
    return s


def print_determinism(rec: dict) -> None:
    """Table of a ``module01_determinism_*`` record: per variant, seeds with the same graded outcome in every repetition."""
    d = rec["determinism"]["per_variant"]
    print(f"{'Variant':<12}{'seeds':>6}{'same outcome in all reps':>26}{'95% Wilson':>16}{'right in all reps':>19}{'one total only':>16}")
    for v, x in d.items():
        c, a = x["consistent"], x["all_correct"]
        one = x.get("distinct_values", {}).get("seeds_with_one_value", {})
        print(f"{v:<12}{x['seeds']:>6}{c['k']:>20}/{c['n']:<5}[{c['ci95'][0]:.2f}, {c['ci95'][1]:.2f}]{a['k']:>14}/{a['n']:<4}"
              f"{one.get('k', 'n/a')!s:>10}/{one.get('n', '')}")


def load_record(path=None) -> dict:
    """Load the newest module01 eval record (or ``path``). Used by the notebook."""
    if path is None:
        path = sorted(RESULTS.glob("module01_context-overflow_*_eval_*.json"))[-1]
    return json.loads(pathlib.Path(path).read_text())


class EvalRecord:
    """Rewrites the JSON record after every row. ``complete`` is false until finish()."""

    def __init__(self, env: dict, directory: pathlib.Path):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        model = "".join(c if c.isalnum() or c in "._-" else "_" for c in env["model"])
        self.path = directory / f"module01_context-overflow_{model}_eval_{stamp}.json"
        self.record = {"scenario": "module01_context-overflow_eval", "environment": env, "rows": [], "summary": {}, "complete": False}
        directory.mkdir(parents=True, exist_ok=True)
        self.write()

    def write(self):
        if self.record["rows"]:
            self.record["summary"] = build_summary(self.record["rows"])
        self.path.write_text(json.dumps(self.record, indent=2) + "\n")

    def add(self, row):
        self.record["rows"].append(row)
        self.write()

    def finish(self):
        self.record["complete"] = True
        self.write()
        return self.path


def run_eval(names, seeds, sizes, reps=1, naive_sizes=None, save=True, token_budget=None):
    """Run every variant on every trial (seed, size, rep). Returns (rows, record_path or None)."""
    import variants as V

    rec = None
    if save:
        env = environment_info(resolve_config(), len(seeds) * len(sizes) * reps)
        env.update({
            "seeds": list(seeds), "sizes": list(sizes), "reps": reps, "variants": list(names),
            "naive_sizes": list(naive_sizes or sizes), "app": V.APP,
            "query_template": V.query_for(200).replace("2 hours", "{hours} hours"),
            "events_per_hour": 100,
            "grader": "token_lab.m01_helpers.grade_answer",
            "note": "temperature 0; reps repeat identical inputs, so they add little at temperature 0",
        })
        rec = EvalRecord(env, RESULTS)
    rows, spent = [], 0
    for seed in seeds:
        for size in sizes:
            for rep in range(1, reps + 1):
                for name in names:
                    if name == "naive" and naive_sizes and size not in naive_sizes:
                        continue
                    if token_budget and spent >= token_budget:
                        print(f"token budget {token_budget:,} reached: stopping (record stays incomplete)", flush=True)
                        return rows, (rec.path if rec else None)
                    row = V.run_variant(name, seed=seed, size=size)
                    row["rep"] = rep
                    rows.append(row)
                    spent += row["totalTokens"]
                    if rec:
                        rec.add(row)
                    print(f"  seed={seed:<3}size={size:<4}rep={rep} {name:<15} {row['totalTokens']:>8,} tok  "
                          f"correct={row['correct']!s:<5} err={bool(row['error'])}  cum={spent:,}", flush=True)
    return rows, (rec.finish() if rec else None)


def _ints(s):
    return [int(x) for x in s.split(",") if x]


if __name__ == "__main__":
    import variants as V

    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=10, help="number of seeds: 1..N (default 10)")
    ap.add_argument("--sizes", default=DEFAULT_SIZES, help="events per trial, multiples of 100 (default 100,200,600)")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--variants", default=",".join(V.VARIANTS))
    ap.add_argument("--naive-sizes", default=None, help="restrict the naive variant to these sizes (budget)")
    ap.add_argument("--token-budget", type=int, default=None, help="stop after this many MEASURED tokens")
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    print(describe())
    seeds, sizes = list(range(1, a.seeds + 1)), _ints(a.sizes)
    print(f"Trials per variant: {len(seeds)} seeds x {len(sizes)} sizes x {a.reps} reps = {len(seeds) * len(sizes) * a.reps}")
    rows, path = run_eval(a.variants.split(","), seeds, sizes, a.reps, _ints(a.naive_sizes) if a.naive_sizes else None,
                          save=not a.no_save, token_budget=a.token_budget)
    print_summary(build_summary(rows))
    if path:
        print(f"\nSaved {path}")
