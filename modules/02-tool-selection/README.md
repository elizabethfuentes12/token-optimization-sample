# Module 02: Send only the tools the request needs

**Time: 25 minutes** (5 min idea, 10 min offline sweep, 10 min live check)

## Prerequisites (advanced audience)

Embeddings and cosine similarity. Skip the idea section if you have built retrieval before.

## The problem

Each tool definition is input tokens on every request. A pool of 33 overlapping tools costs about 1,800 estimated tokens per request before the user says a word, and many similar tools also confuse small models.

## The fix

Embed each tool's name and description once. For each request, rank by similarity and send only the top-k. Adapted from the `SemanticToolHook` in [why-agents-fail-sample-for-amazon-agentcore](https://github.com/elizabethfuentes12/why-agents-fail-sample-for-amazon-agentcore), which used Amazon Bedrock embeddings and Neo4j. Here the default embedder is offline and free.

## Run it

Open `02_tool_selection.ipynb`. Parts A and B are offline (estimates and recall). Part C runs a real agent with all tools versus the top 3 and reports measured tokens plus whether the right tool was used.

## Run the live part on the smallest model

The tutorial is about the harness, not the model, so the live parts are written for the smallest model that did the job in our runs. Download it once (with [Ollama](https://ollama.com)):

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

Memory measured on our CPU sandbox: the model runner used about 2.3 GB resident at Ollama's default 4096-token context and about 3.3 GB at 32768. Optional second model to compare sizes: `ollama pull qwen2.5:7b` (4.7 GB). Details: [docs/open-models.md](../../docs/open-models.md#smallest-model-download-and-context-size).

## Measured so far (`qwen2.5:3b`, 10 questions x 3 repeats)

| Variant | Mean input tokens | Right tool called |
|---|--:|--:|
| all 33 tools | 3,590 | 24/30 |
| top-3 (HashingEmbedder) | 533 | 24/30 |

6.7x fewer input tokens with the same count of right tools, but not the same questions: top-3 fixed one question and lost another. The repeats were identical, so this is 10 independent questions. Treat it as "no net loss on this set", not as a guarantee.

## Exercise

1. Find the smallest `top_k` that keeps recall at 10/10 on the sample questions.
2. Add five questions of your own that should fail. What kind of question breaks a hashing embedder?
3. Set `EMBED_PROVIDER=openai` (or `ollama`) and compare recall. Then read `solutions/02_selector_with_fallback.py`.

## Why the offline embedder is only a teaching tool

`HashingEmbedder` matches shared character patterns. It cannot tell that "reimbursement" means "refund". Use a real embedding model in production and keep a recall test like Part B.

## Stretch exercise (for fast finishers)

Add a fallback: when the top score is below a threshold, send the full pool. Measure recall and tokens against top-k only, and report where the fallback is worth its cost.
