# Module 06: Open-model benchmarking lab

**Time: 20 minutes** (3 min setup check, 12 min runs, 5 min reading the spread)

## Prerequisites (advanced audience)

Module 05, and a local OpenAI-compatible server with a tool-capable model (Ollama, vLLM or llama.cpp; see [docs/open-models.md](../../docs/open-models.md)). No AWS account or paid key is needed.

## What you will do

Reproduce the module 05 comparison (naive tool output vs lean tool output) on an open model, N times, and record what happened with the model name, server version, date, N and per-run MEASURED tokens. The point is the protocol: a claim like "lean is cheaper" counts only if the gap is larger than the run-to-run spread on your model.

## Run it

```bash
# in .env: LLM_PROVIDER=ollama and LLM_MODEL=<the model you pulled>
python scripts/check_setup.py --live
cd modules/06-open-model-lab
python benchmark.py --runs 5
```

The script writes `results/<scenario>_<model>_<timestamp>.json` (git-ignored) and prints a markdown table. Failed runs are recorded with their error, never dropped.

## Questions to answer from your own table

1. Does your server report usage? If "Usage reported" says NO, the token columns are zeros and the run proves nothing about cost.
2. Is `max(lean)` below `min(naive)`? If the ranges overlap, you have not shown a saving.
3. Did `correct` stay at N/N for both variants? A cheaper wrong answer is not a win.

## Exercise

Run the same protocol with a second, larger or smaller model. Do the model rankings change? Do not compare absolute token counts across models, compare the naive-to-lean ratio.

## Stretch exercise

Add a scenario to `benchmark.py` for another module (for example the debounce guard from module 03) using the same record format from `token_lab.bench`.

## Sources

Protocol design follows the variance guidance in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). The scenario comes from module 05.
