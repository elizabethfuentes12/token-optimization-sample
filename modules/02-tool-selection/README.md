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
| D. Evaluation: 5 variants x 51 questions, saves a JSON record | `python run_comparison.py` (flags: `--variants all,hook3,hook5,hook3fb,decision`, `--no-save`; `--offline` prints recall@k with no network). Budget below | Yes |

Run from inside this folder. Open and local models: [docs/open-models.md](../../docs/open-models.md).

## Files

| File | What it is |
|---|---|
| `tools_pool.py` | 33 tool names and descriptions, `QUESTIONS` (10, the descriptions were tuned on them), `HELD_OUT_QUESTIONS` (41 = `HELD_OUT_V1` 9 + `HELD_OUT_NEW` 32; each has one or more acceptable tools) |
| `semantic_hook.py` | `make_tools()`, `SemanticToolHook`, `FallbackToolHook`, `LLMDecisionToolHook`, `ToolCallCap` (max 5 tool calls per request, on every variant, recorded when it fires) |
| `run_comparison.py` | The evaluation, the offline recall report, tables with Wilson intervals and paired verdicts, the record, `load_record()` for the notebook |
| `src/token_lab/m02_helpers.py` | Pure helpers: last user message, recall@k, first tool called, per-request usage on a long-lived agent, summaries |

## How a run is scored

- **Correct** = the FIRST tool the agent called is the expected one, or one of the acceptable ones for multi-intent and ambiguous questions. "no tool called" counts as not correct.
- **Tokens** are MEASURED for that request only, from `event_loop_metrics.latest_agent_invocation`. On a long-lived agent `accumulated_usage` keeps growing across requests, so it is not used per question.
- The conversation is cleared between questions so each request is independent; the agent object, and its hook, stay the same.

## The question sets (frozen)

- **Tuned set** (`QUESTIONS`, 10): the tool descriptions were tuned on these. Reported separately, as exploratory.
- **Held-out set** (`HELD_OUT_QUESTIONS`, 41): the number this README quotes. 9 (`HELD_OUT_V1`) were written after the descriptions were fixed and were run once in an earlier record, so their results had been seen (the descriptions were not changed afterwards). 32 (`HELD_OUT_NEW`) were written afterwards and before any run of this evaluation: 16 paraphrases of tools the earlier sets did not cover, 8 with wording far from the description, 5 multi-intent questions and 3 ambiguous questions. Multi-intent and ambiguous ones list every acceptable first tool.
- **They were written before running anything and are not edited after seeing results.** `tests/test_m02_hook.py` pins a SHA-256 of the questions, their expected tools and the tool descriptions, so an edit fails the test. The fallback threshold (0.35) is the default of `solutions/02_selector_with_fallback.py`, fixed before the set was extended.
- The held-out set is bigger than the tuned one but it is still one author's 41 questions on one pool of 33 tools; it measures this setup, not tool selection in general.

## Measured on gpt-4o-mini

Record: [`docs/validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T003740Z.json`](../../docs/validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T003740Z.json) (complete, 255 rows). `gpt-4o-mini` through OpenAI, temperature 0, 41 held-out and 10 tuned questions, one request per question per variant (**reps = 1**: at temperature 0 the same input gives the same choice, so repeating a question adds requests, not information; the trials are the questions). Hook embedder: `HashingEmbedder`. Tokens are MEASURED for that request only. Variants: all 33 tools; hook top-3; hook top-5; hook top-3 with fallback (best similarity below 0.35, offer all 33); typed decision (`LLMDecisionToolHook`). Statistics from `token_lab.stats`.

**Held-out set (the quoted result), 41 questions per variant:**

| Variant | Right k/n | 95% Wilson CI | No tool called | Median tokens per request | IQR | Min | Max |
|---|--:|---|--:|--:|--:|--:|--:|
| all 33 tools | 38/41 | [0.81, 0.97] | 2 | 2,468 | 2,447-2,582 | 1,193 | 2,703 |
| hook top-3 | 18/41 | [0.30, 0.59] | 19 | 393 | 246-438 | 160 | 731 |
| hook top-5 | 21/41 | [0.36, 0.66] | 15 | 545 | 328-600 | 229 | 928 |
| hook top-3 + fallback (< 0.35: all) | 35/41 | [0.72, 0.93] | 4 | 2,438 | 492-2,467 | 352 | 2,707 |
| typed decision, 1 tool | 41/41 | [0.91, 1.00] | 0 | 267 (agent call only) | 252-358 | 222 | 1,589 |

Paired against all 33 tools, same 41 questions:

| Comparison (all -> variant) | Success table (both / only all / only variant / neither) | Success difference | Median token ratio | Verdict |
|---|---|---|---|---|
| all -> hook top-3 | 18 / 20 / 0 / 3 | -0.488 [-0.634, -0.341] | 0.161 [0.145, 0.166] | less correct (interval below 0); fewer tokens |
| all -> hook top-5 | 21 / 17 / 0 / 3 | -0.415 [-0.561, -0.268] | 0.222 [0.207, 0.231] | less correct (interval below 0); fewer tokens |
| all -> hook top-3 + fallback | 34 / 4 / 1 / 2 | -0.073 [-0.171, +0.024] | 0.995 [0.253, 1.000] | no detectable change in correctness; no detectable change in tokens |
| all -> typed decision | 38 / 0 / 3 / 0 | +0.073 [+0.000, +0.171] | not computed | no detectable change in correctness |

**Tuned set (exploratory, the descriptions were fitted to it), 10 questions per variant:** every variant got 9/10 (Wilson [0.60, 0.98]) with 1 "no tool called" (the same question, "How many bags can I check on this airline?"). Median tokens: all 2,445; top-3 396; top-5 537; top-3 + fallback 459; decision 242 (agent call only). All paired success differences are 0 [0, 0] with 10 pairs, so the tuned set cannot separate the variants. Token ratios against all 33: top-3 0.163, top-5 0.220, fallback 0.180 [0.164, 0.992].

**Offline (no network, `python run_comparison.py --offline`), hashing selector recall@k, the expected tool (or any acceptable tool) inside the top-k:**

| Set | k = 1 | k = 3 | k = 5 | Falls back at < 0.35 | Recall at top-3 with fallback |
|---|--:|--:|--:|--:|--:|
| held-out (41) | 15/41 | 18/41 | 21/41 | 26/41 | 38/41 |
| tuned (10) | 7/10 | 10/10 | 10/10 | 4/10 | 10/10 |

What the data shows and what it does not:

- On the held-out set, offering only 3 or 5 tools used far fewer tokens (median ratio 0.161 and 0.222) and was less correct (the interval is below 0). The expected tool was usually not offered: the offline recall (18/41 at k = 3, 21/41 at k = 5) predicted this before any model call. The tuned set (all five variants tied at 9/10, recall 10/10 at k = 3) hid it.
- Top-3 with fallback recovered most of the correctness (35/41 against 38/41, no detectable difference) because it offered all 33 tools on 26 of the 41 questions, so it also showed no detectable token saving on this set (median ratio 0.995, interval [0.253, 1.000]). On the tuned set, where only 4 of 10 fell back, its median tokens were 459.
- With all 33 tools `gpt-4o-mini` was right on 38/41. The 3 misses: no tool called for "Is 25 percent too much to leave as a gratuity in Canada?" and for "I'm worried about going to Kenya", and `search_car_rentals` instead of `book_car_rental` for "Reserve a compact car in Rome ...". This data does NOT show that many tools confuse this model on single-intent questions; it shows that a hashing top-k loses the right tool on paraphrases.
- The typed decision was right on 41/41 (interval [0.91, 1.00]) and its agent call had the smallest median (267 tokens), but `LLMDecisionModel` reported no usage on OpenAI in any of 51 decisions, so the cost of the decision call is not reported and no token verdict is made. Its prompt lists all 33 tool descriptions, so its real total is higher than 267. The success difference against all 33 tools has an interval of [0.00, +0.17]: not above 0, so "no detectable change in correctness" (3 questions where only the decision was right). It also adds one model call of latency per request. One decision request ended on `ToolCallCap` (the translate question, 6 repeated calls).
- One model, one embedder, 41 held-out questions: the intervals are wide, and a different embedder (`EMBED_PROVIDER=openai`) or a different question set can change the hook rows.
- The earlier record `module02_tool-selection_gpt-4o-mini_20261213T231410Z.json` (9 held-out questions, N=3 over identical inputs) is superseded. The earlier `qwen2.5:3b` record used the 10 tuned questions only and is not comparable.

Token budget of this evaluation (MEASURED, agent calls only): 264,840 tokens for the record (all 33 tools 124,208; top-3 19,156; top-5 25,802; top-3 + fallback 79,343; decision 16,331 without its own calls). The decision calls add model calls that report no usage.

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
