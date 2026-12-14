# Module 07: Decide in code, not in the prompt (decision routing)

**Time: 20 minutes** (3 min idea, 5 min offline rule router, 7 min LLM router run, 5 min confidence-gate exercise)

## Prerequisites (audience: some experience)

Modules 05 and 06. The offline part needs only Python. The live part uses the model you already configured (`gpt-4o-mini` or a small Ollama model). The Strands Decider E2B model (10.3 GB download) is optional and not needed in the room.

## Idea

A harness that sends every request to the biggest model pays large-model prices for requests that need one lookup. A routing step answers one closed question ("does this need a large model?") and your code branches on the answer with an `if`. Nothing here is a better prompt: the decision is a typed value, the branch is deterministic Python, and the tokens it saves come from the requests you no longer send to the large model.

Three routers share one interface (`routers.py`):

| Router | What it is | Network | Routing cost |
|---|---|---|---|
| `rule` | keyword and length rule, standard library | none | 0 tokens |
| `llm` | `strands.LLMDecisionModel` on `get_model()`: one forced structured-output call per request, `uncertainty` ON so the model may answer "uncertain" | local server or API | one LLM call per request; usage is not reported by this path, so tokens print as "not reported" |
| `decider` | [Strands Decider](https://strandsagents.com/docs/labs/strands-decider/overview/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) E2B: one forward pass, no text generation, calibrated confidence | none after download | input tokens of one forward pass |

The labeled set (`scenarios.py`) has 24 requests written from this repository's own scenarios (flight search, log analysis, tool pool, retry loops, slow MCP jobs): 13 labeled `small`, 11 labeled `large`. The labels follow one written rule and have not been reviewed by the repository owner yet.

## Offline part

```bash
cd modules/07-decision-routing
python run_routing.py                 # rule router only, no key, no network
```

The rule router was written while looking at these 24 labels, so its 24/24 is a fit, not a result. The output says so (`[rule written while reading these labels: a fit, NOT a result]`, `tuned_on_labels` in the saved record). That is the point of the first discussion: a hand rule tuned on the test set always looks perfect.

## Live part

```bash
# The model you already configured (gpt-4o-mini by default): LLM decision model, N = 3
python run_routing.py --routers llm --runs 3 --save ../../docs/validation-results

# Route to a real branch: small -> gpt-4o-mini, large -> gpt-4o, answers checked in code
python route_and_run.py --small gpt-4o-mini --large gpt-4o --runs 3 --save ../../docs/validation-results

# Optional, not needed in the room: Strands Decider E2B on CPU (pip install strands-decider pulls torch and transformers)
python run_routing.py --routers decider --runs 3 --save results
```

The LLM router asks `LLMDecisionModel` one closed question with `uncertainty` ON. The model can answer `small`, `large` or `uncertain`; `uncertain` is escalated to `large` and recorded as `uncertain: true`. There is no numeric confidence on this path (the Decider gives one). When the backend returns no usage, the routing tokens print as "not reported", never as 0.

The first decider run downloads `StrandsAgents/strands-decider-E2B-gemma4-v2-2611` (10.3 GB). Pre-download it on a USB stick if you want it in the room. Set `DECIDER_MODEL` to a local folder to use a copy.

## Measured on gpt-4o-mini (2026-12-13)

Record: [`docs/validation-results/module07_routing_gpt-4o-mini_20261213T223946Z.json`](../../docs/validation-results/module07_routing_gpt-4o-mini_20261213T223946Z.json). N = 3 passes over the 24 requests (72 decisions), temperature 0, `uncertainty` ON.

| Router | Correct | Under-routed | Over-routed | Routed to large | Uncertain (escalated) | Routing tokens |
|---|--:|--:|--:|--:|--:|--:|
| `llm` on gpt-4o-mini | 39/72 | 0 | 33 | 66 | 21 | not reported |
| rule (tuned on these labels, not a result) | 24/24 (1 pass) | 0 | 0 | 11 | n/a | 0 |
| always-large baseline | 33/72 | 0 | 39 | 72 | n/a | 0 |

(The always-large row is the labels' 33 large decisions out of 72, computed from the label counts; 39 of the 72 are labeled small.) The LLM router never sent a hard request to the small model, and it sent 33 of the 39 easy ones to large. Treating uncertain as small instead (`python ../../solutions/07_confidence_gate.py <record>`) gives 3 under-routed and 15 over-routed, from the saved rows. So on this model the escalation protects 3 hard requests and costs 18 extra large calls. The labels have not been reviewed by the owner.

### Real branch: small to gpt-4o-mini, large to gpt-4o

Record: [`docs/validation-results/module07_routing-branch_gpt-4o-mini_20261213T224146Z.json`](../../docs/validation-results/module07_routing-branch_gpt-4o-mini_20261213T224146Z.json). Six requests (3 small, 3 large) over the module 05 flight data, answers checked in code, each request run on both models N = 3.

| Policy | Correct | Total tokens (provider-reported) |
|---|--:|--:|
| always `gpt-4o-mini` | 18/18 | 14,594 |
| always `gpt-4o` | 18/18 | 14,318 (gpt-4o tokens) |
| routed by the LLM router | 18/18 | 14,318 (gpt-4o tokens) |

The router sent all six requests to `large`, so "routed" equals "always large" here and saved nothing. Both models answered all 18 correctly, so on these six requests the large model bought no measured quality. Tokens of two models are not prices; convert with `scripts/tokens_to_cost.py` and your own price list. The routing call's own tokens are not counted (not reported). Six requests is a smoke test.

## Earlier measurements (local models, 2026-12-12)

See [docs/validation-plan.md](../../docs/validation-plan.md) for the records, environment and caveats. One CPU sandbox (8 vCPU Intel Xeon Platinum 8488C, 30 GB RAM, no GPU), N = 3 passes over the 24 requests (72 decisions per router):

| Router | Correct | Under-routed (hard sent to small) | Over-routed (easy sent to large) | Mean seconds per decision | Routing tokens |
|---|--:|--:|--:|--:|--:|
| decider E2B v2, bf16, CPU | 69/72 | 3 | 0 | 0.36 | 8,238 input+output (reported by the engine) |
| `LLMDecisionModel` on qwen2.5:3b, Ollama | 41/72 | 27 | 4 | 1.88 | not reported by this server path (0), so no token claim |
| always-large baseline | n/a | 0 | 39 | n/a | 0, but every request pays large-model tokens |

All 3 decider misses are the same request, run three times (module 03 trace review, confidence 0.86). Peak resident memory of the decider process after loading and one decision: 4.2 GB. This is one machine and one hand-labeled set of 24; it does not show the decider is accurate on your traffic.

## Questions to answer

1. Which error costs more in your application: under-routing (quality) or over-routing (tokens)?
2. Your router answered in under a second. How many large-model tokens did each correct `small` decision save? Measure it with module 05 on one `small` request.
3. Why is a confidence number more useful to a harness than an explanation?

## Exercise

Add a confidence gate: below a threshold, escalate to `large`. With the LLM router the gate is the `uncertain` answer (no number); with the decider it is a numeric threshold. Run `python ../../solutions/07_confidence_gate.py <your record.json>` afterwards to compare. On the record above, the sweep (computed offline from the saved decisions) gives 0 under-routed at threshold 0.9 at the cost of 6 over-routed decisions.

## Stretch exercises

- Replace the routing call with `strands.models.routing.ModelRouter` and `ClassifierStrategy` (API marked provisional in strands-agents 1.69.0).
- Use the decider as a `before_tool_call` intervention that returns `Guide` when a tool argument is not grounded in the user's message (the pattern of the `examples/strands` folder in the [strands-decider repository](https://github.com/strands-labs/strands-decider)).

## Sources

Model card: [StrandsAgents/strands-decider-E2B-gemma4-v2-2611](https://huggingface.co/StrandsAgents/strands-decider-E2B-gemma4-v2-2611) (Apache-2.0). SDK: [Decision models in the Strands SDK](https://strandsagents.com/docs/user-guide/sdk/decision-models/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). Scenarios come from modules 01 to 05.
