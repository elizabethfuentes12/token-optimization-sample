# Validation plan: open-model runs

## Honest status

The techniques in this tutorial are ideas adapted from the author's public repositories. Their earlier numbers (in each `DEEP_DIVE.md` and `docs/images`) come from earlier runs on other models and are not reproduced here. This repository was validated as follows:

- Offline suite (`python -m pytest -q`): passes. It tests helpers and, with a scripted fake model, the hook mechanisms of modules 03 and 08. It tests no model behavior.
- Wiring test against a FAKE local server: proves plumbing only.
- **Evaluation after audit (2026-12-14)**: every module re-evaluated on OpenAI `gpt-4o-mini` (module 06 also on `gpt-4o`) under the updated [evaluation-standard.md](evaluation-standard.md), saved as `*_eval_*` and `*_determinism_*` records. This is the current validation and the only source of quoted results (next section). The first evaluation records of modules 02, 03, 04, 07 and 08 are superseded and listed there.
- Reworked modules 00 to 08 first run on `gpt-4o-mini` on 2026-12-13 (N=3 or N=5 on identical inputs). Those records are **earlier and exploratory, superseded** by the evaluation records; they are kept for the history only and are never quoted as results.
- Earlier open-model runs on one CPU sandbox (`qwen2.5` 3B and 7B, 2026-12-11 and 12), kept below and marked as earlier. Several used different data, questions or scoring than the gpt-4o-mini records, so they are not comparable row by row.
- NOT run: the reworked modules on a laptop with Ollama (next phase), module 09 with a trained embedding model instead of the offline `HashingEmbedder`, the Strands Decider on the reworked module 07, and a metered-cost check (no bill was checked).

No AWS service is needed for any of this. Amazon Bedrock stays only as an optional `LLM_PROVIDER`.

## Protocol

For every claim "A uses fewer tokens than B":

1. Start an OpenAI-compatible server (Ollama, vLLM or llama.cpp) and set `LLM_PROVIDER`, `LLM_MODEL` in `.env`.
2. Run `python modules/06-open-model-lab/benchmark.py --runs 5` (or add a scenario using `token_lab.bench`).
3. The record stores: model, server version, date (UTC), N runs, temperature, Python, strands-agents and mcp versions, and per-run MEASURED input/output/total tokens, cycles, correctness, and any error. The API key is never stored.
4. Check that "Usage reported" is yes. A server that reports no usage gives zeros and proves nothing.
5. Claim a saving only under [evaluation-standard.md](evaluation-standard.md): paired trials, token-ratio interval below 1, and correctness reported with its own interval. Runs with fewer trials are exploratory.
6. Commit the JSON under `docs/validation-results/` and add one row below. Never edit numbers by hand.

At temperature 0 on one machine repeated runs can be identical (zero spread). That shows repeatability, not that other models or servers behave the same.

## Evaluation after audit (2026-12-14)

Module owners re-ran the evaluations after an independent audit, under the updated [evaluation-standard.md](evaluation-standard.md): the unit is the seed with a cluster bootstrap; a correctness claim needs the interval AND the exact McNemar p below 0.05; the primary token metric is the summed-token ratio with a cluster interval; a determinism claim needs at least 5 repetitions per seed at a temperature above 0. Records quoted anywhere in this repository are only the ones in the first table. Environment, from the records: provider `openai` (default endpoint), Python 3.11.7, strands-agents 1.69.0, mcp 1.30.0, Darwin arm64, run on 2026-12-14. Tokens are provider-reported (MEASURED). Where a record has a `stats_v2` block, the paired numbers come from it; the older `stats` or `summary` paired numbers in the same file are superseded by it.

### Records in use

| Module | Record (in `validation-results/`) | Model, temperature | Seeds or units | Trials | Analysis | Measured tokens | Status |
|---|---|---|---|---|---|--:|---|
| 01 | `module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json` | `gpt-4o-mini`, 0.0 | 10 seeds (1 to 10) x 3 sizes (100, 200, 600 hours) | 4 variants x 30 trials, 1 repetition | `stats_v2` (restat) | 2,302,761 | complete; naive had 1 `MaxTokensReachedException` |
| 01 determinism | `module01_determinism_gpt-4o-mini_20261214T022110Z.json` | `gpt-4o-mini`, 0.7 | 10 seeds (1 to 10), size 200 | 3 variants x 10 seeds x 5 repetitions | `determinism` block (`token_lab.consistency`) | 1,259,757 | complete |
| 02 | `module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json` | `gpt-4o-mini`, 0.0 | 41 held-out and 10 tuned questions (the unit is the question) | 5 variants x 51 questions plus 2 repeats of the all-33 variant on the held-out set (337 rows) | paired comparisons in the record, sequence grading (`grade_sequence`) | 466,441 | PARTIAL: questions written by the assistant and not reviewed by the owner (9 of the 41 had been run before); the typed decision's own call reports no usage |
| 03 | `module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json` | `gpt-4o-mini`, 0.0 | 30 seeds (201 to 230) | 5 variants x 30 trials, 4 worker processes | paired vs baseline in the record; seed-derived truth, negation-aware grader | 495,645 | complete; window 6 had 1 recursion-limit error, reported |
| 04 | `module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json` | `gpt-4o-mini`, 0.0 | 12 seeds (301 to 312), 5 scenarios | 156 trials, strictly sequential, outcome hidden from the model (`JOB_SCENARIO`) | per scenario and pooled, in the record | 1,811,615 | PARTIAL: 12 trials per scenario and variant; the pooled 36 depend on the scenario mix; wall time 3249.9 s |
| 05 | `module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json` | `gpt-4o-mini`, 0.0 | 12 seeds x 3 queries | 3 variants x 36 trials | `stats_v2` (restat) | 208,842 | complete |
| 05 determinism | `module05_determinism_gpt-4o-mini_20261214T022222Z.json` | `gpt-4o-mini`, 0.7 | 12 seeds, near-tie query | 3 variants x 12 seeds x 5 repetitions | `determinism` block | 346,898 | complete |
| 06 | `module06_second-model_gpt-4o_eval_20261214T004212Z.json` | `gpt-4o`, 0.0 | same 12 seeds and queries as module 05 | 3 variants x 36 trials | `stats_v2` (restat) | 208,860 | complete |
| 06 | `module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json` | `gpt-4o-mini`, 0.7 | same 12 seeds and queries as module 05 | 3 variants x 36 trials | `stats_v2` (restat) | 208,910 | complete |
| 07 | `module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json` | `gpt-4o-mini` small, `gpt-4o` large, 0.0 | 48 held-out requests (the unit is the request) | 48 routing decisions per router; 36 checkable requests x 2 models (72 agent runs) plus 2 re-run H06 answers | router agreement, `as_run`, `h06_excluded`, `h06_fixed`, capability | 55,459 | PARTIAL: labels written by the assistant and not reviewed; length threshold not blind; H06 wording fixed after the first results; routing calls report no usage |
| 08 | `module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json` | `gpt-4o-mini`, 0.0 | 15 seeds (1 to 15) x 5 tasks | 6 variants x 75 trials (450 rows) | paired comparisons in the record (`correct`, `correct_report`, `no_false_claim`, `no_invalid_reached`) | 240,910 | complete; tool failures are injected |
| 09 | `module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json` | `gpt-4o-mini`, 0.0, relate-db 1.6.0 | 12 seeds (1 to 12) x 6 questions; tuned on dev seeds 9001 to 9003 only | 4 variants x 72 trials (288 rows), paired | `stats` block (`token_lab.stats.paired`, seed-level sign test) | 566,152 | complete; the grader was fixed after the run and the stored answers re-graded (`--regrade`, 0 of 288 rows changed); the questions are synthetic and the graph templates were written for the six question kinds; the vector baseline uses the offline `HashingEmbedder`; the record stores no Cypher written by the model |

Git state: module 01 determinism, module 02, module 03, module 04, module 05 determinism, module 07, module 08, module 09 stored the commit SHA and `git_dirty: true` (the work was uncommitted when the records were made). The records of modules 01, 05 and 06 do not store the git state; their `stats_v2` blocks were added by `scripts/restat.py`, which does not change raw rows. Module 07's record has `labels_reviewed_by_owner: false`.

### Superseded records (never quote)

Each of these is marked `superseded_by` in its JSON and is kept for its raw rows only.

| Module | Superseded record | Superseded by | Measured tokens | Why |
|---|---|---|--:|---|
| 02 | `module02_tool-selection_gpt-4o-mini_eval_20261214T003740Z.json` | `module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json` | 264,840 | first-tool grading only and intervals not clustered by question. Its 255 rows are carried unchanged into the superseding record |
| 03 | `module03_reasoning-loops_gpt-4o-mini_eval_20261214T003630Z.json` | `module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json` | 453,270 | Ground truth was the cheapest price among the calls the run executed (favours variants that make fewer calls); the grader accepted answers that state the correct price but call it over budget (6 of 150 rows); repetitions of a seed were treated as independent. Do not quote its rates; the superseding record uses seed-derived truth, a negation-aware grader and seeds as the unit. |
| 04 | `module04_mcp-async_gpt-4o-mini_eval_20261214T004725Z.json` | `module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json` | 842,420 | The model passed scenario='hang' in its own tool call (it knew the outcome); results were pooled across scenarios; two repetitions of a seed were treated as independent; the quoted wall time differed from the record. Its finding that wait_seconds=0 fails the hang scenario did not replicate with the outcome hidden. Do not quote it. |
| 07 | `module07_routing_gpt-4o-mini_eval_20261214T004022Z.json` | `module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json` | 54,262 | the first analysis of the same 72 agent runs (the superseding record reuses the rows and re-analyses them) |
| 08 | `module08_validate-and-verify_gpt-4o-mini_eval_20261214T003538Z.json` | `module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json` | 152,813 | 12 seeds, 4 variants, no rules-in-the-prompt variant, ad-hoc mean-ratio analysis |

The earlier records without `_eval_` in the name (N=3 or N=5 on identical inputs, 2026-12-13 and the notebook runs of 2026-12-14 of modules 03 and 04) are exploratory and are listed further down.

### Measured tokens

- The 12 records in use hold 8,172,250 measured tokens (module 09 adds 566,152), of which 236,367 are `gpt-4o` (module 06 and module 07's large-model runs) and the rest `gpt-4o-mini`.
- The superseded runs of modules 03, 04 and 08 were separate model calls and add 1,448,503 tokens. The superseded runs of modules 02 and 07 (264,840 and 54,262 tokens) are carried unchanged inside the records in use, so they are not added again.
- Not counted: module 01's cost probe (about 150,000 tokens, not in a record), the LLM router's routing calls and the typed decision's own calls (no usage reported), the exploratory notebook runs, and the runs of 2026-12-13.
- No bill was checked. See [credits.md](credits.md) for the totals and for how to turn them into an estimated cost.

Budgets and runtimes for a rerun: [instructor-guide.md](instructor-guide.md#evaluation-budgets-and-runtimes).

What these records support: Python computing or checking gave correct answers where the model counting, comparing or reporting did not (modules 01, 05 on `gpt-4o-mini`, 08, and 09, where a graph database computed what the model got wrong from five chunks), and the answers were right in every repetition at temperature 0.7 (modules 01 and 05 determinism); fewer tokens when the code also shrank what the model read (modules 01, 05, 02 with the fallback, 03 with `LimitToolCounts` and the clear state); more tokens for checks and polling (module 04 handles, module 08 verifier, module 01 `ContextOffloader`); no detectable benefit from module 03 windows 3 and 6, module 07 routing and module 08 rules written in the prompt. They do not support: that the graded outcome repeats more often (p = 0.25 in both determinism records), results on other vendors or model families, a failure rate for your agent, any claim that a harness beats a bigger model, or the module 07 and module 02 held-out numbers as final until the owner reviews the labels and questions. The results with the numbers are in the [README](../README.md#what-do-the-measurements-show).

## Earlier exploratory runs on gpt-4o-mini (2026-12-13), superseded

Everything from here to the end of the `gpt-4o-mini` section is **earlier and exploratory** (N=3 or N=5 on identical inputs, temperature 0; the `module03_..._20261214T014939Z`, `..._20261214T033724Z`, `module04_..._20261214T014215Z` and `..._20261214T032554Z` records are notebook runs of the same kind). The records are kept for the history. Do not quote them as results; use the evaluation section above. The Status column below describes those earlier runs only.

Environment, from the saved records: provider `openai` (default endpoint), model `gpt-4o-mini` (module 06 also `gpt-4o`), macOS arm64, Python 3.11.7, strands-agents 1.69.0, mcp 1.30.0. Tokens are provider-reported (MEASURED, usage reported: yes) unless a row says "not reported". Status: **VERIFIED** = run live, record saved, numbers in the module README match the record; **PARTIAL** = run, with a stated limit on what it supports; **NOT RUN**.

| Module | Record (in `validation-results/`) | N | What is measured | Status |
|:-:|---|---|---|---|
| 01 | `module01_context-overflow_gpt-4o-mini_20261213T223800Z.json` | 3 per variant, 4 variants | Total tokens and correctness (true ERROR total 54 and top service, computed in Python) for naive, manual pointer, native `ContextOffloader`, selective tool. Naive mean 35,651 (0/3, two runs ended in `MaxTokensReachedException`), pointer 980 (3/3), native 31,064 (0/3), selective 441 (3/3) | VERIFIED (naive row mixes failed runs) |
| 02 | `module02_tool-selection_gpt-4o-mini_20261213T231410Z.json` | 3 per variant, 10 tuned and 9 held-out questions (57 requests per variant) | First tool called against the expected tool, tokens per request, offline recall. All 33: 27/30 tuned, 27/27 held-out, 2,410 tokens. Hook top-3: 27/30 and 15/27, 388 tokens. Typed decision: 27/30 and 27/27, 259 tokens. | PARTIAL: the typed decision's own call reported no usage (57 of 57), and repeats were identical (19 independent questions) |
| 03 | `module03_reasoning-loops_gpt-4o-mini_20261213T223953Z.json` | 3 per scenario, 5 scenarios | Executed and blocked calls from message history, tokens, answer completeness. Ambiguous 2,343 tokens (6.7 calls); window 3 blocked 0 (2,359); window 6 blocked 1.3 (2,380); clear states 502; `LimitToolCounts` 1,033 with completeness 1/3 | VERIFIED (loop reproduced; debounce saved nothing; completeness is a heuristic) |
| 04 | `module04_mcp-async_gpt-4o-mini_20261213T225741Z.json` | 3 per row, 3 scenarios x 3 variants | Time to handle, time to result, polls, tokens, correctness backed by the server's terminal state. ok: sync 861, `wait_seconds=0` 10,387, `wait_seconds=10` 1,529 tokens. hang: `wait_seconds=0` 0/3, `wait_seconds=10` 3/3 | VERIFIED (correctness is a wording heuristic; hosted-MCP 424 error and concurrent jobs not tested) |
| 05 | `module05_cost-report_gpt-4o-mini_20261213T223654Z.json` | 3 per variant | naive 3,960, lean 586, cheapest 463 tokens; all 3/3 on cheapest offer id AND price | VERIFIED (temperature 0: identical runs, so no spread shown) |
| 05 | `flight-search-naive-vs-lean_gpt-4o-mini_20261213T221345Z.json` | 5 per variant | Earlier gpt-4o-mini run before the rework: naive 3,960, lean 586, 5/5 | Earlier |
| 06 | `module06_second-model-spread_gpt-4o-mini_20261213T223738Z.json` | 5 per variant, temperature 0.7 | naive 3,959 to 3,967, lean 580 to 586, cheapest 456 to 465; all correct | VERIFIED |
| 06 | `module06_second-model-spread_gpt-4o_20261213T223816Z.json` | 3 per variant, temperature 0 | naive 3,959, lean 578 to 584, cheapest 460; all correct | VERIFIED (one vendor, two models; naive was already correct, so no correctness gap) |
| 07 | `module07_routing_gpt-4o-mini_20261213T223946Z.json` | 3 passes x 24 requests = 72 decisions | `LLMDecisionModel` router with uncertainty ON: 39/72 correct, 0 under-routed, 33 over-routed, 21 uncertain escalated. Always-large baseline 33/72 | PARTIAL: labels not owner-reviewed; routing tokens not reported; the rule router's 24/24 is a fit |
| 07 | `module07_routing-branch_gpt-4o-mini_20261213T224146Z.json` | 6 requests x 3 runs, small `gpt-4o-mini`, large `gpt-4o` | Always small 18/18 and 14,594 tokens; always large 18/18 and 14,318 gpt-4o tokens; routed 18/18 and 14,318 (all six sent to large, nothing saved) | PARTIAL: six requests is a smoke test; the router call's tokens are not counted |
| 08 | `module08_validate-and-verify_gpt-4o-mini_20261213T223621Z.json` | 5 runs x 6 tasks per variant | Ledger-based counts. Baseline: 7 invalid calls reached the tool, 5 of 10 valid saved, 17 false claims, 2,980 tokens per run, 0/5 fully right. Gate: 0, 5, 10, 3,013, 0/5. Gate + verifier: 0, 10, 0, 3,986, 5/5 | VERIFIED (six tasks written for this module; T2 and T3 tool failures are injected) |
| 00 | none (executed notebook outputs only) | 1 | Part C live call | VERIFIED as a run, no record |
| 01 Swarm | none (single run, prints tool-computed count against ground truth) | 1 | Not a comparison; no tokens quoted | NOT a measurement |
| 07 | Strands Decider E2B on the reworked module | | | NOT RUN (optional, 10.3 GB; see the earlier decider row below) |
| All | Reworked modules on a laptop with Ollama | | | NOT RUN (next phase) |

What these records support: Python computing or checking gave correct answers where the model reading or claiming did not (modules 01 and 08); tool filtering by hashing recall saved tokens and lost accuracy on questions it was not tuned on (module 02); the debounce hook saved nothing, handles and the verifier cost tokens, and routing saved nothing in the real branch (modules 03, 04, 08, 07); a lean tool output cut tokens on two OpenAI models with every run correct (modules 05 and 06). They do not support: results on other model families or larger models, a failure rate for your agent, or any claim that a harness beats a bigger model (on module 06 the naive variant was already correct on both models). Cost of these earlier runs: an estimated 1.5M `gpt-4o-mini` tokens and 30k `gpt-4o` tokens, estimated from measured token counts; no bill was checked (see [credits.md](credits.md)).

## Earlier open-model runs: measured so far (qwen2.5, 2026-12-11)

Earlier record, kept for reference; not comparable with the gpt-4o-mini section where the agents changed data, questions or scoring (01, 02, 03, 04, 05 and 06 were reworked).

Environment (from the saved record, nothing estimated): Ollama 0.40.22 on Linux x86_64 (CPU), model `qwen2.5:3b` (Ollama id 357c53fb659c, pulled 2026-12-11), temperature 0, Python 3.11.15, strands-agents 1.69.0, mcp 1.30.0, N = 5 runs per variant, run date 2026-12-11. Record: [validation-results/flight-search-naive-vs-lean_qwen2.5_3b_20261211T235633Z.json](validation-results/flight-search-naive-vs-lean_qwen2.5_3b_20261211T235633Z.json).

| Variant | N | Total tokens (all 5 runs) | Correct | Usage reported |
|---|--:|--:|--:|:-:|
| naive tool output | 5 | 4,700 each | 0/5 | yes |
| lean tool output | 5 | 874 each | 5/5 | yes |

Reading: on this one small model, the naive variant used more tokens and the model did not return the correct offer in any run; the lean variant returned it in every run. This is one model, one scenario, one machine. It does not show the saving holds for other models, and the "naive was wrong" result is a property of a 3B model, not of the technique.

### Module 07: decision routing (earlier, measured 2026-12-12)

Environment (nothing estimated): Linux x86_64 container, 8 vCPU Intel Xeon Platinum 8488C, 30 GB RAM, no GPU; Python 3.11.15. Set: 24 requests from `modules/07-decision-routing/scenarios.py` (13 small, 11 large), labels written by the assistant from one rule and NOT yet reviewed by the owner. N = 3 passes per router (72 decisions).

- Decider: `StrandsAgents/strands-decider-E2B-gemma4-v2-2611`, revision `eca68159a790d1e7ff93559d166dc3fbe24d5975`, bf16 on CPU, strands-decider 0.4.0, torch 2.15.0+cpu, transformers 5.27.1. Record: [validation-results/routing_decider-E2B-gemma4-v2-2611_20261212T002549Z.json](validation-results/routing_decider-E2B-gemma4-v2-2611_20261212T002549Z.json). Separately measured: peak resident memory 4.2 GB after loading and one decision (`resource.getrusage`), load 4.7 s from local disk, first decision 9.6 s (warm-up).
- LLM router: `strands.LLMDecisionModel` on `qwen2.5:3b` (Ollama 0.40.22, id 357c53fb659c), temperature 0, strands-agents 1.69.0. Record: [validation-results/routing_llmdecision-qwen2.5_3b_20261212T003100Z.json](validation-results/routing_llmdecision-qwen2.5_3b_20261212T003100Z.json).

| Router | Decisions | Correct | Under-routed | Over-routed | Mean s per decision | Routing tokens |
|---|--:|--:|--:|--:|--:|--:|
| decider E2B v2 | 72 | 69 | 3 | 0 | 0.36 | 8,238 (engine-reported) |
| LLMDecisionModel, qwen2.5:3b | 72 | 41 | 27 | 4 | 1.88 | not reported (0) |
| always large (no routing) | 72 | n/a | 0 | 39 | n/a | n/a |

Reading: the 3 decider misses are one request repeated three times (confidence 0.86). The rule router scores 24/24 because it was written while looking at the labels, so it is not a result. The token saving downstream of routing (large-model tokens not spent on `small` requests) has NOT been measured; run module 05 on a `small` request to measure it.

## Earlier matrix of live runs (qwen2.5, 2026-12-11 and 2026-12-12)

Common environment, from the saved records: Ollama 0.40.22, Linux x86_64 CPU sandbox (not a laptop), Python 3.11.15, strands-agents 1.69.0, mcp 1.30.0, temperature 0. Tokens are server-reported (usage reported: yes) unless a row says otherwise. At temperature 0 repeated runs are often identical (zero spread), so N shows repeatability, not variance.

| Module / scenario | Model | Context (`num_ctx`) | N | Result | Record | Notes |
|---|---|---|--:|---|---|---|
| 00 setup, `check_setup.py --live` | `qwen2.5:7b` | default | 1 | all required checks passed, reply `ready`, 36 tokens | none (console output) | the API-key message printed "an API key is set" for Ollama; fixed in code |
| 01 context overflow: naive JSON vs pointer | `qwen2.5:3b` | 32768 | 3 per variant | naive mean 19,070 tokens (19,021 / 19,188 / 19,002), correct 0/3; pointer mean 2,284 (1,852 / 2,540 / 2,460), correct 3/3; 8.3x fewer tokens | [record](validation-results/context-overflow-naive-vs-pointer_qwen2.5_3b_20261212T015910Z.json) | one model, one query. N=3 not 5 (one naive run took about 15 min on a contended CPU). At Ollama's default 4096 context the naive prompt (about 19k tokens) is truncated, so the naive column needs 32768. 7b NOT run. "Correct" = the answer states the true ERROR count of the dataset the agent held. Naive answers were wrong or just echoed the data; in pointer runs 2 and 3 the model fetched twice |
| 02 tool selection: all 33 tools vs top-3 (HashingEmbedder) | `qwen2.5:3b` | 32768 | 10 questions x 3 | mean input tokens 3,590 vs 533 (6.7x fewer); right tool called 24/30 in both | [record](validation-results/tool-selection-all-vs-top3_qwen2.5_3b_20261212T023952Z.json) | same count of right tools, NOT the same questions: top-3 fixed "Compare hotel prices in Lisbon" (0/3 to 3/3) and lost "How many bags can I check" (3/3 to 0/3, the model called no tool); "How much is 200 USD in euros" 0/3 in both. Repeats were identical, so effectively 10 independent questions. Expected tool was in the top-3 for 10/10 questions |
| 03 reasoning loops (debounce, limits) | `qwen2.5:3b` | default | 1 per variant | **PARTIAL, loop NOT reproduced.** ambiguous 922 tokens, DebounceHook 974 (blocked 0 calls), clear states 773, limits unhooked 1,546 (6 calls); limits hooked never finished; all runs correct 1/1 | [record](validation-results/03-reasoning-loops_qwen2.5_3b_20261212T013800Z.json) | the model made 2 calls and stopped, so the hook had nothing to block and cost slightly more tokens. No saving can be claimed and hooks were NOT shown cancelling a call on a live model. N=1, not 5; 7b not run. The hook mechanism is covered by an offline test with a scripted fake model (`tests/test_hooks_mechanism.py`), which is a mechanism test, not model behavior |
| 04 MCP async handle | `qwen2.5:3b` | default | 3 per variant | **tool latency, not tokens.** blocking: 965 tokens each, tool time 15.0 s, correct 3/3. handle: 4,366 / 4,320 / 4,376 tokens (mean 4,354, MORE than blocking), tool time 0.01 s, correct 2/3 | [record](validation-results/mcp-async-blocking-vs-handle_qwen2.5_3b_20261212T012557Z.json) | the handle pattern returns control in 0.01 s instead of 15 s but the agent then polls (8 cycles in run 1), which re-sends context, so it costs about 4.5x the tokens here. Its benefit is not blocking, not token saving. The handle variant is two prompts on one agent (start the job, then ask for the result). Run 2 scored wrong only because its answer ("the job has completed ... processed successfully") did not repeat the string "Processed: large dataset" the scorer looks for; the model did report completion. Runs 1 and 3 polled once, saw PROCESSING and said the job was still running (the job needs 10 s). `check_job_status` also deleted a job on its first COMPLETED read; that is not what caused the 2/3, but it is changed so a second check returns the same result. Wall-clock times were affected by CPU contention and are not quoted |
| 05 flight search, naive vs lean | `qwen2.5:3b` | default (not stored in the record) | 5 per variant | naive 4,700 tokens each (in 4,295 / out 405), correct 0/5; lean 874 each (in 776 / out 98), correct 5/5; 5.4x fewer | [record](validation-results/flight-search-naive-vs-lean_qwen2.5_3b_20261211T235633Z.json) | `run_cost_report.py` itself was not run separately; `benchmark.py` uses the identical loop and tools |
| 05 / 06 second, larger model | `qwen2.5:7b` | default 4096 | 5 per variant | naive 5,638 tokens each (in 4,295 / out 1,343), correct 0/5; lean 874 each, correct 5/5; 6.5x fewer | [record](validation-results/module05-06_flight-search-naive-vs-lean_qwen2.5_7b_20261212T025500Z.json) | the server log showed the naive prompt truncated at 4096 (`truncated = 1`), so the naive correctness gap is partly the context limit, not only model weakness; I did not retest with a larger context. Rows came from a resumable driver with the same loop (`benchmark.py` saved only at the end, which timed out; now fixed). `server_version` was filled in by hand in the record |
| 06 lab on `qwen2.5:3b` | `qwen2.5:3b` | default | 5 per variant | reproduced the 05 numbers exactly: naive 4,700 vs lean 874, 0/5 vs 5/5 | [record](validation-results/module06_flight-search-naive-vs-lean_qwen2.5_3b_20261212T014022Z.json) | |
| 07 routing, decider E2B | see above | n/a | 3 x 24 | 69/72 correct | see above | labels not reviewed by the owner |
| 07 downstream tokens saved per `small` route | | | | NOT RUN | | |
| `docs/strands-harness-features.md` | n/a | n/a | n/a | the doc has no runnable snippets, only import paths and an API table; every path imports and every named symbol exists (extras needed: `strands-agents[cost-estimator]`, `cedarpy`, `dogwood-aws`) | none | behavior on a real model was NOT run for any row |

## What the earlier open-model records do and do not support

Supported, for the earlier models and scenarios only:

- The same harness change (lean tool output, module 05) moves `qwen2.5:3b` and `qwen2.5:7b` from 0/5 to 5/5 correct and cuts tokens 5.4x and 6.5x. The 7b model without the harness (0/5) did worse than the 3b model with it (5/5). Caveat: the naive variant was truncated by Ollama's 4096 default context on the 7b run.
- A code-side pointer (module 01) took `qwen2.5:3b` from 0/3 to 3/3 correct and from a mean of 19,070 to 2,284 tokens. Only the 3b model was run.
- Tool filtering (module 02) cut mean input tokens 6.7x with equal right-tool counts (24/30), with per-question changes in both directions.

Not supported:

- "Model size does not matter." Two sizes of one family on one scenario (modules 05 and 06) cannot show that. The records show that a harness change mattered more than going from 3B to 7B in that scenario.
- Any token saving from module 03 hooks or module 04 handles. On `qwen2.5:3b` module 03 did not reproduce the loop and module 04 used more tokens. On `gpt-4o-mini` the loop reproduced but the debounce hook still saved nothing, and module 04 still cost more tokens (see above).
- Results on other model families, larger models, or a laptop. Timings were measured on a contended CPU and are not quoted.

## Metered models: from measured tokens to money

Open models run locally and have no per-token price, so the records above are in tokens, not dollars. The token counts are still the real consumption of each harness, so a metered API would bill for them (and a larger prompt also means more latency). To convert a saved record, with prices from your provider's pricing page:

```bash
python scripts/tokens_to_cost.py docs/validation-results/module06_flight-search-naive-vs-lean_qwen2.5_3b_20261212T014022Z.json --price-in <USD per Mtok> --price-out <USD per Mtok>
```

`run_cost_report.py` does the same live with `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK`. The `gpt-4o-mini` runs above are metered, but no bill was checked, and another model tokenizes differently, so a converted result is an estimate of cost, not a quote.

## Still to run

| Item | Why it is open |
|---|---|
| Reworked modules 00 to 08 on a laptop with Ollama (`qwen2.5:3b`, then `gemma4:e2b`) | NOT RUN. The next phase; the open-model path exists but is untested on the reworked code |
| Strands Decider E2B on the reworked module 07, and downstream tokens saved per `small` route | NOT RUN. Optional, 10.3 GB. The earlier run was on the old module |
| Module 07 labels (24 tuned, 48 held-out) and module 02 questions (10 tuned, 41 held-out) reviewed by the owner | Written by the assistant; the 9 original held-out questions of module 02 had been run once before |
| Module 08 rules-in-the-prompt wording on other models | `gpt-4o-mini` refused every valid booking with one wording; other wordings and models are untested |
| Module 02 with a real embedder (`EMBED_PROVIDER=openai`) on the held-out set | Not run; the hook result is for the hashing embedder only |
| Evaluations on a second vendor or model family | One vendor (OpenAI) so far; temperature 0 except one module 06 record and the two determinism records (0.7) |
| Modules 01 to 04 and 08 on a model other than `gpt-4o-mini` | Loop length and polling behavior depend on the model |

**Second run of the earlier exploratory set (final integration check, 2026-12-13 23:47-23:49 UTC; earlier and superseded).** Every notebook was re-executed live on gpt-4o-mini after all changes, without errors; the saved notebook outputs come from this run. Modules 03 and 04 saved new records that agree with the first ones within the run-to-run spread:
- `module03_reasoning-loops_gpt-4o-mini_20261213T234745Z.json`: ambiguous 2,341 mean tokens (1,257 to 2,887), debounce window 3 2,041, window 6 2,494, clear states 503; all complete 3/3 except as listed in the record.
- `module04_mcp-async_gpt-4o-mini_20261213T234934Z.json` (9 rows per variant across ok, fail, hang): sync 867 mean tokens, 9/9 correct; `wait_seconds=0` 11,453, 6/9 (the hang runs fail again); `wait_seconds=10` 2,015, 9/9.
