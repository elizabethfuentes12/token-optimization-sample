# Module 01: Keep big data out of the context window

**Time: 25 minutes** (5 min idea, 5 min offline demo, 10 min live agent comparison, 5 min exercise)

## Prerequisites (audience: some experience)

Python decorators and reading agent state. You should know why tool results are re-sent as input on later cycles.

## The problem, and the claim about determinism

A tool returns 200 log events (about 70 KB of JSON with stack traces, seed 7). If the tool result goes into the context, **the model reads the events and counts the errors itself**. That costs input tokens on this call and on every later one, and the count is only as good as the model's reading: it can be wrong.

If the data stays outside the context and a tool counts in Python, **the number is computed by Python, not read by the model**. The model only repeats it. That is the harness idea of the tutorial: code around the model makes the answer more deterministic, and here it also saves tokens. It saves tokens when the question can be answered by a tool that computes the answer. It does not when the model needs to read every event anyway (see the native row below).

The pattern comes from IBM Research, [Solving Context Window Overflow in AI Agents](https://arxiv.org/html/2511.22729v1).

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| A. Estimate savings, compute the ground truth | `python offline_demo.py` (standard library + `token_lab` only, no strands) | No |
| B. Four variants, N=3, saves a JSON record | `python test_context_overflow.py` (flags: `--runs`, `--variants`, `--no-save`) | Yes |
| B. Same, as a notebook | `test_context_overflow.ipynb` | Yes |
| C. ContextOffloader details (no management, plugin, `context_manager="auto"`, read back by key) | `python test_native_pointer.py` | Yes |
| D. Multi-agent version (Swarm, shared `invocation_state`) | `test_multiagent_context_overflow.ipynb` or `python swarm_demo.py` | Yes |

Live scripts and notebooks must be run from inside this folder. Open and local models: [docs/open-models.md](../../docs/open-models.md). Note for Ollama: its default context is 4096 tokens, and the naive variant sends about 24,000 tokens, so start the server with `OLLAMA_CONTEXT_LENGTH=32768` or the prompt is truncated silently.

## Files

| File | What it is |
|---|---|
| `src/token_lab/m01_helpers.py` | ONE seeded generator (`random.Random`, fixed clock), `ground_truth()`, `answer_correct()`. Standard library only. Every variant and the offline demo use it, so all variants see byte-identical data |
| `variants.py` | The four agents and `run_variant()`: naive, manual pointer, native ContextOffloader, selective tool |
| `tools.py` | Manual pattern tools (`agent.state`): `fetch_application_logs`, `analyze_error_patterns`, `detect_latency_anomalies`, `recall_logs_by_id`, `list_memory_pointers`, `generate_incident_report`, plus the Swarm tools |
| `native_tools.py` | Ordinary `fetch_application_logs` (no pointer logic) and the selective `count_errors_by_service` |
| `test_context_overflow.py` | N runs per variant, prints the table, writes the record |
| `test_native_pointer.py` | Native pattern details, ported from the author's source repo |

## Correctness check

The query asks for the total number of ERROR events and the single service with the most. The generator is seeded, so the truth is computed in Python before the run: 54 ERROR events of 200, `db-connector` highest with 19 (api-gateway 16, auth-service 11, cache-layer 8). A run is `correct` when its answer contains the true total as a whole number and names the top service. This is a substring check, not a grader. The raw answers are in the record.

## Measured on gpt-4o-mini

Record: [`docs/validation-results/module01_context-overflow_gpt-4o-mini_20261213T223800Z.json`](../../docs/validation-results/module01_context-overflow_gpt-4o-mini_20261213T223800Z.json). `gpt-4o-mini` through OpenAI, temperature 0, N=3 per variant, one seed, one query. Tokens are server-reported (input + output, all cycles).

| Variant | Who counts | Mean total tokens | Min | Max | Cycles | Correct |
|---|---|--:|--:|--:|--:|--:|
| naive (full JSON in context) | the model | 35,651 | 24,870 | 41,041 | 2 | 0/3 |
| manual pointer (`agent.state`) | Python | 980 | 980 | 980 | 3 | 3/3 |
| native `ContextOffloader` | the model | 31,064 | 31,057 | 31,077 | 4 | 0/3 |
| selective tool | Python | 441 | 441 | 441 | 2 | 3/3 |

What the data shows and what it does not:

- Both variants where Python counts were correct 3/3 and cost 441 and 980 tokens. Both variants where the model counts were correct 0/3.
- Two of the three naive runs raised `MaxTokensReachedException` (the model wrote about 16,400 output tokens) and have no answer. The third described how it would count and gave no number. Their usage is counted up to the failure, so the naive mean mixes one completed run with two failed ones.
- The native `ContextOffloader` row did not save tokens on this task: the model retrieved the offloaded content twice per run. The plugin keeps the first tool result small, and the model then reads the data back because the question needs every event, and in all three runs it reported 38 ERROR events (truth: 54). In one run in the notebook the model answered from the preview alone (4,223 tokens) and was wrong, so the native total varies between runs. The native agent has only the plain fetch tool on purpose; the author's source also gives it `count_errors_by_service`, and then the model would skip the data, which tests the selective tool and not the plugin.
- Manual pointer and selective tool were identical across runs: same tool calls, same totals.
- One model, one seed, one query. The earlier `qwen2.5:3b` record (`context-overflow-naive-vs-pointer_qwen2.5_3b_*.json`) used a different, unseeded generator and is not comparable to this table.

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
