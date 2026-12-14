# AGENTS.md

## What this is

A 3-hour PyCon-style tutorial repository: "Build better AI agents in Python". The harness (code around the model: pointers, tool filters, hooks, guards, validators, typed decisions) makes answers more deterministic, and saves tokens when it applies. Correctness first, tokens second. It consolidates the author's public repositories (see `docs/sources.md`) into 9 modules (00 to 08). Each module has an offline part (pure Python, no key; module 04 needs `requirements.txt`) and a live part (real agent). OpenAI `gpt-4o-mini` is the default and the tested path in this phase; open models on a laptop (Ollama) are the next phase.

State plainly where the harness costs tokens (modules 04 and 08) or saved nothing (module 03 debounce, module 07 routing).

## The 4 blocks (3 hours of teaching; the break is outside the 180 minutes)

| Block | Min | Modules |
|---|--:|---|
| A. What a harness is and how to measure it | 30 | 00, 05, idea of 06 |
| B. Show the model less | 60 | 01, 02 |
| C. Decide and check in code | 60 | 03, 08, 07, 04 as a short demo |
| D. Prove it and apply it | 30 | 06 (spread, second model), then apply one technique to your own agent |

Order to follow: 00, 05, 01, 02, 03, 08, 07, 04, 06. Module 08 keeps the number 08; the blocks define the order. Module READMEs state their full length (15 to 25 minutes); `docs/instructor-guide.md` has per-block minutes, buffers and what to pre-record.

## Structure

```text
src/token_lab/   llm.py (get_model, provider config), tokens.py (count_tokens, usage_from_result, TokenLedger),
                 pointer_store.py, debounce.py, embeddings.py (HashingEmbedder), tool_select.py, bench.py (IncrementalRecord, environment_info),
                 m01_helpers.py (ONE seeded log generator, ground_truth, answer_correct; stdlib only),
                 m02_helpers.py (last user message, recall@k, first tool called, per-request usage, summaries),
                 m03_helpers.py (executed vs blocked from message history, completeness heuristics),
                 m04_helpers.py (grades a final answer against what the tools returned), validate.py (module 08 rules: validate_booking, verify_confirmation)
modules/NN-*/    README.md, offline part, live notebook/script, exercise
  00-setup-and-token-basics/   00_token_basics.ipynb
  01-context-overflow/         variants.py (4 agents, run_variant), native_tools.py (plain fetch + count_errors_by_service),
                               test_native_pointer.py (ContextOffloader details), tools.py (manual pointer + Swarm tools),
                               test_context_overflow.py (N runs, record), offline_demo.py, swarm_demo.py, notebooks, DEEP_DIVE.md
  02-tool-selection/           tools_pool.py (33 tools, QUESTIONS 10 tuned, HELD_OUT_QUESTIONS 9), semantic_hook.py (SemanticToolHook,
                               LLMDecisionToolHook, ToolCallCap), run_comparison.py, 02_tool_selection.ipynb
  03-reasoning-loops/          tools.py (seeded prices, tools.seed(n)), hooks.py (DebounceHook, LimitToolCounts),
                               loop_scripted_model.py (scripted fake model for Part A), test_reasoning_loops.py, offline_demo.py, notebook, DEEP_DIVE.md
  04-mcp-async/                mcp_server.py (start_long_job scenarios ok/fail/hang, check_job_status with wait_seconds, terminal states COMPLETED/FAILED/TIMED_OUT),
                               test_mcp_timeout.py, offline_demo.py, notebook, DEEP_DIVE.md
  05-observability-and-cost/   local_tools.py (naive/lean/cheapest, check_answer id AND price), run_cost_report.py, notebook
  06-open-model-lab/           benchmark.py (module 05 comparison, second model, --temperature; saves after every run)
  07-decision-routing/         scenarios.py (24 labeled requests), routers.py (rule/llm/decider), run_routing.py, route_and_run.py (real branch small to large)
  08-validate-and-verify/      booking_tools.py (tool with injected save failures, BookingGate, BookingVerifier, 6 TASKS), run_validate.py, notebook
solutions/       exercise solutions (01 pointer threshold, 01 selective summary, 02 x2, 03 x2, 04 x2, 05, 06, 07, 08 bounded retry), covered by tests
tests/           offline pytest suite (116 tests, about 7 s): test_token_lab, test_bench, test_m01_helpers, test_m02_hook, test_m03_helpers, test_m03_hooks,
                 test_m04_helpers, test_m04_server, test_m04_solutions, test_m05_cost, test_m07_routing, test_routing, test_m08_validate, test_m08_hooks,
                 test_solutions, test_harness_fixes; scripted_model.py + test_hooks_mechanism.py (MECHANISM tests, not model behavior);
                 fake_openai_server.py + test_live_wiring.py (wiring only, fake server)
scripts/         check_setup.py (setup check, --live makes one model call), tokens_to_cost.py (MEASURED tokens of a record to USD; prices from the user)
docs/            README-linked docs: instructor-guide.md (4 blocks, buffers, pre-record plan), pycon-notes.md (PyCon US 2027 facts), validation-plan.md,
                 validation-results/ (JSON records), credits.md, sources.md, open-models.md, strands-harness-features.md, images/
requirements.txt (attendees), requirements-dev.txt (adds pytest, matplotlib), pyproject.toml (extras: agents, notebooks, charts, dev)
```

## Commands

```bash
pip install -e .                    # token_lab helpers, standard library only
pip install -r requirements.txt     # notebooks and live demos (strands-agents[openai]==1.69.0, mcp<2, openai, tiktoken, python-dotenv, jupyter)
pip install -r requirements-dev.txt # contributors: adds pytest and matplotlib
python scripts/check_setup.py [--live]
python -m pytest -q                 # offline, 116 tests, about 7 s (pythonpath=src, no install needed)
cd modules/01-context-overflow && python offline_demo.py        # stdlib only
cd modules/03-reasoning-loops && python offline_demo.py         # stdlib only
cd modules/04-mcp-async && python offline_demo.py               # about 40 s, local MCP server, needs requirements.txt
cd modules/07-decision-routing && python run_routing.py         # rule router, stdlib only; --routers llm for live; decider: pip install strands-decider (10.3 GB, optional)
cd modules/08-validate-and-verify && python run_validate.py --runs 5 --save ../../docs/validation-results
```

Executing notebooks headless: `jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=token-lab <notebook>` from the notebook's folder. The notebook metadata says `python3`, so pass the kernel `token-lab` (create it with `python -m ipykernel install --user --name token-lab` from the venv).

Live notebooks and scripts must be run from inside their module directory (they import sibling files).

## Environment variables (see `.env.example`; never commit `.env`)

`LLM_PROVIDER` (openai default, ollama, vllm, llamacpp, hf, openai_compatible, bedrock), `LLM_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY` or `OPENAI_API_KEY`, `LLM_TEMPERATURE` (default 0), `EMBED_PROVIDER`, `EMBED_MODEL`, `EMBED_BASE_URL`, `PRICE_IN_PER_MTOK`, `PRICE_OUT_PER_MTOK`, `DECIDER_MODEL` (module 07, repo id or local folder).

## Audience and key handling

- Audience level is PyCon's **Some experience**. Prerequisites: Python functions, classes and virtual environments; has called an LLM API with tool calling; knows what a token is. Do not add basics; add stretch exercises instead. Total stays 180 minutes of teaching.
- `OPENAI_API_KEY` is read from the environment or `.env` (`token_lab.llm.load_env`, real env vars win). `.env` is git-ignored; `.env.example` holds only a placeholder, which counts as missing. `check_setup.py` reports a missing key clearly and never prints it. Never commit, log or show a key.
- Credits: none confirmed. See `docs/credits.md` before promising any to attendees. GitHub Models is retired.

## Conventions and gotchas

- All model construction goes through `token_lab.get_model()`. Do not hard-code `OpenAIModel` in modules.
- MEASURED (provider usage) and ESTIMATE (`count_tokens`) numbers must be labelled and never mixed.
- Never write a measured result into prose unless a record produced it. Numbers must match `docs/validation-results/`. Numbers inside `DEEP_DIVE.md` and `docs/images` are the author's earlier runs.
- **One seeded generator per module and Python ground truth.** Data comes from a seeded `random.Random` (module 01: `m01_helpers.generate_log_events`; module 05: `local_tools`; module 03: `tools.seed(n)`); the true answer is computed in Python before the run and correctness is checked in code, not by a model.
- **Per-request usage on long-lived agents** comes from `event_loop_metrics.latest_agent_invocation` (`m02_helpers.invocation_usage`). `accumulated_usage` keeps growing across requests, so do not use it per question.
- **"not reported" when usage is missing.** `LLMDecisionModel` returns no usage on OpenAI and Ollama paths used here. Print "not reported", never 0, and make no token claim for it.
- Notebooks executed live keep their outputs as the room fallback. Tool table in cell 0, print token usage, run real comparisons, no invented numbers.
- `mcp` is pinned `<2`: module 04 imports `mcp.server.FastMCP`, which is not in mcp 2.x. `strands-agents` is pinned to 1.69.0, the version every record was measured with.
- PyCon rules shaped the design: no mandatory paid tools, no large pre-installs, offline-capable. Keep every offline part working with the standard library where possible and say so when it does not (module 04).
- PyCon rejects LLM-written proposals. Do not generate proposal text in this repo. Facts for the submission are in `docs/pycon-notes.md` (PyCon US 2027).
- Style: no em dashes in prose, plain direct English, inclusive language, TRK params (`?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el`) on AWS, Strands and Kiro links in READMEs (owner convention; do not remove).
- License MIT-0, `Copyright Amazon`; keep LICENSE, CONTRIBUTING, CODE_OF_CONDUCT and the README Contributing, Security and License sections.

## Current state (2026-12-13)

Branch `fix/notebook-model-and-live-run`. Modules 00 to 08 were reworked and every notebook and live script was run on OpenAI `gpt-4o-mini` (module 06 also on `gpt-4o`) on 2026-12-13 with strands-agents 1.69.0 and mcp 1.30.0 on macOS arm64. Offline `pytest`: 116 passed. Records are in `docs/validation-results/` (`module0N_*_gpt-4o*.json`); the matrix with N and status (VERIFIED, PARTIAL, NOT RUN) is in `docs/validation-plan.md`. All tokens below are provider-reported.

Results (gpt-4o-mini, temperature 0 unless noted):

- **01, N=3:** naive 35,651 mean tokens, 0/3 (two runs hit `MaxTokensReachedException`); manual pointer 980, 3/3; native `ContextOffloader` 31,064, 0/3 (the model read the data back, no saving); selective tool 441, 3/3. Python counting is correct, the model counting is not.
- **02, N=3, 10 tuned and 9 held-out questions:** all 33 tools 27/30 and 27/27, 2,410 tokens per request; hook top-3 27/30 and **15/27**, 388; typed decision 27/30 and 27/27, 259 plus an unreported decision call. Repeats were identical, so 19 independent questions.
- **03, N=3, source prompt restored:** the loop reproduced (6.7 executed calls, 2,343 tokens). `DebounceHook(window_size=3)` blocked 0 (2,359); window 6 blocked 1.3 (2,380); clear states 2 calls, 502; `LimitToolCounts(2)` 4 calls, 1,033, answer complete 1/3. Debounce saved nothing; fixing the tool beat guarding it.
- **04, N=3 per row:** sync 861 tokens (ok); handle `wait_seconds=0` 10,387; `wait_seconds=10` 1,529; hang with `wait_seconds=0` 0/3 correct, with 10 3/3. The handle costs tokens and does not make the result arrive sooner.
- **05, N=3:** naive 3,960, lean 586, cheapest 463, all 3/3 on id and price. **06:** gpt-4o-mini temperature 0.7 N=5 naive 3,959 to 3,967, lean 580 to 586, cheapest 456 to 465; gpt-4o N=3 naive 3,959, lean 578 to 584; all correct. Naive was correct on both models, so this shows a token saving, not that a harness beats a bigger model.
- **07, N=3 over 24 labels:** `llm` router 39/72, 0 under-routed, 33 over-routed, 21 uncertain escalated; always-large 33/72. Real branch (6 requests, N=3): the router sent all six to large; always small 18/18 and 14,594 tokens, always large and routed 18/18 and 14,318. Routing saved nothing; routing tokens not reported.
- **08, N=5 runs of 6 tasks:** baseline 7 invalid calls reached the tool, 5 valid saves, 17 false claims, 2,980 tokens per run, 0/5 fully right; gate 0, 5, 10, 3,013, 0/5; gate + verifier 0, 10, 0, 3,986, 5/5. The verifier costs about 1,000 tokens per run. T2 and T3 tool failures are injected.

Earlier open-model runs (`qwen2.5` 3b and 7b, 2026-12-11 and 12, Ollama 0.40.22, CPU sandbox) stay in `docs/validation-plan.md` and the README as a separate table. They used different data, questions or scoring for modules 01 to 06, so they are not comparable row by row. Module 07's decider E2B run (69/72) used the same 24 labels.

Estimated cost of the 2026-12-13 runs: about 1.5M `gpt-4o-mini` tokens and 30k `gpt-4o` tokens, estimated from measured token counts, no bill checked (`docs/credits.md`).

Pending:

- Open-model phase on a laptop (Ollama `qwen2.5:3b`, then `gemma4:e2b`): the reworked modules are NOT re-run there.
- Strands Decider on the reworked module 07: optional (10.3 GB), never needed in the room.
- Owner review of the module 07 labels (the 24 labels were written by the assistant from one rule; the rule router's 24/24 is a fit, not a result).
- Module 08 numbering stays 08; the blocks define the order.
- PyCon US 2027 deadline: December 19, 2026. The proposal text is written by the author.

Gotchas: on Ollama, naive module 01 needs `OLLAMA_CONTEXT_LENGTH=32768` (default 4096 truncates it). `LLMDecisionModel` reports no usage, so its own token cost is unknown. In a sandboxed shell a backgrounded `ollama serve` dies when the command ends. A hosted-MCP 424 error, concurrent jobs and other models were not tested in module 04. Module 01's Swarm demo prints the tool-computed count against ground truth but is a single run, not a measured comparison.

Source repositories: `how-agents-evolve-sample-for-aws` is published as `resilient-agent-harness-sample-for-aws` (the old name redirects). Module 01's `native_tools.py` and `test_native_pointer.py` and module 04's terminal states and `wait_seconds` were ported from uncommitted work in `stop-wasting-tokens-sample-for-aws`.
