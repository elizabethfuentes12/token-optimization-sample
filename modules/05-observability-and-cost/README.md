# Module 05: See the cost, then cut it (capstone)

**Time: 25 minutes** (10 min guided run, 10 min exercise, 5 min wrap-up)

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

## Exercise

Add a third tool variant that returns only the single cheapest offer. Predict first whether it will beat `lean`, then measure with `--runs 3`. Does the answer stay correct? Write down the break-even: at what point does trimming hurt the agent's ability to decide?

## Turn tokens into money (optional)

Set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` from your provider's pricing page. The repository does not hard-code prices because they change.

## Sources

Adapted from [observability-for-agents-sample-for-aws](https://github.com/elizabethfuentes12/observability-for-agents-sample-for-aws) (01-agent-metrics) and the measurement approach in [how-to-evaluate-ai-agents-sample-for-aws](https://github.com/elizabethfuentes12/how-to-evaluate-ai-agents-sample-for-aws). Strands metrics docs: [strandsagents.com metrics guide](https://strandsagents.com/docs/user-guide/observability-evaluation/metrics/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el).

## Next

[Module 06](../06-open-model-lab/) repeats this comparison on an open model with a recorded protocol.

## Stretch exercise (for fast finishers)

Run `--runs 3` and report mean and spread, not a single run. Add a third variant of your own and decide with the numbers whether the saving is larger than the run-to-run noise.
