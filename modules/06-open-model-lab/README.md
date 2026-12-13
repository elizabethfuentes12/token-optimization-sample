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

The script writes `results/<scenario>_<model>_<timestamp>.json` (git-ignored) after EVERY run, with `"complete": false` until the last one, so a run you stop or that times out (slow CPU, 7b model) keeps its rows. It prints a markdown table at the end. Failed runs are recorded with their error, never dropped.

On Ollama, keep the default 4096 context in mind: the naive variant's prompt is about 4,300 tokens, so it can be truncated and its correctness is then partly a context limit. Set `OLLAMA_CONTEXT_LENGTH=8192` or more to separate the two (not yet measured here).

## Questions to answer from your own table

1. Does your server report usage? If "Usage reported" says NO, the token columns are zeros and the run proves nothing about cost.
2. Is `max(lean)` below `min(naive)`? If the ranges overlap, you have not shown a saving.
3. Did `correct` stay at N/N for both variants? A cheaper wrong answer is not a win.

## Run the live part on the smallest model

The tutorial is about the harness, not the model, so the live parts are written for the smallest model that did the job in our runs. Download it once (with [Ollama](https://ollama.com)):

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

Memory measured on our CPU sandbox: the model runner used about 2.3 GB resident at Ollama's default 4096-token context and about 3.3 GB at 32768. Optional second model to compare sizes: `ollama pull qwen2.5:7b` (4.7 GB). Details: [docs/open-models.md](../../docs/open-models.md#smallest-model-download-and-context-size).

## Exercise

Run the same protocol with a second, larger or smaller model. Do the model rankings change? Do not compare absolute token counts across models, compare the naive-to-lean ratio.

## Stretch exercise

Add a scenario to `benchmark.py` for another module (for example the debounce guard from module 03) using the same record format from `token_lab.bench`.

## Sources

Protocol design follows the variance guidance in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). The scenario comes from module 05.
