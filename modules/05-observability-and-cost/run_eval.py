"""Module 05/06 EVALUATION (docs/evaluation-standard.md): seeded offer sets, three tool variants, paired.

    python run_eval.py --seeds 12 --save ../../docs/validation-results                       # module 05 record
    LLM_MODEL=gpt-6.2-sol python run_eval.py --scenario module06_second-model ...                  # module 06 second model
    python run_eval.py --scenario module06_second-model --temperature 0.7 ...                # module 06 spread

Each seed gives three queries (standard, near-tie, tie-or-currency-trap) on a freshly generated offer set (6 to 24
offers). Every variant runs the SAME trials. The grader checks the offer id AND the USD price against Python ground truth.
Token budget: naive about 1k to 7k per trial (grows with offers), lean about 600, cheapest about 500, so roughly
36 trials x 3 variants = about 0.2M tokens per model.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from local_tools import grade_cheapest, make_trial_tools, trial_spec  # noqa: E402
from token_lab import get_model, resolve_config, usage_from_result  # noqa: E402
from token_lab.bench import IncrementalRecord, environment_info  # noqa: E402
from token_lab.llm import load_env  # noqa: E402
from token_lab.stats import paired, summarize, verdict  # noqa: E402

VARIANTS = ("naive", "lean", "cheapest")
COMPARISONS = (("naive", "lean"), ("naive", "cheapest"), ("lean", "cheapest"))
SYSTEM = "You are a travel assistant. Use the tool, then answer concisely."


def prompt_for(route) -> str:
    return (f"Find flights from {route[0]} to {route[1]} on {route[2]} and tell me the offer_id of the cheapest one "
            "and its price in USD. Answer in one sentence.")


def run_trial(variant: str, spec: dict, temperature: float | None) -> dict:
    from strands import Agent

    tools = make_trial_tools(spec["offers"])
    agent = Agent(model=get_model(temperature=temperature), system_prompt=SYSTEM, tools=[tools[variant]], callback_handler=None)
    result = agent(prompt_for(spec["route"]))
    answer = str(result)
    u = usage_from_result(result)
    return {**grade_cheapest(answer, spec), "answer": answer, "total_tokens": u.get("totalTokens"),
            "input_tokens": u.get("inputTokens"), "output_tokens": u.get("outputTokens"), "cycles": u.get("cycles")}


def analyse(rows: list[dict], variants) -> dict:
    out = {"per_variant": summarize(rows), "paired": {}}
    for a, b in COMPARISONS:
        if a in variants and b in variants:
            c = paired(rows, a, b)
            c["verdict"] = verdict(c)
            out["paired"][f"{a}->{b}"] = c
    out["by_kind"] = {k: {v: f"{sum(r['correct'] for r in rows if r['variant'] == v and r['kind'] == k)}/"
                          f"{sum(1 for r in rows if r['variant'] == v and r['kind'] == k)}" for v in variants}
                      for k in sorted({r["kind"] for r in rows})}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--scenario", default="module05_cost-report")
    ap.add_argument("--temperature", type=float, default=None)
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--save", default=str(HERE.parent.parent / "docs" / "validation-results"))
    a = ap.parse_args()
    load_env()
    env = environment_info(resolve_config(), a.seeds)
    if a.temperature is not None:
        env["temperature"] = a.temperature
    seeds = list(range(1, a.seeds + 1))
    env.update({"seeds": seeds, "queries_per_seed": 3, "variants": a.variants})
    rec = IncrementalRecord(a.scenario, env, a.save, file_tag="eval")
    rec.record["trials"] = {f"{s}-{q}": {k: v for k, v in trial_spec(s, q).items() if k != "offers"} for s in seeds for q in range(3)}
    print("saving to", rec.path)
    for s in seeds:
        for q in range(3):
            spec = trial_spec(s, q)
            for v in a.variants:
                try:
                    r = run_trial(v, spec, a.temperature)
                except Exception as exc:  # recorded, never hidden
                    r = {"id_ok": False, "price_ok": False, "correct": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
                r.setdefault("totalTokens", r.get("total_tokens") or 0)
                r.update({"variant": v, "seed": s, "size": q, "rep": 0, "kind": spec["kind"], "n_offers": spec["n_offers"]})
                rec.add(r)
                print(s, q, spec["kind"], v, "correct" if r["correct"] else "WRONG", r.get("total_tokens"), r.get("error", ""), flush=True)
    rec.record["stats"] = analyse(rec.record["rows"], a.variants)
    rec.finish()
    print("saved", rec.path)


if __name__ == "__main__":
    main()
