# Module 02: Send only the tools the request needs

**Time: 25 minutes** (5 min idea, 10 min offline recall, 10 min live comparison)

## Prerequisites (audience: some experience)

Embeddings and cosine similarity, and Strands hooks. Skip the idea section if you have built retrieval before.

## The problem

Each tool definition is input tokens on every request. With the 33 overlapping travel tools of this module, the tool definitions are most of the input of a one-line question (see the measured table below).

## The fix, as a harness: a hook on a long-lived agent

The agent is created once with all 33 tools. A `SemanticToolHook` runs on every `BeforeInvocationEvent`: it reads the new user message, ranks the tools by similarity in Python, and rewrites the agent's tool registry (`ToolRegistry.remove` / `register_tool`) so the model sees only the top 3 for this request. The hook keeps its own copy of all 33, so the next request ranks the full list again.

Which tools are offered is then decided by code, so it is repeatable and testable offline. The model still chooses among the 3 it is offered, and a tool that is not offered cannot be chosen. That is why recall is reported next to tokens.

Adapted from `SemanticToolHook` in [why-agents-fail-sample-for-amazon-agentcore](https://github.com/elizabethfuentes12/why-agents-fail-sample-for-amazon-agentcore) (02-semantic-tools-demo/semantic_tools.py), which used Amazon Bedrock embeddings, FAISS and Neo4j. Here the default embedder is `token_lab.HashingEmbedder` (offline, free), so the hook needs no AWS and no database. A second hook with the same shape, `LLMDecisionToolHook`, asks a typed decision (`strands.decisions.LLMDecisionModel` on `get_model()`) to pick one tool, as `DeciderToolHook` does in the source `chat_decider.py`.

## Run it

| Step | Command | Needs a model? |
|------|---------|----------------|
| A and B. Estimated cost of the pool, recall on tuned and held-out questions | `02_tool_selection.ipynb`, Parts A and B | No |
| C. The hook on a real agent, a few questions | `02_tool_selection.ipynb`, Part C | Yes |
| D. Full comparison, every question, saves a JSON record | `python run_comparison.py` (flags: `--runs`, `--variants all,hook,decision`, `--no-save`) | Yes |

Run from inside this folder. Open and local models: [docs/open-models.md](../../docs/open-models.md).

## Files

| File | What it is |
|---|---|
| `tools_pool.py` | 33 tool names and descriptions, `QUESTIONS` (10, the descriptions were tuned on them), `HELD_OUT_QUESTIONS` (9, written after the descriptions were fixed, never used to tune) |
| `semantic_hook.py` | `make_tools()`, `SemanticToolHook`, `LLMDecisionToolHook`, `ToolCallCap` (max 5 tool calls per request, on every variant, recorded when it fires) |
| `run_comparison.py` | The live comparison and the record |
| `src/token_lab/m02_helpers.py` | Pure helpers: last user message, recall@k, first tool called, per-request usage on a long-lived agent, summaries |

## How a run is scored

- **Correct** = the FIRST tool the agent called is the expected one. "no tool called" counts as not correct.
- **Tokens** are MEASURED for that request only, from `event_loop_metrics.latest_agent_invocation`. On a long-lived agent `accumulated_usage` keeps growing across requests, so it is not used per question.
- The conversation is cleared between questions so each request is independent; the agent object, and its hook, stay the same.

## Measured on gpt-4o-mini

Record: [`docs/validation-results/module02_tool-selection_gpt-4o-mini_20261213T231410Z.json`](../../docs/validation-results/module02_tool-selection_gpt-4o-mini_20261213T231410Z.json). `gpt-4o-mini` through OpenAI, temperature 0, every question of both sets, N=3 per variant (57 requests per variant). Hook embedder: `HashingEmbedder`, top_k=3. Tokens are server-reported for the agent call.

| Variant | Tuned set (10 q x 3) | Held-out set (9 q x 3) | No tool called | Mean total tokens per request |
|---|--:|--:|--:|--:|
| all 33 tools | 27/30 | 27/27 | 3 | 2,410 |
| hook, top-3 (`SemanticToolHook`) | 27/30 | 15/27 | 9 | 388 |
| typed decision, 1 tool (`LLMDecisionToolHook`) | 27/30 | 27/27 | 3 | 259 + the decision call (not reported) |

Offline recall of the hashing selector (the expected tool is inside the top-k): tuned set 7/10 at k=1, 10/10 at k=3 and k=5; held-out set 4/9 at k=1, 5/9 at k=3 and k=5.

What the data shows and what it does not:

- The three repeats gave the same tool on every question for every variant, so this is 19 questions, not 57 independent samples.
- On the tuned set the hook used about 6x fewer tokens than sending all 33 tools with the same 27/30. The 3 misses are the same question in all variants: "How many bags can I check on this airline?" got no tool call in every variant and run.
- On the held-out set the hook lost 4 of 9 questions (12 of 27 runs). In each case the expected tool was not in the top 3, so the model could not choose it: it called a near tool (`get_exchange_rate` for "yen for 50 pounds", `get_visa_requirements` for "shots") or no tool at all ("dogs" for pet policy, "tip the waiter"). The offline recall (5/9 at k=3) predicted this before any model call. Tuned-set recall is a fit, not a result.
- With all 33 tools, `gpt-4o-mini` picked the right tool on every held-out question. This data does NOT show that many tools confuse this model; for this model and these questions the full list was more accurate than the hashing top-3.
- The typed decision row matched the all-tools accuracy with the smallest agent call, but `LLMDecisionModel` returned no usage on OpenAI in all 57 decisions, so its own cost is "not reported", not 0. Its prompt lists all 33 tool descriptions (about 550 tokens for that text alone, ESTIMATE with `count_tokens`), so the real per-request total is higher than 259. It also adds one model call of latency per request.
- `ToolCallCap` never fired in this run and no request raised. One model, one embedder, 19 questions.
- The earlier `qwen2.5:3b` record (`tool-selection-all-vs-top3_qwen2.5_3b_*.json`) used the 10 tuned questions only and a different stub; it is not comparable to this table.

A note on the stub tools: they now return a short "complete" synthetic result. An earlier stub returned only "(name) ok", and in a trial request `gpt-4o-mini` called `convert_currency` 8 times in a row. That is why `ToolCallCap` is on every variant.

## Exercise

1. Find the smallest `top_k` that keeps the held-out recall at its maximum. What does it cost in estimated tokens?
2. Add five questions of your own that should fail. What kind of question breaks a hashing embedder?
3. `solutions/02_selector_with_fallback.py`: when the best similarity is low, send more tools.
4. `solutions/02_hook_with_fallback.py`: put that fallback inside the hook (`FallbackToolHook`) and measure held-out recall against how many requests fall back.
5. Set `EMBED_PROVIDER=openai` (or `ollama`) and rerun `python run_comparison.py --variants hook`. Does the held-out row change?

## Why the offline embedder is only a teaching tool

`HashingEmbedder` matches shared character patterns. It cannot tell that "shots" means "vaccinations" or that "dogs" is a pet policy, which is exactly where the held-out set fails. Use a real embedding model in production and keep a held-out recall test like Part B.

Strands docs: [hooks](https://strandsagents.com/docs/user-guide/concepts/agents/hooks/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).
