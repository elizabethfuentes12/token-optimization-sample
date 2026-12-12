# Module 07: Decide in code, not in the prompt (decision routing)

**Time: 20 minutes** (3 min idea, 5 min offline rule router, 7 min decider or small-model run, 5 min confidence-gate exercise)

## Prerequisites (advanced audience)

Modules 05 and 06. The offline part needs only Python. The live part is optional and runs on a laptop: either the small Ollama model you already pulled, or the Strands Decider E2B model (10.3 GB download, see below).

## Idea

A harness that sends every request to the biggest model pays large-model prices for requests that need one lookup. A routing step answers one closed question ("does this need a large model?") and your code branches on the answer with an `if`. Nothing here is a better prompt: the decision is a typed value, the branch is deterministic Python, and the tokens it saves come from the requests you no longer send to the large model.

Three routers share one interface (`routers.py`):

| Router | What it is | Network | Routing cost |
|---|---|---|---|
| `rule` | keyword and length rule, standard library | none | 0 tokens |
| `llm` | `strands.LLMDecisionModel` on `get_model()`: one forced structured-output call per request | local server or API | one LLM call per request |
| `decider` | [Strands Decider](https://strandsagents.com/docs/labs/strands-decider/overview/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) E2B: one forward pass, no text generation, calibrated confidence | none after download | input tokens of one forward pass |

The labeled set (`scenarios.py`) has 24 requests written from this repository's own scenarios (flight search, log analysis, tool pool, retry loops, slow MCP jobs): 13 labeled `small`, 11 labeled `large`. The labels follow one written rule and have not been reviewed by the repository owner yet.

## Offline part

```bash
cd modules/07-decision-routing
python run_routing.py                 # rule router only, no key, no network
```

The rule router was written while looking at these 24 labels, so its score on them says nothing about new requests. That is the point of the first discussion: a hand rule tuned on the test set always looks perfect.

## Live part (optional, laptop)

```bash
# Small model you already have (module 06): LLM decision model
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:3b python run_routing.py --routers llm --runs 3 --save results

# Strands Decider E2B on CPU: pip install strands-decider (pulls torch and transformers)
python run_routing.py --routers decider --runs 3 --save results
```

The first decider run downloads `StrandsAgents/strands-decider-E2B-gemma4-v2-2611` from Hugging Face (10.3 GB, `model.safetensors` is 10,246,621,918 bytes). Pre-download it on a USB stick for the room. Set `DECIDER_MODEL` to a local folder to use a copy.

## What was measured in this repository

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

Add a confidence gate: below a threshold, escalate to `large`. Run `python ../../solutions/07_confidence_gate.py <your record.json>` afterwards to compare. On the record above, the sweep (computed offline from the saved decisions) gives 0 under-routed at threshold 0.9 at the cost of 6 over-routed decisions.

## Stretch exercises

- Replace the routing call with `strands.models.routing.ModelRouter` and `ClassifierStrategy` (API marked provisional in strands-agents 1.69.0).
- Use the decider as a `before_tool_call` intervention that returns `Guide` when a tool argument is not grounded in the user's message (the pattern of the `examples/strands` folder in the [strands-decider repository](https://github.com/strands-labs/strands-decider)).

## Sources

Model card: [StrandsAgents/strands-decider-E2B-gemma4-v2-2611](https://huggingface.co/StrandsAgents/strands-decider-E2B-gemma4-v2-2611) (Apache-2.0). SDK: [Decision models in the Strands SDK](https://strandsagents.com/docs/user-guide/sdk/decision-models/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). Scenarios come from modules 01 to 05.
