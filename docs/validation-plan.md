# Validation plan

What is validated, how to add a record, and what is still open. Every comparison of the current records is in the generated [results.md](results.md). The method is in [evaluation-standard.md](evaluation-standard.md). History of replaced records: [CHANGELOG.md](CHANGELOG.md).

## Status

- Offline suite (`python -m pytest -q`): passes without a key. It tests helpers and, with a scripted fake model, the hook mechanisms of modules 03 and 08. It tests no model behavior.
- A wiring test against a fake local OpenAI-compatible server proves plumbing only.
- Every module was evaluated live on OpenAI `gpt-4o-mini` (module 06 also on `gpt-4o`, and module 07's large model is `gpt-4o`) under [evaluation-standard.md](evaluation-standard.md) and saved as `*_eval_*` and `*_determinism_*` records. Only these records are quoted as results.
- Records without `_eval_` or `_determinism_` in the name (earlier runs with N=3 or N=5 on identical inputs, runs on `qwen2.5` through Ollama on one CPU sandbox, notebook runs) are exploratory. They stay in `validation-results/` as raw history and are never quoted.
- Not measured: the current modules on a laptop with Ollama, module 09 with a trained embedding model instead of the offline `HashingEmbedder`, the Strands Decider on the current module 07, and a metered-cost check (no bill was checked).

No AWS service is needed. Amazon Bedrock stays only as an optional `LLM_PROVIDER`.

## How do I add a record?

1. Set `LLM_PROVIDER` and `LLM_MODEL` in `.env` (an OpenAI-compatible server such as Ollama, vLLM or llama.cpp also works).
2. Run the module's evaluation script (the commands are in [AGENTS.md](../AGENTS.md#commands)) or build a record with `token_lab.bench`.
3. The record stores model, server version, date (UTC), seeds, temperature, Python, strands-agents and mcp versions, the git SHA and dirty flag, and per-run MEASURED input, output and total tokens, cycles, correctness and any error. The API key is never stored.
4. Check that usage is reported. A server that reports no usage gives zeros and proves nothing.
5. Claim a saving only under [evaluation-standard.md](evaluation-standard.md): paired trials, a token-ratio interval below 1, and correctness with its own interval. Fewer trials are exploratory.
6. Commit the JSON under `docs/validation-results/`, add the record to `scripts/make_results.py` if it is a new family, and run `python scripts/make_results.py`. Never edit numbers by hand.

At temperature 0 on one machine, repeated runs can be identical. That shows repeatability, not that other models or servers behave the same.

## Which records are authoritative?

Environment: provider `openai` (default endpoint), macOS arm64, Python 3.11.7, strands-agents 1.69.0, mcp 1.30.0, openai 3.68.0, relate-db 1.6.0. Tokens are provider-reported (MEASURED). Some records were produced from a working tree with uncommitted changes (`git_dirty: true` in the record), so their recorded SHA may not match a commit. The records of modules 01, 05 and 06 carry `stats_v2` blocks added by `scripts/restat.py`, which never changes the raw rows.

| Module | Record (in `validation-results/`) | Model, temperature | Seeds or units | Trials | Analysis | Status |
|---|---|---|---|---|---|---|
| 01 | `module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json` | `gpt-4o-mini`, 0.0 | 10 seeds (1 to 10) x 3 sizes (100, 200, 600 hours) | 4 variants x 30 trials, 1 repetition | `stats_v2` (restat) | complete; naive had 1 `MaxTokensReachedException` |
| 01 determinism | `module01_determinism_gpt-4o-mini_20261214T022110Z.json` | `gpt-4o-mini`, 0.7 | 10 seeds (1 to 10), size 200 | 3 variants x 10 seeds x 5 repetitions | `determinism` block (`token_lab.consistency`) | complete |
| 02 | `module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json` | `gpt-4o-mini`, 0.0 | 41 held-out and 10 tuned questions (the unit is the question) | 5 variants x 51 questions plus 2 repeats of the all-33 variant on the held-out set (337 rows) | paired comparisons in the record, sequence grading (`grade_sequence`) | PARTIAL: questions written for this tutorial, not independently labeled (9 of the 41 had been run before); the typed decision's own call reports no usage |
| 03 | `module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json` | `gpt-4o-mini`, 0.0 | 30 seeds (201 to 230) | 5 variants x 30 trials, 4 worker processes | paired vs baseline in the record; seed-derived truth, negation-aware grader | complete; window 6 had 1 recursion-limit error, reported |
| 04 | `module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json` | `gpt-4o-mini`, 0.0 | 12 seeds (301 to 312), 5 scenarios | 156 trials, strictly sequential, outcome hidden from the model (`JOB_SCENARIO`) | per scenario and pooled, in the record | PARTIAL: 12 trials per scenario and variant; the pooled 36 depend on the scenario mix; wall time 3249.9 s |
| 05 | `module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json` | `gpt-4o-mini`, 0.0 | 12 seeds x 3 queries | 3 variants x 36 trials | `stats_v2` (restat) | complete |
| 05 determinism | `module05_determinism_gpt-4o-mini_20261214T022222Z.json` | `gpt-4o-mini`, 0.7 | 12 seeds, near-tie query | 3 variants x 12 seeds x 5 repetitions | `determinism` block | complete |
| 06 | `module06_second-model_gpt-4o_eval_20261214T004212Z.json` | `gpt-4o`, 0.0 | same 12 seeds and queries as module 05 | 3 variants x 36 trials | `stats_v2` (restat) | complete |
| 06 | `module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json` | `gpt-4o-mini`, 0.7 | same 12 seeds and queries as module 05 | 3 variants x 36 trials | `stats_v2` (restat) | complete |
| 07 | `module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json` | `gpt-4o-mini` small, `gpt-4o` large, 0.0 | 48 held-out requests (the unit is the request) | 48 routing decisions per router; 36 checkable requests x 2 models (72 agent runs) plus 2 re-run H06 answers | router agreement, `as_run`, `h06_excluded`, `h06_fixed`, capability | PARTIAL: labels written for this tutorial, not independently labeled; length threshold not blind; H06 wording fixed after the first results; routing calls report no usage |
| 08 | `module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json` | `gpt-4o-mini`, 0.0 | 15 seeds (1 to 15) x 5 tasks | 6 variants x 75 trials (450 rows) | paired comparisons in the record (`correct`, `correct_report`, `no_false_claim`, `no_invalid_reached`) | complete; tool failures are injected |
| 09 | `module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json` | `gpt-4o-mini`, 0.0, relate-db 1.6.0 | 12 seeds (1 to 12) x 6 questions; tuned on dev seeds 9001 to 9003 only | 4 variants x 72 trials (288 rows), paired | `stats` block (`token_lab.stats.paired`, seed-level sign test) | complete; the grader was fixed after the run and the stored answers re-graded (`--regrade`, 0 of 288 rows changed); the questions are synthetic and the graph templates were written for the six question kinds; the vector baseline uses the offline `HashingEmbedder`; the record stores no Cypher written by the model |

Measured tokens per record: [results.md](results.md#token-budget-of-the-records). Budgets and runtimes for a rerun: [instructor-guide.md](instructor-guide.md#evaluation-budgets-and-runtimes).

## What is still open?

| Item | Why it is open |
|---|---|
| Current modules on a laptop with Ollama (`qwen2.5:3b`, then `gemma4:e2b`) | Not measured. The open-model path exists in code. Earlier exploratory `qwen2.5` records exist but used older code and different data |
| Strands Decider E2B on the current module 07, and downstream tokens saved per `small` route | Not run. Optional, 10.3 GB |
| Independent review of the module 07 labels (24 tuned, 48 held-out) and of the module 02 questions (10 tuned, 41 held-out) | They were written for this tutorial. 9 of the 41 module 02 held-out questions had been run once before |
| Module 08 rules-in-the-prompt wording on other models | `gpt-4o-mini` refused every valid booking with one wording. Other wordings and models are untested |
| Module 02 with a real embedder (`EMBED_PROVIDER=openai`) on the held-out set | The hook result is for the hashing embedder only |
| Module 01 `context_manager` variant (GA replacement for the deprecated `ContextOffloader`) | Code and a mechanism test exist; no live record yet. Needs one run of `test_context_overflow.py` with all 5 variants, then `scripts/restat.py` and `scripts/make_results.py` |
| A second vendor or model family | One vendor (OpenAI) so far. Temperature 0 except one module 06 record and the two determinism records (0.7) |
| Modules 01 to 04 and 08 on a model other than `gpt-4o-mini` | Loop length and polling behavior depend on the model |
| Module 07 H20 grader defect | The request does not ask for offer ids but the grader requires them (same defect as H06). Both models gave the right prices and total. Counted correct, always large would be 36/36 and always small 33/36, and no verdict changes |

## Metered models: from measured tokens to money

Open models have no per-token price, but the token counts are the real consumption of each harness, and a metered API bills for them. To convert a saved record, with prices from your provider:

```bash
python scripts/tokens_to_cost.py docs/validation-results/<record>.json --price-in <USD per Mtok> --price-out <USD per Mtok>
```

`modules/05-observability-and-cost/run_cost_report.py` does the same live with `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK`. Another model tokenizes differently, so a converted result is an estimate of cost, not a quote.
