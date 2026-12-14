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

`heldout.py` holds 48 requests that were **not** used to write the rule router, its keyword list, the LLM prompt or any threshold. The 24 requests in `scenarios.py` are the *tuned* set: they are reported separately and never quoted as a result. **The held-out labels were written by the tutorial's author-assistant and have not been reviewed by the repository owner yet (pending owner review).** Treat every held-out number as provisional until she has reviewed the labels. **"Agreement" below always means agreement with these labels, not proof that a request needed a large model.** The capability view further down measures that directly.

Rubric, applied to the *reference solution* of a request, not to its wording:

- **small**: the answer is one fact read from one lookup or one tool call, and every argument of the call is already in the request. Sorting or taking the minimum done by the tool counts as part of the one call.
- **large**: the reference solution needs two or more dependent calls or lookups, or a comparison, ranking or aggregation across results, or an open-ended analysis, design or writing task.
- A request is not large because it is long, or small because it is short. A short "why" question that needs investigation is large.
- Borderline cases are decided by counting calls in the reference solution: one call is small, two or more is large.

Composition: 36 requests are *checkable* (flight data of module 05, graded in code): 18 small (cheapest offer id and price, airline of the cheapest offer, departure time of the cheapest offer) and 18 large (two-leg total, fewest stops among the three cheapest, overall cheapest across three routes, price difference between two routes). 12 requests are in other domains (6 small, 6 large) and are used for routing accuracy only. The grader requires numbers to the cent; for "fewest stops" and "overall cheapest" it only requires the right offer id to be present (lenient on extra text).

Baselines: `always_large` (everything to the large model; it agrees with 24 of 48 labels **by construction**, because the set is balanced 24/24) and `length_rule` (more than 15 words means large). **The 15-word threshold is not blind:** it was fixed before the run but after I had written the 48 requests, and 29 of the 48 requests are longer than 15 words (all 24 large-labeled ones and 5 of the 24 small-labeled ones). A set written by someone else may not have that correlation.

**Grader changes after the first run (found in an audit; both made after seeing results).** (1) H32 ("find the lowest fare in each route and report the offer_id of the best one") passed the first grader when the answer listed the cheapest offer of every route without choosing one. The grader now requires the answer to commit: the candidate offer ids named in its final paragraph must be exactly the right one (same rule for the "fewest stops" requests). That changed one outcome, H32 for the small model, from correct to wrong. (2) H06 asked for "which offer is the cheapest, with its price" and the grader required an offer id. The request now says "with its offer_id and price". Because this changes a held-out item after the results, the tables report three scenarios: `as_run` (original text and first grader), `h06_excluded` (35 requests) and `h06_fixed` (primary, H06 re-run on both models).

**Known defect, not fixed: H20.** H20 ("Cheapest offer for each leg, plus what the pair costs together.") has the same problem H06 had: the request does not ask for offer ids, but the grader requires them (H19, H21, H22 and H23 ask for them explicitly). In the record (`rows`, id H20) both models gave the correct prices (160.15 and 255.98) and the correct total 416.13 and are graded wrong only for the missing ids. Counting H20 as correct would give always large 36/36 (reported: 35/36) and always small 33/36 (reported: 32/36); the small-wrong/large-right cases stay 3 against 0, and no verdict in this README changes (all pairwise verdicts recomputed with `token_lab.stats`). The tables below keep the record as graded.

Run: `python run_heldout.py --save ../../docs/validation-results` (72 agent runs and 72 routing calls), then `python reanalyze_heldout.py --source <that record>` for the fixed grader, the H06 re-run and every pairwise comparison.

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

Record: [`docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json`](../../docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) (`run_heldout.py` + `reanalyze_heldout.py`). It supersedes `module07_routing_gpt-4o-mini_eval_20261214T004022Z.json`, which stays in the repository for its raw rows and is marked `superseded_by`. `gpt-4o-mini` (small) and `gpt-4o` (large) via openai, temperature 0.0, strands-agents 1.69.0, 2026-12-14. **The labels were written by the tutorial's author-assistant and are pending review by the repository owner.** The unit of independence is the request (each request is its own cluster in the bootstrap); n is 48 requests for routing and 36 for the real branch, one pass each at temperature 0. All numbers are provisional until the labels are reviewed. Claims are scoped to what was measured: flight-search requests from one tool, one model pair, one pass.

### 1. Routing decisions: agreement with the labels (48 requests)

| Router | Agreement with labels (k/48, 95% Wilson) | Large-labeled sent to small (of 24) | Small-labeled sent to large (of 24) | Uncertain (escalated) |
|---|---|---|---|---|
| rule (tuned on the 24 tuned labels) | 35/48 (59% to 83%) | 13/24 (35% to 72%) | 0/24 (0% to 14%) | 0/48 |
| LLM router, `gpt-4o-mini`, uncertainty on | 26/48 (40% to 67%) | 0/24 (0% to 14%) | 22/24 (74% to 98%) | 15/48 |
| always large | 24/48 (36% to 64%) | 0/24 (0% to 14%) | 24/24 (86% to 100%) | 0/48 |
| length rule (more than 15 words, not blind) | 43/48 (78% to 95%) | 0/24 (0% to 14%) | 5/24 (9% to 40%) | 0/48 |

Routing tokens of the LLM router are not reported by this backend path, so there is no token claim for routing calls. "Always large" scores 24/48 by construction.

All six pairwise comparisons on agreement with the labels (b minus a; exact McNemar p; cluster bootstrap 95% interval):

| a -> b | Paired table | McNemar p | Mean diff (95% CI) | Verdict |
|---|---|---|---|---|
| rule -> llm | both=13 / only rule=22 / only llm=13 / neither=0 | 0.175 | -0.188 (-0.417 to +0.042) | no detectable change in correctness |
| rule -> always_large | both=11 / only rule=24 / only always_large=13 / neither=0 | 0.099 | -0.229 (-0.458 to +0.000) | no detectable change in correctness |
| rule -> length_rule | both=30 / only rule=5 / only length_rule=13 / neither=0 | 0.096 | +0.167 (+0.000 to +0.333) | no detectable change in correctness |
| llm -> always_large | both=24 / only llm=2 / only always_large=0 / neither=22 | 0.500 | -0.042 (-0.104 to +0.000) | no detectable change in correctness |
| llm -> length_rule | both=26 / only llm=0 / only length_rule=17 / neither=5 | <0.001 | +0.354 (+0.229 to +0.500) | more agreement with the labels |
| always_large -> length_rule | both=24 / only always_large=0 / only length_rule=19 / neither=5 | <0.001 | +0.396 (+0.271 to +0.542) | more agreement with the labels |

Reading it:

- **Two comparisons are supported, and both are about the length rule.** The length rule agrees with the labels more often than the LLM router (+0.354) and than "always large" (+0.396). The second one is the comparison the first version of this README said was "not in the record"; it is in the record and it is large. Neither shows the length rule picks the right model, only that it matches labels I wrote with longer text for the large requests (see the non-blind threshold above).
- **The rule router (tuned on 24 labels) is not detectably different from the others.** It scored 24/24 on the tuned labels (a fit, not a result) and 35/48 on held-out. It sends 13 of the 24 large-labeled requests to the small model (35% to 72%). Against "always large" the interval starts at 0.000 and p is 0.099.
- **The LLM router escalates almost everything.** It answered "uncertain" for 15 of 48 requests and sent 22 of 24 small-labeled requests to large. It is not detectably different from "always large" (p 0.500).

### 2. Real branch: small to `gpt-4o-mini`, large to `gpt-4o` (36 checkable requests, answers graded in code)

Each request ran once on each model with the module 05 lean flight tool. A policy picks the tier per request, so its correctness and tokens are those of the tier it picked. Tokens of two models are not prices. Primary scenario `h06_fixed` (H06 re-run with the corrected request):

| Policy | Correct (k/36, 95% Wilson) | Answer tokens per request: median (IQR) | Sum of tokens | Sent to large |
|---|---|---|--:|--:|
| always `gpt-4o-mini` | 32/36 (75% to 96%) | 636 (565 to 941) | 27,377 | 0 |
| always `gpt-4o` | 35/36 (86% to 100%) | 617 (558 to 921) | 26,929 | 36 |
| oracle on the labels | 35/36 (86% to 100%) | 618 (565 to 921) | 27,002 | 18 |
| oracle on capability (small if the small model was right) | 35/36 (86% to 100%) | 618 (565 to 941) | 27,283 | 4 |
| routed by the rule router | 32/36 (75% to 96%) | 628 (565 to 941) | 27,267 | 8 |
| routed by the LLM router | 35/36 (86% to 100%) | 618 (558 to 921) | 26,956 | 35 |
| routed by the length rule | 35/36 (86% to 100%) | 618 (565 to 921) | 26,990 | 23 |

The same table in the other two scenarios, correct k/n: `as_run` (original H06 text, first grader): always-small 32/36, always-large 34/36, rule 32/36, LLM 34/36, length 34/36. `h06_excluded` (35 requests): always-small 31/35, always-large 34/35, rule 31/35, LLM 34/35, length 34/35. The conclusions below hold in all three; the fixed grader moved H32 from correct to wrong for the small model, and the H06 fix made H06 correct for both models.

All pairwise comparisons in the primary scenario (b minus a; sum ratio = sum(b) / sum(a) over the shared requests, cluster bootstrap 95% interval):

| a -> b | Paired table | McNemar p | Mean diff in correct (95% CI) | Token sum ratio (95% CI) | Verdict |
|---|---|---|---|---|---|
| always_small -> always_large | both=32 / only small=0 / only large=3 / neither=1 | 0.250 | +0.083 (+0.000 to +0.194) | 0.984 (0.972 to 0.995) | no detectable change in correctness; fewer tokens |
| always_small -> oracle_label | both=32 / only small=0 / only oracle=3 / neither=1 | 0.250 | +0.083 (+0.000 to +0.194) | 0.986 (0.975 to 0.997) | no detectable change in correctness; fewer tokens |
| always_small -> oracle_capability | both=32 / only small=0 / only oracle=3 / neither=1 | 0.250 | +0.083 (+0.000 to +0.194) | 0.997 (0.992 to 1.000) | no detectable change in correctness; fewer tokens |
| always_small -> routed_rule | both=32 / only small=0 / only routed=0 / neither=4 | 1.000 | +0.000 (+0.000 to +0.000) | 0.996 (0.987 to 1.004) | no detectable change in correctness; no detectable change in tokens |
| always_small -> routed_llm | both=32 / only small=0 / only routed=3 / neither=1 | 0.250 | +0.083 (+0.000 to +0.194) | 0.985 (0.973 to 0.996) | no detectable change in correctness; fewer tokens |
| always_small -> routed_length_rule | both=32 / only small=0 / only routed=3 / neither=1 | 0.250 | +0.083 (+0.000 to +0.194) | 0.986 (0.974 to 0.996) | no detectable change in correctness; fewer tokens |
| always_large -> oracle_label | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 1.003 (1.000 to 1.006) | no detectable change in correctness; more tokens |
| always_large -> oracle_capability | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 1.013 (1.003 to 1.025) | no detectable change in correctness; more tokens |
| always_large -> routed_rule | both=32 / only large=3 / only routed=0 / neither=1 | 0.250 | -0.083 (-0.194 to +0.000) | 1.013 (1.005 to 1.022) | no detectable change in correctness; more tokens |
| always_large -> routed_llm | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 1.001 (1.000 to 1.003) | no detectable change in correctness; no detectable change in tokens |
| always_large -> routed_length_rule | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 1.002 (1.000 to 1.006) | no detectable change in correctness; no detectable change in tokens |
| oracle_label -> oracle_capability | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 1.010 (1.000 to 1.023) | no detectable change in correctness; more tokens |
| oracle_label -> routed_rule | both=32 / only oracle=3 / only routed=0 / neither=1 | 0.250 | -0.083 (-0.194 to +0.000) | 1.010 (1.003 to 1.019) | no detectable change in correctness; more tokens |
| oracle_label -> routed_llm | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 0.998 (0.996 to 1.000) | no detectable change in correctness; no detectable change in tokens |
| oracle_label -> routed_length_rule | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 1.000 (0.999 to 1.000) | no detectable change in correctness; fewer tokens (0.0% to 0.1%) |
| oracle_capability -> routed_rule | both=32 / only oracle=3 / only routed=0 / neither=1 | 0.250 | -0.083 (-0.194 to +0.000) | 0.999 (0.990 to 1.008) | no detectable change in correctness; no detectable change in tokens |
| oracle_capability -> routed_llm | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 0.988 (0.976 to 0.998) | no detectable change in correctness; fewer tokens |
| oracle_capability -> routed_length_rule | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 0.989 (0.977 to 0.999) | no detectable change in correctness; fewer tokens |
| routed_rule -> routed_llm | both=32 / only rule=0 / only llm=3 / neither=1 | 0.250 | +0.083 (+0.000 to +0.194) | 0.989 (0.979 to 0.996) | no detectable change in correctness; fewer tokens |
| routed_rule -> routed_length_rule | both=32 / only rule=0 / only length=3 / neither=1 | 0.250 | +0.083 (+0.000 to +0.194) | 0.990 (0.981 to 0.997) | no detectable change in correctness; fewer tokens |
| routed_llm -> routed_length_rule | both=35 / 0 / 0 / neither=1 | 1.000 | +0.000 (+0.000 to +0.000) | 1.001 (0.999 to 1.004) | no detectable change in correctness; no detectable change in tokens |

("0 / 0" in the paired table means no request where only one policy was right.)

### 3. Capability view: did the small model fail where the large one succeeded?

A label is an opinion; the behaviour of the two models is the routing ground truth. On the 36 checkable requests (`h06_fixed`, one pass per tier):

| | large model right | large model wrong |
|---|--:|--:|
| **small model right** | 32 | 0 |
| **small model wrong** | 3 (H22, H26, H32) | 1 (H20, graded wrong for missing offer ids the request never asked for; see the known defect above) |

- **`gpt-4o-mini` solved most of the requests I labeled "large".** It was right on 14/18 of them (55% to 91%) and on 18/18 of the small-labeled ones (82% to 100%); `gpt-4o` was right on 17/18 (74% to 99%) and 18/18. The three requests where the small model failed and the large one succeeded are all large-labeled (H22 a wrong offer on one leg, H26 not the fewest-stops offer, H32 no overall cheapest chosen). In McNemar terms this is 3 against 0, p = 0.250: no detectable difference in correctness between the two models on this set.
- **Do the routers send those three to the large model?** `always large`, the LLM router and the length rule did, 3 of 3 (44% to 100%); the rule router did 0 of 3 (0% to 56%). Looked at the other way, among the 32 requests the small model got right, the rule router sent 7 to large (11% to 39%), the length rule 19 (42% to 74%), the LLM router 31 (84% to 99%) and "always large" all 32.
- **What this means.** With n = 3 requests that needed the large model, no router comparison on protecting them is detectable. The data do not show that the large model is needed for the labeled-large requests; they show a small number of misses that a larger sample would have to confirm.
- **Real branch cost.** The large model used fewer total tokens than the small one on the same requests (ratio 0.984, 0.972 to 0.995). These are tokens of two different models, not prices: a large-model token costs more. Routed policies differ from "always large" by 0% to 1.3% of tokens (the rule router: 1.013, 1.005 to 1.022, more tokens). So the token saving from routing is not detectable here and the cost of routing is not either; a saving, if any, would be in price per token, which this record does not measure.

Scope: labels written by the assistant and not reviewed; the checkable requests are all flight searches from one tool; one pass at temperature 0; one model pair; request-level clusters but n = 36 to 48. This does not show that routing never helps. It shows that on this set, with these routers, it was not detectably useful.

Exploratory only (not quoted as rates): an earlier six-request real branch (the LLM router sent all six requests to large) and the 24 tuned labels. The 2026-12-12 local-model records (decider E2B, `qwen2.5:3b`) used tuned labels and N = 3 repeats of one set; they are exploratory mechanism demos and their rates are not repeated here. See [docs/validation-plan.md](../../docs/validation-plan.md).

## Rerun the evaluation

```bash
python run_heldout.py --save ../../docs/validation-results                # held-out routing and the real branch
python run_heldout.py --skip-branch                                       # routing decisions only
python reanalyze_heldout.py --source ../../docs/validation-results/<record from run_heldout.py>   # fixed grader, H06 re-run, all pairs
```

Token budget: the first held-out run used about 54,000 provider-reported answer tokens (72 agent runs); the re-analysis adds 2 agent runs (about 1,200 tokens) and one routing call. The 72 routing calls of the LLM router (48 held-out, 24 tuned) report no usage on this backend, so their cost is not measured. A rerun of `run_heldout.py` costs about 60,000 tokens and `reanalyze_heldout.py` about 2,000.

## Questions to answer

1. Which error costs more in your application: under-routing (quality) or over-routing (tokens)?
2. Your router answered in under a second. How many large-model tokens did each correct `small` decision save? Measure it with module 05 on one `small` request.
3. Why is a confidence number more useful to a harness than an explanation?

## Exercise

Add a confidence gate: below a threshold, escalate to `large`. With the LLM router the gate is the `uncertain` answer (no number); with the decider it is a numeric threshold. Run `python ../../solutions/07_confidence_gate.py <your record.json>` afterwards to compare. (The earlier decider record, 24 tuned labels, is an exploratory mechanism demo; do not quote its rates.)

## Stretch exercises

- Replace the routing call with `strands.models.routing.ModelRouter` and `ClassifierStrategy` (API marked provisional in strands-agents 1.69.0).
- Use the decider as a `before_tool_call` intervention that returns `Guide` when a tool argument is not grounded in the user's message (the pattern of the `examples/strands` folder in the [strands-decider repository](https://github.com/strands-labs/strands-decider)).

## Sources

Model card: [StrandsAgents/strands-decider-E2B-gemma4-v2-2611](https://huggingface.co/StrandsAgents/strands-decider-E2B-gemma4-v2-2611) (Apache-2.0). SDK: [Decision models in the Strands SDK](https://strandsagents.com/docs/user-guide/sdk/decision-models/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). Scenarios come from modules 01 to 05.
