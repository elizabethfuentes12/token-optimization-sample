# AGENTS.md

## What this is

A 3-hour PyCon-style tutorial repository on token economics for Python AI agents. It consolidates the author's public repositories (see `docs/sources.md`) into 8 modules (00 to 07). Framing: build a harness that controls agents deterministically in code and saves tokens, not better prompts. Each module has an offline part (pure Python, no key) and a live part (real agent, OpenAI by default, open models optional).

## Structure

```text
src/token_lab/   llm.py (get_model, provider config), tokens.py (count_tokens, usage_from_result, TokenLedger),
                 pointer_store.py, debounce.py, embeddings.py, tool_select.py, bench.py (validation records)
modules/NN-*/    README.md, offline_demo.py or notebook Part A, live notebook/script, exercise
                 01, 03, 04 keep original files plus DEEP_DIVE.md (original README); 02, 05, 06, 07 are new code (05 = cost report, 06 = open-model lab, 07 = decision routing: scenarios.py labeled set, routers.py rule/llm/decider, run_routing.py)
solutions/       exercise solutions, covered by tests/test_solutions.py and tests/test_routing.py (07_confidence_gate.py)
tests/           offline pytest suite; fake_openai_server.py + test_live_wiring.py (wiring smoke test, also exercises 06 benchmark.py, needs strands-agents); scripted_model.py + test_hooks_mechanism.py (module 03 hooks driven by a scripted fake model: MECHANISM test, not model behavior); test_harness_fixes.py (IncrementalRecord, usage_or_estimate, cost_usd, tokens_to_cost, check_setup message, module 04 job read twice)
scripts/check_setup.py   setup check, --live makes one model call
scripts/tokens_to_cost.py   converts the MEASURED tokens of a saved record into USD for a metered model (prices given by the user, none hard-coded)
docs/            open-models.md (laptop model tiers, Strands Decider, short Ergo note), strands-harness-features.md, validation-plan.md, validation-results/, credits.md, instructor-guide.md, sources.md, pycon-notes.md, images/
```

## Commands

```bash
pip install -e .                    # offline helpers, standard library only
pip install -r requirements.txt     # live demos (strands-agents[openai], mcp<2, jupyter, tiktoken)
python scripts/check_setup.py [--live]
pytest                              # offline, about 1 s (pythonpath=src, no install needed)
cd modules/01-context-overflow && python offline_demo.py
cd modules/04-mcp-async && python offline_demo.py     # about 30 s, local MCP server
cd modules/07-decision-routing && python run_routing.py   # offline rule router; --routers llm,decider for live (decider: pip install strands-decider, 10.3 GB download)
```

Live notebooks and scripts must be run from inside their module directory (they import sibling files).

## Environment variables (see `.env.example`; never commit `.env`)

`LLM_PROVIDER` (openai default, ollama, vllm, llamacpp, hf, openai_compatible, bedrock), `LLM_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY` or `OPENAI_API_KEY`, `LLM_TEMPERATURE` (default 0), `EMBED_PROVIDER`, `EMBED_MODEL`, `EMBED_BASE_URL`, `PRICE_IN_PER_MTOK`, `PRICE_OUT_PER_MTOK`, `DECIDER_MODEL` (module 07, repo id or local folder).

## Audience and key handling

- Audience is ADVANCED (confirmed by the user). Assume solid Python, async, and prior LLM tool-calling. Do not add basics; add stretch exercises instead. Total stays 180 minutes.
- `OPENAI_API_KEY` is read from the environment or `.env` (`token_lab.llm.load_env`, real env vars win). `.env` is git-ignored; `.env.example` holds only a placeholder, which counts as missing. `check_setup.py` reports a missing key clearly and never prints it. Never commit, log or show a key.
- Credits: none confirmed. See `docs/credits.md` before promising any to attendees. GitHub Models is retired.

## Conventions and gotchas

- All model construction goes through `token_lab.get_model()`. Do not hard-code `OpenAIModel` in modules.
- MEASURED (provider usage) and ESTIMATED (`count_tokens`) numbers must be labelled and never mixed.
- Never write a measured result into prose unless a run produced it. READMEs state what to measure, not invented outcomes. Numbers inside `DEEP_DIVE.md` and `docs/images` are the author's earlier runs.
- `mcp` is pinned `<2`: module 04 imports `mcp.server.FastMCP`, which is not available in mcp 2.x.
- PyCon rules shaped the design: no mandatory paid tools, no large pre-installs, offline-capable. Keep every new module's offline part working with only the standard library.
- PyCon rejects LLM-written proposals. Do not generate proposal text in this repo.
- Notebooks: tool table in cell 0, print token usage, run real before/after comparisons, no invented numbers.
- Style: no em dashes in prose, inclusive language, TRK params (`?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el`) on AWS, Strands and Kiro links in READMEs.
- License MIT-0, `Copyright Amazon`; keep LICENSE, CONTRIBUTING and CODE_OF_CONDUCT.

## Current state

Offline `pytest` (36 tests; the hook mechanism and wiring tests need strands-agents, mcp tests need mcp) verified. `tests/test_live_wiring.py` runs a real Strands agent against a FAKE local server, so it proves wiring only. Real-model runs, all on a CPU sandbox (8 vCPU Xeon 8488C, 30 GB RAM, no GPU, not a laptop, shared with other jobs) with Ollama 0.40.22, strands-agents 1.69.0, mcp 1.30.0: modules 00 (7b), 01 (3b, N=3, num_ctx 32768), 02 (3b, 10 questions x 3), 03 (3b, N=1, PARTIAL), 04 (3b, N=3), 05/06 (3b and 7b, N=5), 07 routing. Records are in `docs/validation-results/`, the matrix with exact N, model ids and caveats is in `docs/validation-plan.md`. Never write numbers that no record supports.

Results to state plainly: module 03's loop did NOT reproduce on qwen2.5:3b (hooks blocked 0 calls, no saving claimed; the hook mechanism is covered only by the scripted-model test); module 04's handle pattern saves tool blocking time (15 s to 0.01 s), not tokens (about 4,354 vs 965 tokens); module 01's naive baseline needs Ollama `num_ctx` 32768 (default 4096 truncates it); 05/06 naive on 7b was truncated at 4096. The thesis "a well-built harness matters more than model size" is supported only for modules 05/06 (3b and 7b) and 02, one model family; do not write "model size does not matter".

Changes made after the live runs (why): `benchmark.py` saves after every row via `token_lab.bench.IncrementalRecord` (a 7b run timed out before it could save); module 04 `check_job_status` no longer deletes a COMPLETED job; module 01 prints server-reported tokens via `token_lab.usage_or_estimate` (it printed chars/4 estimates) and the num_ctx reminder; `check_setup.py` no longer says an API key is set for Ollama; module 03 test script defines `PERSISTENT_PROMPT` and `BUDGET_QUERY` (were NameErrors); `scripts/tokens_to_cost.py` and `token_lab.cost_usd` convert measured tokens to USD for metered models.

Model policy: laptop-runnable models are the recommended path for live content; `qwen2.5:3b` is the Ollama default in `token_lab.llm` (was `llama3.2`). OpenAI `gpt-4o-mini` stays the default external provider. Laptop tier sizes in `docs/open-models.md` come from Ollama tag pages and model cards; only qwen2.5:3b and decider E2B were measured. Amazon Ergo is only a short license-quoted note (usable, 626 GB, not for laptops) and is in no default or recommended path. The decider E2B is optional (10.3 GB); module 07 falls back to the rule router or an Ollama model.

Gotchas: `LLMDecisionModel` on Ollama returned no usage (token column 0, no claim). In a sandboxed shell, a backgrounded `ollama serve` dies when the command ends; start it in the same command as the run. The 07 labels are not owner-reviewed. The 07 rule router was tuned on the labels, so its 24/24 is not a result.

Timings: 15/25/25/25/20/20/20/20 + 10 min break = 180. Earlier: semantic cache module removed (AWS-dependent), module 05 cost report, module 06 open-model lab. No required path uses AWS; Bedrock is only an optional `LLM_PROVIDER`.

### Live run on OpenAI gpt-4o-mini (2026-12-13, branch `fix/notebook-model-and-live-run`)

Every notebook and live script was run against `gpt-4o-mini` (temperature 0); the executed notebooks keep their outputs as a fallback for the room. Old branches were deleted and `main` is now the GitHub default branch.

Fixes made because the live run failed: `03-reasoning-loops/test_reasoning_loops.ipynb` used `MODEL` without defining it (NameError in every live cell); `04-mcp-async/test_mcp_timeout.ipynb` setup cell was truncated (IndentationError, no `create_mcp_agent`); `01-context-overflow/test_context_overflow.py` crashed with `KeyError: 'source'` and measured test 1 with an estimate and test 2 with server usage (now both use `usage_or_estimate`).

Measured on gpt-4o-mini (server-reported totals): 01 naive 11,668 vs pointer 1,014 tokens; 01 swarm 4,193 (3 turns 8,531); 02 all 33 tools 2,394 vs top-3 358 (offline recall top_k=3 10/10); 03 ambiguous 660, debounce 646, clear states 529, LimitToolCounts 1,145 with 2 calls blocked: the loop did NOT reproduce on gpt-4o-mini either (2 calls without a guard), so module 03 cannot claim a saving from the debounce hook; 04 slow 16.8 s vs handle 3.4 s, but the handle used 2,842 tokens vs 600 (time saved, tokens spent); 05 and 06 naive 3,960 vs lean 586, identical in all 3 and 5 runs, 5/5 correct (`docs/validation-results/flight-search-naive-vs-lean_gpt-4o-mini_*.json`); 07 rule router 24/24 (it was written against these 24 scenarios), LLM router 46/72 with 26 over-routed and routing tokens 0 because `LLMDecisionModel` returned no usage on OpenAI as well. The Decider router was not run (local model, 10.3 GB).
