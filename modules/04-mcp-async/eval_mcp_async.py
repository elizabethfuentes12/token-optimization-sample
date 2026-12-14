"""Module 04 evaluation under docs/evaluation-standard.md: 3 scenarios x 3 variants x 10 payload seeds x reps,
trials run ONE AT A TIME (wall-clock time is a metric, so nothing runs in parallel), MEASURED tokens,
correctness graded against the payload's expected result and the server's terminal state.

    python eval_mcp_async.py --seeds 101-110 --reps 2          # about 50 min, writes docs/validation-results/
    python eval_mcp_async.py --summarize ../../docs/validation-results/<record>.json
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OTEL_SDK_DISABLED", "true")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from token_lab import stats  # noqa: E402

SCENARIOS = ["ok", "fail", "hang"]
VARIANTS = ["sync", "async_wait0", "async_wait10"]
LABELS = {"sync": "sync (blocking tool)", "async_wait0": "async, wait_seconds=0", "async_wait10": "async, wait_seconds=10"}
COMPARISONS = [("sync", "async_wait0"), ("sync", "async_wait10"), ("async_wait0", "async_wait10")]
RESULTS = Path(__file__).resolve().parents[2] / "docs" / "validation-results"
KEY = ("scenario", "seed", "rep")


def _pair_time(rows, a, b, field, seed=0):
    """Median paired ratio b/a of a timing field with a bootstrap 95% interval (same trials only)."""
    by = {}
    for r in rows:
        by.setdefault(tuple(r[k] for k in KEY), {})[r["variant"]] = r
    ratios = [v[b][field] / v[a][field] for v in by.values() if a in v and b in v and v[a].get(field) and v[b].get(field)]
    if not ratios:
        return None
    med = stats.quantile(ratios, 0.5)
    lo, hi = stats.bootstrap_ci(ratios, stat=lambda xs: stats.quantile(xs, 0.5), seed=seed)
    return {"pairs": len(ratios), "median": med, "ci95": [lo, hi]}


def _block(rows):
    out = {"per_variant": {}, "paired": {}}
    for v in VARIANTS:
        rs = [r for r in rows if r["variant"] == v]
        if not rs:
            continue
        out["per_variant"][v] = {
            "success": stats.success_summary(r["correct"] for r in rs),
            "tokens": stats.describe_tokens(r["totalTokens"] for r in rs if r.get("totalTokens")),
            "time_to_result": stats.describe_tokens(r["time_to_result"] for r in rs),
            "time_to_handle": stats.describe_tokens(r["time_to_handle"] for r in rs if r.get("time_to_handle") is not None),
            "polls": stats.describe_tokens(r["polls"] for r in rs),
            "errors": sum(1 for r in rs if r.get("error")),
            "cap_hit": sum(1 for r in rs if r.get("cap_hit")),
        }
    for a, b in COMPARISONS:
        c = stats.paired(rows, a, b, key=KEY, tokens_field="totalTokens")
        if c.get("pairs"):
            c["verdict"] = stats.verdict(c)
            c["time_to_result_ratio"] = _pair_time(rows, a, b, "time_to_result")
            c["polls_diff_median"] = None
        out["paired"][f"{a}->{b}"] = c
    return out


def build_summary(rows):
    s = {"overall": _block(rows)}
    for sc in SCENARIOS:
        sel = [r for r in rows if r["scenario"] == sc]
        if sel:
            s[sc] = _block(sel)
    return s


def fmt_tables(summary):
    pc = lambda x: f"{x['successes']}/{x['n']} ({x['ci95'][0]:.2f}-{x['ci95'][1]:.2f})"  # noqa: E731
    iqr = lambda d, f="{:,.1f}": "-" if not d.get("n") else f"{f.format(d['median'])} ({f.format(d['p25'])}-{f.format(d['p75'])})"  # noqa: E731
    out = ["| Scenario | Variant | Correct k/n (95% Wilson) | Tokens median (IQR) [min-max] | To handle s median (IQR) | To result s median (IQR) | Polls median (IQR) | Errors |",
           "|---|---|---|---|---|---|---|---|"]
    for sc in ["ok", "fail", "hang", "overall"]:
        for v, x in summary.get(sc, {}).get("per_variant", {}).items():
            t = x["tokens"]
            out.append(f"| {sc} | {LABELS[v]} | {pc(x['success'])} | {t['median']:,.0f} ({t['p25']:,.0f}-{t['p75']:,.0f}) [{t['min']:,.0f}-{t['max']:,.0f}] | "
                       f"{iqr(x['time_to_handle'])} | {iqr(x['time_to_result'])} | {iqr(x['polls'], '{:g}')} | {x['errors']} |")
    out += ["", "| Scenario | Comparison (a -> b) | Pairs | Correct: both / only a / only b / neither | Correct diff (95% CI) | Token ratio median (95% CI) | Time-to-result ratio median (95% CI) | Verdict |",
            "|---|---|---|---|---|---|---|---|"]
    for sc in ["ok", "fail", "hang", "overall"]:
        for k, c in summary.get(sc, {}).get("paired", {}).items():
            if not c.get("pairs"):
                continue
            t = list(c["success_table"].values())
            tr = c.get("time_to_result_ratio")
            trs = f"{tr['median']:.2f} ({tr['ci95'][0]:.2f}, {tr['ci95'][1]:.2f})" if tr else "-"
            out.append(f"| {sc} | {k} | {c['pairs']} | {t[0]} / {t[1]} / {t[2]} / {t[3]} | {c['success_diff_mean']:+.2f} "
                       f"({c['success_diff_ci95'][0]:+.2f}, {c['success_diff_ci95'][1]:+.2f}) | {c.get('token_ratio_median', float('nan')):.2f} "
                       f"({c['token_ratio_ci95'][0]:.2f}, {c['token_ratio_ci95'][1]:.2f}) | {trs} | {c['verdict']} |")
    return "\n".join(out)


def parse_seeds(spec):
    if "-" in spec:
        a, b = spec.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in spec.split(",")]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="101-110")
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--scenarios", default=",".join(SCENARIOS))
    ap.add_argument("--summarize", default="")
    args = ap.parse_args()
    if args.summarize:
        print(fmt_tables(json.loads(Path(args.summarize).read_text())["summary"]))
        sys.exit(0)

    from dotenv import load_dotenv
    load_dotenv()
    from token_lab import get_model, resolve_config
    from token_lab.bench import environment_info
    import test_mcp_timeout as M

    seeds, scens = parse_seeds(args.seeds), args.scenarios.split(",")
    env = environment_info(resolve_config(), args.reps)
    stamp = env["date_utc"].replace(":", "").replace("-", "")
    path = RESULTS / f"module04_mcp-async_{env['model']}_eval_{stamp}.json"
    RESULTS.mkdir(parents=True, exist_ok=True)
    record = {"scenario": "module04_mcp-async_eval", "environment": env, "complete": False, "rows": [], "summary": {},
              "design": {"seeds": seeds, "reps": args.reps, "scenarios": scens, "variants": VARIANTS,
                         "trials_per_scenario_variant": len(seeds) * args.reps,
                         "trials_per_variant": len(seeds) * args.reps * len(scens),
                         "payload": "task text 'customer records batch <seed>'; expected rows = token_lab.m04_helpers.expected_rows(task)",
                         "tool_timeout_s": M.TOOL_TIMEOUT.seconds, "poll_cap": M.POLL_CAP,
                         "order": "seed, rep, scenario, variant; strictly sequential, one trial at a time (timing is a metric)",
                         "correct": "ok: answer has the expected row count and the tool returned it; fail/hang: answer reports the "
                                    "failure/timeout without claiming success, backed by the server state (FAILED/TIMED_OUT) for "
                                    "handle variants and by an errored tool call for the blocking variant",
                         "held_out": "grader developed on the earlier N=3 record (fixed task text); evaluation payloads are new"}}

    def save():
        record["summary"] = build_summary(record["rows"]) if record["rows"] else {}
        path.write_text(json.dumps(record, indent=2) + "\n")

    save()
    model = get_model()
    trials = [(sc, v, s, r) for s in seeds for r in range(1, args.reps + 1) for sc in scens for v in VARIANTS]
    print(f"{len(trials)} trials, sequential, record {path}", flush=True)
    t_all = time.time()
    for i, (sc, v, s, r) in enumerate(trials, 1):
        try:
            row = M.run_once(sc, v, model, seed=s)
        except Exception as e:  # noqa: BLE001 - recorded as an error row
            row = {"scenario": sc, "variant": v, "seed": s, "inputTokens": 0, "outputTokens": 0, "totalTokens": 0, "cycles": 0,
                   "time_to_handle": None, "time_to_result": None, "polls": 0, "tool_calls": 0, "cap_hit": False,
                   "terminal_state": None, "error": f"{type(e).__name__}: {e}", "answer": "", "correct": False}
        row["rep"] = r
        row["elapsed_total_s"] = round(time.time() - t_all, 1)
        record["rows"].append(row)
        save()
        print(f"[{i}/{len(trials)}] {sc:<5}{v:<13}seed={s} rep={r} handle={row['time_to_handle']} result={row['time_to_result']} "
              f"polls={row['polls']} tok={row['totalTokens']} correct={row['correct']} state={row['terminal_state']}", flush=True)
    record["complete"] = True
    save()
    print(fmt_tables(record["summary"]))
    print("saved", path, "total_seconds", round(time.time() - t_all))
