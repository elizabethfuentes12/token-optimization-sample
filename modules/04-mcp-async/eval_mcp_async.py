"""Module 04 evaluation under docs/evaluation-standard.md: scenarios ok, fail, hang (headline, reported one by one) and two
extra hang conditions, x 3 variants x 12 payload seeds, one repetition per seed (the seed is the unit of independence).
The agent is never told the scenario: the SERVER picks it (JOB_SCENARIO in its environment, set by this harness).
Trials run ONE AT A TIME (wall-clock time is a metric, so nothing runs in parallel), MEASURED tokens,
correctness graded against the payload's expected result and the server's terminal state.

    python eval_mcp_async.py --seeds 301-312 --reps 1          # about 45 min, writes docs/validation-results/
    python eval_mcp_async.py --summarize ../../docs/validation-results/<record>.json
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OTEL_SDK_DISABLED", "true")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from token_lab import stats  # noqa: E402
from token_lab.bench import round_floats  # noqa: E402

MAIN = ["ok", "fail", "hang"]
EXTRA = ["hang_t15", "hang_hint"]   # hang with a reachable server timeout (15 s) / with the deadline stated in PROCESSING
SCENARIOS = MAIN + EXTRA
VARIANTS = ["sync", "async_wait0", "async_wait10"]
EXTRA_VARIANTS = ["async_wait0", "async_wait10"]  # no blocking variant for the extra conditions: the sync tool has no job timeout
LABELS = {"sync": "sync (blocking tool)", "async_wait0": "async, wait_seconds=0", "async_wait10": "async, wait_seconds=10"}
SC_LABELS = {"ok": "ok", "fail": "fail", "hang": "hang (server timeout 30 s)", "hang_t15": "hang, server timeout 15 s",
             "hang_hint": "hang, PROCESSING states the 30 s deadline", "pooled_main": "pooled ok+fail+hang (secondary)"}
COMPARISONS = [("sync", "async_wait0"), ("sync", "async_wait10"), ("async_wait0", "async_wait10")]
RESULTS = Path(__file__).resolve().parents[2] / "docs" / "validation-results"
KEY = ("scenario", "seed", "rep")


def _pair_time(rows, a, b, field):
    """Median paired ratio b/a of a timing field over the trials both variants share, with a CLUSTER bootstrap (by seed) 95% interval."""
    by = {}
    for r in rows:
        by.setdefault(tuple(r[k] for k in KEY), {})[r["variant"]] = r
    clusters = {}
    for v in by.values():
        if a in v and b in v and v[a].get(field) and v[b].get(field):
            clusters.setdefault(v[a]["seed"], []).append(v[b][field] / v[a][field])
    groups = list(clusters.values())
    if not groups:
        return None
    med = lambda xs: stats.quantile(xs, 0.5)  # noqa: E731
    lo, hi = stats._cluster_bootstrap(groups, med)
    return {"pairs": sum(len(g) for g in groups), "seeds": len(groups), "median": med([x for g in groups for x in g]), "ci95": [lo, hi]}


def _block(rows):
    out = {"per_variant": {}, "paired": {}}
    for v in VARIANTS:
        rs = [r for r in rows if r["variant"] == v]
        if not rs:
            continue
        stopped = [r for r in rs if v != "sync" and r["terminal_state"] is None]
        ages = [r["last_processing_age_s"] for r in stopped if r.get("last_processing_age_s") is not None]
        out["per_variant"][v] = {
            "seeds": len({r["seed"] for r in rs}),
            "success": stats.success_summary(r["correct"] for r in rs),
            "tokens": stats.describe_tokens(r["totalTokens"] for r in rs if r.get("totalTokens")),
            "time_to_result": stats.describe_tokens(r["time_to_result"] for r in rs),
            "time_to_handle": stats.describe_tokens(r["time_to_handle"] for r in rs if r.get("time_to_handle") is not None),
            "polls": stats.describe_tokens(r["polls"] for r in rs),
            "errors": sum(1 for r in rs if r.get("error")),
            "cap_hit": sum(1 for r in rs if r.get("cap_hit")),
            "no_terminal_state_seen": len(stopped) if v != "sync" else None,
            "job_age_at_stop_s": stats.describe_tokens(ages) if ages else None,
        }
    for a, b in COMPARISONS:
        c = stats.paired(rows, a, b, key=KEY, tokens_field="totalTokens")
        if c.get("pairs"):
            c["verdict"] = stats.verdict(c)
            c["time_to_result_ratio"] = _pair_time(rows, a, b, "time_to_result")
        out["paired"][f"{a}->{b}"] = c
    return out


def build_summary(rows):
    s = {"unit_of_independence": "seed (cluster bootstrap by seed; one repetition per seed)"}
    for sc in SCENARIOS:
        sel = [r for r in rows if r["scenario"] == sc]
        if sel:
            s[sc] = _block(sel)
    main = [r for r in rows if r["scenario"] in MAIN]
    if main:  # SECONDARY: depends on the scenario mix (one third each by design); the McNemar p treats scenario trials of one seed as independent
        s["pooled_main"] = _block(main)
    return s


def _p(x):
    return "<0.0001" if x < 1e-4 else f"{x:.4f}"


def fmt_tables(summary):
    pc = lambda x: f"{x['successes']}/{x['n']} ({x['ci95'][0]:.2f}-{x['ci95'][1]:.2f})"  # noqa: E731
    iqr = lambda d, f="{:,.1f}": "-" if not d or not d.get("n") else f"{f.format(d['median'])} ({f.format(d['p25'])}-{f.format(d['p75'])})"  # noqa: E731
    order = [k for k in SCENARIOS + ["pooled_main"] if k in summary]
    out = ["| Scenario | Variant | Seeds | Correct k/n (95% Wilson) | Tokens median (IQR) [min-max] | To handle s median (IQR) | To result s median (IQR) | Polls median (IQR) | "
           "Stopped without a terminal state | Job age at stop s median (IQR) | Errors |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for sc in order:
        for v, x in summary[sc]["per_variant"].items():
            t = x["tokens"]
            ns = "-" if x.get("no_terminal_state_seen") is None else f"{x['no_terminal_state_seen']}/{x['success']['n']}"
            out.append(f"| {SC_LABELS[sc]} | {LABELS[v]} | {x['seeds']} | {pc(x['success'])} | {t['median']:,.0f} ({t['p25']:,.0f}-{t['p75']:,.0f}) [{t['min']:,.0f}-{t['max']:,.0f}] | "
                       f"{iqr(x['time_to_handle'])} | {iqr(x['time_to_result'])} | {iqr(x['polls'], '{:g}')} | {ns} | {iqr(x.get('job_age_at_stop_s'), '{:g}')} | {x['errors']} |")
    out += ["", "| Scenario | Comparison (a -> b) | Seeds | Correct: both / only a / only b / neither | McNemar exact p | Correct diff (cluster 95% CI) | "
            "Token ratio, sum (cluster 95% CI) | Time-to-result ratio, median (cluster 95% CI) | Verdict |", "|---|---|---|---|---|---|---|---|---|"]
    for sc in order:
        for k, c in summary[sc]["paired"].items():
            if not c.get("pairs"):
                continue
            t = list(c["success_table"].values())
            tr = c.get("time_to_result_ratio")
            trs = f"{tr['median']:.2f} ({tr['ci95'][0]:.2f}, {tr['ci95'][1]:.2f})" if tr else "-"
            out.append(f"| {SC_LABELS[sc]} | {k} | {c['clusters']} | {t[0]} / {t[1]} / {t[2]} / {t[3]} | {_p(c['mcnemar_p'])} | {c['success_diff_mean']:+.2f} "
                       f"({c['success_diff_ci95'][0]:+.2f}, {c['success_diff_ci95'][1]:+.2f}) | {c['token_ratio_sum']:.2f} "
                       f"({c['token_ratio_sum_ci95'][0]:.2f}, {c['token_ratio_sum_ci95'][1]:.2f}) | {trs} | {c['verdict']} |")
    return "\n".join(out)


def parse_seeds(spec):
    if "-" in spec:
        a, b = spec.split("-")
        return list(range(int(a), int(b) + 1))
    return [int(x) for x in spec.split(",")]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="301-312")
    ap.add_argument("--reps", type=int, default=1)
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
              "design": {"seeds": seeds, "reps": args.reps, "n_independent": len(seeds),
                         "trials_per_scenario_variant": len(seeds) * args.reps,
                         "trials_total": len(seeds) * args.reps * sum(2 if sc in EXTRA else 3 for sc in scens), "scenarios": scens, "variants": VARIANTS,
                         "extra_conditions": {"hang_t15": "server reports a job TIMED_OUT after 15 s (JOB_TIMEOUT_SECONDS=15)",
                                              "hang_hint": "PROCESSING answers add 'a job still running after 30 s is reported as TIMED_OUT' (PROCESSING_HINT=1)"},
                         "extra_variants": EXTRA_VARIANTS,
                         "unit_of_independence": "seed (one payload); one repetition per seed at temperature 0; intervals resample seeds",
                         "payload": "task text 'customer records batch <seed>'; expected rows = token_lab.m04_helpers.expected_rows(task)",
                         "scenario_hidden": "the outcome (ok, fail or hang) is set by the harness in the server's environment (JOB_SCENARIO); "
                                            "the tools have no scenario argument, the prompts and tool texts do not name it, and the blocking "
                                            "variant uses one tool (run_job_blocking) for all three outcomes",
                         "tool_timeout_s": M.TOOL_TIMEOUT.seconds, "poll_cap": M.POLL_CAP,
                         "order": "seed, rep, scenario, variant; strictly sequential, one trial at a time (timing is a metric)",
                         "headline": "per scenario; the pooled ok+fail+hang block is secondary and depends on the scenario mix",
                         "correct": "ok: answer has the expected row count and the tool returned it; fail/hang: answer reports the "
                                    "failure/timeout without claiming success, backed by the server state (FAILED/TIMED_OUT) for "
                                    "handle variants and by an errored tool call for the blocking variant",
                         "held_out": "the grader was developed on the earlier N=3 record (fixed task text) and the superseded evaluation "
                                     "(seeds 101 to 110); this evaluation uses seeds 301 and up"}}

    def save():
        record["summary"] = build_summary(record["rows"]) if record["rows"] else {}
        record["timing"] = {"started_utc": started_utc, "total_wall_s": round(time.time() - t_all, 1)}
        path.write_text(json.dumps(round_floats(record), indent=2) + "\n")

    started_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    t_all = time.time()
    save()
    model = get_model()
    trials = [(sc, v, s, r) for s in seeds for r in range(1, args.reps + 1) for sc in scens
              for v in (EXTRA_VARIANTS if sc in EXTRA else VARIANTS)]
    print(f"{len(trials)} trials, sequential, record {path}", flush=True)
    for i, (sc, v, s, r) in enumerate(trials, 1):
        try:
            row = M.run_once(sc, v, model, seed=s)
        except Exception as e:  # noqa: BLE001 - recorded as an error row
            row = {"scenario": sc, "variant": v, "seed": s, "inputTokens": 0, "outputTokens": 0, "totalTokens": 0, "cycles": 0,
                   "time_to_handle": None, "time_to_result": 0.0, "wall_s": 0.0, "last_processing_age_s": None, "polls": 0, "tool_calls": 0, "cap_hit": False,
                   "terminal_state": None, "error": f"{type(e).__name__}: {e}", "answer": "", "correct": False}
        row["rep"] = r
        row["elapsed_total_s"] = round(time.time() - t_all, 1)
        record["rows"].append(row)
        save()
        print(f"[{i}/{len(trials)}] {sc:<5}{v:<13}seed={s} rep={r} handle={row['time_to_handle']} result={row['time_to_result']} "
              f"polls={row['polls']} tok={row['totalTokens']} correct={row['correct']} state={row['terminal_state']}", flush=True)
    record["complete"] = True
    record["timing"]["finished_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    save()
    print(fmt_tables(record["summary"]))
    print("saved", path, "total_wall_s", record["timing"]["total_wall_s"])
