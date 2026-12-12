# Validation plan: open-model runs

## Honest status

The techniques in this tutorial are ideas adapted from the author's public repositories. Their earlier numbers (in each `DEEP_DIVE.md` and `docs/images`) come from earlier runs on other models and are not reproduced here. This repository was validated only as follows:

- Offline suite (`pytest`): passes. It tests helpers, not model behavior.
- Wiring test against a FAKE local server: proves plumbing only.
- One real open-model run, module 05 scenario only (see "Measured so far"). Modules 01, 02 (live), 03 and 04 (live) have NOT been run against a real model.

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

## Planned matrix (empty until run)

| Module / scenario | Model | Server + version | Date | N | Result record | Notes |
|---|---|---|---|--:|---|---|
| 01 context overflow (pointer store) | | | | | | |
| 02 tool selection (live) | | | | | | |
| 03 reasoning loops (debounce) | | | | | | |
| 04 MCP async handle | | | | | | |
| 05 flight search naive vs lean | a second, larger model | | | | | |
| 06 lab with another model | | | | | | |
| 05 or 06, optional instructor demo | Amazon Ergo (vLLM/SGLang or Bedrock) | | | | | NOT RUN. Left empty on purpose. See open-models.md |
