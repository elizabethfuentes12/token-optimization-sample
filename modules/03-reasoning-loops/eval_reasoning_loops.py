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
    """Add the deterministic grade and the loop flag to a row that has answer, tool_results and executed."""
    g = H.grade_budget_answer(row["answer"], [tuple(r) for r in row["tool_results"]])
    row.update({"flight_ok": g["flight_ok"], "hotel_ok": g["hotel_ok"], "correct": g["correct"] and not row.get("error"),
                "faithful": g["faithful"], "valid": g["valid"] and not row.get("error"), "ungrounded_figures": g["ungrounded_figures"], "truth": g["truth"]})
    # An exception (recursion limit after endless blocked calls) leaves a trimmed message history, so the call
    # counts of that trial are not reliable: loop is undefined (None) and the trial is left out of the loop analysis.
    row["loop"] = None if row.get("error") else H.loop_occurred(row["executed"])
    row["loop_free"] = None if row.get("error") else not row["loop"]
    row["total_tokens"] = row["totalTokens"] or None  # stats.* reads this column; None = not measured
    return row


def build_summary(rows: list[dict]) -> dict:
    per = stats.summarize(rows)
    ok_rows = [r for r in rows if not r.get("error")]
    for v in per:
        rs = [r for r in rows if r["variant"] == v]
        rs_ok = [r for r in rs if not r.get("error")]
        per[v]["loop"] = stats.success_summary(r["loop"] for r in rs_ok)
        per[v]["valid"] = stats.success_summary(r["valid"] for r in rs)
        per[v]["faithful"] = stats.success_summary(r["faithful"] for r in rs)
        per[v]["executed"] = stats.describe_tokens(r["executed"] for r in rs_ok)
        per[v]["blocked"] = stats.describe_tokens(r["blocked"] for r in rs_ok)
        per[v]["blocked_any"] = sum(1 for r in rs_ok if r["blocked"] > 0)
    cmp_ = {}
    for a, b in COMPARISONS:
        c = stats.paired(rows, a, b, key=("seed", "rep"))
        lf = stats.paired(ok_rows, a, b, key=("seed", "rep"), success_field="loop_free")
        c["verdict"] = stats.verdict(c)
        va = stats.paired(rows, a, b, key=("seed", "rep"), success_field="valid")
        c["valid"] = {k: va[k] for k in ("success_table", "success_diff_mean", "success_diff_ci95") if k in va}
        c["valid"]["verdict"] = stats.verdict({**va, "token_ratio_ci95": [0, 2]}).split(";")[0]
        c["loop_free"] = {k: lf[k] for k in ("success_table", "success_diff_mean", "success_diff_ci95") if k in lf}
        c["loop_free"]["verdict"] = (stats.verdict({**lf, "token_ratio_ci95": [0, 2]}).split(";")[0]
                                     .replace("more correct", "fewer loops").replace("less correct", "more loops")
                                     .replace("correctness", "loops"))
        cmp_[f"{a}->{b}"] = c
    return {"per_variant": per, "paired_vs_baseline": cmp_}


def fmt_tables(summary: dict) -> str:
    out = ["| Variant | Correct (cheapest) k/n (95% Wilson) | Valid (any in-budget price) k/n | Loop k/n, completed trials (95% Wilson) | Executed median (IQR) | Blocked median (calls blocked in k trials) | "
           "Tokens median (IQR) [min-max] | Faithful k/n | Errors |", "|---|---|---|---|---|---|---|---|---|"]
    for v in VARIANTS:
        s = summary["per_variant"].get(v)
        if not s:
            continue
        sc, lp, ex, bl, tk, fa = s["success"], s["loop"], s["executed"], s["blocked"], s["tokens"], s["faithful"]
        pc = lambda x: f"{x['successes']}/{x['n']} ({x['ci95'][0]:.2f}-{x['ci95'][1]:.2f})"  # noqa: E731
        out.append(f"| {LABELS[v]} | {pc(sc)} | {pc(s['valid'])} | {pc(lp)} | {ex['median']:g} ({ex['p25']:g}-{ex['p75']:g}) | "
                   f"{bl['median']:g} ({s['blocked_any']}) | {tk['median']:,.0f} ({tk['p25']:,.0f}-{tk['p75']:,.0f}) "
                   f"[{tk['min']:,.0f}-{tk['max']:,.0f}] | {fa['successes']}/{fa['n']} | {s['errors']} |")
    out += ["", "| Comparison (baseline -> variant) | Pairs | Correct: both / only base / only variant / neither | "
            "Correct diff (95% CI) | Valid diff (95% CI) | Loop-free diff (95% CI) | Token ratio median (95% CI) | Verdict |", "|---|---|---|---|---|---|---|---|"]
    for k, c in summary["paired_vs_baseline"].items():
        if not c.get("pairs"):
            continue
        t = list(c["success_table"].values())
        lf = c["loop_free"]
        out.append(f"| {k} | {c['pairs']} | {t[0]} / {t[1]} / {t[2]} / {t[3]} | {c['success_diff_mean']:+.2f} "
                   f"({c['success_diff_ci95'][0]:+.2f}, {c['success_diff_ci95'][1]:+.2f}) | {c['valid']['success_diff_mean']:+.2f} "
                   f"({c['valid']['success_diff_ci95'][0]:+.2f}, {c['valid']['success_diff_ci95'][1]:+.2f}) [{c['valid']['verdict']}] | {lf['success_diff_mean']:+.2f} "
                   f"({lf['success_diff_ci95'][0]:+.2f}, {lf['success_diff_ci95'][1]:+.2f}) [{lf['verdict']}] | "
                   f"{c.get('token_ratio_median', float('nan')):.2f} ({c['token_ratio_ci95'][0]:.2f}, {c['token_ratio_ci95'][1]:.2f}) | "
                   f"correctness: {c['verdict']} |")
    return "\n".join(out)


def parse_seeds(spec: str) -> list[int]:
    if "-" in spec:
        a, b = spec.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in spec.split(",")]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="101-110")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--summarize", default="")
    ap.add_argument("--regrade", default="", help="re-run the deterministic grader over a saved record (adds new grade fields)")
    args = ap.parse_args()
    if args.regrade:
        pth = Path(args.regrade)
        rec = json.loads(pth.read_text())
        before = [r["correct"] for r in rec["rows"]]
        rec["rows"] = [grade_row(r) for r in rec["rows"]]
        assert before == [r["correct"] for r in rec["rows"]], "regrade changed the stored primary grade"
        rec["summary"] = build_summary(rec["rows"])
        pth.write_text(json.dumps(rec, indent=2) + "\n")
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
                         "ground_truth": "cheapest flight and hotel price among EXECUTED tool results of the same run; "
                                         "correct = both parts right (see token_lab/m03_helpers.grade_budget_answer)",
                         "held_out": "the grader and the hook windows were developed on seeds 1 to 3 (earlier records); "
                                     "the evaluation seeds were not used while developing them",
                         "parallelism": "trials run in worker processes; timing per trial is not a claim of this module"}}

    def save():
        record["summary"] = build_summary(record["rows"]) if record["rows"] else {}
        path.write_text(json.dumps(record, indent=2) + "\n")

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
