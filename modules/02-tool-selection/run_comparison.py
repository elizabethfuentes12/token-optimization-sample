"""Live comparison, module 02: all 33 tools vs a hook that keeps the top-3 vs (optional) a typed decision.

For EVERY question (10 original + 9 held-out), N runs per variant, it records: the tool the agent called (or
"no tool called"), whether it was the expected tool, and MEASURED total tokens. One long-lived agent per variant
and run; the conversation is cleared between questions so each request is independent, while the hook still
rewrites the registry of the same agent object every time.

    python run_comparison.py                       # N=3, all three variants, saves a JSON record
    python run_comparison.py --runs 1 --variants all,hook --no-save
    EMBED_PROVIDER=openai python run_comparison.py  # hook with a real embedding model instead of the hashing one

Record: docs/validation-results/module02_tool-selection_<model>_<UTC timestamp>.json. Run from inside this folder.
"""

import argparse
import os
import pathlib
import time

os.environ.setdefault("OTEL_SDK_DISABLED", "true")
import logging
import warnings

logging.getLogger("opentelemetry").setLevel(logging.CRITICAL)
warnings.filterwarnings("ignore", message="Failed to detach context")

from dotenv import load_dotenv

load_dotenv()

from strands import Agent

from semantic_hook import LLMDecisionToolHook, SemanticToolHook, ToolCallCap, make_tools
from token_lab import describe, get_embedder, get_model, resolve_config
from token_lab.bench import IncrementalRecord, environment_info
from token_lab.m02_helpers import invocation_usage, is_correct, recall_at_k, summarize_rows, tool_called
from token_lab.tool_select import ToolSelector
from tools_pool import HELD_OUT_QUESTIONS, QUESTIONS, SPECS

RESULTS = pathlib.Path(__file__).resolve().parents[2] / "docs" / "validation-results"
SETS = [("tune", QUESTIONS), ("held_out", HELD_OUT_QUESTIONS)]
LABELS = {"all": "all 33 tools", "hook": "hook top-3 (SemanticToolHook)", "decision": "typed decision, 1 tool"}


def tools_called(agent) -> list[str]:
    return [b["toolUse"]["name"] for m in agent.messages for b in m.get("content", []) if isinstance(b, dict) and "toolUse" in b]


def build(variant, tools):
    cap, hook = ToolCallCap(max_calls=5), None
    if variant == "hook":
        hook = SemanticToolHook(tools, top_k=3, embedder=get_embedder())
    elif variant == "decision":
        hook = LLMDecisionToolHook(tools)
    hooks = [cap] + ([hook] if hook else [])
    return Agent(model=get_model(), tools=tools, hooks=hooks, callback_handler=None), hook, cap


def run_all(variants, runs, save=True):
    rec = None
    if save:
        env = environment_info(resolve_config(), runs)
        env["questions"] = {name: len(qs) for name, qs in SETS}
        env["embedder_for_hook"] = get_embedder().name
        env["top_k"] = 3
        rec = IncrementalRecord("module02_tool-selection", env, RESULTS)
    tools = make_tools()
    rows = []
    for variant in variants:
        for run in range(1, runs + 1):
            agent, hook, cap = build(variant, tools)  # one long-lived agent for the whole question list
            for qset, questions in SETS:
                for question, expected in questions:
                    agent.messages.clear()
                    t0 = time.time()
                    err = None
                    try:
                        result = agent(question)
                    except Exception as exc:
                        result, err = None, f"{type(exc).__name__}: {str(exc)[:120]}"
                    u = invocation_usage(agent)  # this request only; accumulated_usage grows across requests
                    called = tools_called(agent)
                    row = {
                        "variant": variant, "run": run, "set": qset, "question": question, "expected": expected,
                        "tool_called": tool_called(called), "all_tools_called": called,
                        "correct": is_correct(called, expected),
                        "offered": (len(hook.last_selected) if hook else len(tools)),
                        "expected_was_offered": (expected in hook.last_selected) if hook else True,
                        "inputTokens": u["inputTokens"], "outputTokens": u["outputTokens"],
                        "totalTokens": u["totalTokens"], "cycles": u["cycles"], "seconds": round(time.time() - t0, 1),
                        "tool_call_cap_fired": cap.fired, "error": err,
                    }
                    if variant == "decision":
                        du = hook.last_usage
                        # None = the decision call reported no usage ("not reported"), which is not 0 tokens.
                        row["decision_tokens"] = du.get("totalTokens") if du else None
                        row["decision_chose"] = hook.last_selected
                    rows.append(row)
                    if rec:
                        rec.add(row)
                    print(f"  {variant:<8} run {run} [{qset:<8}] {tool_called(called):<30} "
                          f"{'ok ' if row['correct'] else 'NO '} {row['totalTokens']:>6} tok  {question[:42]}", flush=True)
    return rows, rec


def offline_recall():
    out = {}
    emb = get_embedder()
    sel = ToolSelector(SPECS, emb)
    for name, qs in SETS:
        out[name] = {f"top_{k}": list(recall_at_k(sel, qs, k)) for k in (1, 3, 5)}
    return emb.name, out


def print_report(rows):
    s = summarize_rows(rows)
    print(f"\n{'Variant':<32}{'Set':<10}{'N':>4}{'Correct':>10}{'No tool':>9}{'Mean tokens':>13}")
    for v, sets in s.items():
        for qset, x in sets.items():
            mt = f"{x['mean_total_tokens']:,.0f}" if x["mean_total_tokens"] is not None else "not reported"
            print(f"{LABELS[v]:<32}{qset:<10}{x['n']:>4}{x['correct']:>6}/{x['n']:<3}{x['no_tool_called']:>9}{mt:>13}")
    dec = [r for r in rows if r["variant"] == "decision"]
    if dec:
        n_rep = sum(1 for r in dec if r.get("decision_tokens") is not None)
        print(f"\nDecision call usage reported in {n_rep}/{len(dec)} rows (the table's tokens are the agent call only).")
    print("Tokens: MEASURED, server-reported. Correct = the FIRST tool called is the expected one.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--variants", default="all,hook,decision")
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    print(describe())
    emb_name, off = offline_recall()
    print(f"Offline recall ({emb_name}):", off, "\n")
    rows, rec = run_all(a.variants.split(","), a.runs, save=not a.no_save)
    print_report(rows)
    if rec:
        rec.record["offline_recall"] = {"embedder": emb_name, **off}
        rec.record["per_question_summary"] = summarize_rows(rows)
        print(f"\nSaved {rec.finish()}")
