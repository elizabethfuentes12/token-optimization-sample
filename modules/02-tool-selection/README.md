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
| D. Evaluation: 5 variants x 51 questions plus 2 repeats of the all-33 variant on the 41 held-out questions (noise floor), saves a JSON record | `python run_comparison.py` (flags: `--variants all,hook3,hook5,hook3fb,decision`, `--no-save`; `--offline` prints recall@k with no network; `--extend <record> --repeat-all 2` regrades a record and adds the repeats). Budget below | Yes |

Run from inside this folder. Open and local models: [docs/open-models.md](../../docs/open-models.md).

## Files

| File | What it is |
|---|---|
| `tools_pool.py` | 33 tool names and descriptions, `QUESTIONS` (10, the descriptions were tuned on them), `HELD_OUT_QUESTIONS` (41 = `HELD_OUT_V1` 9 + `HELD_OUT_NEW` 32; each has one or more acceptable tools) |
| `semantic_hook.py` | `make_tools()`, `SemanticToolHook`, `FallbackToolHook`, `LLMDecisionToolHook`, `ToolCallCap` (max 5 tool calls per request, on every variant, recorded when it fires) |
| `run_comparison.py` | The evaluation, the offline recall report, tables with Wilson intervals and paired verdicts (each question is its own cluster), sequence grading, the noise-floor repeats, the record, `load_record()` for the notebook |
| `src/token_lab/m02_helpers.py` | Pure helpers: last user message, recall@k, first tool called, `grade_sequence` (first tool, any expected tool, any wrong tool), `first_tool_flips`, per-request usage on a long-lived agent, summaries |

## How a run is scored

- **First tool right (the primary metric)** = the FIRST tool the agent called is the expected one, or one of the acceptable ones for multi-intent and ambiguous questions. "No tool called" counts as not right.
- **The full tool sequence is graded too.** *Any expected tool called*: an acceptable tool was called at some point of the request. *Any wrong tool called*: at least one call went to a tool outside the acceptable set (a wasted or wrong action; a request with no tool call has none). `grade_sequence` in `m02_helpers.py` computes all three from the list of tools called, and every row stores the whole list (`all_tools_called`). For multi-intent questions the acceptable set lists the tools of every intent, so a variant that serves only one of the two intents is still "right"; the separate coverage count below shows that.
- **Tokens** are MEASURED for that request only, from `event_loop_metrics.latest_agent_invocation`. On a long-lived agent `accumulated_usage` keeps growing across requests, so it is not used per question.
- The conversation is cleared between questions so each request is independent; the agent object, and its hook, stay the same.
- **Statistics.** The independent unit is the question: every question is its own cluster in the bootstrap. A correctness claim needs the cluster interval above (or below) 0 AND an exact McNemar p below 0.05. The token metric is the ratio of summed tokens over the shared questions (sum(variant) / sum(all 33)) with a cluster-bootstrap interval.

## The question sets (frozen)

- **Tuned set** (`QUESTIONS`, 10): the tool descriptions were tuned on these. Reported separately, as exploratory.
- **Held-out set** (`HELD_OUT_QUESTIONS`, 41): the number this README quotes. 9 (`HELD_OUT_V1`) were written after the descriptions were fixed and were run once in an earlier record, so their results had been seen (the descriptions were not changed afterwards). 32 (`HELD_OUT_NEW`) were written afterwards and before any run of this evaluation: 16 paraphrases of tools the earlier sets did not cover, 8 with wording far from the description, 5 multi-intent questions and 3 ambiguous questions. Multi-intent and ambiguous ones list every acceptable first tool.
- **Who wrote them.** All questions and the expected tools were written by the tutorial's author-assistant, not by the repository owner, and none has been reviewed by her yet (**pending owner review**). 9 held-out questions (`HELD_OUT_V1`) had been run once before, so their results were seen. Every number below is provisional until the owner reviews the questions and the acceptable tools.
- **They were written before running anything and are not edited after seeing results.** `tests/test_m02_hook.py` pins a SHA-256 of the questions, their expected tools and the tool descriptions, so an edit fails the test. The fallback threshold (0.35) is the default of `solutions/02_selector_with_fallback.py`, fixed before the set was extended.
- The held-out set is bigger than the tuned one but it is still one author's 41 questions on one pool of 33 tools; it measures this setup, not tool selection in general.

## Measured on gpt-4o-mini

Record: [`docs/validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json`](../../docs/validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json) (complete, 337 rows). It supersedes `..._eval_20261214T003740Z.json` (same 255 rows, graded on the first tool only, intervals not clustered by question), which is marked `superseded_by`. `gpt-4o-mini` through OpenAI, temperature 0, 41 held-out and 10 tuned questions, one request per question per variant, plus **two more identical runs of the all-33 variant on the held-out set** to measure run-to-run noise. Hook embedder: `HashingEmbedder`. Variants: all 33 tools; hook top-3; hook top-5; hook top-3 with fallback (best similarity below 0.35, offer all 33); typed decision (`LLMDecisionToolHook`). The unit is the question (41 clusters). **The questions and the acceptable tools were written by the assistant, 9 were seen before, and the owner has not reviewed them yet.**

**Held-out set (the quoted result), 41 questions per variant:**

| Variant | First tool right k/n | 95% Wilson | Any expected tool called | Any wrong tool called | No tool called | Tool calls | Median tokens (IQR) | Min to max | Sum of tokens |
|---|--:|---|--:|--:|--:|--:|---|---|--:|
| all 33 tools | 38/41 | [0.81, 0.97] | 38/41 | 3/41 | 2 | 47 | 2,468 (2,447-2,582) | 1,193-2,703 | 100,703 |
| hook top-3 | 18/41 | [0.30, 0.59] | 18/41 | 4/41 | 19 | 28 | 393 (246-438) | 160-731 | 15,116 |
| hook top-5 | 21/41 | [0.36, 0.66] | 21/41 | 6/41 | 15 | 32 | 545 (328-600) | 229-928 | 20,530 |
| hook top-3 + fallback (< 0.35: all) | 35/41 | [0.72, 0.93] | 35/41 | 2/41 | 4 | 44 | 2,438 (492-2,467) | 352-2,707 | 68,189 |
| typed decision, 1 tool | 41/41 | [0.91, 1.00] | 41/41 | 0/41 | 0 | 52 | 267 (252-358) | 222-1,589 | 13,793 (agent call only) |
| all 33 tools, repeat 2 | 38/41 | [0.81, 0.97] | 38/41 | 4/41 | 2 | 48 | 2,470 (2,450-2,616) | 1,193-2,725 | 100,864 |
| all 33 tools, repeat 3 | 38/41 | [0.81, 0.97] | 38/41 | 3/41 | 2 | 47 | 2,473 (2,447-2,606) | 1,193-2,709 | 100,737 |

Paired against all 33 tools (first run), same 41 questions. Success difference is variant minus all-33 with a cluster-bootstrap 95% interval; the token ratio is sum(variant) / sum(all 33):

| Comparison (all -> variant) | First-tool table (both / only all / only variant / neither) | McNemar p | Success difference (95% CI) | Token sum ratio (95% CI) | Verdict |
|---|---|--:|---|---|---|
| all -> hook top-3 | 18 / 20 / 0 / 3 | <0.001 | -0.488 (-0.634 to -0.342) | 0.150 (0.136 to 0.165) | less correct; fewer tokens |
| all -> hook top-5 | 21 / 17 / 0 / 3 | <0.001 | -0.415 (-0.561 to -0.268) | 0.204 (0.186 to 0.221) | less correct; fewer tokens |
| all -> hook top-3 + fallback | 34 / 4 / 1 / 2 | 0.375 | -0.073 (-0.171 to +0.024) | 0.677 (0.557 to 0.798) | no detectable change in correctness; fewer tokens |
| all -> typed decision | 38 / 0 / 3 / 0 | 0.250 | +0.073 (+0.000 to +0.171) | not computed (decision call reports no usage) | no detectable change in correctness |
| all -> all repeat 2 (null comparison) | 38 / 0 / 0 / 3 | 1.000 | +0.000 (+0.000 to +0.000) | 1.002 (1.000 to 1.004) | no detectable change in correctness; no detectable change in tokens |
| all -> all repeat 3 (null comparison) | 38 / 0 / 0 / 3 | 1.000 | +0.000 (+0.000 to +0.000) | 1.000 (0.996 to 1.005) | no detectable change in correctness; no detectable change in tokens |

On "no wrong tool called" the same comparisons are all not detectable (McNemar p 1.000 for top-3, 0.453 for top-5, 1.000 for fallback, 0.250 for the decision), so no variant detectably changes how often a wrong tool is called.

**Noise floor (identical all-33 runs, held-out, 3 runs).** The first tool was the same in all three runs for 41 of 41 questions (changed for 0/41, Wilson 0% to 9%); correctness is identical (38/41 each time). The full sequence changed for one question ("Is Lisbon a good place for dinner and what is open late?" made a second call in one run), and the sum of tokens differs by 0.0% to 0.2% between runs. So at temperature 0 on this model the noise is small here, but it is not zero and not assumed zero: an earlier repeat seen during the audit had 2 of 26 questions change first tool, and the 41-question repeat gives an upper bound of 9% for the share of questions that flip. Differences between variants smaller than a few questions (for example the typed decision's +3 questions, or the fallback's -4 and +1) are within what this noise bound cannot exclude as flips of single questions; the top-3 and top-5 losses (20 and 17 questions) are far outside it.

**Multi-intent questions (5 held-out questions that need both listed tools), all needed tools called:** all 33 tools 5/5, hook top-3 4/5, hook top-5 4/5, top-3 + fallback 4/5, typed decision 0/5. The typed decision picks one tool by design, so its 41/41 first-tool result is not the same service as all-33's: it answered one of the two intents on each of those questions. A first-tool grader cannot see that; the coverage count does.

**Tuned set (exploratory, the descriptions were fitted to it), 10 questions per variant:** every variant got 9/10 (Wilson [0.60, 0.98]) with 1 "no tool called" (the same question, "How many bags can I check on this airline?"), 0 wrong tool calls. All paired success differences are 0 with McNemar p = 1.000, so the tuned set cannot separate the variants. Sum-ratio token cost against all 33: top-3 0.172, top-5 0.224, fallback 0.474 (0.252 to 0.736).

**Offline (no network, `python run_comparison.py --offline`), hashing selector recall@k, the expected tool (or any acceptable tool) inside the top-k:**

| Set | k = 1 | k = 3 | k = 5 | Falls back at < 0.35 | Recall at top-3 with fallback |
|---|--:|--:|--:|--:|--:|
| held-out (41) | 15/41 | 18/41 | 21/41 | 26/41 | 38/41 |
| tuned (10) | 7/10 | 10/10 | 10/10 | 4/10 | 10/10 |

What the data shows and what it does not:

- **Fewer tools, fewer tokens, lower correctness.** On the held-out set, offering only 3 or 5 tools used a small share of the tokens (sum ratio 0.150 and 0.204, intervals below 1) and was less correct (the interval is below 0 and McNemar p < 0.001). The expected tool was usually not offered: the offline recall (18/41 at k = 3, 21/41 at k = 5) predicted this before any model call. The tuned set (all five variants tied at 9/10, recall 10/10 at k = 3) hid it.
- **Top-3 with fallback saves tokens and no loss in correctness is detectable.** 35/41 against 38/41: the difference (-0.073, -0.171 to +0.024, p 0.375) is not detectable with 41 questions, which is not the same as no loss. It offered all 33 tools on 26 of the 41 questions and its sum of tokens is 0.677 of all-33 (0.557 to 0.798). The earlier version of this table read the median per-question ratio (0.995) and said "no detectable saving"; the primary metric, the ratio of sums, shows a saving, because the 15 questions that did not fall back cost a fraction of the others.
- **With all 33 tools `gpt-4o-mini` was right on 38/41**, in each of the 3 runs. The 3 misses: no tool called for "Is 25 percent too much to leave as a gratuity in Canada?" and for "I'm worried about going to Kenya", and `search_car_rentals` instead of `book_car_rental` for "Reserve a compact car in Rome ...". This data does NOT show that many tools confuse this model on single-intent questions; it shows that a hashing top-k loses the right tool on paraphrases.
- **The typed decision was right on 41/41 on the first tool (interval [0.91, 1.00]), but the difference from all-33 is not detectable** (3 questions in its favour, 0 against, p 0.250, interval 0.000 to +0.171) and it served one of two intents on every multi-intent question (0/5). Its agent call had the smallest median (267 tokens) but `LLMDecisionModel` reported no usage on OpenAI in any of the 51 decisions, so the cost of the decision call is not measured and no token claim is made. Its prompt lists all 33 tool descriptions, so its real total is higher than 267. It adds one model call of latency per request. One decision request ended on `ToolCallCap` (the translate question, 6 repeated calls).
- One model, one embedder, 41 held-out questions written by one author: the intervals are wide, and a different embedder (`EMBED_PROVIDER=openai`) or a different question set can change the hook rows. The 2 repeats cover the all-33 variant only; the noise of the hook variants was not measured.
- Earlier records are superseded: `module02_tool-selection_gpt-4o-mini_eval_20261214T003740Z.json` (first-tool grading, unclustered intervals) and `module02_tool-selection_gpt-4o-mini_20261213T231410Z.json` (9 held-out questions, N=3 over identical inputs). The earlier `qwen2.5:3b` record used the 10 tuned questions only and is not comparable.

Token budget of this evaluation (MEASURED, agent calls only): 466,441 tokens for the record: the original 255 rows used 264,840 (all 33 tools 124,208; top-3 19,156; top-5 25,802; top-3 + fallback 79,343; decision 16,331 without its own calls) and the two repeats of all-33 on the held-out set added 201,601. A rerun of `python run_comparison.py` costs about 265,000 tokens; `--extend --repeat-all 2` adds about 200,000. The decision calls add model calls that report no usage.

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
