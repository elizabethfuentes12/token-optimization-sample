# Module 01: Keep big data out of the context window

**Time: 30 minutes** (5 min idea, 5 min offline demo, 10 min live agent comparison, 10 min exercise)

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

## Exercise

1. Run `solutions/01_pointer_threshold.py` only after you try it yourself: find the smallest payload size where the pointer is cheaper than the raw data.
2. In `tools.py`, change the 20,000-byte threshold. Predict what happens to a payload of 15 KB, then measure.

## Deep dive and original results

See [DEEP_DIVE.md](DEEP_DIVE.md), copied from [stop-wasting-tokens-sample-for-aws](https://github.com/elizabethfuentes12/stop-wasting-tokens-sample-for-aws).

## Stretch exercise (for fast finishers)

Make the pointer store safe for concurrent agents: add a TTL and a size cap, and write a test that proves an expired pointer returns a clear error instead of stale data.
