# Module 05: See the cost, then cut it (capstone)

**Time: 20 minutes** (10 min guided run, 7 min exercise, 3 min wrap-up)

## Prerequisites (audience: some experience)

All previous modules, or at least their offline parts.

## What you will do

1. Read what the Strands SDK already measures for you: `result.metrics.get_summary()` returns token usage, reasoning cycles and per-tool timings with no extra setup.
2. Run one task with three tool outputs, changing only what the tool returns.
3. Compare MEASURED tokens, and check the answer for the offer id AND the price.

## The deterministic part

The model's job is the same in all three variants. What differs is where the work is done:

- `naive`: the tool returns 12 verbose offers and the model has to find the minimum itself.
- `lean`: the tool sorts the offers **in Python** (`sorted(...)[:3]` in `local_tools.py`) and returns the 3 cheapest.
- `cheapest`: the tool picks the single cheapest offer **in Python** (`min(...)`) and returns only that.

In `lean` and `cheapest`, which offer is the cheapest is decided by code, so it is the same on every run and cannot be mis-read by the model. The token saving comes with that. If the question changes (see the exercise), the code has already thrown away what the model needs.

## Run it

```bash
cd modules/05-observability-and-cost
python run_cost_report.py                                    # one run per variant
python run_cost_report.py --runs 3 --save ../../docs/validation-results
python run_cost_report.py --runs 5 --temperature 0.7         # sampling on, so runs differ
```

Open `05_cost_report.ipynb` for the same flow cell by cell (executed against `gpt-4o-mini`, outputs kept).

## Tools used

| Tool | What it does | Key behavior |
|------|--------------|--------------|
| `search_flights_naive(origin, destination, date)` | Returns all 12 generated offers as indented JSON | Large result re-sent as input on every later cycle; the model picks the minimum |
| `search_flights_lean(origin, destination, date)` | Python returns the 3 cheapest offers, 6 fields each | Same data source, far fewer tokens, deterministic choice |
| `search_flights_cheapest(origin, destination, date)` | Python returns only the single cheapest offer, 6 fields | Smallest result, deterministic choice, cannot answer other questions |

Data is generated from a fixed seed in `local_tools.py`: no API key for the tools, no network.

## The check

`check_answer` (in `local_tools.py`) requires the cheapest `offer_id` AND the cheapest price, to the cent, in the answer. The earlier version checked only the id, so an answer with the right id and a wrong price counted as correct. `tests/test_m05_cost.py` covers right id with wrong price and the reverse.

## Measured

Record: [`docs/validation-results/module05_cost-report_gpt-4o-mini_20261213T223654Z.json`](../../docs/validation-results/module05_cost-report_gpt-4o-mini_20261213T223654Z.json). `gpt-4o-mini`, temperature 0, N = 3, provider-reported tokens.

| Variant | Total tokens per run (min-max) | Mean | Correct (id and price) |
|---|--:|--:|--:|
| naive | 3,960 to 3,960 | 3,960 | 3/3 |
| lean | 586 to 586 | 586 | 3/3 |
| cheapest | 458 to 465 | 463 | 3/3 |

At temperature 0 naive and lean were identical in all 3 runs, so the spread is zero or a few tokens. That is why N=3 at temperature 0 is a weak teaching case for variance: see [module 06](../06-open-model-lab/) for the same table with sampling on and with a second model. Earlier local runs on `qwen2.5:3b` and `qwen2.5:7b` (N=5, id-only check, default 4096 context) are in `docs/validation-results/` and `docs/validation-plan.md`.

## Exercise

`cheapest` is smaller than `lean`. Predict where trimming hurts, then check: ask "of the three cheapest offers, which has the fewest stops". Break-even is the question the trimmed result can no longer answer. Solution: [`solutions/05_break_even.py`](../../solutions/05_break_even.py) checks it offline from the tool output (6 of the 15 seeded routes it tries are ones where `lean` can answer and `cheapest` cannot). Whether the live model then answers wrongly or calls the tool again is not measured here.

## Turn tokens into money (optional)

Set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` (USD per million tokens, from your provider's pricing page) and `run_cost_report.py` prints the cost of the measured tokens. To convert a saved record instead: `python scripts/tokens_to_cost.py <record.json> --price-in X --price-out Y`. The repository hard-codes no prices, so this is an estimate of cost, not a quote.

## Run the live part on the smallest model

The tutorial is about the harness, not the model. To run on a local open model (with [Ollama](https://ollama.com)):

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

Details and memory sizes: [docs/open-models.md](../../docs/open-models.md#smallest-model-download-and-context-size).

## Sources

Adapted from [observability-for-agents-sample-for-aws](https://github.com/elizabethfuentes12/observability-for-agents-sample-for-aws) (01-agent-metrics) and the measurement approach in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). Strands metrics docs: [strandsagents.com metrics guide](https://strandsagents.com/docs/user-guide/observability-evaluation/metrics/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

## Next

[Module 06](../06-open-model-lab/) runs this same comparison on a second model and with sampling on, to measure spread.
