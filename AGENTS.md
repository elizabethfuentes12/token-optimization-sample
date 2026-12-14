# AGENTS.md

## What this is

A 3-hour PyCon-style tutorial repository: "Build better AI agents in Python". The harness (code around the model: pointers, tool filters, hooks, guards, validators, typed decisions) makes answers more deterministic, and saves tokens when it applies. Correctness first, tokens second. It consolidates the author's public repositories (see `docs/sources.md`) into 9 modules (00 to 08). Each module has an offline part (pure Python, no key; module 04 needs `requirements.txt`) and a live part (real agent). OpenAI `gpt-4o-mini` is the default and the tested path in this phase; open models on a laptop (Ollama) are the next phase.

State plainly where the harness cost tokens (module 01 `ContextOffloader`, 03 window 6, 04, 08 verifier), lost correctness (module 02 top-k filters, 04 `wait_seconds=0`) or showed no benefit (03 window 3, 07 routing). Every result follows `docs/evaluation-standard.md`.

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
                 stats.py (wilson, describe_tokens, success_summary, paired, verdict, summarize: the evaluation standard's statistics),
                 pointer_store.py, debounce.py, embeddings.py (HashingEmbedder), tool_select.py, bench.py (IncrementalRecord, environment_info),
                 m01_helpers.py (ONE seeded log generator, ground_truth, answer_correct; stdlib only),
                 m02_helpers.py (last user message, recall@k, first tool called, per-request usage, summaries),
                 m03_helpers.py (executed vs blocked from message history, completeness heuristics),
                 m04_helpers.py (grades a final answer against what the tools returned), validate.py (module 08 rules: validate_booking, verify_confirmation)
modules/NN-*/    README.md, offline part, live notebook/script, exercise
  00-setup-and-token-basics/   00_token_basics.ipynb
  01-context-overflow/         variants.py (4 agents, run_variant), native_tools.py (plain fetch + count_errors_by_service),
                               test_native_pointer.py (ContextOffloader details), tools.py (manual pointer + Swarm tools),
                               test_context_overflow.py (evaluation: flags --seeds, --sizes, --reps, --variants, --naive-sizes, --token-budget, --no-save; writes the eval record), offline_demo.py, swarm_demo.py, notebooks, DEEP_DIVE.md
  02-tool-selection/           tools_pool.py (33 tools, QUESTIONS 10 tuned, HELD_OUT_QUESTIONS 9), semantic_hook.py (SemanticToolHook,
                               LLMDecisionToolHook, ToolCallCap), run_comparison.py, 02_tool_selection.ipynb
  03-reasoning-loops/          tools.py (seeded prices, tools.seed(n)), hooks.py (DebounceHook, LimitToolCounts),
                               loop_scripted_model.py (scripted fake model for Part A), eval_reasoning_loops.py (evaluation: 10 seeds x 3 reps x 5 variants, 4 worker processes, --summarize), test_reasoning_loops.py, offline_demo.py, notebook, DEEP_DIVE.md
  04-mcp-async/                mcp_server.py (start_long_job scenarios ok/fail/hang, check_job_status with wait_seconds, terminal states COMPLETED/FAILED/TIMED_OUT),
                               eval_mcp_async.py (evaluation: 10 seeds x 2 reps x 3 scenarios x 3 variants, strictly sequential, --summarize), test_mcp_timeout.py, offline_demo.py, notebook, DEEP_DIVE.md
  05-observability-and-cost/   local_tools.py (naive/lean/cheapest, check_answer id AND price), run_cost_report.py, run_eval.py (evaluation: 12 seeds x 3 queries x 3 variants), notebook
  06-open-model-lab/           benchmark.py (module 05 comparison, second model, --temperature; saves after every run); the module 06 evaluation is module 05's run_eval.py with `--scenario module06_second-model` and `LLM_MODEL=gpt-4o` or `--temperature 0.7`
  07-decision-routing/         scenarios.py (24 labeled requests, the TUNED set), heldout.py (48 held-out requests with a written rubric), routers.py (rule/llm/decider), run_routing.py, run_heldout.py (evaluation: held-out routers and downstream answers), route_and_run.py (real branch small to large)
  08-validate-and-verify/      booking_tools.py (tool with injected save failures, BookingGate, BookingVerifier, 6 TASKS), run_validate.py, run_eval.py (evaluation: 12 seeds x 5 tasks x 4 variants), notebook
solutions/       exercise solutions (01 pointer threshold, 01 selective summary, 02 x2, 03 x2, 04 x2, 05, 06, 07, 08 bounded retry), covered by tests
tests/           offline pytest suite (168 tests, about 7 s): test_token_lab, test_bench, test_stats, test_m01_helpers, test_m01_eval, test_m02_hook, test_m03_helpers, test_m03_hooks, test_m03_eval,
                 test_m04_helpers, test_m04_eval, test_m04_server, test_m04_solutions, test_m05_cost, test_m07_routing, test_routing, test_m08_validate, test_m08_hooks,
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
python -m pytest -q                 # offline, 168 tests, about 7 s (pythonpath=src, no install needed)
cd modules/01-context-overflow && python offline_demo.py        # stdlib only
cd modules/03-reasoning-loops && python offline_demo.py         # stdlib only
cd modules/04-mcp-async && python offline_demo.py               # about 40 s, local MCP server, needs requirements.txt
cd modules/07-decision-routing && python run_routing.py         # rule router, stdlib only; --routers llm for live; decider: pip install strands-decider (10.3 GB, optional)
cd modules/08-validate-and-verify && python run_validate.py --runs 5 --save ../../docs/validation-results   # exploratory
```

Evaluations (cost real tokens; budgets are in `docs/instructor-guide.md`): `modules/01-context-overflow/test_context_overflow.py`, `modules/03-reasoning-loops/eval_reasoning_loops.py` (about 25 min, 4 workers), `modules/04-mcp-async/eval_mcp_async.py` (about 51 min, sequential), `modules/05-observability-and-cost/run_eval.py --seeds 12` (also drives module 06 with `--scenario module06_second-model`, `LLM_MODEL=gpt-4o` or `--temperature 0.7`), `modules/02-tool-selection/run_comparison.py`, `modules/07-decision-routing/run_heldout.py`, `modules/08-validate-and-verify/run_eval.py`. The 03 and 04 scripts take `--summarize <record>` to reprint a table without calling the model.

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
- **Evaluation standard.** A claim (README, notebook, slide, proposal) may only quote a `*_eval_*` record in `docs/validation-results/` that meets `docs/evaluation-standard.md`: at least 10 seeds, 30 trials per variant, paired trials, Python ground truth, held-out data for anything tuned, k/n with a 95% Wilson interval, median tokens with IQR, and a paired verdict (`token_lab.stats.paired`). Say "no detectable change" when the interval includes 0 (or 1 for ratios). Records without `_eval_` in the name are earlier or exploratory: mark them so, never quote them as results. Live demos in the room are single exploratory runs.
- Never write a measured result into prose unless an eval record produced it. Numbers must match `docs/validation-results/`. Numbers inside `DEEP_DIVE.md` and `docs/images` are the author's earlier runs.
- **One seeded generator per module and Python ground truth.** Data comes from a seeded `random.Random` (module 01: `m01_helpers.generate_log_events`; module 05: `local_tools`; module 03: `tools.seed(n)`); the true answer is computed in Python before the run and correctness is checked in code, not by a model.
- **Per-request usage on long-lived agents** comes from `event_loop_metrics.latest_agent_invocation` (`m02_helpers.invocation_usage`). `accumulated_usage` keeps growing across requests, so do not use it per question.
- **"not reported" when usage is missing.** `LLMDecisionModel` returns no usage on OpenAI and Ollama paths used here. Print "not reported", never 0, and make no token claim for it.
- Notebooks executed live keep their outputs as the room fallback. Tool table in cell 0, print token usage, run real comparisons, no invented numbers.
- `mcp` is pinned `<2`: module 04 imports `mcp.server.FastMCP`, which is not in mcp 2.x. `strands-agents` is pinned to 1.69.0, the version every record was measured with.
- PyCon rules shaped the design: no mandatory paid tools, no large pre-installs, offline-capable. Keep every offline part working with the standard library where possible and say so when it does not (module 04).
- PyCon rejects LLM-written proposals. Do not generate proposal text in this repo. Facts for the submission are in `docs/pycon-notes.md` (PyCon US 2027).
- Style: no em dashes in prose, plain direct English, inclusive language, TRK params (`?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el`) on AWS, Strands and Kiro links in READMEs (owner convention; do not remove).
- License MIT-0, `Copyright Amazon`; keep LICENSE, CONTRIBUTING, CODE_OF_CONDUCT and the README Contributing, Security and License sections.

## Current state (2026-12-14)

Branch `eval/rigorous-protocol` (uncommitted work). Every module was re-evaluated under `docs/evaluation-standard.md` on OpenAI `gpt-4o-mini` (module 06 also on `gpt-4o`, module 07's large model is `gpt-4o`) with strands-agents 1.69.0, mcp 1.30.0, macOS arm64, temperature 0 unless noted. The eval records are `docs/validation-results/module0N_*_eval_2026121[4]T*.json` and `module06_second-model_*_eval_*`; the matrix with trials, seeds and status is in `docs/validation-plan.md`. Offline `pytest`: 168 passed. All tokens are provider-reported (MEASURED).

Results (k/n with 95% Wilson interval in the README table; paired verdicts from the records):

- **01** (30 trials per variant): naive 1/30; manual pointer 30/30 and selective tool 30/30 (more correct, ratios 0.040 and 0.018); native `ContextOffloader` 0/30 with more tokens (ratio 1.13).
- **02** (41 held-out questions): all 33 tools 38/41; top-3 18/41 and top-5 21/41 (less correct, fewer tokens); top-3 with fallback 35/41 and typed decision 41/41 (no detectable change in correctness). The typed decision call reports no usage, so no token verdict.
- **03** (30 trials per variant): window 3 no effect; window 6 fewer loops (22/27 against 30/30) and more tokens (ratio 1.17); `LimitToolCounts` no loops (0/30) and fewer tokens (ratio 0.672), no detectable change in correctness; clear states no effect on this task.
- **04** (60 trials per variant): `wait_seconds=0` 41/60 against 60/60 for the blocking tool, about 11.7x tokens; `wait_seconds=10` 60/60 at 1.78x tokens.
- **05** (36 trials): naive 28/36; lean and `cheapest` 36/36 at ratios 0.120 and 0.0955. **06**: `gpt-4o` naive 35/36 (no detectable change in correctness, saving holds); temperature 0.7 same as module 05.
- **07** (48 held-out requests): LLM router 26/48, length rule 43/48, keyword rule 35/48, always large 24/48; routing saved no measurable tokens; labels written by the assistant, owner review pending.
- **08** (60 trials per variant): baseline 19/60, gate 36/60, gate + verifier 60/60, verifier only 43/60; the verifier costs tokens (mean ratio 1.27 against baseline).

Caveats: one vendor and one model family; temperature 0 repetitions are not independent (intervals in 03 and 04 are somewhat narrow); seeds are synthetic; the module 07 labels and the module 02 held-out questions were written by the assistant. The 2026-12-13 records (N=3 or N=5) and the earlier `qwen2.5` records are exploratory and superseded; do not quote them.

Measured tokens of the eval records: about 4.70 million in total (01 2,302,761; 02 264,840 agent calls only; 03 453,270; 04 842,420; 05 208,842; 06 208,860 on `gpt-4o` and 208,910 on `gpt-4o-mini` at 0.7; 07 54,262 answer tokens, routing calls not reported; 08 152,813). No bill was checked (`docs/credits.md`).

Pending:

- Owner review of the module 07 labels (48 held-out and 24 tuned) and of the module 02 held-out questions (written by the assistant). The 9 original held-out questions of module 02 had been run once in an earlier exploratory record, so their results had been seen.
- Open-model phase on a laptop (Ollama `qwen2.5:3b`, then `gemma4:e2b`): the reworked modules are NOT re-run there.
- Strands Decider on the reworked module 07: optional (10.3 GB), never needed in the room.
- Re-run the long evaluations (03 about 25 min, 04 about 51 min, 01 about 2.3M tokens) before the event.
- Module 08 numbering stays 08; the blocks define the order.
- PyCon US 2027 deadline: December 19, 2026. The proposal text is written by the author.

Gotchas: on Ollama, naive module 01 needs `OLLAMA_CONTEXT_LENGTH=32768` (default 4096 truncates it). `LLMDecisionModel` reports no usage, so its own token cost is unknown. In a sandboxed shell a backgrounded `ollama serve` dies when the command ends. A hosted-MCP 424 error, concurrent jobs and other models were not tested in module 04. Module 01's Swarm demo prints the tool-computed count against ground truth but is a single run, not a measured comparison.

Source repositories: `how-agents-evolve-sample-for-aws` is published as `resilient-agent-harness-sample-for-aws` (the old name redirects). Module 01's `native_tools.py` and `test_native_pointer.py` and module 04's terminal states and `wait_seconds` were ported from uncommitted work in `stop-wasting-tokens-sample-for-aws`.
