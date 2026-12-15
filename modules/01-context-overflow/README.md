# Module 01: Keep big data out of the context window

**Time: 25 minutes** (5 min idea, 5 min offline demo, 10 min live agent comparison, 5 min exercise)

## Prerequisites (audience: some experience)

Python decorators and reading agent state. You should know why tool results are re-sent as input on later cycles.

## The problem, and the claim about determinism

A tool returns 200 log events (about 70 KB of JSON with stack traces). If the tool result goes into the context, **the model reads the events and counts the errors itself**. That costs input tokens on this call and on every later one, and the count is only as good as the model's reading: it can be wrong.

If the data stays outside the context and a tool counts in Python, **the number is computed by Python, not read by the model**. The model only repeats it. The tutorial's idea is that code around the model makes the answer more deterministic. This module measures that claim instead of assuming it (section "Determinism" below, 5 repetitions per seed at temperature 0.7). It saves tokens when the question can be answered by a tool that computes the answer. It does not when the model needs to read every event anyway (see the native row below).

The pattern comes from IBM Research, [Solving Context Window Overflow in AI Agents](https://arxiv.org/html/2511.22729v1).

## What changes in the flow?

```mermaid
flowchart LR
    subgraph naive["naive: naive_fetch_logs"]
        n1["Model"] --> n2["Tool returns all log events as JSON"] --> n3["Result stays in messages, billed on every later call"] --> n4["Model counts the errors itself"]
    end
    subgraph pointer["pointer: fetch_application_logs + analyze_error_patterns"]
        p1["Model"] --> p2["fetch stores the logs in agent.state"] --> p3["Model receives only a key"] --> p4["analyze_error_patterns reads the state and Python counts"]
    end
    subgraph selective["selective: count_errors_by_service"]
        s1["Model"] --> s2["Python returns only the counts"]
    end
    subgraph native["native: ContextOffloader"]
        o1["Model"] --> o2["Result above max_result_tokens=800 goes to LocalFileStorage, 200-token preview stays"] --> o3["Model still counts the events itself"]
    end
    subgraph cm["context_manager: Offload.truncate"]
        c1["Model"] --> c2["Result above block_threshold is archived, a preview stays"] --> c3["retrieve_context reads the archive"] --> c4["Model counts the events itself"]
    end
```

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| A. Estimate savings, compute the ground truth | `python offline_demo.py` (standard library + `token_lab` only, no strands) | No |
| B. Evaluation: 5 variants on 10 seeds x 3 sizes (30 trials per variant), saves a JSON record | `python test_context_overflow.py` (flags: `--seeds` 10, `--sizes` 100,200,600, `--reps` 1, `--variants`, `--naive-sizes`, `--token-budget`, `--no-save`). Budget below | Yes |
| B. Same, as a notebook | `test_context_overflow.ipynb` | Yes |
| B2. Determinism: 3 variants x 10 seeds x 5 repetitions at temperature 0.7, saves a JSON record | `LLM_TEMPERATURE=0.7 python run_determinism.py` (`--recompute <record>` re-derives the summary from the raw rows without a model). Budget below | Yes |
| C. Native details (no management, `ContextOffloader`, `context_manager` with `Offload.truncate`, `context_manager="auto"`, read back by key) | `python test_native_pointer.py` | Yes |
| D. Multi-agent version (Swarm, shared `invocation_state`) | `test_multiagent_context_overflow.ipynb` or `python swarm_demo.py` | Yes |

Live scripts and notebooks must be run from inside this folder. Open and local models: [docs/open-models.md](../../docs/open-models.md). Note for Ollama: its default context is 4096 tokens, and the naive variant sends about 24,000 tokens, so start the server with `OLLAMA_CONTEXT_LENGTH=32768` or the prompt is truncated silently.

## Files

| File | What it is |
|---|---|
| `src/token_lab/m01_helpers.py` | ONE seeded generator (`random.Random`, fixed clock), `ground_truth()`, `trial_truth(seed, size)`, `grade_answer()` / `answer_correct()`. Standard library only. Every variant and the offline demo use it, so all variants see byte-identical data |
| `variants.py` | The five agents and `run_variant()`: naive, manual pointer, native ContextOffloader, `context_manager` (its GA replacement), selective tool |
| `tools.py` | Manual pattern tools (`agent.state`): `fetch_application_logs`, `analyze_error_patterns`, `detect_latency_anomalies`, `recall_logs_by_id`, `list_memory_pointers`, `generate_incident_report`, plus the Swarm tools |
| `native_tools.py` | Ordinary `fetch_application_logs` (no pointer logic) and the selective `count_errors_by_service` |
| `test_context_overflow.py` | The evaluation: every variant on every trial (seed, size, rep), tables with Wilson intervals, paired comparisons, the record, `load_record()` for the notebook |
| `run_determinism.py` | The determinism measurement (rule 9 of the standard); summary from `token_lab.consistency` |
| `test_native_pointer.py` | Native pattern details, adapted from stop-wasting-tokens-sample-for-aws |

## Correctness check

A trial is `(seed, size)`: the generator makes `size` events (100, 200 or 600; 100 per hour) for app `payments` from the seed. The query asks for the total number of ERROR events and the single service with the most. The truth is computed in Python before the model is called (`trial_truth`): total ERROR count and top service(s). Ties for the top service are real (4 of the 30 trials); an answer naming any tied service counts.

`token_lab.m01_helpers.grade_answer` is deterministic and unit-tested (`tests/test_m01_eval.py`), including real answers from the first, smaller record (`..._20261213T223800Z.json`: two correct, two wrong). A trial is `correct` when the answer contains the true total as a whole number AND the service it names on the "most / highest / top" lines is a true top service. Limits: the total is a whole-number match, so a wrong answer that mentions the true total in passing would pass (the raw answers are in the record); an answer that names no service as the top, or names a wrong one on any such line, fails.

## Measured on gpt-4o-mini

Record: [`docs/validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json`](../../docs/validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json) (complete, 120 rows, raw answers included). `gpt-4o-mini` through OpenAI, temperature 0, **10 seeds** (1 to 10) x sizes 100, 200, 600 events x 1 repetition = **30 trials per variant**, and all four variants ran on the same 30 trials. Tokens are MEASURED (server-reported, input + output, all cycles).

The paired numbers below are `stats_v2` in that record: `scripts/restat.py` recomputed them from the raw rows with the current `token_lab.stats` (evaluation standard rules 6 to 8). The unit is the seed: intervals resample whole seeds (cluster bootstrap), the correctness test is the exact McNemar p-value on the discordant trials, and the token metric is the ratio of summed tokens, sum(b) / sum(a). Reproduce with `python test_context_overflow.py` or read the tables from the record in the notebook.

| Variant | Correct (k/n, 95% Wilson) | Tokens median (IQR) | min-max | errors |
|---|---|---|---|---|
| naive (full JSON in context) | 1/30 (1% to 17%) | 24,146 (12,610 to 69,432) | 11,597 to 74,625 | 1 |
| manual pointer (`agent.state`) | 30/30 (89% to 100%) | 962 (938 to 969) | 926 to 1,034 | 0 |
| native `ContextOffloader` | 0/30 (0% to 11%) | 29,344 (18,670 to 75,575) | 4,148 to 80,668 | 0 |
| selective tool (Python counts) | 30/30 (89% to 100%) | 436 (435 to 441) | 430 to 491 | 0 |

| Comparison (a -> b) | Paired table | Mean diff in success (cluster 95% CI) | McNemar exact p | Sum token ratio b/a (cluster 95% CI) | Verdict |
|---|---|---|---|---|---|
| naive -> pointer | both=1 / only naive=0 / only pointer=29 / neither=0 | +0.967 (+0.900 to +1.000) | 3.7e-09 | 0.026 (0.026 to 0.027) | more correct; fewer tokens |
| naive -> selective | both=1 / only naive=0 / only selective=29 / neither=0 | +0.967 (+0.900 to +1.000) | 3.7e-09 | 0.012 (0.012 to 0.012) | more correct; fewer tokens |
| naive -> native | both=0 / only naive=1 / only native=0 / neither=29 | -0.033 (-0.100 to +0.000) | 1.000 | 1.087 (1.034 to 1.137) | no detectable change in correctness; more tokens |
| pointer -> selective | both=30 / only pointer=0 / only selective=0 / neither=0 | +0.000 (+0.000 to +0.000) | 1.000 | 0.457 (0.455 to 0.459) | no detectable change in correctness; fewer tokens |

By size (10 trials, 10 seeds each; right k/n, median total tokens). Each 10/10 cell has a Wilson interval of 72% to 100%, each 0/10 cell 0% to 28%, and naive at 200 events (1/10) 2% to 40%:

| Variant | 100 events | 200 events | 600 events |
|---|--:|--:|--:|
| naive | 0/10, 12,399 | 1/10, 24,146 | 0/10, 70,644 |
| manual pointer | 10/10, 932 | 10/10, 962 | 10/10, 968 |
| native `ContextOffloader` | 0/10, 18,300 | 0/10, 29,344 | 0/10, 76,733 |
| selective tool | 10/10, 441 | 10/10, 435 | 10/10, 436 |

At each size separately (`stats_v2.paired_by_size`), naive -> pointer and naive -> selective keep the exact McNemar p at 0.002 (100 and 600 events) and 0.004 (200 events), with sum token ratios 0.076 / 0.038 / 0.014 for the pointer and 0.036 / 0.017 / 0.006 for the selective tool. Naive -> native shows no detectable change in correctness at any size (p = 1.0) and no detectable change in tokens at 100 and 200 events (the sum-ratio intervals include 1: 0.800 to 1.395 and 0.815 to 1.256); at 600 events it is more tokens (1.086, 1.085 to 1.088).

What the data shows and what it does not:

- **Correctness.** Where Python counts, the answer was right in 30 of 30 trials (manual pointer and selective tool). Where the model counts, it was right in 1 of 30 (naive) and 0 of 30 (`ContextOffloader`). More correct is claimed for pointer and selective against naive because the interval is above 0 AND the McNemar p is below 0.05. The one naive success is seed 7 at 200 events. The model miscounts at every size tested, including 100 events.
- **Tokens.** Summed over the 30 shared trials, the pointer used 0.026 of the naive tokens (0.026 to 0.027) and the selective tool 0.012. The selective tool used about 0.46 of the pointer's tokens (0.455 to 0.459) with the same correctness (30/30 for both).
- **`ContextOffloader` cost more tokens and did not help correctness here**: sum ratio 1.087 against naive (1.034 to 1.137). The model retrieved the offloaded content and then still counted. It also answered from the preview alone in some trials (4,148 to 4,198 tokens, wrong). The native agent has only the plain fetch tool on purpose; with `count_errors_by_service` in its tool list the model would skip the data, which would test the selective tool, not the plugin.
- Naive: 1 of 30 trials stopped with `MaxTokensReachedException` (seed 6, 200 events, 41,174 tokens used before the stop); it is counted as a failure with its usage. No naive trial ran out of context at 600 events (74,625 tokens at most).
- The single-run cells in the notebook are **exploratory**. One model, one app, one query wording. Temperature 0, so repetitions of a seed would repeat the same trial; the determinism record below uses temperature 0.7 for that reason.

### Determinism: does the harness make the answer more deterministic?

Record: [`docs/validation-results/module01_determinism_gpt-4o-mini_20261214T022110Z.json`](../../docs/validation-results/module01_determinism_gpt-4o-mini_20261214T022110Z.json) (complete, 150 rows, raw answers included). `gpt-4o-mini`, **temperature 0.7**, 10 seeds x **5 repetitions per seed** at 200 events, variants naive, pointer, selective, every variant on the same 50 trials. Design: the seed is the unit; the five repetitions of a seed are the measurement (`token_lab.consistency`, standard rule 9). The ERROR total each answer reports is read by `reported_total` (a heuristic, tested on real answers; it counts distinct reported totals and never decides correctness; it matched the true total in all 100 pointer and selective answers).

| Variant | Seeds | Same graded outcome in all 5 reps (k/n, Wilson) | Right in all 5 reps (k/n, Wilson) | Wrong in all 5 reps | Mean distinct totals reported per seed (of 5) | Seeds with a single reported total (k/n, Wilson) |
|---|--:|---|---|--:|--:|---|
| naive | 10 | 7/10 (40% to 89%) | 0/10 (0% to 28%) | 7 | 4.90 | 0/10 (0% to 28%) |
| manual pointer | 10 | 10/10 (72% to 100%) | 10/10 (72% to 100%) | 0 | 1.00 | 10/10 (72% to 100%) |
| selective tool | 10 | 10/10 (72% to 100%) | 10/10 (72% to 100%) | 0 | 1.00 | 10/10 (72% to 100%) |

Pooled over repetitions (descriptive only; repetitions of a seed are not independent): right in 3/50 naive, 50/50 pointer, 50/50 selective.

Seed-level comparisons (exact McNemar over the 10 seeds): "right in all 5 reps" naive -> pointer and naive -> selective, 0 vs 10 seeds, p = 0.002. "Single reported total", same counts, p = 0.002. "Same graded outcome in all 5 reps", 7 vs 10 seeds, p = 0.25: **no detectable difference in outcome consistency**.

How to read it:

- **Claim supported: the reported number is deterministic when Python counts.** With the pointer or the selective tool, every seed gave one total in all five repetitions, and it was the true one. With naive, the answers gave 4.9 different totals per seed on average (at most 5), and in no seed were all five repetitions right. Naive's graded outcome is "consistent" in 7 of 10 seeds only because it is consistently wrong there (7 seeds wrong in all 5 repetitions); that is stable failure, not reliability. For this reason the outcome-consistency difference (7/10 against 10/10) is not detectable, and the claim is stated in terms of the reported number and correctness in all repetitions, not of "consistency of the graded outcome".
- **Not claimed:** that this holds at other temperatures, other models, other sizes (naive at 100 events or 600 events was not run), or for questions the tool cannot compute. Ten seeds give wide intervals (72% to 100% for 10/10).
- At temperature 0 the same seeds gave 1/30 naive and 30/30 pointer and selective (record above); the repeated runs at 0.7 agree with that picture for the pointer and selective tool and show the naive count unstable in addition to wrong.

Token budget of this record (MEASURED): 1,259,757 tokens (naive 1,188,795; pointer 48,651; selective 22,311) for 150 runs.

Token budget of the evaluation above (MEASURED): 2,302,761 tokens (naive 1,083,496; `ContextOffloader` 1,177,358; manual pointer 28,757; selective 13,150), plus about 150,000 for the cost probe run first. A rerun now also runs `context_manager` (cost not measured yet); `--variants naive,pointer,native,selective` reproduces this record. `--naive-sizes 100,200` or `--seeds 5` shrink it, but fewer than 30 trials per variant is exploratory.

### Does the GA `context_manager` do better than `ContextOffloader`?

**Not measured yet (TODO).** Strands deprecated `ContextOffloader` and conversation managers, and removes them in v2.0.0. The replacement is `context_manager`, GA since strands-agents 1.67.0 ([context management docs](https://strandsagents.com/docs/user-guide/sdk/context-management/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el)). The `context_manager` variant in `variants.py` is the documented migration with the same thresholds as the native variant:

```python
from strands.context_manager import ContextManager, Offload
from strands.storage import LocalFileStorage

strategy = Offload.truncate("tool_results", {"preview_tokens": 200}).when(block_threshold=800)
agent = Agent(
    model=get_model(),
    tools=[native_tools.fetch_application_logs],
    context_manager=ContextManager(strategies=[strategy], archive={"storage": LocalFileStorage(base_dir=...)}),
)
```

The archive keeps the full tool result and the agent gets a `retrieve_context` tool to read it back. A mechanism test with a scripted model (`tests/test_m01_eval.py`) checks that the 70 KB result becomes a short preview with a reference and that `retrieve_context` finds text in the archived original. It says nothing about correctness or tokens on a real model. The numbers come from a new record: run `python test_context_overflow.py` (all 5 variants on the same 30 trials), then `python ../../scripts/restat.py ../../docs/validation-results/<new record>.json` and `python ../../scripts/make_results.py`. Until that record exists, no claim is made for this variant.

## Swarm (multi-agent)

`swarm_demo.py` and `test_multiagent_context_overflow.ipynb` run collector, analyzer and reporter on shared `invocation_state`. Both now print what the run produced: the stored size of the logs, the ERROR count the tool computed, and the ground truth from the generator (they match when the tool is right). Token totals are printed per run from the provider; none are quoted here because a Swarm run is a single run, not a measured comparison.

## Exercise

1. `solutions/01_pointer_threshold.py`: find the smallest payload where the pointer is cheaper than the raw data. Try it yourself first.
2. `solutions/01_selective_summary.py`: write `errors_summary(logs)` and show it equals the ground truth with a fraction of the (estimated) tokens.
3. In `tools.py`, change the 20,000-byte threshold. Predict what happens to a 15 KB payload, then measure.

Stretch: make the pointer store safe for concurrent agents. Add a TTL and a size cap, and write a test that proves an expired pointer returns a clear error instead of stale data.

## Deep dive

[DEEP_DIVE.md](DEEP_DIVE.md) is the original README of [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). Its numbers are the author's earlier runs, not this module's.

Strands docs: [context management](https://strandsagents.com/docs/user-guide/sdk/context-management/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el), [agent state](https://strandsagents.com/docs/user-guide/sdk/agents/state/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).
