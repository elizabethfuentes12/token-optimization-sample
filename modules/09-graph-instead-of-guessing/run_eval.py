"""Module 09 EVALUATION (docs/evaluation-standard.md): vector RAG vs a graph in Relate, same agent, same questions.

    python run_eval.py --seeds 12 --save ../../docs/validation-results     # the record behind the README table
    python run_eval.py --seeds 3 --seed-start 9001 --tag pilot --save /tmp  # pilot on DEV seeds (never quoted)
    python run_eval.py --reanalyse ../../docs/validation-results/<record>.json   # recompute the analysis, no model calls

Design: each seed generates one hotel world (6 cities, 6 to 9 hotels each) and six questions, one per kind (lookup as the
control, then count_filter, cheapest, avg_rate, none_match, cities_without). Four variants answer the SAME 6 x seeds
trials: vector (top-5 chunks), vector_k20 (top-20), graph (harness-written Cypher templates), graph_cypher (the model
writes read-only Cypher). The grader is deterministic and the truth comes from the generated facts, in Python.
Tuning (tool docstrings, system prompt, question wording) used DEV seeds 9001 to 9003 only; the evaluation seeds are 1 to 12.

Token budget: about 0.5k to 2k tokens per vector trial (k = 5), 2k to 4k at k = 20, about 1.2k for graph, about 2k for
graph_cypher. 12 seeds x 6 questions x 4 variants = 288 trials, roughly 0.5M to 0.7M tokens (about 25 minutes, sequential).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts"))

from token_lab import m09_helpers as M  # noqa: E402
from token_lab.bench import IncrementalRecord, environment_info, round_floats  # noqa: E402
from token_lab.stats import paired, summarize, verdict  # noqa: E402

VARIANTS = ("vector", "vector_k20", "graph", "graph_cypher")
# The headline is vector -> graph. The others show what the cheap fix (more chunks) and the freer tool (model-written Cypher) do.
COMPARISONS = (("vector", "graph"), ("vector_k20", "graph"), ("vector", "vector_k20"), ("graph", "graph_cypher"), ("vector", "graph_cypher"))
EVAL_SEEDS_START = 1
DEV_SEEDS = (9001, 9002, 9003)


def run_trial(store, variant: str, question: dict, hotels, temperature=None) -> dict:
    from strands import Agent
    from token_lab import get_model, usage_from_result
    from hotel_tools import SYSTEM, K, coverage, make_trial_tools

    tools, trace = make_trial_tools(store, variant)
    agent = Agent(model=get_model(temperature=temperature), system_prompt=SYSTEM, tools=tools, callback_handler=None)
    result = agent(question["question"])
    answer = str(result)
    u = usage_from_result(result)
    g = M.grade_answer(question, answer, hotels)
    row = {**g, "answer": answer, "total_tokens": u.get("totalTokens"), "input_tokens": u.get("inputTokens"),
           "output_tokens": u.get("outputTokens"), "cycles": u.get("cycles"), "tool_calls": trace["calls"], "tool_errors": trace["errors"], "tool_capped": trace["capped"]}
    if variant in K:
        row["coverage"] = coverage(trace, question["needed"])
    return row


def analyse(rows: list[dict], variants) -> dict:
    from seed_sign_test import sign

    out = {"per_variant": summarize(rows), "paired": {}, "seed_sign_test": {}}
    for a, b in COMPARISONS:
        if a in variants and b in variants:
            c = paired(rows, a, b)
            c["verdict"] = verdict(c)
            out["paired"][f"{a}->{b}"] = c
            s = sign(rows, a, b)
            out["seed_sign_test"][f"{a}->{b}"] = {k: v for k, v in s.items() if k != "majority"} | {"majority_informational": s["majority"]}
    kinds = [k for k in M.KINDS if any(r["kind"] == k for r in rows)]
    out["by_kind"] = {k: {v: f"{sum(r['correct'] for r in rows if r['variant'] == v and r['kind'] == k)}/"
                          f"{sum(1 for r in rows if r['variant'] == v and r['kind'] == k)}" for v in variants} for k in kinds}
    out["failure_reasons"] = {v: {w: sum(1 for r in rows if r["variant"] == v and not r["correct"] and r.get("why") == w)
                                  for w in sorted({r.get("why") for r in rows if not r["correct"] and r.get("why")})} for v in variants}
    out["retrieval"] = {v: _retrieval(rows, v) for v in variants if any("coverage" in r for r in rows if r["variant"] == v)}
    return out


def _retrieval(rows, v) -> dict:
    rs = [r for r in rows if r["variant"] == v and r.get("coverage") is not None]
    full = [r for r in rs if r["coverage"] >= 1.0]
    return {"trials": len(rs), "all_needed_hotels_retrieved": len(full),
            "correct_when_complete": f"{sum(r['correct'] for r in full)}/{len(full)}",
            "correct_when_incomplete": f"{sum(r['correct'] for r in rs if r['coverage'] < 1.0)}/{len(rs) - len(full)}"}


def regrade(rec: dict) -> int:
    """Re-grade every stored answer with the CURRENT grader (no model calls). The questions are regenerated from the seed
    and must equal the stored ones, so the truth cannot drift. Returns how many rows changed their ``correct`` flag."""
    worlds = {}
    changed = 0
    for r in rec["rows"]:
        if r.get("why") == "exception":
            continue
        s = r["seed"]
        if s not in worlds:
            w = M.generate_world(s)
            qs = M.make_questions(s, w)
            stored = rec["questions"][str(s)]
            assert [{k: v for k, v in q.items() if k != "needed"} for q in qs] == stored, f"seed {s}: stored questions differ from the generator"
            worlds[s] = (w, {q["kind"]: q for q in qs})
        w, qs = worlds[s]
        g = M.grade_answer(qs[r["kind"]], r["answer"], w.hotels)
        changed += g["correct"] != r["correct"]
        r.update(g)
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--seed-start", type=int, default=EVAL_SEEDS_START)
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--scenario", default="module09_graph-instead-of-guessing")
    ap.add_argument("--tag", default="eval", help="file tag; 'eval' only for the evaluation record (pilots use another tag)")
    ap.add_argument("--temperature", type=float, default=None)
    ap.add_argument("--save", default=str(ROOT / "docs" / "validation-results"))
    ap.add_argument("--reanalyse", help="record path: recompute the analysis from its rows, no model calls")
    ap.add_argument("--regrade", help="record path: re-grade the stored answers with the current grader, then recompute the analysis")
    a = ap.parse_args()
    if a.reanalyse or a.regrade:
        p = Path(a.reanalyse or a.regrade)
        rec = json.loads(p.read_text())
        if a.regrade:
            n = regrade(rec)
            rec["regrade"] = {"rows_changed": n, "note": "answers re-graded with the final grader (cities_without counts any known city); raw answers unchanged"}
            print("rows whose correct flag changed:", n)
        variants = [v for v in VARIANTS if any(r["variant"] == v for r in rec["rows"])]
        rec["stats"] = analyse(rec["rows"], variants)
        p.write_text(json.dumps(round_floats(rec), indent=2) + "\n")
        print("reanalysed", p)
        return
    from hotel_graph import HotelStore
    from hotel_tools import MAX_TOOL_CALLS
    from token_lab import resolve_config
    from token_lab.llm import load_env

    load_env()
    seeds = list(range(a.seed_start, a.seed_start + a.seeds))
    env = environment_info(resolve_config(), a.seeds)
    if a.temperature is not None:
        env["temperature"] = a.temperature
    import relate
    env.update({"seeds": seeds, "questions_per_seed": len(M.KINDS), "kinds": list(M.KINDS), "variants": a.variants,
                "relate_db": relate.__version__, "embedder": "token_lab.HashingEmbedder(dim=512, ngram=(3, 4))", "dev_seeds": list(DEV_SEEDS),
                "top_k": {"vector": 5, "vector_k20": 20}, "max_tool_calls": MAX_TOOL_CALLS})
    rec = IncrementalRecord(a.scenario, env, a.save, file_tag=a.tag)
    rec.record["questions"] = {}
    print("saving to", rec.path)
    for s in seeds:
        world = M.generate_world(s)
        questions = M.make_questions(s, world)
        rec.record["questions"][str(s)] = [{k: v for k, v in q.items() if k != "needed"} for q in questions]
        store = HotelStore(world)
        try:
            for q in questions:
                for v in a.variants:
                    try:
                        r = run_trial(store, v, q, world.hotels, a.temperature)
                    except Exception as exc:  # recorded, never hidden
                        r = {"correct": False, "why": "exception", "error": f"{type(exc).__name__}: {exc}"[:300]}
                    r.setdefault("totalTokens", r.get("total_tokens") or 0)  # IncrementalRecord's summary reads this key
                    r.update({"variant": v, "seed": s, "size": q["index"], "rep": 0, "kind": q["kind"], "qid": q["qid"]})
                    rec.add(r)
                    print(s, q["kind"], v, "correct" if r["correct"] else "WRONG", r.get("total_tokens"), r.get("error", ""), flush=True)
        finally:
            store.close()
    rec.record["stats"] = analyse(rec.record["rows"], a.variants)
    rec.finish()
    print("saved", rec.path)


if __name__ == "__main__":
    main()
