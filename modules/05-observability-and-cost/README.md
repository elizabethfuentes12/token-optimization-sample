# Module 05: See the cost, then cut it (capstone)

**Time: 20 minutes** (10 min guided run, 7 min exercise, 3 min wrap-up)

## Prerequisites (advanced audience)

All previous modules, or at least their offline parts.

## What you will do

1. Read what the Strands SDK already measures for you: `result.metrics.get_summary()` returns token usage, reasoning cycles and per-tool timings with no extra setup.
2. Run one task twice, changing only the size of the tool result: a naive tool that returns 12 verbose offers and a lean tool that returns the 3 cheapest with 6 fields.
3. Compare MEASURED tokens, and check the answer is still correct.

## Run it

```bash
cd modules/05-observability-and-cost
python run_cost_report.py            # one pair of runs
python run_cost_report.py --runs 3   # see run-to-run variance before you trust a difference
```

Open `05_cost_report.ipynb` for the same flow cell by cell.

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `search_flights_naive(origin, destination, date)` | Returns all 12 generated offers as indented JSON | Large result re-sent as input on every later cycle |
| `search_flights_lean(origin, destination, date)` | Returns the 3 cheapest offers, 6 fields each | Same data source, far fewer tokens |

Data is generated from a fixed seed in `local_tools.py`: no API key, no network.

## Run the live part on the smallest model

The tutorial is about the harness, not the model, so the live parts are written for the smallest model that did the job in our runs. Download it once (with [Ollama](https://ollama.com)):

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

Memory measured on our CPU sandbox: the model runner used about 2.3 GB resident at Ollama's default 4096-token context and about 3.3 GB at 32768. Optional second model to compare sizes: `ollama pull qwen2.5:7b` (4.7 GB). Details: [docs/open-models.md](../../docs/open-models.md#smallest-model-download-and-context-size).

## Measured so far

| Model | Variant | N | Total tokens per run | Correct |
|---|---|--:|--:|--:|
| `qwen2.5:3b` | naive | 5 | 4,700 | 0/5 |
| `qwen2.5:3b` | lean | 5 | 874 | 5/5 |
| `qwen2.5:7b` | naive | 5 | 5,638 | 0/5 |
| `qwen2.5:7b` | lean | 5 | 874 | 5/5 |

The same change to the tool output helps both sizes. Caveat: those runs used Ollama's default 4096 context and the 7b server log showed the naive prompt truncated, so part of the naive failure is the context limit. Two sizes of one family on one scenario is a data point, not a proof that model size is irrelevant.

## Exercise

Add a third tool variant that returns only the single cheapest offer. Predict first whether it will beat `lean`, then measure with `--runs 3`. Does the answer stay correct? Write down the break-even: at what point does trimming hurt the agent's ability to decide?

## Turn tokens into money (optional)

A local open model has no per-token price, but the measured token counts are what a metered API would bill (and more input tokens also means more latency). Set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` (USD per million tokens, from your provider's pricing page) and `run_cost_report.py` prints the cost of the measured tokens. To convert a saved record instead: `python scripts/tokens_to_cost.py <record.json> --price-in X --price-out Y`. The repository hard-codes no prices, and no metered model was run here, so this is an estimate of cost, not a quote.

## Sources

Adapted from [observability-for-agents-sample-for-aws](https://github.com/elizabethfuentes12/observability-for-agents-sample-for-aws) (01-agent-metrics) and the measurement approach in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). Strands metrics docs: [strandsagents.com metrics guide](https://strandsagents.com/docs/user-guide/observability-evaluation/metrics/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

## Next

[Module 06](../06-open-model-lab/) repeats this comparison on an open model with a recorded protocol.

## Stretch exercise (for fast finishers)

Run `--runs 3` and report mean and spread, not a single run. Add a third variant of your own and decide with the numbers whether the saving is larger than the run-to-run noise.
