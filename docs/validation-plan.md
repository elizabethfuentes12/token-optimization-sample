# Validation plan: open-model runs

## Honest status

The techniques in this tutorial are ideas adapted from the author's public repositories. Their earlier numbers (in each `DEEP_DIVE.md` and `docs/images`) come from earlier runs on other models and are not reproduced here. This repository was validated only as follows:

- Offline suite (`pytest`): passes. It tests helpers, not model behavior.
- Wiring test against a FAKE local server: proves plumbing only.
- Real open-model runs for module 05 and module 07 only (see "Measured so far"). Modules 01, 02 (live), 03 and 04 (live) have NOT been run against a real model.

No AWS service is needed for any of this. Amazon Bedrock stays only as an optional `LLM_PROVIDER`.

## Protocol

For every claim "A uses fewer tokens than B":

1. Start an OpenAI-compatible server (Ollama, vLLM or llama.cpp) and set `LLM_PROVIDER`, `LLM_MODEL` in `.env`.
2. Run `python modules/06-open-model-lab/benchmark.py --runs 5` (or add a scenario using `token_lab.bench`).
3. The record stores: model, server version, date (UTC), N runs, temperature, Python, strands-agents and mcp versions, and per-run MEASURED input/output/total tokens, cycles, correctness, and any error. The API key is never stored.
4. Check that "Usage reported" is yes. A server that reports no usage gives zeros and proves nothing.
5. Claim a saving only if the ranges do not overlap AND correctness holds in both variants.
6. Commit the JSON under `docs/validation-results/` and add one row below. Never edit numbers by hand.

At temperature 0 on one machine repeated runs can be identical (zero spread). That shows repeatability, not that other models or servers behave the same.

## Measured so far

Environment (from the saved record, nothing estimated): Ollama 0.40.22 on Linux x86_64 (CPU), model `qwen2.5:3b` (Ollama id 357c53fb659c, pulled 2026-12-11), temperature 0, Python 3.11.15, strands-agents 1.69.0, mcp 1.30.0, N = 5 runs per variant, run date 2026-12-11. Record: [validation-results/flight-search-naive-vs-lean_qwen2.5_3b_20261211T235633Z.json](validation-results/flight-search-naive-vs-lean_qwen2.5_3b_20261211T235633Z.json).

| Variant | N | Total tokens (all 5 runs) | Correct | Usage reported |
|---|--:|--:|--:|:-:|
| naive tool output | 5 | 4,700 each | 0/5 | yes |
| lean tool output | 5 | 874 each | 5/5 | yes |

Reading: on this one small model, the naive variant used more tokens and the model did not return the correct offer in any run; the lean variant returned it in every run. This is one model, one scenario, one machine. It does not show the saving holds for other models, and the "naive was wrong" result is a property of a 3B model, not of the technique.

### Module 07: decision routing (measured 2026-12-12)

Environment (nothing estimated): Linux x86_64 container, 8 vCPU Intel Xeon Platinum 8488C, 30 GB RAM, no GPU; Python 3.11.15. Set: 24 requests from `modules/07-decision-routing/scenarios.py` (13 small, 11 large), labels written by the assistant from one rule and NOT yet reviewed by the owner. N = 3 passes per router (72 decisions).

- Decider: `StrandsAgents/strands-decider-E2B-gemma4-v2-2611`, revision `eca68159a790d1e7ff93559d166dc3fbe24d5975`, bf16 on CPU, strands-decider 0.4.0, torch 2.15.0+cpu, transformers 5.27.1. Record: [validation-results/routing_decider-E2B-gemma4-v2-2611_20261212T002549Z.json](validation-results/routing_decider-E2B-gemma4-v2-2611_20261212T002549Z.json). Separately measured: peak resident memory 4.2 GB after loading and one decision (`resource.getrusage`), load 4.7 s from local disk, first decision 9.6 s (warm-up).
- LLM router: `strands.LLMDecisionModel` on `qwen2.5:3b` (Ollama 0.40.22, id 357c53fb659c), temperature 0, strands-agents 1.69.0. Record: [validation-results/routing_llmdecision-qwen2.5_3b_20261212T003100Z.json](validation-results/routing_llmdecision-qwen2.5_3b_20261212T003100Z.json).

| Router | Decisions | Correct | Under-routed | Over-routed | Mean s per decision | Routing tokens |
|---|--:|--:|--:|--:|--:|--:|
| decider E2B v2 | 72 | 69 | 3 | 0 | 0.36 | 8,238 (engine-reported) |
| LLMDecisionModel, qwen2.5:3b | 72 | 41 | 27 | 4 | 1.88 | not reported (0) |
| always large (no routing) | 72 | n/a | 0 | 39 | n/a | n/a |

Reading: the 3 decider misses are one request repeated three times (confidence 0.86). The rule router scores 24/24 because it was written while looking at the labels, so it is not a result. The token saving downstream of routing (large-model tokens not spent on `small` requests) has NOT been measured; run module 05 on a `small` request to measure it.

## Planned matrix (empty until run)

| Module / scenario | Model | Server + version | Date | N | Result record | Notes |
|---|---|---|---|--:|---|---|
| 01 context overflow (pointer store) | | | | | | |
| 02 tool selection (live) | | | | | | |
| 03 reasoning loops (debounce) | | | | | | |
| 04 MCP async handle | | | | | | |
| 05 flight search naive vs lean | a second, larger model | | | | | |
| 06 lab with another model | | | | | | |
| 07 routing on a real laptop (decider E2B and gemma4:e2b) | | | | | | NOT RUN |
| 07 downstream tokens saved per `small` route | | | | | | NOT RUN |
