# AGENTS.md

## What this is

Companion repository of the tutorial "Build a Token-Efficient, Reliable AI Agent Harness in Python". The harness (code around the model: pointers, tool filters, hooks, guards, validators, typed decisions) makes agents more correct where code can do the counting, comparing and checking, and saves tokens when it also shrinks what the model reads. It costs tokens when it adds checks or polling. Correctness first, tokens second. There are 10 modules (00 to 09), each with an offline part (pure Python, no key; module 04 needs `requirements.txt`, module 09 needs `relate-db`) and a live part (real agent). OpenAI `gpt-6-luna` is the default model; the saved records were measured on `gpt-4o-mini` (kept as history, not re-run on `gpt-6-luna`).

State plainly where the harness cost tokens (module 01 `ContextOffloader`, 04 handles, 08 verifier), lost correctness (module 02 top-k filters without the fallback) or showed no detectable benefit (03 windows 3 and 6, 07 routing, 08 rules written in the prompt). Every result follows `docs/evaluation-standard.md`.

The four teaching blocks and the module order are in `README.md` (section "Where do I start?"); `docs/instructor-guide.md` is the teaching guide.

## Structure

```text
src/token_lab/   llm.py (get_model, provider config), tokens.py (count_tokens, usage_from_result, TokenLedger),
                 stats.py (the evaluation standard's statistics: wilson, describe_tokens, success_summary, mcnemar_exact, paired with cluster bootstrap by seed and the summed-token ratio, verdict, summarize),
                 consistency.py (determinism: cell_consistency, consistency_summary; share of seeds right or identical in every repetition, exact McNemar between variants),
                 bench.py (IncrementalRecord, environment_info, git_state (SHA and dirty flag), round_floats, write_record),
                 pointer_store.py, debounce.py, embeddings.py (HashingEmbedder), tool_select.py,
                 m01_helpers.py (ONE seeded log generator, ground_truth, grade_answer, reported_total; stdlib only),
                 m02_helpers.py (last user message, recall@k, first tool called, grade_sequence, per-request usage, summaries),
                 m03_helpers.py (executed vs blocked from message history, seed_catalog and seed_truth, negation-aware grade_with_truth and grade_seed_answer),
                 m04_helpers.py (task_for_seed, expected_rows, grade_trial against what the tools returned),
                 validate.py (module 08: validate_booking, rules_prompt, verify_confirmation, booking_family, grade_booking),
                 m09_helpers.py (module 09, stdlib only: generate_world (seeded hotels), make_questions (six kinds with Python truth), chunk_text, grade_answer)
modules/NN-*/    README.md, offline part, live notebook/script, exercise
  00-setup-and-token-basics/   00_token_basics.ipynb
  01-context-overflow/         variants.py (5 agents: naive, pointer, native ContextOffloader, context_manager, selective; run_variant), native_tools.py (plain fetch + count_errors_by_service),
                               test_native_pointer.py (ContextOffloader, context_manager Offload.truncate and "auto" side by side), tools.py (manual pointer + Swarm tools),
                               test_context_overflow.py (evaluation: flags --seeds, --sizes, --reps, --variants, --naive-sizes, --token-budget, --no-save; writes the eval record),
                               run_determinism.py (3 variants x 10 seeds x 5 repetitions at temperature 0.7; --recompute <record>), offline_demo.py, swarm_demo.py, notebooks, DEEP_DIVE.md
  02-tool-selection/           tools_pool.py (33 tools, QUESTIONS 10 tuned, HELD_OUT_QUESTIONS 41, SHA-pinned), semantic_hook.py (SemanticToolHook,
                               LLMDecisionToolHook, ToolCallCap), run_comparison.py (5 variants; grade_sequence over every tool called; --extend <record> --repeat-all 2 adds noise-floor repeats of the all-33 variant), 02_tool_selection.ipynb
  03-reasoning-loops/          tools.py (fixed price catalog per seed via m03_helpers.seed_catalog, tools.seed(n)), hooks.py (DebounceHook, LimitToolCounts),
                               loop_scripted_model.py (scripted fake model for Part A), eval_reasoning_loops.py (evaluation: seeds 201-230 x 1 rep x 5 variants, 4 worker processes, seed-derived truth, negation-aware grader, --summarize, --regrade), test_reasoning_loops.py, offline_demo.py, notebook, DEEP_DIVE.md
  04-mcp-async/                mcp_server.py (start_long_job, run_job_blocking, check_job_status with wait_seconds, terminal states COMPLETED/FAILED/TIMED_OUT; the scenario is hidden from the agent and set by the harness in the JOB_SCENARIO environment variable),
                               eval_mcp_async.py (evaluation: seeds 301-312 x 5 scenarios (ok, fail, hang, hang_t15, hang_hint) x sync/async_wait0/async_wait10, strictly sequential, wall time stored in the record, --summarize), test_mcp_timeout.py, offline_demo.py, notebook, DEEP_DIVE.md
  05-observability-and-cost/   local_tools.py (naive/lean/cheapest, check_answer id AND price), run_cost_report.py, run_eval.py (evaluation: 12 seeds x 3 queries x 3 variants),
                               run_determinism.py (12 seeds x 5 repetitions at temperature 0.7, near-tie query; --recompute), notebook
  06-open-model-lab/           benchmark.py (module 05 comparison, second model, --temperature; saves after every run); the module 06 evaluation is module 05's run_eval.py with `--scenario module06_second-model` and `LLM_MODEL=gpt-4o` or `--temperature 0.7`
  07-decision-routing/         scenarios.py (24 labeled requests, the TUNED set), heldout.py (48 held-out requests with a written rubric, committing-id grader v2), routers.py (rule/llm/decider), run_routing.py,
                               run_heldout.py (evaluation: held-out routers and downstream answers), reanalyze_heldout.py (fixed grader, H06 re-run, all pairs, capability view; writes the eval2 record), route_and_run.py (real branch small to large)
  08-validate-and-verify/      booking_tools.py (tool with injected save failures, BookingLedger, BookingGate, BookingVerifier, family_tasks(seed)), run_validate.py,
                               run_eval.py (evaluation: 15 seeds x 5 tasks x 6 variants: baseline, baseline_with_rules, gate, verifier, gate+verifier, rules+gate+verifier; --reanalyse <record>), notebook
  09-graph-instead-of-guessing/  hotel_graph.py (HotelStore: the hotel graph and chunk vectors in Relate, built to a temp file and reopened read-only; every database call runs on ONE dedicated thread because Relate connections are thread-affine; vector_search, graph_query templates, run_cypher guarded by classify),
                               hotel_tools.py (4 variants: vector top-5, vector_k20, graph templates, graph_cypher; 6-call cap; system prompt), run_eval.py (evaluation: 12 seeds x 6 questions x 4 variants; --reanalyse, --regrade <record>),
                               make_table.py (README tables from the record), offline_demo.py, 09_graph_instead_of_guessing.ipynb; needs relate-db==1.6.0
solutions/       exercise solutions (01 pointer threshold, 01 selective summary, 02 x2, 03 x2, 04 x2, 05, 06, 07, 08 bounded retry, 09 add a graph template), covered by tests
tests/           offline pytest suite (about 330 tests, about 16 s): test_token_lab, test_bench, test_stats, test_restat, test_m01_helpers, test_m01_eval, test_m01_consistency, test_m02_hook, test_m02_sequence,
                 test_m03_helpers, test_m03_hooks, test_m03_eval, test_m04_helpers, test_m04_eval, test_m04_server, test_m04_solutions, test_m05_cost, test_m07_routing, test_routing,
                 test_m08_validate, test_m08_hooks, test_hash_values (non-security hashes keep their values), test_make_results (docs/results.md is up to date), test_m08_eval, test_m09_helpers, test_m09_graph, test_m09_eval, test_solutions, test_harness_fixes; scripted_model.py + test_hooks_mechanism.py (MECHANISM tests, not model behavior);
                 fake_openai_server.py + test_live_wiring.py (wiring only, fake server)
scripts/         check_setup.py (setup check, --live makes one model call), tokens_to_cost.py (MEASURED tokens of a record to USD; prices from the user),
                 restat.py (recompute the paired statistics of an eval record with the current token_lab.stats and store them as stats_v2; raw rows are never changed; --dry-run),
                 seed_sign_test.py (seed-level sign test of rule 8 (net right trials per seed; majority only as an informational column), from saved records; no model calls),
                 make_results.py (writes docs/results.md from the non-superseded eval and determinism records; `--check` exits 1 when the file is stale; tests/test_make_results.py runs it)
                 check_links.py (relative links, anchors and external URLs of every tracked .md file; `--offline` skips the network; run it before a release)
docs/            evaluation-standard.md, results.md (GENERATED by scripts/make_results.py, do not edit), validation-plan.md, CHANGELOG.md (history of replaced records),
                 instructor-guide.md (teaching guide), sources.md, open-models.md, strands-harness-features.md, validation-results/ (JSON records), images/legacy/ (images with earlier numbers, referenced only from DEEP_DIVE.md)
SECURITY.md      vulnerability reporting (AWS wording); LICENSE, CONTRIBUTING.md, CODE_OF_CONDUCT.md are the standard Amazon files
requirements.txt (attendees, every version pinned), requirements-dev.txt (adds pytest, matplotlib, pinned), pyproject.toml (extras: agents, notebooks, charts, dev)
```

## Commands

```bash
pip install -e .                    # token_lab helpers, standard library only
pip install -r requirements.txt     # notebooks and live demos (all versions pinned: strands-agents[openai]==1.69.0, mcp==1.30.0, openai, tiktoken, python-dotenv, relate-db==1.6.0, jupyter)
pip install -r requirements-dev.txt # contributors: adds pytest and matplotlib
python scripts/check_setup.py [--live]
python scripts/make_results.py      # regenerate docs/results.md after any new or changed record (idempotent)
python -m pytest -q                 # offline, about 330 tests, about 16 s (pythonpath=src, no install needed)
cd modules/01-context-overflow && python offline_demo.py        # stdlib only
cd modules/03-reasoning-loops && python offline_demo.py         # stdlib only
cd modules/04-mcp-async && python offline_demo.py               # about 40 s, local MCP server, needs requirements.txt
cd modules/07-decision-routing && python run_routing.py         # rule router, stdlib only; --routers llm for live; decider: pip install strands-decider (10.3 GB, optional)
cd modules/08-validate-and-verify && python run_validate.py --runs 5 --save ../../docs/validation-results   # exploratory
cd modules/09-graph-instead-of-guessing && python offline_demo.py 1                         # needs relate-db, no model, no key
```

Evaluations (cost real tokens; budgets are in `docs/results.md#token-budget-of-the-records`, runtimes in `docs/instructor-guide.md`): `modules/01-context-overflow/test_context_overflow.py` and `run_determinism.py` (`LLM_TEMPERATURE=0.7`), `modules/02-tool-selection/run_comparison.py` (`--extend <record> --repeat-all 2`), `modules/03-reasoning-loops/eval_reasoning_loops.py --seeds 201-230 --reps 1 --workers 4` (about 15 min), `modules/04-mcp-async/eval_mcp_async.py --seeds 301-312 --reps 1` (3,249.9 s sequential), `modules/05-observability-and-cost/run_eval.py --seeds 12` and `run_determinism.py` (`LLM_TEMPERATURE=0.7`), module 06 as module 05's `run_eval.py --scenario module06_second-model` with `LLM_MODEL=gpt-4o` or `--temperature 0.7`, `modules/07-decision-routing/run_heldout.py` then `reanalyze_heldout.py`, `modules/08-validate-and-verify/run_eval.py --seeds 15` (about 20 min), `modules/09-graph-instead-of-guessing/run_eval.py --seeds 12` (288 trials, 566,152 tokens, about 14 min; `--reanalyse` and `--regrade <record>` need no model; tune only on dev seeds 9001 to 9003). The 03, 04 and 08 scripts take `--summarize` or `--reanalyse <record>` to reprint or recompute without calling the model. `python scripts/restat.py <record.json> [--dry-run]` recomputes the paired statistics of any record.

Executing notebooks headless: `jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=token-lab <notebook>` from the notebook's folder. The notebook metadata says `python3`, so pass the kernel `token-lab` (create it with `python -m ipykernel install --user --name token-lab` from the venv).

Live notebooks and scripts must be run from inside their module directory (they import sibling files).

## Environment variables (see `.env.example`; never commit `.env`)

`LLM_PROVIDER` (openai default, ollama, vllm, llamacpp, hf, openai_compatible, bedrock), `LLM_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY` or `OPENAI_API_KEY`, `LLM_TEMPERATURE` (default 0), `EMBED_PROVIDER`, `EMBED_MODEL`, `EMBED_BASE_URL`, `PRICE_IN_PER_MTOK`, `PRICE_OUT_PER_MTOK`, `DECIDER_MODEL` (module 07, repo id or local folder).

## Key handling

- `OPENAI_API_KEY` is read from the environment or `.env` (`token_lab.llm.load_env`, real env vars win). `.env` is git-ignored; `.env.example` holds only a placeholder, which counts as missing. `check_setup.py` reports a missing key clearly and never prints it. Never commit, log or show a key, an account ID or a profile name.
- Tutorial level is "some experience": Python functions, classes and virtual environments; has called an LLM API with tool calling once. Do not add basics; add stretch exercises.

## Conventions and gotchas

- All model construction goes through `token_lab.get_model()`. Do not hard-code `OpenAIModel` in modules.
- MEASURED (provider usage) and ESTIMATE (`count_tokens`) numbers must be labelled and never mixed.
- **Evaluation standard.** A claim (README, notebook, slide) may only quote a non-superseded `*_eval_*` or `*_determinism_*` record in `docs/validation-results/` that meets `docs/evaluation-standard.md`: the seed is the unit (cluster bootstrap), at least 10 seeds and 30 trials per variant, paired trials, Python ground truth, held-out data for anything tuned, k/n with a 95% Wilson interval, median tokens with IQR, and a paired verdict (`token_lab.stats.paired`). "More correct" needs the success-difference interval above 0 AND an exact McNemar p below 0.05. "Fewer tokens" needs the summed-token ratio interval below 1. A determinism claim needs at least 5 repetitions per seed at a temperature above 0 (`token_lab.consistency`). Say "no detectable change" otherwise. Records without `_eval_` or `_determinism_` in the name, and records with `superseded_by`, are earlier or exploratory: mark them so, never quote them as results. Live demos in the room are single exploratory runs.
- **Writing records.** Build them with `token_lab.bench` (`environment_info`, `git_state` for the SHA and the dirty flag, `IncrementalRecord`, `write_record`, which applies `round_floats`). Do not hand-edit numbers or rows. Re-analyse an existing record with `scripts/restat.py` (adds `stats_v2`, keeps the raw rows) or the module's `--reanalyse` and `--recompute` flags. Where a record has `stats_v2`, quote that, not the older `stats` or `summary` paired numbers.
- Never write a measured result into prose unless a record produced it. Generate tables from the JSON with a script (`scripts/make_results.py` for `docs/results.md`); do not retype numbers. The README headline table repeats a few k/n values from `docs/results.md` and `tests/test_make_results.py` checks they appear there. Numbers inside `DEEP_DIVE.md` and `docs/images/legacy` are the author's earlier runs.
- **One seeded generator per module and Python ground truth.** Data comes from a seeded `random.Random` (module 01: `m01_helpers.generate_log_events`; module 05: `local_tools`; module 03: `m03_helpers.seed_catalog` through `tools.seed(n)`; module 08: `validate.booking_family`); the true answer is computed in Python before the run and correctness is checked in code, not by a model.
- **Per-request usage on long-lived agents** comes from `event_loop_metrics.latest_agent_invocation` (`m02_helpers.invocation_usage`). `accumulated_usage` keeps growing across requests, so do not use it per question.
- **"not reported" when usage is missing.** `LLMDecisionModel` returns no usage on OpenAI and Ollama paths used here. Print "not reported", never 0, and make no token claim for it.
- Notebooks executed live keep their outputs as a fallback. Tool table in cell 0, print token usage, run real comparisons, no invented numbers.
- `mcp` is pinned to 1.30.0 (any 1.x works, 2.x does not): module 04 imports `mcp.server.FastMCP`, which is not in mcp 2.x. `strands-agents` is pinned to 1.69.0, the version every record was measured with.
- Design rules: no mandatory paid tools, no large pre-installs, offline-capable. Keep every offline part working with the standard library where possible and say so when it does not (module 04, module 09).
- Style: no em dashes in prose, plain direct English, inclusive language. Keep the `?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el` tracking parameters on AWS, Strands and Kiro links in READMEs.
- Diagrams are Mermaid blocks in the README and in each module README (module 00 has none). Use real hook, tool and function names from the code, quote every label and keep numbers out of the diagrams.
- Non-security hashes (md5 and sha1 used as stable seeds or ids in `embeddings.py`, `m04_helpers.py`, module 04 `mcp_server.py`, module 08 `booking_tools.py`) pass `usedforsecurity=False`. Their values must not change because records and graders depend on them (`tests/test_hash_values.py`).
- `token_lab.bench.server_version` only opens http and https URLs.
- Module 01 `native` is `ContextOffloader`, deprecated in Strands and removed in v2.0.0. It stays so the current record can be reproduced. `context_manager` is its GA replacement (`strands.context_manager.ContextManager` with `Offload.truncate("tool_results", {"preview_tokens": 200}).when(block_threshold=800)` and a `LocalFileStorage` archive). Do not pass `conversation_manager` in new code; in 1.69 the default is `SlidingWindowConversationManager(window_size=40)`, which the module 01 pointer variant relies on.
- License MIT-0, `Copyright Amazon`; keep LICENSE, CONTRIBUTING, CODE_OF_CONDUCT and the README Contributing, Security and License sections.

## Current state

- All modules were evaluated on OpenAI `gpt-4o-mini` (module 06 also on `gpt-4o`, module 07's large model was `gpt-4o`; live defaults are now `gpt-6-luna` small and `gpt-6.2-sol` large) with strands-agents 1.69.0, mcp 1.30.0 and openai 3.68.0; the exact environment is stored in each record. The authoritative records are listed in `docs/validation-plan.md` and every comparison is in `docs/results.md`. Replaced records are marked `superseded_by` and described in `docs/CHANGELOG.md`.
- Open items (details in `docs/validation-plan.md`): the module 01 `context_manager` variant has no record yet (needs one live run of `test_context_overflow.py`); open models on a laptop are not measured with the current modules; the module 07 labels and the module 02 questions are not independently labeled; module 07 H20 has a known grader defect (disclosed, no verdict flips); module 08 rules-in-the-prompt wording is untested on other models; the Strands Decider is optional and not re-run on the current module 07.
- Gotchas: Relate connections are thread-affine and Strands runs sync tools on worker threads, so `HotelStore` pins every database call to one thread; `read_only=True` needs a file database (an in-memory one opens empty); without the 6-call cap a `vector_k20` trial looped on searches until Strands reported a context window overflow; `vector.similarity.cosine` returns (1 + cosine) / 2. On Ollama, naive module 01 needs `OLLAMA_CONTEXT_LENGTH=32768` (default 4096 truncates it). `LLMDecisionModel` reports no usage, so its own token cost is unknown. A hosted-MCP 424 error, concurrent jobs and other models were not tested in module 04. Module 01's Swarm demo prints the tool-computed count against ground truth but is a single run, not a measured comparison.
