# Module 01: Keep big data out of the context window

**Time: 25 minutes** (5 min idea, 5 min offline demo, 10 min live agent comparison, 5 min exercise)

## Prerequisites (audience: some experience)

Python decorators and reading agent state. You should know why tool results are re-sent as input on later cycles.

## The problem, and the claim about determinism

A tool returns 200 log events (about 70 KB of JSON with stack traces). If the tool result goes into the context, **the model reads the events and counts the errors itself**. That costs input tokens on this call and on every later one, and the count is only as good as the model's reading: it can be wrong.

If the data stays outside the context and a tool counts in Python, **the number is computed by Python, not read by the model**. The model only repeats it. That is the harness idea of the tutorial: code around the model makes the answer more deterministic, and here it also saves tokens. It saves tokens when the question can be answered by a tool that computes the answer. It does not when the model needs to read every event anyway (see the native row below).

The pattern comes from IBM Research, [Solving Context Window Overflow in AI Agents](https://arxiv.org/html/2511.22729v1).

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| A. Estimate savings, compute the ground truth | `python offline_demo.py` (standard library + `token_lab` only, no strands) | No |
| B. Evaluation: 4 variants on 10 seeds x 3 sizes (30 trials per variant), saves a JSON record | `python test_context_overflow.py` (flags: `--seeds` 10, `--sizes` 100,200,600, `--reps` 1, `--variants`, `--naive-sizes`, `--token-budget`, `--no-save`). Budget below | Yes |
| B. Same, as a notebook | `test_context_overflow.ipynb` | Yes |
| C. ContextOffloader details (no management, plugin, `context_manager="auto"`, read back by key) | `python test_native_pointer.py` | Yes |
| D. Multi-agent version (Swarm, shared `invocation_state`) | `test_multiagent_context_overflow.ipynb` or `python swarm_demo.py` | Yes |

Live scripts and notebooks must be run from inside this folder. Open and local models: [docs/open-models.md](../../docs/open-models.md). Note for Ollama: its default context is 4096 tokens, and the naive variant sends about 24,000 tokens, so start the server with `OLLAMA_CONTEXT_LENGTH=32768` or the prompt is truncated silently.

## Files

| File | What it is |
|---|---|
| `src/token_lab/m01_helpers.py` | ONE seeded generator (`random.Random`, fixed clock), `ground_truth()`, `trial_truth(seed, size)`, `grade_answer()` / `answer_correct()`. Standard library only. Every variant and the offline demo use it, so all variants see byte-identical data |
| `variants.py` | The four agents and `run_variant()`: naive, manual pointer, native ContextOffloader, selective tool |
| `tools.py` | Manual pattern tools (`agent.state`): `fetch_application_logs`, `analyze_error_patterns`, `detect_latency_anomalies`, `recall_logs_by_id`, `list_memory_pointers`, `generate_incident_report`, plus the Swarm tools |
| `native_tools.py` | Ordinary `fetch_application_logs` (no pointer logic) and the selective `count_errors_by_service` |
| `test_context_overflow.py` | The evaluation: every variant on every trial (seed, size, rep), tables with Wilson intervals, paired comparisons, the record, `load_record()` for the notebook |
| `test_native_pointer.py` | Native pattern details, ported from the author's source repo |

## Correctness check

A trial is `(seed, size)`: the generator makes `size` events (100, 200 or 600; 100 per hour) for app `payments` from the seed. The query asks for the total number of ERROR events and the single service with the most. The truth is computed in Python before the model is called (`trial_truth`): total ERROR count and top service(s). Ties for the top service are real (4 of the 30 trials); an answer naming any tied service counts.

`token_lab.m01_helpers.grade_answer` is deterministic and unit-tested (`tests/test_m01_eval.py`), including real answers from the first, smaller record (`..._20261213T223800Z.json`: two correct, two wrong). A trial is `correct` when the answer contains the true total as a whole number AND the service it names on the "most / highest / top" lines is a true top service. Limits: the total is a whole-number match, so a wrong answer that mentions the true total in passing would pass (the raw answers are in the record); an answer that names no service as the top, or names a wrong one on any such line, fails.

## Measured on gpt-4o-mini

Record: [`docs/validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json`](../../docs/validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json) (complete, 120 rows, raw answers included). `gpt-4o-mini` through OpenAI, temperature 0, seeds 1 to 10 x sizes 100, 200, 600 events x 1 repetition = **30 trials per variant**, and all four variants ran on the same 30 trials. Tokens are MEASURED (server-reported, input + output, all cycles). Statistics come from `token_lab.stats` (95% Wilson interval for k/n; bootstrap 95% intervals for the paired parts). Reproduce the tables with `python test_context_overflow.py` or read them from the record in the notebook.

| Variant | Right k/n | 95% Wilson CI | Median total tokens | IQR | Min | Max | Errors |
|---|--:|---|--:|--:|--:|--:|--:|
| naive (full JSON in context) | 1/30 | [0.01, 0.17] | 24,146 | 12,610-69,432 | 11,597 | 74,625 | 1 |
| manual pointer (`agent.state`) | 30/30 | [0.89, 1.00] | 962 | 938-969 | 926 | 1,034 | 0 |
| native `ContextOffloader` | 0/30 | [0.00, 0.11] | 29,344 | 18,670-75,575 | 4,148 | 80,668 | 0 |
| selective tool (Python counts) | 30/30 | [0.89, 1.00] | 436 | 435-441 | 430 | 491 | 0 |

By size (10 trials each; right k/n, median total tokens):

| Variant | 100 events | 200 events | 600 events |
|---|--:|--:|--:|
| naive | 0/10, 12,399 | 1/10, 24,146 | 0/10, 70,644 |
| manual pointer | 10/10, 932 | 10/10, 962 | 10/10, 968 |
| native `ContextOffloader` | 0/10, 18,300 | 0/10, 29,344 | 0/10, 76,733 |
| selective tool | 10/10, 441 | 10/10, 435 | 10/10, 436 |

Each of those cells has a Wilson interval of [0.00, 0.28] (0/10) or [0.72, 1.00] (10/10) except naive 200 events, [0.02, 0.40]. The record has them all.

Paired comparisons on the same 30 trials (b against a; difference = mean paired change in success, bootstrap 95% interval; token ratio = median of b/a per trial):

| Comparison (a -> b) | Success table (both / only a / only b / neither) | Success difference | Median token ratio | Verdict (`token_lab.stats.verdict`) |
|---|---|---|---|---|
| naive -> manual pointer | 1 / 0 / 29 / 0 | +0.967 [+0.900, +1.000] | 0.040 [0.020, 0.058] | more correct (interval above 0); fewer tokens |
| naive -> selective | 1 / 0 / 29 / 0 | +0.967 [+0.900, +1.000] | 0.018 [0.009, 0.027] | more correct (interval above 0); fewer tokens |
| naive -> native `ContextOffloader` | 0 / 1 / 0 / 29 | -0.033 [-0.100, +0.000] | 1.129 [1.086, 1.257] | no detectable change in correctness; more tokens |
| manual pointer -> selective | 30 / 0 / 0 / 0 | +0.000 [+0.000, +0.000] | 0.453 [0.450, 0.464] | no detectable change in correctness; fewer tokens |

What the data shows and what it does not:

- Where Python counts, the answer was right in 30 of 30 trials at every size (manual pointer and selective tool). Where the model counts, it was right in 1 of 30 (naive) and 0 of 30 (`ContextOffloader`). The one naive success is seed 7 at 200 events. The model miscounts at every size tested, including 100 events.
- The pointer used a median of 0.040 of the naive tokens per trial, and the selective tool 0.018. The selective tool also used about 0.45 of the pointer's tokens with the same correctness (30/30 for both).
- `ContextOffloader` did not save tokens here: it cost more than naive (median ratio 1.129), because the model retrieved the offloaded content and then still counted. It also answered from the preview alone in some trials (4,148 to 4,198 tokens, wrong). The native agent has only the plain fetch tool on purpose; with `count_errors_by_service` in its tool list the model would skip the data, which would test the selective tool, not the plugin.
- Naive: 1 of 30 trials stopped with `MaxTokensReachedException` (seed 6, 200 events, 41,174 tokens used before the stop); it is counted as a failure with its usage. No naive trial ran out of context at 600 events (74,625 tokens at most).
- The single-run cells in the notebook are **exploratory**. One model, one app, one query wording, one repetition per trial (repetitions add little at temperature 0). The earlier record `module01_context-overflow_gpt-4o-mini_20261213T223800Z.json` (1 seed, N=3, app `api-gateway`) is superseded by this one.
- The earlier `qwen2.5:3b` record (`context-overflow-naive-vs-pointer_qwen2.5_3b_*.json`) used a different, unseeded generator and is not comparable.

Token budget of this evaluation (MEASURED): 2,302,761 tokens for the full record (naive 1,083,496; `ContextOffloader` 1,177,358; manual pointer 28,757; selective 13,150), plus about 150,000 for the cost probe run first. A rerun costs about the same; `--naive-sizes 100,200` or `--seeds 5` shrink it, but fewer than 30 trials per variant is exploratory.

## Swarm (multi-agent)

`swarm_demo.py` and `test_multiagent_context_overflow.ipynb` run collector, analyzer and reporter on shared `invocation_state`. Both now print what the run produced: the stored size of the logs, the ERROR count the tool computed, and the ground truth from the generator (they match when the tool is right). Token totals are printed per run from the provider; none are quoted here because a Swarm run is a single run, not a measured comparison.

## Exercise

1. `solutions/01_pointer_threshold.py`: find the smallest payload where the pointer is cheaper than the raw data. Try it yourself first.
2. `solutions/01_selective_summary.py`: write `errors_summary(logs)` and show it equals the ground truth with a fraction of the (estimated) tokens.
3. In `tools.py`, change the 20,000-byte threshold. Predict what happens to a 15 KB payload, then measure.

Stretch: make the pointer store safe for concurrent agents. Add a TTL and a size cap, and write a test that proves an expired pointer returns a clear error instead of stale data.

## Deep dive

[DEEP_DIVE.md](DEEP_DIVE.md) is the original README of [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). Its numbers are the author's earlier runs, not this module's.

Strands docs: [context management](https://strandsagents.com/docs/user-guide/concepts/context-management/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el), [agent state](https://strandsagents.com/docs/user-guide/concepts/agents/state/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).
