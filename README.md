# Token Economics for Python Agents: 3-Hour Hands-On Tutorial

**Build better AI agents in Python: the harness makes answers more deterministic, and saves tokens when it applies.**

The harness is the code around the model: pointers, tool filters, hooks, guards, validators and typed decisions. This tutorial teaches nine small harness techniques, and for each one it measures what changed: correctness first, tokens second. Every claim in this repository comes from a saved evaluation record that meets [docs/evaluation-standard.md](docs/evaluation-standard.md). Where the harness cost tokens (modules 01 `ContextOffloader`, 03 window 6, 04 and 08), lost correctness (module 02 top-k filters, module 04 `wait_seconds=0`) or showed no benefit (module 03 window 3, module 07 routing), the README says so.

**How we measure:** [docs/evaluation-standard.md](docs/evaluation-standard.md) (10 seeds, 30 trials per variant, paired design, Wilson intervals, held-out data). Results: [What do the measurements show?](#what-do-the-measurements-show).

Every module runs offline first, then live. The live parts are tested on OpenAI `gpt-4o-mini` in this phase. Open models on a laptop (Ollama) are the next phase: the code path exists, laptop testing is pending. No AWS service is required.

> Code in this repository is provided "as is" and is not officially supported by Amazon. This sample works with [Strands Agents](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) and, optionally, [Amazon Bedrock](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). The patterns apply to LangGraph, PydanticAI, AutoGen and other agent frameworks.

[![Python](https://img.shields.io/badge/Python-3.10+-green.svg)](https://python.org) [![License: MIT-0](https://img.shields.io/badge/License-MIT--0-blue.svg)](LICENSE) [![Model](https://img.shields.io/badge/Model-OpenAI%20default%20%7C%20Ollama%20next-412991.svg)](docs/open-models.md)

## Who is this for?

**Audience level: Some experience** (PyCon's wording: some background knowledge is required). You should already:

- write Python functions and classes, and create and use a virtual environment;
- have called an LLM API with tool calling at least once;
- know what a token is (the tutorial does not teach it; module 00 is a quick measurement refresher).

The tutorial does not require async knowledge, except to read one short MCP server in module 04. Each module README has a stretch exercise for people who finish early.

---

## How is the 3 hours organized?

Four blocks of teaching, 180 minutes in total. The coffee break is outside the 3 hours (PyCon: "3 full hours plus a break"). Details, buffers and live-run plan: [docs/instructor-guide.md](docs/instructor-guide.md).

| Block | Minutes | Modules | What you do |
|:-:|--:|---|---|
| **A. What a harness is and how to measure it** | 30 | 00, 05, and the idea of 06 | Count tokens, run one task with three tool outputs, label MEASURED against ESTIMATE |
| **B. Show the model less** | 60 | 01, 02 | Keep big data out of the context, send only the tools a request needs |
| **C. Decide and check in code** | 60 | 03, 08, 07, and 04 as a short demo | Guard calls, validate arguments and verify results, branch on a typed decision, hand back slow jobs |
| **D. Prove it and apply it** | 30 | 06, then your own agent | Repeat a comparison on a second model with sampling on, then apply one technique to your agent |

Module order to follow: **00, 05, 01, 02, 03, 08, 07, 04, 06**. The folder numbers do not change; the blocks define the order. Module 08 is new and keeps its number.

## Modules

| # | Module | Problem it solves | Block | Min in block | Offline part | Live part |
|:-:|--------|-------------------|:-:|--:|:------------:|:---------:|
| 00 | [Setup and token basics](modules/00-setup-and-token-basics/) | You cannot cut what you do not measure | A | 10 | yes | 1 call |
| 05 | [Cost report](modules/05-observability-and-cost/) | Prove a saving with measured tokens and a correctness check | A | 15 | no | yes |
| 06 | [Second model and spread](modules/06-open-model-lab/) | A claim is only real if the gap beats run-to-run spread on a second model | A (idea 5), D (run 15) | 20 | no | yes |
| 01 | [Context overflow](modules/01-context-overflow/) | A tool result of hundreds of KB is billed on every later call, and the model may miscount it | B | 30 | yes | yes |
| 02 | [Tool selection](modules/02-tool-selection/) | 33 tool definitions are sent with every request | B | 30 | yes | yes |
| 03 | [Reasoning loops](modules/03-reasoning-loops/) | Retries re-send the whole conversation | C | 15 | yes | yes |
| 08 | [Validate and verify](modules/08-validate-and-verify/) | A tool accepts bad arguments, or says "confirmed" when nothing was saved | C | 20 | yes | yes |
| 07 | [Decision routing](modules/07-decision-routing/) | Every request goes to the large model, even one-lookup requests | C | 15 | yes | yes |
| 04 | [MCP async handles](modules/04-mcp-async/) | A slow MCP tool blocks the agent and the outcome is left to a hung call | C | 10 | yes (needs `requirements.txt`) | yes |

Module READMEs state their full length (15 to 25 minutes each). The "Min in block" column is what the module gets inside the 180 minutes: the instructor guide says what to cut. Strands features for the harness are listed in [docs/strands-harness-features.md](docs/strands-harness-features.md).

## How do I get started?

You need Python 3.10 or newer.

```bash
git clone https://github.com/elizabethfuentes12/token-optimization-sample.git
cd token-optimization-sample
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .                                       # the token_lab helpers, standard library only
python scripts/check_setup.py                          # offline checks
```

Standard library only (no `requirements.txt` needed): `check_setup.py`, the `token_lab` helpers, `modules/01-context-overflow/offline_demo.py`, `modules/03-reasoning-loops/offline_demo.py` and the module 07 rule router (`python run_routing.py`). Everything else needs the next step. In particular, **module 04's offline demo needs `requirements.txt`** (its local MCP server imports `mcp`), and the notebooks need `jupyter`.

For the notebooks and live agent demos:

```bash
pip install -r requirements.txt                        # strands-agents (pinned), mcp<2, openai, tiktoken, jupyter
cp .env.example .env                                   # .env is git-ignored; never commit it
```

Then put your OpenAI key in `.env` as `OPENAI_API_KEY=...` (or run `export OPENAI_API_KEY=...` in your shell; a real environment variable wins over `.env`). Do not paste the key into notebooks, slides or chat.

```bash
python scripts/check_setup.py                          # says clearly if the key is missing; never prints it
python scripts/check_setup.py --live                   # one tiny model call (costs a fraction of a cent)
```

To run the tests or regenerate the charts, install `requirements-dev.txt` (adds `pytest` and `matplotlib`). No key? Every module still has an offline part. Whether attendees can get credits is covered in [docs/credits.md](docs/credits.md). Verified status and every record: [docs/validation-plan.md](docs/validation-plan.md).

## What do the measurements show?

**How we measure:** every number below follows [docs/evaluation-standard.md](docs/evaluation-standard.md): at least 10 seeds and 30 trials per variant, the same trials for every variant (paired), the correct answer computed in Python, held-out data for anything tuned, success as k/n with a 95% Wilson interval, MEASURED tokens as a median, and a paired verdict. "More correct" needs the success-difference interval above 0, "fewer tokens" needs the token-ratio interval below 1; otherwise the text says "no detectable change". A run that does not meet the standard is labelled exploratory and is not quoted as a result.

All records are from 2026-12-14 on OpenAI `gpt-4o-mini` (module 06 also on `gpt-4o`, and module 07's large model is `gpt-4o`), strands-agents 1.69.0, temperature 0 unless a row says otherwise. Tokens are reported by the provider (MEASURED). The table lists each harness change against its baseline in the same module. Percent intervals are rounded to whole numbers; token medians are rounded to whole tokens. The earlier 2026-12-13 records (N=3 or N=5, identical inputs) are exploratory and superseded: they are kept in `docs/validation-results/` and are not used here.

| Module | Harness change | Correctness: baseline -> harness, k/n (95% Wilson) | Tokens: median baseline -> harness; paired median ratio (95% CI) | Verdict | Record (`docs/validation-results/`) |
|:-:|---|---|---|---|---|
| 01 | manual pointer (`agent.state`) | 1/30 (1% to 17%) -> 30/30 (89% to 100%) | 24,146 -> 962; ratio 0.040 (0.020 to 0.058) | more correct (interval above 0); fewer tokens | `module01_..._eval_20261214T003508Z` |
| 01 | selective tool (Python counts) | 1/30 (1% to 17%) -> 30/30 (89% to 100%) | 24,146 -> 436; ratio 0.018 (0.009 to 0.027) | more correct (interval above 0); fewer tokens | `module01_..._eval_20261214T003508Z` |
| 01 | native `ContextOffloader` | 1/30 (1% to 17%) -> 0/30 (0% to 11%) | 24,146 -> 29,345; ratio 1.13 (1.09 to 1.26) | no detectable change in correctness; more tokens | `module01_..._eval_20261214T003508Z` |
| 02 (held-out, 41 questions) | `SemanticToolHook` top-3 | 38/41 (81% to 97%) -> 18/41 (30% to 59%) | 2,468 -> 393; ratio 0.161 (0.145 to 0.166) | less correct (interval below 0); fewer tokens | `module02_..._eval_20261214T003740Z` |
| 02 (held-out, 41 questions) | `SemanticToolHook` top-5 | 38/41 (81% to 97%) -> 21/41 (36% to 66%) | 2,468 -> 545; ratio 0.222 (0.207 to 0.231) | less correct (interval below 0); fewer tokens | `module02_..._eval_20261214T003740Z` |
| 02 (held-out, 41 questions) | top-3 with fallback to all tools | 38/41 (81% to 97%) -> 35/41 (72% to 93%) | 2,468 -> 2,438; ratio 0.995 (0.253 to 1.00) | no detectable change in correctness; no detectable change in tokens | `module02_..._eval_20261214T003740Z` |
| 02 (held-out, 41 questions) | typed decision, 1 tool (`LLMDecisionToolHook`) | 38/41 (81% to 97%) -> 41/41 (91% to 100%) | 2,468 -> 267 (agent call only); ratio not reported | no detectable change in correctness; token verdict not made (the decision call reports no usage) | `module02_..._eval_20261214T003740Z` |
| 03 | `DebounceHook` window 3; trials with a loop 30/30 -> 30/30 | 9/30 (17% to 48%) -> 8/30 (14% to 44%) | 2,865 -> 2,866; ratio 1.000 (0.998 to 1.00) | no detectable change in correctness; no detectable change in tokens | `module03_..._eval_20261214T003630Z` |
| 03 | `DebounceHook` window 6; trials with a loop 30/30 -> 22/27 | 9/30 (17% to 48%) -> 15/30 (33% to 67%) | 2,865 -> 3,418; ratio 1.17 (1.02 to 1.40) | no detectable change in correctness; more tokens | `module03_..._eval_20261214T003630Z` |
| 03 | `LimitToolCounts` (2 per tool); trials with a loop 30/30 -> 0/30 | 9/30 (17% to 48%) -> 16/30 (36% to 70%) | 2,865 -> 1,931; ratio 0.672 (0.494 to 0.905) | no detectable change in correctness; fewer tokens | `module03_..._eval_20261214T003630Z` |
| 03 | clear SUCCESS state in the tool result; trials with a loop 30/30 -> 29/30 | 9/30 (17% to 48%) -> 8/30 (14% to 44%) | 2,865 -> 2,850; ratio 0.785 (0.724 to 1.05) | no detectable change in correctness; no detectable change in tokens | `module03_..._eval_20261214T003630Z` |
| 04 (all scenarios, 60 trials) | async handle, `wait_seconds=0` vs blocking tool | 60/60 (94% to 100%) -> 41/60 (56% to 79%) | 871 -> 10,282; ratio 11.7 (11.4 to 13.0) | less correct (interval below 0); more tokens | `module04_..._eval_20261214T004725Z` |
| 04 (all scenarios, 60 trials) | async handle, `wait_seconds=10` vs blocking tool | 60/60 (94% to 100%) -> 60/60 (94% to 100%) | 871 -> 1,558; ratio 1.78 (1.77 to 1.80) | no detectable change in correctness; more tokens | `module04_..._eval_20261214T004725Z` |
| 05 | lean tool output | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 4,862 -> 583; ratio 0.120 (0.107 to 0.147) | more correct (interval above 0); fewer tokens | `module05_..._eval_20261214T003809Z` |
| 05 | `cheapest` tool (Python picks) | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 4,862 -> 463; ratio 0.095 (0.085 to 0.117) | more correct (interval above 0); fewer tokens | `module05_..._eval_20261214T003809Z` |
| 06 | lean tool output, `gpt-4o` | 35/36 (86% to 100%) -> 36/36 (90% to 100%) | 4,859 -> 585; ratio 0.121 (0.107 to 0.147) | no detectable change in correctness; fewer tokens | `module06_second-model_gpt-4o_eval_20261214T004212Z` |
| 06 | `cheapest` tool, `gpt-4o` | 35/36 (86% to 100%) -> 36/36 (90% to 100%) | 4,859 -> 464; ratio 0.096 (0.086 to 0.117) | no detectable change in correctness; fewer tokens | `module06_second-model_gpt-4o_eval_20261214T004212Z` |
| 06 | lean tool output, `gpt-4o-mini` at temperature 0.7 | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 4,861 -> 584; ratio 0.120 (0.107 to 0.147) | more correct (interval above 0); fewer tokens | `module06_second-model_gpt-4o-mini_eval_20261214T004453Z` |
| 06 | `cheapest` tool, temperature 0.7 | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 4,861 -> 463; ratio 0.096 (0.085 to 0.117) | more correct (interval above 0); fewer tokens | `module06_second-model_gpt-4o-mini_eval_20261214T004453Z` |
| 07 (held-out, 48 requests) | `LLMDecisionModel` router vs always large | 24/48 (36% to 64%) -> 26/48 (40% to 67%) | answer tokens on 36 checkable requests: 608 -> 618; ratio 1.00 (1.00 to 1.00); routing-call tokens not reported | no detectable change in correctness; no detectable change in tokens | `module07_routing_gpt-4o-mini_eval_20261214T004022Z` |
| 07 (held-out, 48 requests) | keyword rule router vs always large | 24/48 (36% to 64%) -> 35/48 (59% to 83%) | 608 -> 627; ratio 1.001 (1.00 to 1.005) | no detectable change in correctness (+0.23, 0.00 to +0.46); no detectable change in tokens | same record |
| 07 (held-out, 48 requests) | length rule (more than 15 words is large) vs always large | 24/48 (36% to 64%) -> 43/48 (78% to 95%) | 608 -> 618; ratio 1.00 (1.00 to 1.00) | paired correctness test not in the record; no detectable change in tokens. The LLM router was less correct than the length rule (-0.35, -0.50 to -0.23) | same record |
| 08 | gate before the tool | 19/60 (21% to 44%) -> 36/60 (47% to 71%) | 612 -> 591 (median); mean-token ratio 0.97 (0.94 to 0.98); ratio 1.00 (0.998 to 1.00) | more correct (interval above 0); no detectable change in tokens (mean ratio 0.97 is below 1) | `module08_..._eval_20261214T003538Z` |
| 08 | gate + verifier | 19/60 (21% to 44%) -> 60/60 (94% to 100%) | 612 -> 613 (median); mean-token ratio 1.27 (1.17 to 1.37); ratio 1.00 (1.00 to 1.67) | more correct (interval above 0); costs tokens by the mean (median ratio: no detectable change) | `module08_..._eval_20261214T003538Z` |
| 08 | verifier only | 19/60 (21% to 44%) -> 43/60 (59% to 81%) | 612 -> 618 (median); mean-token ratio 1.30 (1.21 to 1.40); ratio 1.03 (1.00 to 1.67) | more correct (interval above 0); costs tokens by the mean (median ratio: no detectable change) | `module08_..._eval_20261214T003538Z` |

Records (all in [docs/validation-results/](docs/validation-results/)): `module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json`, `module02_tool-selection_gpt-4o-mini_eval_20261214T003740Z.json`, `module03_reasoning-loops_gpt-4o-mini_eval_20261214T003630Z.json`, `module04_mcp-async_gpt-4o-mini_eval_20261214T004725Z.json`, `module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json`, `module06_second-model_gpt-4o_eval_20261214T004212Z.json`, `module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json`, `module07_routing_gpt-4o-mini_eval_20261214T004022Z.json`, `module08_validate-and-verify_gpt-4o-mini_eval_20261214T003538Z.json`.

How to read the rows:

- **Sizes.** Module 01: 10 seeds x 3 sizes (100, 200 and 600 hours of logs), 30 trials per variant. Module 02: 41 held-out questions (the 10 tuned questions are reported in the record and not quoted). Module 03: 10 seeds x 3 repetitions. Module 04: 10 seeds x 2 repetitions x 3 scenarios (ok, fail, hang), 60 trials per variant. Modules 05 and 06: 12 seeds x 3 queries, 36 trials per variant. Module 07: 48 held-out requests for the routers, 36 checkable requests for the downstream answers. Module 08: 12 seeds x 5 tasks, 60 trials per variant.
- **Module 01.** The naive variant was right in 1 of 30 trials and had 1 `MaxTokensReachedException`. The native `ContextOffloader` was right in 0/30 and used more tokens than naive (ratio 1.13), because the question needs every event and the model counted them itself. Python counting (pointer, selective tool) was right 30/30 at 4% and 2% of the naive tokens.
- **Module 02.** On the held-out questions, top-3 (18/41) and top-5 (21/41) were less correct than all 33 tools (38/41), at 16% and 22% of the tokens. The fallback to all tools (35/41) showed no detectable change in correctness or tokens against all tools. The typed decision was 41/41 with no detectable change in correctness; its agent call used a median of 267 tokens, but the decision call reports no usage on this backend, so no token verdict is made. The 9 original held-out questions had been run once before in an earlier exploratory record; see the module README.
- **Module 03.** Window 3 blocked nothing and changed nothing. Window 6 had fewer trials with a loop (22/27 against 30/30, with 3 errors) and used more tokens (ratio 1.17). `LimitToolCounts` removed the loop (0/30) with fewer tokens (ratio 0.672) and no detectable change in correctness (16/30 against 9/30, interval includes 0). Clear tool states had no effect on this task: 29/30 trials still looped, no detectable change in correctness or tokens.
- **Module 04.** `wait_seconds=0` was less correct than the blocking tool (41/60 against 60/60; on the hung-job scenario it was right in 1 of 20 trials, against 20/20 for `wait_seconds=10`) and used about 11.7x the tokens. `wait_seconds=10` matched the blocking tool's correctness (60/60) at 1.78x the tokens. The handle returns control early; the result does not arrive sooner, and it costs tokens.
- **Modules 05 and 06.** Lean and `cheapest` were right in 36/36 on every model and temperature, at ratios of 0.120 and 0.0955 of the naive tokens on `gpt-4o-mini`. Naive was 28/36 on `gpt-4o-mini` and at temperature 0.7, and 35/36 on `gpt-4o`, so on `gpt-4o` the correctness gain is not detectable while the token saving holds.
- **Module 07.** On the held-out requests the LLM router was right 26/48, the length rule 43/48, the keyword rule 35/48 and always-large 24/48. The keyword rule was fitted to the 24 tuned labels (24/24 there), which is why its held-out score is lower. Routing saved no measurable tokens on the 36 checkable requests (token ratios 1.00 against always large). The labels were written by the assistant and the owner has not reviewed them yet, so treat these accuracies as provisional.
- **Module 08.** Baseline 19/60, gate 36/60, gate + verifier 60/60, verifier only 43/60. The gate costs no tokens. The verifier does: mean tokens per task rose by a factor of 1.27 (1.17 to 1.37) with gate + verifier against baseline, although the median ratio shows no detectable change.

### What the evidence supports

The harness reliably improved correctness where the model had to count, compare or report outcomes it could not see: module 01 (counting events), module 05 (picking the cheapest offer, on `gpt-4o-mini`) and module 08 (reporting whether a booking was saved). It saved tokens in module 01 (pointer and selective tool), module 02 (top-k filters, at a correctness cost unless the fallback is used; the typed decision's token cost is unmeasured) and module 05. Guards and async handles trade tokens for control: `LimitToolCounts` stopped the loop and saved tokens, window 6 reduced loops at a token cost, handles cost tokens and, with `wait_seconds=0`, correctness, and the verifier costs tokens. Routing showed no benefit here.

Scope limits: one vendor (OpenAI) and one model family (`gpt-4o-mini`, with `gpt-4o` in module 06 and as module 07's large model); temperature 0 for every record except one module 06 run at 0.7; the seeded data is synthetic; the module 07 labels and the module 02 held-out questions were written by the assistant and are pending owner review; repetitions at temperature 0 are not independent, so the intervals in modules 03 and 04 are somewhat narrow. Open models on a laptop are not re-run yet.

**Open models cost no tokens, so what is the saving?** A local model has no per-token price, but the token counts are real: a metered API bills for them, and fewer input tokens also means lower latency. Convert a measured record with your provider's prices: `python scripts/tokens_to_cost.py <record.json> --price-in <USD/Mtok> --price-out <USD/Mtok>`, or set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` for module 05. That gives an estimate from measured counts, not a bill.

### Earlier exploratory runs (superseded)

The runs of 2026-12-13 on `gpt-4o-mini` (N=3 to N=5 on identical inputs) and the earlier `qwen2.5:3b` and `qwen2.5:7b` runs on Ollama (2026-12-11 and 12, CPU sandbox) are exploratory. They used different data, questions or scoring than the evaluation above, so they are not quoted as results and are not comparable with it. They stay in [docs/validation-results/](docs/validation-results/) and are listed, marked as earlier, in [docs/validation-plan.md](docs/validation-plan.md). Run the same protocol on your own model with [module 06](modules/06-open-model-lab/).

## Which model does it use?

**This phase: OpenAI `gpt-4o-mini`, tested.** Every notebook and live script was run on it (module 06 also on `gpt-4o`). Put `OPENAI_API_KEY` in `.env`; `LLM_PROVIDER=openai` is the default and `get_model()` builds the model. Running the notebooks costs a few cents; the full evaluations behind the table used about 4.7 million measured tokens, so check [docs/credits.md](docs/credits.md) before a rerun.

**Next phase: open models on a laptop.** The Ollama path exists (`LLM_PROVIDER=ollama`, default model `qwen2.5:3b`) and earlier records ran on it, but the reworked modules have NOT been re-run on a laptop yet. Treat it as untested until that phase is done. The repository ships no model; you download it yourself:

```bash
ollama pull qwen2.5:3b        # 1.9 GB download
```

**Ollama context:** the default is 4096 tokens. Module 01's naive agent needs 32768 (`OLLAMA_CONTEXT_LENGTH=32768 ollama serve`), otherwise the server truncates the prompt. See [docs/open-models.md](docs/open-models.md#smallest-model-download-and-context-size). Laptop tiers and sizes: [docs/open-models.md](docs/open-models.md#laptop-model-tiers).

| Provider | `.env` |
|----------|--------|
| OpenAI (default, tested) | `LLM_PROVIDER=openai` and `OPENAI_API_KEY=...` |
| Ollama (next phase, laptop testing pending) | `LLM_PROVIDER=ollama` and `LLM_MODEL=qwen2.5:3b` |
| vLLM, llama.cpp, Hugging Face TGI, any OpenAI-compatible server | see [docs/open-models.md](docs/open-models.md) |

## How is each module structured?

1. **Idea** (a few minutes): the problem and the fix, with the source paper or repository.
2. **Offline experiment**: pure Python, no key, no cost, no network (module 04 needs `requirements.txt`).
3. **Live experiment**: the same comparison with a real agent. Tokens come from the provider's usage and are labelled MEASURED. Pre-call numbers from `count_tokens` are labelled ESTIMATE. Correctness is checked in Python against a ground truth, not by asking a model.
4. **Exercise**: one task, with a solution in [solutions/](solutions/) to check afterwards.

## What does it mean when the numbers differ from the old READMEs?

Each `DEEP_DIVE.md` keeps the author's earlier results for reference. Model output varies between runs and providers, so a claim needs the evaluation standard: many seeds, paired trials and an interval (for example `python modules/05-observability-and-cost/run_eval.py`), not one number. Executed notebooks keep their outputs as a fallback for the room.

## Repository layout

```text
src/token_lab/        shared helpers: get_model, token counting, pointer store, debounce guard, tool selector,
                      validation records, per-module helpers (m01 to m04), validate.py (module 08 rules),
                      stats.py (Wilson interval, paired verdicts, token summaries)
modules/              00 to 08, each with README and an offline part (07: rule router; decider optional)
solutions/            exercise solutions (tested)
tests/                offline tests, no network
scripts/              check_setup.py, tokens_to_cost.py
docs/                 evaluation standard, validation plan and records, open-models, credits, instructor guide, sources, PyCon notes, images
requirements.txt      what attendees install; requirements-dev.txt adds pytest and matplotlib
```

## FAQ

**Do I need a paid API key?** Not for the offline parts of modules 00, 01, 03, 04 and 07 (the rule router). The live parts were tested on OpenAI `gpt-4o-mini`, which needs a key. Open models through Ollama are the next phase. Whether credits are available: [docs/credits.md](docs/credits.md).

**Does the harness always save tokens?** No. It always makes a check or a choice repeatable, and it saves tokens when it applies. It cost tokens in module 04 (polling), module 08 (the verifier) and module 01 (`ContextOffloader`), lost correctness in module 02 (top-k filters on held-out questions), and showed no detectable benefit in module 03 (window 3) and module 07 (routing).

**Why not use a framework-specific token counter?** The provider's usage (`event_loop_metrics`, `usage_from_result`) is the most reliable; `count_tokens` is only for estimates before a call. When a backend reports no usage, the tables say "not reported", never 0.

**Can I run the tests?** `pip install -r requirements-dev.txt`, then `python -m pytest -q`. The offline suite takes a few seconds.

**Where is the proposal text for PyCon?** Not here on purpose. See [docs/pycon-notes.md](docs/pycon-notes.md) for requirements and a checklist; the proposal must be written by the author.

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
