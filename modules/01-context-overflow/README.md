# Module 01: Keep big data out of the context window

**Time: 25 minutes** (5 min idea, 5 min offline demo, 10 min live agent comparison, 5 min exercise)

## Prerequisites (advanced audience)

Python decorators and reading agent state. You should know why tool results are re-sent as input on later cycles.

## The problem

A tool returns hundreds of KB of logs. If the whole payload goes back to the model, it is billed as input on this call and on every later one, and it can overflow the context window.

## The fix: Memory Pointer Pattern

Store the payload outside the model context, return a short pointer, and let later tools read the data by pointer. Idea from IBM Research, [Solving Context Window Overflow in AI Agents](https://arxiv.org/html/2511.22729v1).

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| A. Estimate savings | `python offline_demo.py` | No |
| B. Real agents, with and without the pointer | open `test_context_overflow.ipynb` (or `python test_context_overflow.py`) | Yes |
| C. Multi-agent version (Swarm, shared `invocation_state`) | `test_multiagent_context_overflow.ipynb` or `python swarm_demo.py` | Yes |

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `fetch_application_logs` | Generates synthetic log events | Above 20 KB it stores data in `agent.state` and returns a pointer instead of the data |
| `analyze_error_patterns` | Reads logs by pointer | Returns a small JSON of error counts by service |
| `detect_latency_anomalies`, `generate_incident_report` | More pointer readers | Same pointer, no data copied into the prompt |

## Run the live part on the smallest model

The tutorial is about the harness, not the model, so the live parts are written for the smallest model that did the job in our runs. Download it once (with [Ollama](https://ollama.com)):

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

Memory measured on our CPU sandbox: the model runner used about 2.3 GB resident at Ollama's default 4096-token context and about 3.3 GB at 32768. Optional second model to compare sizes: `ollama pull qwen2.5:7b` (4.7 GB). Details: [docs/open-models.md](../../docs/open-models.md#smallest-model-download-and-context-size).

### Ollama context size (module 01 needs 32768)

Ollama's default context is 4096 tokens. The naive agent here sends about 19,000 tokens of raw logs, so at the default the server truncates the prompt silently and the naive answer is wrong for a reason that has nothing to do with the technique. Start the server with a bigger context and check it with `ollama ps` (CONTEXT column):

```bash
OLLAMA_CONTEXT_LENGTH=32768 ollama serve
# or keep your normal server and make a 32k variant of the model:
printf 'FROM qwen2.5:3b\nPARAMETER num_ctx 32768\n' > Modelfile
ollama create qwen2.5:3b-32k -f Modelfile      # then LLM_MODEL=qwen2.5:3b-32k
```

The script prints whether its token numbers are server-reported or an estimate.

## Measured so far (`qwen2.5:3b`, Ollama 0.40.22, context 32768, N=3 per variant)

| Variant | Mean total tokens (server-reported) | Correct |
|---|--:|--:|
| naive raw JSON | 19,070 | 0/3 |
| memory pointer | 2,284 | 3/3 |

About 8.3x fewer tokens, one model, one query, one sandbox. The naive answers were wrong or only echoed the data, which is a property of a 3B model reading 200 raw events; the token gap is not. The `qwen2.5:7b` model was not run for this module. Record: [validation-plan.md](../../docs/validation-plan.md).

## Exercise

1. Run `solutions/01_pointer_threshold.py` only after you try it yourself: find the smallest payload size where the pointer is cheaper than the raw data.
2. In `tools.py`, change the 20,000-byte threshold. Predict what happens to a payload of 15 KB, then measure.

## Deep dive and original results

See [DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws).

## Stretch exercise (for fast finishers)

Make the pointer store safe for concurrent agents: add a TTL and a size cap, and write a test that proves an expired pointer returns a clear error instead of stale data.
