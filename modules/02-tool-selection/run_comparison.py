"""Live evaluation, module 02: all 33 tools vs hooks that offer fewer tools vs a typed decision.

Standard: docs/evaluation-standard.md. Every variant answers EVERY question (paired by question). The HELD-OUT
set is the quoted result; the tuned set (the descriptions were tuned on it) is reported separately.

Repetitions are not used: at temperature 0 the same input gives the same tool choice, so repeating a question adds
requests, not information. Trials = questions (reps = 1).

Variants:
  all        all 33 tools
  hook3      SemanticToolHook, top-3 (HashingEmbedder)
  hook5      SemanticToolHook, top-5
  hook3fb    FallbackToolHook: top-3, or ALL tools when the best similarity is below 0.35
  decision   LLMDecisionToolHook: a typed decision picks one tool (its own call reports no usage on OpenAI)

    python run_comparison.py                              # every variant, saves a record
    python run_comparison.py --variants all,hook3 --no-save
    python run_comparison.py --offline                    # recall@k and fallback rate only, no network

Record: docs/validation-results/module02_tool-selection_<model>_eval_<UTC timestamp>.json (rewritten after every
row, ``complete`` false until the end). Run from inside this folder.
"""

import argparse
import hashlib
import json
import os
import pathlib
import time
from datetime import datetime, timezone

os.environ.setdefault("OTEL_SDK_DISABLED", "true")
import logging
import warnings

logging.getLogger("opentelemetry").setLevel(logging.CRITICAL)
warnings.filterwarnings("ignore", message="Failed to detach context")

from dotenv import load_dotenv

load_dotenv()

from token_lab import describe, get_embedder, resolve_config
from token_lab.bench import environment_info
from token_lab.m02_helpers import (expected_set, invocation_usage, is_correct, recall_at_k, select_with_fallback,
                                   tool_called)
from token_lab.stats import paired, summarize, verdict
from token_lab.tool_select import ToolSelector
from tools_pool import HELD_OUT_QUESTIONS, HELD_OUT_V1, QUESTIONS, SPECS

RESULTS = pathlib.Path(__file__).resolve().parents[2] / "docs" / "validation-results"
SETS = [("tuned", QUESTIONS), ("held_out", HELD_OUT_QUESTIONS)]
VARIANTS = ["all", "hook3", "hook5", "hook3fb", "decision"]
LABELS = {
    "all": "all 33 tools",
    "hook3": "hook top-3",
    "hook5": "hook top-5",
    "hook3fb": "hook top-3 + fallback (<0.35: all)",
    "decision": "typed decision, 1 tool",
}
MIN_SCORE = 0.35  # fixed before the held-out set was extended; not tuned on it
V1 = {q for q, _ in HELD_OUT_V1}


def tools_called(agent) -> list[str]:
    return [b["toolUse"]["name"] for m in agent.messages for b in m.get("content", []) if isinstance(b, dict) and "toolUse" in b]


def build(variant, tools):
    from strands import Agent

    from semantic_hook import FallbackToolHook, LLMDecisionToolHook, SemanticToolHook, ToolCallCap
    from token_lab import get_model

    cap, hook = ToolCallCap(max_calls=5), None
    if variant == "hook3":
        hook = SemanticToolHook(tools, top_k=3, embedder=get_embedder())
    elif variant == "hook5":
        hook = SemanticToolHook(tools, top_k=5, embedder=get_embedder())
    elif variant == "hook3fb":
        hook = FallbackToolHook(tools, top_k=3, min_score=MIN_SCORE, embedder=get_embedder())
    elif variant == "decision":
        hook = LLMDecisionToolHook(tools)
    hooks = [cap] + ([hook] if hook else [])
    return Agent(model=get_model(), tools=tools, hooks=hooks, callback_handler=None), hook, cap


def question_digest() -> str:
    payload = [[q, e if isinstance(e, str) else list(e)] for _, qs in SETS for q, e in qs]
    return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def offline_report() -> dict:
    """Recall@k of the hashing selector and the fallback rate, per set. Needs no network and no strands."""
    emb = get_embedder()
    sel = ToolSelector(SPECS, emb)
    out = {"embedder": emb.name, "min_score": MIN_SCORE}
    for name, qs in SETS:
        r = {f"recall_at_{k}": list(recall_at_k(sel, qs, k)) for k in (1, 3, 5)}
        fb = [select_with_fallback(sel, q, 3, MIN_SCORE) for q, _ in qs]
        r["fallback_rate_top3"] = [sum(f for *_, f in fb), len(qs)]
        r["recall_top3_with_fallback"] = [
            sum(bool(set(expected_set(e)) & set(names)) for (_, e), (names, _, _) in zip(qs, fb)), len(qs)]
        out[name] = r
    return out


def build_summary(rows: list[dict]) -> dict:
    """Per set: per variant success/tokens/no-tool counts; paired comparisons vs ``all`` with verdicts."""
    out = {}
    for qset in ("held_out", "tuned"):
        sub = [r for r in rows if r["set"] == qset]
        if not sub:
            continue
        by_variant = summarize(sub)
        for v, x in by_variant.items():
            x["no_tool_called"] = sum(1 for r in sub if r["variant"] == v and r["tool_called"] == "no tool called")
            x["tokens_note"] = ("agent call only; the decision call reports no usage on OpenAI"
                                if v == "decision" else "agent call, MEASURED")
        comps = {}
        for v in by_variant:
            if v == "all" or "all" not in by_variant:
                continue
            # The decision variant's tokens leave out its own model call, so no token ratio is computed for it.
            pr = [dict(r, total_tokens=None) if r["variant"] == "decision" else r for r in sub]
            c = paired(pr, "all", v, key=("question",))
            c["verdict"] = verdict(c)
            comps[f"all->{v}"] = c
        out[qset] = {"by_variant": by_variant, "comparisons": comps}
    return out


def _f(x):
    return "n/a" if x is None else f"{x:,.0f}"


def print_summary(summary: dict) -> None:
    for qset, block in summary.items():
        print(f"\n{'HELD-OUT (quoted)' if qset == 'held_out' else 'TUNED (exploratory: descriptions were tuned on it)'}")
        print(f"{'Variant':<38}{'right k/n':>10}{'95% Wilson CI':>18}{'no tool':>8}{'median tok':>12}{'IQR':>18}{'min':>8}{'max':>8}")
        for v, x in block["by_variant"].items():
            s, t = x["success"], x["tokens"]
            ci = f"[{s['ci95'][0]:.2f}, {s['ci95'][1]:.2f}]"
            iqr = f"{_f(t.get('p25'))}-{_f(t.get('p75'))}" if t.get("n") else "n/a"
            print(f"{LABELS.get(v, v):<38}{s['successes']:>5}/{s['n']:<4}{ci:>18}{x['no_tool_called']:>8}"
                  f"{_f(t.get('median')):>12}{iqr:>18}{_f(t.get('min')):>8}{_f(t.get('max')):>8}")
        print("  paired vs all 33 tools:")
        for k, c in block["comparisons"].items():
            tr = (f"token ratio median {c['token_ratio_median']:.3f} CI [{c['token_ratio_ci95'][0]:.3f}, {c['token_ratio_ci95'][1]:.3f}]"
                  if "token_ratio_median" in c else "no token ratio")
            print(f"   {k}: pairs={c['pairs']} {c['success_table']} diff={c['success_diff_mean']:+.3f} "
                  f"CI [{c['success_diff_ci95'][0]:+.3f}, {c['success_diff_ci95'][1]:+.3f}]; {tr}\n       -> {c['verdict']}")
    print("\nTokens: MEASURED per request (event_loop_metrics.latest_agent_invocation). reps=1: temperature 0 repeats identical inputs.")


def load_record(path=None) -> dict:
    """Load the newest module02 eval record (or ``path``). Used by the notebook."""
    if path is None:
        path = sorted(RESULTS.glob("module02_tool-selection_*_eval_*.json"))[-1]
    return json.loads(pathlib.Path(path).read_text())


class EvalRecord:
    def __init__(self, env, offline, directory):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        model = "".join(c if c.isalnum() or c in "._-" else "_" for c in env["model"])
        self.path = directory / f"module02_tool-selection_{model}_eval_{stamp}.json"
        self.record = {"scenario": "module02_tool-selection_eval", "environment": env, "offline_recall": offline,
                       "questions": {n: [{"question": q, "expected": list(expected_set(e)),
                                          "origin": "tuned" if n == "tuned" else ("held_out_v1" if q in V1 else "held_out_new")}
                                         for q, e in qs] for n, qs in SETS},
                       "rows": [], "summary": {}, "complete": False}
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


def run_all(variants, save=True, offline=None):
    from semantic_hook import make_tools

    rec = None
    if save:
        env = environment_info(resolve_config(), 1)
        env.update({"reps": 1, "reps_note": "temperature 0 repeats identical inputs; trials are questions",
                    "variants": list(variants), "min_score": MIN_SCORE, "embedder_for_hook": get_embedder().name,
                    "questions": {n: len(qs) for n, qs in SETS}, "questions_sha256": question_digest(),
                    "tool_call_cap": 5,
                    "scoring": "correct = the FIRST tool called is one of the expected tools; 'no tool called' is not correct"})
        rec = EvalRecord(env, offline, RESULTS)
    tools = make_tools()
    rows = []
    for variant in variants:
        agent, hook, cap = build(variant, tools)  # one long-lived agent per variant for the whole question list
        for qset, questions in SETS:
            for question, expected in questions:
                agent.messages.clear()
                t0, err = time.time(), None
                try:
                    agent(question)
                except Exception as exc:
                    err = f"{type(exc).__name__}: {str(exc)[:120]}"
                u = invocation_usage(agent)  # this request only; accumulated_usage grows across requests
                called = tools_called(agent)
                exp = list(expected_set(expected))
                row = {
                    "variant": variant, "set": qset, "question": question, "expected": exp,
                    "origin": "tuned" if qset == "tuned" else ("held_out_v1" if question in V1 else "held_out_new"),
                    "tool_called": tool_called(called), "all_tools_called": called,
                    "correct": is_correct(called, expected),
                    "offered": (len(hook.last_selected) if hook else len(tools)),
                    "expected_was_offered": bool(set(exp) & set(hook.last_selected)) if hook else True,
                    "inputTokens": u["inputTokens"], "outputTokens": u["outputTokens"],
                    "totalTokens": u["totalTokens"], "total_tokens": u["totalTokens"], "cycles": u["cycles"],
                    "seconds": round(time.time() - t0, 1), "tool_call_cap_fired": cap.fired, "error": err, "rep": 1,
                }
                if variant == "hook3fb":
                    row["fell_back"] = hook.last_fell_back
                if variant == "decision":
                    du = hook.last_usage
                    row["decision_tokens"] = du.get("totalTokens") if du else None  # None = not reported, not 0
                    row["decision_chose"] = hook.last_selected
                rows.append(row)
                if rec:
                    rec.add(row)
                print(f"  {variant:<8}[{qset:<8}] {row['tool_called']:<30} {'ok ' if row['correct'] else 'NO '}"
                      f"{row['totalTokens']:>6} tok  {question[:46]}", flush=True)
    return rows, rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--no-save", action="store_true")
    ap.add_argument("--offline", action="store_true", help="only recall@k and fallback rate, no network")
    a = ap.parse_args()
    off = offline_report()
    print(f"Offline ({off['embedder']}):")
    for name, _ in SETS:
        print(f"  {name}: {json.dumps(off[name])}")
    if a.offline:
        raise SystemExit(0)
    print(describe())
    rows, rec = run_all(a.variants.split(","), save=not a.no_save, offline=off)
    summary = build_summary(rows)
    print_summary(summary)
    if rec:
        print(f"\nSaved {rec.finish()}")
