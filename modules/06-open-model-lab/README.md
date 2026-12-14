# Module 06: Second model and spread

**Time: 20 minutes** (3 min setup check, 12 min runs, 5 min reading the spread)

## Prerequisites (audience: some experience)

Module 05. For an open model, a local OpenAI-compatible server with a tool-capable model (Ollama, vLLM or llama.cpp; see [docs/open-models.md](../../docs/open-models.md)). A second OpenAI model id works too. No AWS account is needed.

## What you will do

Module 05 gave one number per variant. This module adds no new scenario. It reruns the module 05 comparison (same tools, same prompt, same id-and-price check, via `run_comparison`) with ONE thing changed, and asks whether the saving survives:

1. **A second model:** `LLM_MODEL=gpt-4o`, or an open model through Ollama.
2. **Spread:** `--temperature 0.7` turns sampling on, so runs differ. At temperature 0 the spread in module 05 was zero.

A claim like "lean is cheaper" counts only if `max(lean) < min(naive)` across the runs on your model.

## Run it

```bash
cd modules/06-open-model-lab
python benchmark.py --runs 5 --temperature 0.7 --variants naive,lean,cheapest   # spread
LLM_MODEL=gpt-4o python benchmark.py --runs 3 --variants naive,lean,cheapest    # second model
# open model:  LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:3b python benchmark.py --runs 5
```

`benchmark.py` writes `results/<scenario>_<model>_<timestamp>.json` (git-ignored; add `--out ../../docs/validation-results` to keep it) after EVERY run, `"complete": false` until the end, and prints a markdown table. Failed runs are recorded with their error, never dropped. Default variants are `naive,lean`.

## Measured

Records in `docs/validation-results/`: `module06_second-model-spread_gpt-4o-mini_20261213T223738Z.json` and `module06_second-model-spread_gpt-4o_20261213T223816Z.json`. All tokens provider-reported, every run correct on id and price.

| Model | Temperature | N | naive (min-max) | lean (min-max) | cheapest (min-max) |
|---|--:|--:|--:|--:|--:|
| `gpt-4o-mini` | 0.7 | 5 | 3,959-3,967 | 580-586 | 456-465 |
| `gpt-4o` | 0 | 3 | 3,959-3,959 | 578-584 | 460-460 |

What the spread says: with sampling on the runs differ by a few tokens (naive 8, lean 6, cheapest 9), and the ranges do not come near each other (`max(lean)` 586 against `min(naive)` 3,959). The saving is far larger than the noise here, on both models. That is a property of this scenario: the tool result is nearly all of the input, and the output is one sentence. A task whose output varies more would show more spread. `gpt-4o` and `gpt-4o-mini` are two sizes of one vendor; do not read this as "model size does not matter".

Earlier open-model runs (`qwen2.5:3b` and `7b`, N=5, id-only check, Ollama default 4096 context where the naive prompt was truncated) are kept in `docs/validation-results/`.

## Questions to answer from your own table

1. Does your server report usage? If "Usage reported" says NO, the token columns are zeros and the run proves nothing about cost.
2. Is `max(lean)` below `min(naive)`? If the ranges overlap, you have not shown a saving.
3. Did `correct` stay at N/N for every variant? A cheaper wrong answer is not a win.

## Exercise

Run the protocol on a second model or with `--temperature` above 0, then run `python ../../solutions/06_spread_report.py <your record.json>`. It prints mean, standard deviation and range per variant and says which variants are cheaper in every run. Compare the naive-to-lean ratio, not absolute tokens across models.

## Stretch exercise

Add a variant to `local_tools.VARIANTS` (for example a tool with a `max_price` argument) and see whether it keeps its ranking.

## Sources

Protocol design follows the variance guidance in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). The scenario comes from [module 05](../05-observability-and-cost/).
