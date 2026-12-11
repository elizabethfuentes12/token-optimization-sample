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

## Exercise

1. Find the smallest `top_k` that keeps recall at 10/10 on the sample questions.
2. Add five questions of your own that should fail. What kind of question breaks a hashing embedder?
3. Set `EMBED_PROVIDER=openai` (or `ollama`) and compare recall. Then read `solutions/02_selector_with_fallback.py`.

## Why the offline embedder is only a teaching tool

`HashingEmbedder` matches shared character patterns. It cannot tell that "reimbursement" means "refund". Use a real embedding model in production and keep a recall test like Part B.

## Stretch exercise (for fast finishers)

Add a fallback: when the top score is below a threshold, send the full pool. Measure recall and tokens against top-k only, and report where the fallback is worth its cost.
