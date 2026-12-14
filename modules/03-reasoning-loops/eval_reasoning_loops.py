"""Module 03 evaluation under docs/evaluation-standard.md: 10 price seeds x 3 repetitions per variant, all
variants on identical (seed, rep) trials, MEASURED tokens, deterministic grader against ground truth computed
in Python from the prices the tools returned.

    python eval_reasoning_loops.py --seeds 101-110 --reps 3 --workers 4        # writes docs/validation-results/
    python eval_reasoning_loops.py --summarize ../../docs/validation-results/<record>.json   # reprint the summary

Each trial runs in a worker PROCESS (the tools' price generator is a module global, so threads would share it).
Rows are written to the record after every trial.
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

os.environ["OTEL_SDK_DISABLED"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parent))

from token_lab import stats  # noqa: E402
from token_lab import m03_helpers as H  # noqa: E402
from token_lab.bench import round_floats  # noqa: E402

VARIANTS = ["ambiguous", "debounce", "debounce_w6", "limit_budget", "clear_search"]
LABELS = {"ambiguous": "ambiguous tools, no hook (baseline)", "debounce": "DebounceHook(window_size=3)",
          "debounce_w6": "DebounceHook(window_size=6)", "limit_budget": "LimitToolCounts(2 per tool)",
          "clear_search": "clear SUCCESS state in the tool result"}
COMPARISONS = [("ambiguous", v) for v in VARIANTS[1:]]
RESULTS = Path(__file__).resolve().parents[2] / "docs" / "validation-results"


def run_trial(key: str, seed: int, rep: int) -> dict:
    """One MEASURED trial. Runs in a worker process."""
    import test_reasoning_loops as R
    import tools as T
    from token_lab import get_model, usage_from_result

    T.seed(seed)
    agent, hook, query = R._make(key, get_model())
    t0 = time.time()
    row = {"variant": key, "seed": seed, "rep": rep, "error": None}
    try:
        response = agent(query)
        row.update(usage_from_result(response))
        answer = str(response)
    except Exception as e:  # noqa: BLE001 - recorded, counted as an error and as incorrect
        answer, row["error"] = "", f"{type(e).__name__}: {e}"
        row.update({"inputTokens": 0, "outputTokens": 0, "totalTokens": 0, "cycles": 0})
    row["seconds"] = round(time.time() - t0, 1)
    row.update(H.executed_vs_blocked(agent.messages))
    results = H.executed_results(agent.messages)
    row["tool_results"] = [list(r) for r in results]
    row["answer"] = answer
    return grade_row(row)


def grade_row(row: dict) -> dict:
    """Add the deterministic grades and the loop flag to a row that has answer, tool_results, seed and executed.

    PRIMARY (``correct``, ``valid``, ``faithful``): the answer against the truth computed from the SEED
    (``H.seed_truth``): the cheapest in-budget fare and hotel price the tools can return for that seed, or "none within
    budget". It does not depend on how many calls the run made.
    SECONDARY (``correct_seen``): the answer against the prices the executed tool results of the same run showed."""
    g = H.grade_seed_answer(row["answer"], row["seed"])
    s = H.grade_budget_answer(row["answer"], [tuple(r) for r in row["tool_results"]])
    row.update({"flight_ok": g["flight_ok"], "hotel_ok": g["hotel_ok"], "correct": g["correct"] and not row.get("error"),
                "valid": g["valid"] and not row.get("error"), "faithful": g["faithful"],
                "ungrounded_figures": g["ungrounded_figures"], "truth": g["truth"],
                "correct_seen": s["correct"] and not row.get("error"), "truth_seen": s["truth"]})
    # An exception (recursion limit after endless blocked calls) leaves a trimmed message history, so the call
    # counts of that trial are not reliable: loop is undefined (None) and the trial is left out of the loop analysis.
    row["loop"] = None if row.get("error") else H.loop_occurred(row["executed"])
    row["loop_free"] = None if row.get("error") else not row["loop"]
    row["total_tokens"] = row["totalTokens"] or None  # stats.* reads this column; None = not measured
    return row


def _secondary(rows: list[dict], a: str, b: str, field: str) -> dict:
    """Paired comparison on a secondary outcome (valid, correct_seen, loop_free): same statistics, correctness part only."""
    c = stats.paired(rows, a, b, key=("seed", "rep"), success_field=field)
    out = {k: c[k] for k in ("pairs", "clusters", "success_table", "success_diff_mean", "success_diff_ci95", "mcnemar_p") if k in c}
    if c.get("pairs"):
        out["verdict"] = stats.verdict({**c, "token_ratio_ci95": [0, 2]}).split(";")[0]
    return out


def build_summary(rows: list[dict]) -> dict:
    per = stats.summarize(rows)
    ok_rows = [r for r in rows if not r.get("error")]
    for v in per:
        rs = [r for r in rows if r["variant"] == v]
        rs_ok = [r for r in rs if not r.get("error")]
        per[v]["seeds"] = len({r["seed"] for r in rs})
        per[v]["loop"] = stats.success_summary(r["loop"] for r in rs_ok)
        per[v]["valid"] = stats.success_summary(r["valid"] for r in rs)
        per[v]["correct_seen"] = stats.success_summary(r["correct_seen"] for r in rs)
        per[v]["faithful"] = stats.success_summary(r["faithful"] for r in rs)
        per[v]["executed"] = stats.describe_tokens(r["executed"] for r in rs_ok)
        per[v]["blocked"] = stats.describe_tokens(r["blocked"] for r in rs_ok)
        per[v]["blocked_any"] = sum(1 for r in rs_ok if r["blocked"] > 0)
    cmp_ = {}
    for a, b in COMPARISONS:
        c = stats.paired(rows, a, b, key=("seed", "rep"))
        c["verdict"] = stats.verdict(c)
        c["valid"] = _secondary(rows, a, b, "valid")
        c["correct_seen"] = _secondary(rows, a, b, "correct_seen")
        lf = _secondary(ok_rows, a, b, "loop_free")
        lf["verdict"] = (lf.get("verdict", "").replace("more correct", "fewer loops").replace("less correct", "more loops")
                         .replace("correctness", "loops"))
        c["loop_free"] = lf
        cmp_[f"{a}->{b}"] = c
    return {"unit_of_independence": "seed (cluster bootstrap by seed; repetitions are not independent)",
            "per_variant": per, "paired_vs_baseline": cmp_}


def _p(x: float) -> str:
    return "<0.0001" if x < 1e-4 else f"{x:.4f}"


def fmt_tables(summary: dict) -> str:
    pc = lambda x: f"{x['successes']}/{x['n']} ({x['ci95'][0]:.2f}-{x['ci95'][1]:.2f})"  # noqa: E731
    out = ["| Variant | Seeds | Correct vs seed truth k/n (95% Wilson) | Valid (any in-budget price) k/n | Correct vs what it saw k/n | "
           "Loop k/n, completed (95% Wilson) | Executed median (IQR) | Blocked median (calls blocked in k trials) | "
           "Tokens median (IQR) [min-max] | Faithful k/n | Errors |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for v in VARIANTS:
        s = summary["per_variant"].get(v)
        if not s:
            continue
        ex, bl, tk = s["executed"], s["blocked"], s["tokens"]
        out.append(f"| {LABELS[v]} | {s['seeds']} | {pc(s['success'])} | {pc(s['valid'])} | {pc(s['correct_seen'])} | {pc(s['loop'])} | "
                   f"{ex['median']:g} ({ex['p25']:g}-{ex['p75']:g}) | {bl['median']:g} ({s['blocked_any']}) | "
                   f"{tk['median']:,.0f} ({tk['p25']:,.0f}-{tk['p75']:,.0f}) [{tk['min']:,.0f}-{tk['max']:,.0f}] | "
                   f"{s['faithful']['successes']}/{s['faithful']['n']} | {s['errors']} |")
    out += ["", "| Comparison (baseline -> variant) | Seeds | Correct: both / only base / only variant / neither | McNemar exact p | "
            "Correct diff (cluster 95% CI) | Token ratio, sum (cluster 95% CI) | Token ratio, median | Verdict |", "|---|---|---|---|---|---|---|---|"]
    for k, c in summary["paired_vs_baseline"].items():
        if not c.get("pairs"):
            continue
        t = list(c["success_table"].values())
        out.append(f"| {k} | {c['clusters']} | {t[0]} / {t[1]} / {t[2]} / {t[3]} | {_p(c['mcnemar_p'])} | {c['success_diff_mean']:+.2f} "
                   f"({c['success_diff_ci95'][0]:+.2f}, {c['success_diff_ci95'][1]:+.2f}) | {c.get('token_ratio_sum', float('nan')):.2f} "
                   f"({c['token_ratio_sum_ci95'][0]:.2f}, {c['token_ratio_sum_ci95'][1]:.2f}) | {c.get('token_ratio_median', float('nan')):.2f} | {c['verdict']} |")
    out += ["", "Secondary outcomes (baseline -> variant): mean paired difference (cluster 95% CI), McNemar p, reading.", "",
            "| Comparison | Valid diff | p | Correct-vs-seen diff | p | Loop-free diff | p |", "|---|---|---|---|---|---|---|"]
    for k, c in summary["paired_vs_baseline"].items():
        if not c.get("pairs"):
            continue
        cell = lambda d: (f"{d['success_diff_mean']:+.2f} ({d['success_diff_ci95'][0]:+.2f}, {d['success_diff_ci95'][1]:+.2f}) [{d['verdict']}] | "  # noqa: E731
                          f"{_p(d['mcnemar_p'])}")
        out.append(f"| {k} | {cell(c['valid'])} | {cell(c['correct_seen'])} | {cell(c['loop_free'])} |")
    return "\n".join(out)


def parse_seeds(spec: str) -> list[int]:
    if "-" in spec:
        a, b = spec.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in spec.split(",")]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="201-230")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--summarize", default="")
    ap.add_argument("--regrade", default="", help="re-run the deterministic grader over a saved record (adds new grade fields)")
    args = ap.parse_args()
    if args.regrade:
        pth = Path(args.regrade)
        rec = json.loads(pth.read_text())
        rec["rows"] = [grade_row(r) for r in rec["rows"]]
        rec["summary"] = build_summary(rec["rows"])
        pth.write_text(json.dumps(round_floats(rec), indent=2) + "\n")
        print(fmt_tables(rec["summary"]))
        sys.exit(0)
    if args.summarize:
        rec = json.loads(Path(args.summarize).read_text())
        print(fmt_tables(rec["summary"]))
        sys.exit(0)

    from dotenv import load_dotenv
    load_dotenv()
    from token_lab import resolve_config
    from token_lab.bench import environment_info
    import test_reasoning_loops as R

    seeds, variants = parse_seeds(args.seeds), args.variants.split(",")
    env = environment_info(resolve_config(), args.reps)
    stamp = env["date_utc"].replace(":", "").replace("-", "")
    path = RESULTS / f"module03_reasoning-loops_{env['model']}_eval_{stamp}.json"
    RESULTS.mkdir(parents=True, exist_ok=True)
    record = {"scenario": "module03_reasoning-loops_eval", "environment": env, "complete": False, "rows": [], "summary": {},
              "design": {"seeds": seeds, "reps": args.reps, "variants": variants, "trials_per_variant": len(seeds) * args.reps,
                         "workers": args.workers, "query": R.BUDGET_QUERY, "system_prompt": R.PERSISTENT_PROMPT,
                         "limits": R.LIMITS, "loop_definition": f"more than {H.LOOP_THRESHOLD} executed tool calls",
                         "budgets": {"flight": H.FLIGHT_BUDGET, "hotel_per_night": H.HOTEL_BUDGET},
                         "unit_of_independence": "seed (one generated price catalog); repetitions at temperature 0 are not independent, "
                                                 "so intervals resample whole seeds (cluster bootstrap)",
                         "n_independent": len(seeds),
                         "ground_truth": "PRIMARY: computed from the seed (token_lab.m03_helpers.seed_truth): the cheapest in-budget fare and "
                                         "hotel price the tools can return for that seed (prices are fixed per seed), or 'none within budget'. "
                                         "SECONDARY correct_seen: the answer against the prices the executed tool results showed in the same run.",
                         "grader": "token_lab.m03_helpers.grade_with_truth: clause-level reading with negation handling (over / above / "
                                   "exceeds budget, no option under ...); known-wrong real answers are unit tests",
                         "held_out": "the grader and the hook windows were developed on seeds 1 to 3 and on the answers of the superseded record "
                                     "(seeds 101 to 110); this evaluation uses seeds 201 and up, which were not used while developing them",
                         "parallelism": "trials run in worker processes; timing per trial is not a claim of this module"}}

    def save():
        record["summary"] = build_summary(record["rows"]) if record["rows"] else {}
        path.write_text(json.dumps(round_floats(record), indent=2) + "\n")

    save()
    trials = [(v, s, r) for s in seeds for r in range(1, args.reps + 1) for v in variants]
    print(f"{len(trials)} trials, record {path}", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(run_trial, *t): t for t in trials}
        for i, f in enumerate(as_completed(futs), 1):
            t = futs[f]
            try:
                row = f.result()
            except Exception as e:  # noqa: BLE001
                print("TRIAL CRASHED", t, repr(e), flush=True)
                continue
            record["rows"].append(row)
            save()
            print(f"[{i}/{len(trials)}] {row['variant']:<13} seed={row['seed']} rep={row['rep']} exec={row['executed']} "
                  f"blk={row['blocked']} tok={row['totalTokens']} correct={row['correct']} loop={row['loop']}", flush=True)
    record["complete"] = True
    save()
    print(fmt_tables(record["summary"]))
    print("saved", path)
