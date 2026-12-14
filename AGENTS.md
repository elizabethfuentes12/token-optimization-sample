# AGENTS.md

## What this is

A 3-hour PyCon-style tutorial repository: "Build better AI agents in Python". The harness (code around the model: pointers, tool filters, hooks, guards, validators, typed decisions) makes agents more correct where code can do the counting, comparing and checking, and saves tokens when it also shrinks what the model reads. It costs tokens when it adds checks or polling. Correctness first, tokens second. It consolidates the author's public repositories (see `docs/sources.md`) into 10 modules (00 to 09). Each module has an offline part (pure Python, no key; module 04 needs `requirements.txt`) and a live part (real agent). OpenAI `gpt-4o-mini` is the default and the tested path in this phase; open models on a laptop (Ollama) are the next phase.

State plainly where the harness cost tokens (module 01 `ContextOffloader`, 04 handles, 08 verifier), lost correctness (module 02 top-k filters without the fallback) or showed no detectable benefit (03 windows 3 and 6, 07 routing, 08 rules written in the prompt). Every result follows `docs/evaluation-standard.md`.

## The 4 blocks (3 hours of teaching; the break is outside the 180 minutes)

| Block | Min | Modules |
|---|--:|---|
| A. What a harness is and how to measure it | 30 | 00, 05, idea of 06 |
| B. Show the model less | 60 | 01, 02, 09 |
| C. Decide and check in code | 60 | 03, 08, 07, 04 as a short demo |
| D. Prove it and apply it | 30 | 06 (second model, sampling; determinism comes from module 05), then apply one technique to your own agent |

Order to follow: 00, 05, 01, 02, 09, 03, 08, 07, 04, 06. Modules 08 and 09 keep their numbers; the blocks define the order. Block B is 01 (20 min), 02 (20) and 09 (20). Module READMEs state their full length (15 to 25 minutes); `docs/instructor-guide.md` has per-block minutes, buffers and what to pre-record.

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
  01-context-overflow/         variants.py (4 agents, run_variant), native_tools.py (plain fetch + count_errors_by_service),
                               test_native_pointer.py (ContextOffloader details), tools.py (manual pointer + Swarm tools),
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
tests/           offline pytest suite (323 tests, about 16 s): test_token_lab, test_bench, test_stats, test_restat, test_m01_helpers, test_m01_eval, test_m01_consistency, test_m02_hook, test_m02_sequence,
                 test_m03_helpers, test_m03_hooks, test_m03_eval, test_m04_helpers, test_m04_eval, test_m04_server, test_m04_solutions, test_m05_cost, test_m07_routing, test_routing,
                 test_m08_validate, test_m08_hooks, test_m08_eval, test_m09_helpers, test_m09_graph, test_m09_eval, test_solutions, test_harness_fixes; scripted_model.py + test_hooks_mechanism.py (MECHANISM tests, not model behavior);
                 fake_openai_server.py + test_live_wiring.py (wiring only, fake server)
scripts/         check_setup.py (setup check, --live makes one model call), tokens_to_cost.py (MEASURED tokens of a record to USD; prices from the user),
                 restat.py (recompute the paired statistics of an eval record with the current token_lab.stats and store them as stats_v2; raw rows are never changed; --dry-run),
                 seed_sign_test.py (seed-level sign test of rule 8 (net right trials per seed; majority only as an informational column) for every README correctness row, from saved records; no model calls)
docs/            README-linked docs: instructor-guide.md (4 blocks, buffers, pre-record plan), pycon-notes.md (PyCon US 2027 facts), validation-plan.md,
                 validation-results/ (JSON records), credits.md, sources.md, open-models.md, strands-harness-features.md, images/
requirements.txt (attendees), requirements-dev.txt (adds pytest, matplotlib), pyproject.toml (extras: agents, notebooks, charts, dev)
```

## Commands

```bash
pip install -e .                    # token_lab helpers, standard library only
pip install -r requirements.txt     # notebooks and live demos (strands-agents[openai]==1.69.0, mcp<2, openai, tiktoken, python-dotenv, relate-db==1.6.0, jupyter)
pip install -r requirements-dev.txt # contributors: adds pytest and matplotlib
python scripts/check_setup.py [--live]
python -m pytest -q                 # offline, 323 tests, about 16 s (pythonpath=src, no install needed)
cd modules/01-context-overflow && python offline_demo.py        # stdlib only
cd modules/03-reasoning-loops && python offline_demo.py         # stdlib only
cd modules/04-mcp-async && python offline_demo.py               # about 40 s, local MCP server, needs requirements.txt
cd modules/07-decision-routing && python run_routing.py         # rule router, stdlib only; --routers llm for live; decider: pip install strands-decider (10.3 GB, optional)
cd modules/08-validate-and-verify && python run_validate.py --runs 5 --save ../../docs/validation-results   # exploratory
cd modules/09-graph-instead-of-guessing && python offline_demo.py 1                         # needs relate-db, no model, no key
```

Evaluations (cost real tokens; budgets and runtimes are in `docs/instructor-guide.md`): `modules/01-context-overflow/test_context_overflow.py` and `run_determinism.py` (`LLM_TEMPERATURE=0.7`), `modules/02-tool-selection/run_comparison.py` (`--extend <record> --repeat-all 2`), `modules/03-reasoning-loops/eval_reasoning_loops.py --seeds 201-230 --reps 1 --workers 4` (about 15 min), `modules/04-mcp-async/eval_mcp_async.py --seeds 301-312 --reps 1` (3,249.9 s sequential), `modules/05-observability-and-cost/run_eval.py --seeds 12` and `run_determinism.py` (`LLM_TEMPERATURE=0.7`), module 06 as module 05's `run_eval.py --scenario module06_second-model` with `LLM_MODEL=gpt-4o` or `--temperature 0.7`, `modules/07-decision-routing/run_heldout.py` then `reanalyze_heldout.py`, `modules/08-validate-and-verify/run_eval.py --seeds 15` (about 20 min), `modules/09-graph-instead-of-guessing/run_eval.py --seeds 12` (288 trials, 566,152 tokens, about 14 min; `--reanalyse` and `--regrade <record>` need no model; tune only on dev seeds 9001 to 9003). The 03, 04 and 08 scripts take `--summarize` or `--reanalyse <record>` to reprint or recompute without calling the model. `python scripts/restat.py <record.json> [--dry-run]` recomputes the paired statistics of any record.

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
- **Evaluation standard.** A claim (README, notebook, slide, proposal) may only quote a non-superseded `*_eval_*` or `*_determinism_*` record in `docs/validation-results/` that meets `docs/evaluation-standard.md`: the seed is the unit (cluster bootstrap), at least 10 seeds and 30 trials per variant, paired trials, Python ground truth, held-out data for anything tuned, k/n with a 95% Wilson interval, median tokens with IQR, and a paired verdict (`token_lab.stats.paired`). "More correct" needs the success-difference interval above 0 AND an exact McNemar p below 0.05. "Fewer tokens" needs the summed-token ratio interval below 1. A determinism claim needs at least 5 repetitions per seed at a temperature above 0 (`token_lab.consistency`). Say "no detectable change" otherwise. Records without `_eval_` or `_determinism_` in the name, and records with `superseded_by`, are earlier or exploratory: mark them so, never quote them as results. Live demos in the room are single exploratory runs.
- **Writing records.** Build them with `token_lab.bench` (`environment_info`, `git_state` for the SHA and the dirty flag, `IncrementalRecord`, `write_record`, which applies `round_floats`). Do not hand-edit numbers or rows. Re-analyse an existing record with `scripts/restat.py` (adds `stats_v2`, keeps the raw rows) or the module's `--reanalyse` and `--recompute` flags. Where a record has `stats_v2`, quote that, not the older `stats` or `summary` paired numbers.
- Never write a measured result into prose unless a record produced it. Generate tables from the JSON with a script; do not retype numbers. Numbers inside `DEEP_DIVE.md` and `docs/images` are the author's earlier runs.
- **One seeded generator per module and Python ground truth.** Data comes from a seeded `random.Random` (module 01: `m01_helpers.generate_log_events`; module 05: `local_tools`; module 03: `m03_helpers.seed_catalog` through `tools.seed(n)`; module 08: `validate.booking_family`); the true answer is computed in Python before the run and correctness is checked in code, not by a model.
- **Per-request usage on long-lived agents** comes from `event_loop_metrics.latest_agent_invocation` (`m02_helpers.invocation_usage`). `accumulated_usage` keeps growing across requests, so do not use it per question.
- **"not reported" when usage is missing.** `LLMDecisionModel` returns no usage on OpenAI and Ollama paths used here. Print "not reported", never 0, and make no token claim for it.
- Notebooks executed live keep their outputs as the room fallback. Tool table in cell 0, print token usage, run real comparisons, no invented numbers.
- `mcp` is pinned `<2`: module 04 imports `mcp.server.FastMCP`, which is not in mcp 2.x. `strands-agents` is pinned to 1.69.0, the version every record was measured with.
- PyCon rules shaped the design: no mandatory paid tools, no large pre-installs, offline-capable. Keep every offline part working with the standard library where possible and say so when it does not (module 04).
- PyCon rejects LLM-written proposals. Do not generate proposal text in this repo. Facts for the submission are in `docs/pycon-notes.md` (PyCon US 2027).
- Style: no em dashes in prose, plain direct English, inclusive language, TRK params (`?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el`) on AWS, Strands and Kiro links in READMEs (owner convention; do not remove).
- License MIT-0, `Copyright Amazon`; keep LICENSE, CONTRIBUTING, CODE_OF_CONDUCT and the README Contributing, Security and License sections.

## Current state (2026-12-14)

Module 09 (graph instead of guessing, Relate by Neo4j) was added on branch `feat/relate-graph-module`, uncommitted (see its bullet below). The rest of this section describes branch `eval/rigorous-protocol` (uncommitted work). After an independent audit, module owners re-ran the evaluations under the updated `docs/evaluation-standard.md` on OpenAI `gpt-4o-mini` (module 06 also on `gpt-4o`, module 07's large model is `gpt-4o`) with strands-agents 1.69.0, mcp 1.30.0, macOS arm64, temperature 0 except the two determinism records and one module 06 record (0.7). The authoritative records, with seeds, trials and status, are listed in `docs/validation-plan.md` ("Evaluation after audit"): `module01_*_eval_20261214T003508Z` (`stats_v2`), `module01_determinism_*_20261214T022110Z`, `module02_*_eval_20261214T022709Z`, `module03_*_eval_20261214T022451Z`, `module04_*_eval_20261214T022800Z`, `module05_*_eval_20261214T003809Z` (`stats_v2`), `module05_determinism_*_20261214T022222Z`, `module06_second-model_gpt-4o_eval_20261214T004212Z` and `..._gpt-4o-mini_eval_20261214T004453Z` (`stats_v2`), `module07_routing_*_eval2_20261214T022138Z`, `module08_*_eval_20261214T022408Z`. The first evaluation records of modules 02, 03, 04, 07 and 08 are marked `superseded_by` and are never quoted. Offline `pytest`: 216 passed. All tokens are provider-reported (MEASURED).

Second audit (documentation only, no model calls, no record changed): the headline no longer says answers are "right every time"; it says the harness made agents more correct where code does the counting, comparing and checking (modules 01, 05 and 08 on `gpt-4o-mini`: right in every measured trial; `gpt-4o` baseline already right; no correctness gain in 02, 03, 04, 07). README line 5 names which records meet the standard and the exceptions (module 04 per scenario n = 12; modules 02 and 07 items pending owner review). The module 04 table rows are per scenario (headline) with pooled rows secondary, and the time-to-result text gives `wait_seconds=0` and `=10` separately. Module 08 "rules in the prompt" is described as graded more correct only by refusing every booking, with date errors, and listed under no detectable benefit; the module 08 README no longer says the hooks cost no tokens (verifier 1.31x, gate 0.977x) and separates the six fixed tasks from the evaluation's five tasks per seed. `LimitToolCounts` 0/30 loops is quoted as by construction. Rule 8 of the standard now asks for a seed-level sign test (net right trials per seed) besides the trial-level McNemar; `scripts/seed_sign_test.py` computes it and note 1 under the README table lists it. A first version used the majority outcome per seed, which discarded within-seed differences and wrongly downgraded six rows; the owner's lead decided on the net number of right trials per seed, and all six verdicts (module 05 lean and `cheapest`, module 06 `gpt-4o-mini` at 0.7 lean and `cheapest`, module 08 gate + verifier vs rules in the prompt, and rules added to gate + verifier) were restored because they pass both tests. Module 07 discloses the H20 grader defect; `heldout.py` docstring now lists what was changed after results. The superseded token total is labelled as modules 03, 04 and 08. During this pass README lines 52 to 94 (block-table row 04, "How do I get started?", the results heading, intro and table header, rows 01 pointer to 03) were accidentally overwritten and rebuilt from HEAD and from verbatim copies; the owner should review that region.

Framing the evidence supports: the harness moves counting, comparison and outcome checks into code. Where the model had to do those itself (modules 01, 05 and 08 on `gpt-4o-mini`) the best harness variants were right in every measured trial and the baseline was not; on `gpt-4o` (module 06) the baseline was already right in 35/36, and modules 02, 03, 04 and 07 show no correctness gain; it saves tokens when the code also shrinks what the model reads, and costs tokens when it adds checks or polling. The full table (k/n, Wilson interval, McNemar p, summed-token ratio with interval, verdict) is in the README; it is generated from the records.

- **01** (10 seeds x 3 sizes, 30 trials per variant): naive 1/30; manual pointer and selective tool 30/30 (more correct, summed-token ratios 0.0265 and 0.0121); native `ContextOffloader` 0/30 with more tokens (ratio 1.09). Determinism: right in all 5 repetitions on 0/10 -> 10/10 seeds (p = 0.002), one single reported total on 0/10 -> 10/10 seeds (p = 0.002).
- **02** (41 held-out questions, one per cluster): all 33 tools 38/41; top-3 18/41 and top-5 21/41 (less correct, fewer tokens); top-3 with fallback 35/41 (no detectable loss, ratio 0.68, because the fallback sent all 33 tools offline on 26 of 41 questions); typed decision 41/41 (p = 0.25, no token verdict: the decision call reports no usage; 0/5 on multi-intent questions). Two identical repeats of the all-33 variant changed no first tool.
- **03** (30 seeds, seed-derived truth): baseline correct 26/30 with a loop in 28/30; no variant changed correctness detectably. `LimitToolCounts` loops 28/30 -> 0/30 by construction (the cap makes more than 4 calls impossible), ratio 0.82; clear SUCCESS state ratio 0.66 but 24/30 still looped; windows 3 and 6 no detectable effect on correctness or tokens.
- **04** (12 seeds, 5 scenarios, outcome hidden from the model): correctness 12/12 per scenario (ok, fail, hang; below the standard's 30 trials, these per-scenario rows are the README headline, pooled 36/36 is secondary) for all three variants; handles cost 3.2x to 160x the blocking tool's tokens per scenario (3.2x to 7.1x with `wait_seconds=10`); the result does not arrive sooner.
- **05** (12 seeds x 3 queries, 36 trials): naive 28/36 (62% to 88%); lean and `cheapest` 36/36 (trial-level p = 0.008, seed-level sign test 7 / 0 / 5, p = 0.016, so the README verdict is more correct), ratios 0.12 and 0.097. Determinism: right in all 5 repetitions on 6/12 -> 12/12 seeds (p = 0.031); a single offer id 9/12 -> 12/12 (p = 0.25, not detectable).
- **06**: `gpt-4o` naive 35/36 (86% to 100%) (no detectable change in correctness, saving holds, ratio 0.12); `gpt-4o-mini` at temperature 0.7 naive 28/36 (62% to 88%), same verdicts as module 05 (more correct, seed-level 7 / 0 / 5, p = 0.016); `gpt-4o` seed-level 1 / 0 / 11, p = 1.00.
- **07** (48 held-out requests, 36 checkable): agreement with the assistant-written labels LLM router 26/48, keyword rule 35/48, length rule 43/48 (above always large, labels unreviewed, threshold not blind), always large 24/48; no router changed answer correctness or tokens detectably; capability: 3 small-fail/large-success cases and 0 the other way (p = 0.25).
- **08** (15 seeds x 5 tasks, 75 trials per variant): baseline 25/75, gate 45/75, verifier 55/75, gate + verifier 75/75 at 1.29x the baseline tokens; rules written in the prompt scored 45/75 only because `gpt-4o-mini` refused every booking, with date comparison errors (2030-07-10 read as before 2026-12-13); gate + verifier vs rules (15 / 0 / 0) and rules added to gate + verifier (0 / 15 / 0) pass the seed-level sign test (p < 0.001) and keep their more correct and less correct verdicts (valid bookings saved 0/30).
- **09** (12 seeds x 6 questions, 72 trials per variant, `module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z`; synthetic hotel worlds, truth in Python, grader unit-tested with real answers): the graph tool (harness-written parameterized Cypher in Relate) 72/72 (95% to 100%), vector RAG top-5 42/72 (47% to 69%), top-20 44/72, model-written read-only Cypher 54/72 (64% to 84%). Graph vs vector top-5: more correct (McNemar p < 0.001, seed-level sign test 12 / 0 / 0) and fewer tokens (sum ratio 0.303, 0.225 to 0.436); graph vs top-20: more correct, ratio 0.197; top-20 vs top-5: no detectable change in correctness, 1.54x tokens; model-written Cypher vs the templates: less correct (seed-level 0 / 12 / 0) and 1.32x tokens (1.23 to 1.48). Caveats: the vector agent answered NONE to all 12 `cities_without` questions (right only on the 6 even seeds whose truth is NONE), so "honest empty" did not separate variants; templates written for the six kinds; weak offline embedder; the record stores no model-written Cypher; the grader was fixed once after the run (`--regrade`, 0 of 288 rows changed); tuned on dev seeds 9001 to 9003 only.

What is NOT supported: that the graded outcome repeats more often with the harness (p = 0.25 in both determinism records; naive is already consistent, mostly by being consistently wrong); results on other vendors or model families.

Caveats: one vendor and one model family (`gpt-4o-mini`, `gpt-4o` in module 06 and as module 07's large model); synthetic seeded inputs; small n per scenario (10 to 48 independent units); the module 07 labels and the module 02 questions were written by the assistant and are pending owner review; the module 07 length threshold was not blind and H06's wording was fixed after the first results; module 04 per scenario has 12 trials. The 2026-12-13 records (N=3 or N=5) and the earlier `qwen2.5` records are exploratory; do not quote them.

Measured tokens: 8,172,250 in the 12 records in use (module 09 566,152, plus module 01 2,302,761, 01 determinism 1,259,757, 02 466,441 agent calls only, 03 495,645, 04 1,811,615, 05 208,842, 05 determinism 346,898, 06 208,860 on `gpt-4o` and 208,910 on `gpt-4o-mini` at 0.7, 07 55,459 answer tokens, routing calls not reported, 08 240,910); the superseded runs of modules 03, 04 and 08 add 1,448,503 (9,620,753 in total, 236,367 of them `gpt-4o`). The superseded runs of 02 and 07 are carried unchanged inside the records in use. These are measured tokens, so any cost is an estimate from them; no bill was checked (`docs/credits.md`).

Pending:

- Owner review of the module 07 labels (48 held-out and 24 tuned) and of the module 02 questions (10 tuned, 41 held-out), written by the assistant. The 9 original held-out questions of module 02 had been run once in an earlier exploratory record, so their results had been seen.
- Open-model phase on a laptop (Ollama `qwen2.5:3b`, then `gemma4:e2b`): the reworked modules are NOT re-run there. The RAM figures for `qwen2.5:3b` in `docs/open-models.md` are marked not verified.
- Module 08 rules-in-the-prompt wording on other models (one wording on `gpt-4o-mini` refused every valid booking).
- Module 07 H20 known defect, not fixed: the request does not ask for offer ids but the grader requires them (same defect as H06). Both models gave the right prices and total 416.13; counted correct, always large would be 36/36 and always small 33/36, no verdict flips. Fix the wording and re-run H20 (2 agent runs), or drop the id requirement for it, and report both like H06.
- Owner review of README lines 52 to 94, rebuilt after an accidental overwrite during the second-audit fixes (prose from HEAD, rows from verbatim copies and records).
- Strands Decider on the reworked module 07: optional (10.3 GB), never needed in the room.
- Re-run the long evaluations before the event (03 about 15 min, 04 about 54 min, 01 about 2.3M tokens) and compare their verdicts with the records.
- Module 08 numbering stays 08; the blocks define the order.
- PyCon US 2027 deadline: December 19, 2026. The proposal text is written by the author.

Gotchas: Relate connections are thread-affine and Strands runs sync tools on worker threads, so `HotelStore` pins every database call to one thread (a store opened on the main thread failed on the first tool call); `read_only=True` needs a file database (an in-memory one opens empty); without the 6-call cap a `vector_k20` pilot trial looped on searches until Strands reported a context window overflow and never returned; `vector.similarity.cosine` returns (1 + cosine) / 2. On Ollama, naive module 01 needs `OLLAMA_CONTEXT_LENGTH=32768` (default 4096 truncates it). `LLMDecisionModel` reports no usage, so its own token cost is unknown. In a sandboxed shell a backgrounded `ollama serve` dies when the command ends. A hosted-MCP 424 error, concurrent jobs and other models were not tested in module 04. Module 01's Swarm demo prints the tool-computed count against ground truth but is a single run, not a measured comparison.

Source repositories: `how-agents-evolve-sample-for-aws` is published as `resilient-agent-harness-sample-for-aws` (the old name redirects). Module 01's `native_tools.py` and `test_native_pointer.py` and module 04's terminal states and `wait_seconds` were ported from uncommitted work in `stop-wasting-tokens-sample-for-aws`.
