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

## Held-out set and labeling rubric (written before any router was run on it)

`heldout.py` holds 48 requests that were **not** used to write the rule router, its keyword list, the LLM prompt or any threshold. The 24 requests in `scenarios.py` are the *tuned* set: they are reported separately and never quoted as a result. **The held-out labels were written by the tutorial's author-assistant and have not been reviewed by the repository owner yet (pending owner review).** Treat every held-out number as provisional until she has reviewed the labels.

Rubric, applied to the *reference solution* of a request, not to its wording:

- **small**: the answer is one fact read from one lookup or one tool call, and every argument of the call is already in the request. Sorting or taking the minimum done by the tool counts as part of the one call.
- **large**: the reference solution needs two or more dependent calls or lookups, or a comparison, ranking or aggregation across results, or an open-ended analysis, design or writing task.
- A request is not large because it is long, or small because it is short. A short "why" question that needs investigation is large.
- Borderline cases are decided by counting calls in the reference solution: one call is small, two or more is large.

Composition: 36 requests are *checkable* (flight data of module 05, graded in code): 18 small (cheapest offer id and price, airline of the cheapest offer, departure time of the cheapest offer) and 18 large (two-leg total, fewest stops among the three cheapest, overall cheapest across three routes, price difference between two routes). 12 requests are in other domains (6 small, 6 large) and are used for routing accuracy only. The grader requires numbers to the cent; for "fewest stops" and "overall cheapest" it only requires the right offer id to be present (lenient on extra text).

Baselines fixed before the run: `always_large` (everything to the large model) and `length_rule` (more than 15 words means large; 15 was chosen before running and not changed).

Run: `python run_heldout.py --save ../../docs/validation-results` (about 72 agent runs and 72 routing calls; roughly 0.15M tokens).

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

# Held-out evaluation and the real branch (small -> gpt-4o-mini, large -> gpt-4o, answers checked in code)
python run_heldout.py --save ../../docs/validation-results

# Earlier six-request smoke test (exploratory)
python route_and_run.py --small gpt-4o-mini --large gpt-4o --runs 3 --save ../../docs/validation-results

# Optional, not needed in the room: Strands Decider E2B on CPU (pip install strands-decider pulls torch and transformers)
python run_routing.py --routers decider --runs 3 --save results
```

The LLM router asks `LLMDecisionModel` one closed question with `uncertainty` ON. The model can answer `small`, `large` or `uncertain`; `uncertain` is escalated to `large` and recorded as `uncertain: true`. There is no numeric confidence on this path (the Decider gives one). When the backend returns no usage, the routing tokens print as "not reported", never as 0.

The first decider run downloads `StrandsAgents/strands-decider-E2B-gemma4-v2-2611` (10.3 GB). Pre-download it on a USB stick if you want it in the room. Set `DECIDER_MODEL` to a local folder to use a copy.

## What the measurements show

Record: [`docs/validation-results/module07_routing_gpt-4o-mini_eval_20261214T004022Z.json`](../../docs/validation-results/module07_routing_gpt-4o-mini_eval_20261214T004022Z.json) (`run_heldout.py`). `gpt-4o-mini` via openai, temperature 0.0, strands-agents 1.69.0, 2026-12-14T00:40:22Z. **The labels were written by the tutorial's author-assistant and are pending review by the repository owner; every number below is provisional until she reviews them.** The held-out set (48 requests, 24 small and 24 large, rubric above) was written before any router ran on it, and no rule, prompt or threshold changed after the results.

### Routing decisions on the held-out set (48 requests, one pass, the numbers to quote)

| Router | Correct (k/48, 95% Wilson) | Under-routed (large sent to small, of 24) | Over-routed (small sent to large, of 24) | Uncertain (escalated to large) | Routing tokens |
|---|---|---|---|---|---|
| rule router (tuned on the 24 tuned labels) | 35/48 (59% to 83%) | 13/24 (35% to 72%) | 0/24 (0% to 14%) | 0/48 | 0 (rule, no call) |
| LLM router, `gpt-4o-mini`, uncertainty on | 26/48 (40% to 67%) | 0/24 (0% to 14%) | 22/24 (74% to 98%) | 15/48 | not reported |
| always large | 24/48 (36% to 64%) | 0/24 (0% to 14%) | 24/24 (86% to 100%) | 0/48 | 0 (rule, no call) |
| length rule (more than 15 words is large) | 43/48 (78% to 95%) | 0/24 (0% to 14%) | 5/24 (9% to 40%) | 0/48 | 0 (rule, no call) |

Paired accuracy comparisons on the same 48 requests (`token_lab.stats.paired`; difference in accuracy, b minus a, bootstrap 95% interval):

| a -> b | Paired table | Mean diff (95% CI) | Verdict |
|---|---|---|---|
| always_large->rule | both=11 / only_always_large=13 / only_rule=24 / neither=0 | +0.229 (+0.000 to +0.458) | no detectable change in correctness |
| always_large->llm | both=24 / only_always_large=0 / only_llm=2 / neither=22 | +0.042 (+0.000 to +0.104) | no detectable change in correctness |
| length_rule->rule | both=30 / only_length_rule=13 / only_rule=5 / neither=0 | -0.167 (-0.333 to +0.000) | no detectable change in correctness |
| length_rule->llm | both=26 / only_length_rule=17 / only_llm=0 / neither=5 | -0.354 (-0.500 to -0.229) | less correct (interval below 0) |
| rule->llm | both=13 / only_rule=22 / only_llm=13 / neither=0 | -0.188 (-0.417 to +0.042) | no detectable change in correctness |

The 24 tuned labels are reported separately and are **not** a result: the rule router and the LLM question were written while reading them. On them the rule router scores 24/24, the LLM router 13/24, always large 11/24 and the length rule 24/24. The length rule's 15-word threshold was fixed before it was run, but after I had written the held-out requests, so its held-out score is not a blind result either.

### Real branch: small to `gpt-4o-mini`, large to `gpt-4o` (36 checkable held-out requests, answers graded in code)

Each of the 36 requests ran once on each model with the module 05 lean flight tool. A policy picks the tier per request, so its correctness and its MEASURED answer tokens are those of the tier it picked. Tokens of two models are not prices. The LLM router's own call tokens are **not reported** (the decision call returns no usage on this path), so the routed rows count answer tokens only.

| Policy | Correct (k/36, 95% Wilson) | Answer tokens per request: median (IQR) | Sent to large |
|---|---|---|--:|
| always `gpt-4o-mini` | 32/36 (75% to 96%) | 636 (565 to 941) | 0 |
| always `gpt-4o` | 34/36 (82% to 98%) | 608 (558 to 921) | 36 |
| oracle (the labels) | 34/36 (82% to 98%) | 618 (565 to 921) | 18 |
| routed by the rule router | 32/36 (75% to 96%) | 627 (565 to 941) | 8 |
| routed by the LLM router | 34/36 (82% to 98%) | 618 (558 to 921) | 35 |
| routed by the length rule | 34/36 (82% to 98%) | 618 (565 to 921) | 23 |

| a -> b | Paired table | Mean diff in correct (95% CI) | Median token ratio (95% CI) | Verdict |
|---|---|---|---|---|
| always_small->always_large | both=32 / only_always_small=0 / only_always_large=2 / neither=2 | +0.056 (+0.000 to +0.139) | 0.995 (0.985 to 0.998) | no detectable change in correctness; fewer tokens |
| always_large->routed_rule | both=32 / only_always_large=2 / only_routed_rule=0 / neither=2 | -0.056 (-0.139 to +0.000) | 1.001 (1.000 to 1.005) | no detectable change in correctness; no detectable change in tokens |
| always_large->routed_llm | both=34 / only_always_large=0 / only_routed_llm=0 / neither=2 | +0.000 (+0.000 to +0.000) | 1.000 (1.000 to 1.000) | no detectable change in correctness; no detectable change in tokens |
| always_small->routed_rule | both=32 / only_always_small=0 / only_routed_rule=0 / neither=4 | +0.000 (+0.000 to +0.000) | 1.000 (1.000 to 1.000) | no detectable change in correctness; no detectable change in tokens |
| always_small->routed_llm | both=32 / only_always_small=0 / only_routed_llm=2 / neither=2 | +0.056 (+0.000 to +0.139) | 0.995 (0.988 to 0.999) | no detectable change in correctness; fewer tokens |
| always_large->routed_length_rule | both=34 / only_always_large=0 / only_routed_length_rule=0 / neither=2 | +0.000 (+0.000 to +0.000) | 1.000 (1.000 to 1.000) | no detectable change in correctness; no detectable change in tokens |

Reading it:

- **A rule written on 24 labels does not carry over.** The rule router scored 24/24 on the tuned labels and 35/48 on the held-out set (59% to 83%). On held-out it sends 13 of the 24 large requests to the small model (under-routing, 35% to 72%) and none of the small ones to large. Against "always large" the difference is +0.229 but its interval starts at 0.000, so the stats read "no detectable change in correctness".
- **The LLM router escalates almost everything.** With `uncertainty` on, `gpt-4o-mini` answered "uncertain" for 15 of 48 requests and sent 22 of the 24 small requests to large (over-routing 74% to 98%). It never under-routed (0 of 24, 0% to 14%). Its accuracy (26/48) is not detectably different from "always large" (+0.042, interval 0.000 to +0.104) and is lower than the length rule's (-0.354, -0.500 to -0.229). Its routing tokens are not reported by this backend path, so there is no token claim for the router.
- **The simplest baseline was the most accurate.** "More than 15 words means large" scored 43/48 (78% to 95%) with no under-routing. Treat that as a warning about this set rather than a recommendation: I wrote the large requests with more words than the small ones, and 29 of the 48 requests are longer than 15 words. A set written by someone else, or taken from real traffic, may not have that correlation.
- **Routing saved nothing measurable on the real branch.** Correctness over the 36 checkable requests was 32/36 for always-small (75% to 96%) and 34/36 for always-large and for the LLM-routed and length-routed policies (82% to 98%); the rule-routed policy got 32/36. No paired difference in correctness has an interval above 0 (the largest is +0.056, interval 0.000 to +0.139). Answer tokens are nearly identical across policies (medians 608 to 636), because the two models spend about the same tokens on these requests; the one comparison flagged "fewer tokens" (always-small to always-large, ratio 0.995) is a 0.5% difference. A saving, if any, would be in price per token, which this record does not measure.
- **What the misses were.** Both models missed H06 and H20 (H06's wording does not ask for an offer id, and the grader requires one: a flaw in my request that I found after the run and left unchanged; in H20 both models omitted the offer ids the request asked for). `gpt-4o-mini` alone also missed H22 (a wrong offer on one leg) and H26 (not the fewest-stops offer). `gpt-4o` is therefore ahead by two requests, which the interval cannot tell apart from chance.
- **Scope.** Labels written by the assistant and not reviewed; the checkable requests are all flight searches from one tool; one pass at temperature 0; one model pair. This does not show that routing never helps. It shows that on this set, with these routers, it did not.

Exploratory (not quoted): the earlier records (24 tuned labels, LLM router 39/72 over 3 passes; a six-request real branch where the router sent all six to large) described below.

## Rerun the evaluation

```bash
python run_heldout.py --save ../../docs/validation-results     # held-out routing and the real branch
python run_heldout.py --skip-branch                            # routing decisions only
```

Token budget: the real branch used about 54,000 provider-reported answer tokens (72 agent runs). The 120 routing calls of the LLM router (48 held-out, 24 tuned, in one pass) report no usage on this backend, so their cost is not measured.

## Earlier measurements (exploratory: tuned labels, local models, 2026-12-12)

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
