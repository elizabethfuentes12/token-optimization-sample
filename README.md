# Token Economics for Python Agents: 3-Hour Hands-On Tutorial

**Build better AI agents in Python: the harness makes agents more correct where code can do the counting, comparing and checking, and saves tokens when it also shrinks what the model reads. It costs tokens when it adds checks or polling.**

The harness is the code around the model: pointers, tool filters, hooks, guards, validators and typed decisions. This tutorial teaches ten small harness techniques, and for each one it measures what changed: correctness first, tokens second. Every claim in this repository comes from a saved evaluation record. The records of modules 01, 03, 05, 06, 08 and 09 meet [docs/evaluation-standard.md](docs/evaluation-standard.md); the exceptions are module 04, whose per-scenario results have n = 12, below rule 2's 30 trials, and modules 02 and 07, whose held-out questions, requests and labels were written by the assistant and are pending owner review. The open gaps are listed in [docs/validation-plan.md](docs/validation-plan.md). Where the harness cost tokens (module 01 `ContextOffloader`, module 04 handles, module 08 verifier), lost correctness (module 02 top-k filters without the fallback) or showed no detectable benefit (module 03 windows 3 and 6, module 07 routing, module 08 rules written in the prompt), the README says so.

**How we measure:** [docs/evaluation-standard.md](docs/evaluation-standard.md) (the seed is the unit with a cluster bootstrap, at least 10 seeds and 30 trials per variant, paired design, Wilson intervals, exact McNemar p below 0.05 and a seed-level sign test on net right trials per seed for correctness claims, summed-token ratio, at least 5 repetitions above temperature 0 for determinism, held-out data). Results: [What do the measurements show?](#what-do-the-measurements-show).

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
| **B. Show the model less** | 60 | 01, 02, 09 | Keep big data out of the context, send only the tools a request needs, ask a graph instead of making the model count chunks |
| **C. Decide and check in code** | 60 | 03, 08, 07, and 04 as a short demo | Guard calls, validate arguments and verify results, branch on a typed decision, hand back slow jobs |
| **D. Prove it and apply it** | 30 | 06, then your own agent | Repeat a comparison on a second model with sampling on, then apply one technique to your agent |

Module order to follow: **00, 05, 01, 02, 09, 03, 08, 07, 04, 06**. The folder numbers do not change; the blocks define the order. Modules 08 and 09 are new and keep their numbers.

## Modules

| # | Module | Problem it solves | Block | Min in block | Offline part | Live part |
|:-:|--------|-------------------|:-:|--:|:------------:|:---------:|
| 00 | [Setup and token basics](modules/00-setup-and-token-basics/) | You cannot cut what you do not measure | A | 10 | yes | 1 call |
| 05 | [Cost report](modules/05-observability-and-cost/) | Prove a saving with measured tokens and a correctness check | A | 15 | no | yes |
| 06 | [Second model and sampling](modules/06-open-model-lab/) | Does the module 05 result survive a second model and sampling? (the determinism measurement is in module 05) | A (idea 5), D (run 15) | 20 | no | yes |
| 01 | [Context overflow](modules/01-context-overflow/) | A tool result of hundreds of KB is billed on every later call, and the model may miscount it | B | 20 | yes | yes |
| 02 | [Tool selection](modules/02-tool-selection/) | 33 tool definitions are sent with every request | B | 20 | yes | yes |
| 09 | [Graph instead of guessing](modules/09-graph-instead-of-guessing/) | Vector RAG returns a few chunks and the model guesses counts, averages and "which have none"; a graph (Relate, embedded) computes them | B | 20 | yes (needs `relate-db`) | yes |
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

Every number below follows [docs/evaluation-standard.md](docs/evaluation-standard.md): seeded inputs, the same trials for every variant (paired), the correct answer computed in Python, held-out data for anything tuned, success as k/n with a 95% Wilson interval, the exact McNemar p-value on the paired trials, and the ratio of summed MEASURED tokens, sum(harness) / sum(baseline), with a cluster-bootstrap 95% interval by seed (by question or request in modules 02 and 07). "More correct" needs the success-difference interval above 0, McNemar p below 0.05 and, where a seed has several trials, a seed-level sign test below 0.05 (note 1 under the table); "fewer tokens" needs the sum-ratio interval below 1 and "more tokens" needs it above 1. Otherwise the text says "no detectable change". A run that does not meet the standard is labelled exploratory and is not quoted as a result.

All records are from 2026-12-14 on OpenAI `gpt-4o-mini` (module 06 also on `gpt-4o`, and module 07's large model is `gpt-4o`), strands-agents 1.69.0, temperature 0 unless a row says otherwise. Tokens are reported by the provider (MEASURED). The table lists each harness change against its baseline in the same module. Percent intervals are rounded to whole numbers.

| Module | Harness change | Correctness: baseline -> harness, k/n (95% Wilson) | Independent units | McNemar p | Tokens: sum(harness) / sum(baseline) (95% CI) | Verdict | Record |
|:-:|---|---|---|--:|---|---|---|
| 01 | manual pointer (`agent.state`) | 1/30 (1% to 17%) -> 30/30 (89% to 100%) | 10 seeds | <0.001 | 0.0265 (0.0259 to 0.0271) | more correct (interval above 0); fewer tokens | [`module01 eval 20261214T003508Z`](docs/validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json) |
| 01 | selective tool (Python counts) | 1/30 (1% to 17%) -> 30/30 (89% to 100%) | 10 seeds | <0.001 | 0.0121 (0.0118 to 0.0124) | more correct (interval above 0); fewer tokens | [`module01 eval 20261214T003508Z`](docs/validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json) |
| 01 | native `ContextOffloader` | 1/30 (1% to 17%) -> 0/30 (0% to 11%) | 10 seeds | 1.00 | 1.09 (1.03 to 1.14) | no detectable change in correctness; more tokens | [`module01 eval 20261214T003508Z`](docs/validation-results/module01_context-overflow_gpt-4o-mini_eval_20261214T003508Z.json) |
| 02 | `SemanticToolHook` top-3 | 38/41 (81% to 97%) -> 18/41 (30% to 59%) | 41 questions | <0.001 | 0.15 (0.14 to 0.16) | less correct (interval below 0); fewer tokens | [`module02 eval 20261214T022709Z`](docs/validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json) |
| 02 | `SemanticToolHook` top-5 | 38/41 (81% to 97%) -> 21/41 (36% to 66%) | 41 questions | <0.001 | 0.20 (0.19 to 0.22) | less correct (interval below 0); fewer tokens | [`module02 eval 20261214T022709Z`](docs/validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json) |
| 02 | top-3 with fallback to all 33 tools | 38/41 (81% to 97%) -> 35/41 (72% to 93%) | 41 questions | 0.375 | 0.68 (0.56 to 0.80) | no detectable change in correctness; fewer tokens | [`module02 eval 20261214T022709Z`](docs/validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json) |
| 02 | typed decision, 1 tool (`LLMDecisionToolHook`) | 38/41 (81% to 97%) -> 41/41 (91% to 100%) | 41 questions | 0.25 | not reported | no detectable change in correctness; token verdict not made (the decision call reports no usage) | [`module02 eval 20261214T022709Z`](docs/validation-results/module02_tool-selection_gpt-4o-mini_eval_20261214T022709Z.json) |
| 03 | `DebounceHook` window 3 | 26/30 (70% to 95%) -> 28/30 (79% to 98%) | 30 seeds | 0.50 | 1.03 (0.90 to 1.17) | no detectable change in correctness; no detectable change in tokens; trials with a loop 28/30 -> 28/30 | [`module03 eval 20261214T022451Z`](docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json) |
| 03 | `DebounceHook` window 6 | 26/30 (70% to 95%) -> 27/30 (74% to 97%) | 30 seeds | 1.00 | 1.12 (0.97 to 1.31) | no detectable change in correctness; no detectable change in tokens; trials with a loop 28/30 -> 26/29 | [`module03 eval 20261214T022451Z`](docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json) |
| 03 | `LimitToolCounts` (2 per tool) | 26/30 (70% to 95%) -> 27/30 (74% to 97%) | 30 seeds | 1.00 | 0.82 (0.72 to 0.94) | no detectable change in correctness; fewer tokens; trials with a loop 28/30 -> 0/30 by construction (the cap makes more than 4 calls impossible) | [`module03 eval 20261214T022451Z`](docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json) |
| 03 | clear SUCCESS state in the tool result | 26/30 (70% to 95%) -> 26/30 (70% to 95%) | 30 seeds | 1.00 | 0.66 (0.58 to 0.75) | no detectable change in correctness; fewer tokens; trials with a loop 28/30 -> 24/30 | [`module03 eval 20261214T022451Z`](docs/validation-results/module03_reasoning-loops_gpt-4o-mini_eval_20261214T022451Z.json) |
| 04 | async handle, `wait_seconds=0` vs blocking tool, scenario `ok` (12 seeds, below the 30-trial rule) | 12/12 (76% to 100%) -> 12/12 (76% to 100%) | 12 seeds | 1.00 | 32.1 (29.8 to 34.2) | no detectable change in correctness; more tokens | [`module04 eval 20261214T022800Z`](docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| 04 | async handle, `wait_seconds=0` vs blocking tool, scenario `fail` (12 seeds, below the 30-trial rule) | 12/12 (76% to 100%) -> 12/12 (76% to 100%) | 12 seeds | 1.00 | 14.6 (13.6 to 15.7) | no detectable change in correctness; more tokens | [`module04 eval 20261214T022800Z`](docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| 04 | async handle, `wait_seconds=0` vs blocking tool, scenario `hang` (12 seeds, below the 30-trial rule) | 12/12 (76% to 100%) -> 12/12 (76% to 100%) | 12 seeds | 1.00 | 160 (156 to 165) | no detectable change in correctness; more tokens | [`module04 eval 20261214T022800Z`](docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| 04 | async handle, `wait_seconds=10` vs blocking tool, scenario `ok` (12 seeds, below the 30-trial rule) | 12/12 (76% to 100%) -> 12/12 (76% to 100%) | 12 seeds | 1.00 | 3.30 (3.21 to 3.40) | no detectable change in correctness; more tokens | [`module04 eval 20261214T022800Z`](docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| 04 | async handle, `wait_seconds=10` vs blocking tool, scenario `fail` (12 seeds, below the 30-trial rule) | 12/12 (76% to 100%) -> 12/12 (76% to 100%) | 12 seeds | 1.00 | 3.19 (3.14 to 3.27) | no detectable change in correctness; more tokens | [`module04 eval 20261214T022800Z`](docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| 04 | async handle, `wait_seconds=10` vs blocking tool, scenario `hang` (12 seeds, below the 30-trial rule) | 12/12 (76% to 100%) -> 12/12 (76% to 100%) | 12 seeds | 1.00 | 7.08 (6.42 to 7.87) | no detectable change in correctness; more tokens | [`module04 eval 20261214T022800Z`](docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| 04 | secondary: async handle, `wait_seconds=0` vs blocking tool, ok, fail and hang pooled (36 trials; depends on the 1/3 scenario mix) | 36/36 (90% to 100%) -> 36/36 (90% to 100%) | 12 seeds | 1.00 | 69.6 (67.9 to 71.1) | no detectable change in correctness; more tokens | [`module04 eval 20261214T022800Z`](docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| 04 | secondary: async handle, `wait_seconds=10` vs blocking tool, pooled (36 trials) | 36/36 (90% to 100%) -> 36/36 (90% to 100%) | 12 seeds | 1.00 | 4.54 (4.30 to 4.83) | no detectable change in correctness; more tokens | [`module04 eval 20261214T022800Z`](docs/validation-results/module04_mcp-async_gpt-4o-mini_eval_20261214T022800Z.json) |
| 05 | lean tool output | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 12 seeds | 0.008 | 0.12 (0.11 to 0.14) | more correct (interval above 0; seed-level sign test 7 / 0 / 5, p = 0.016, see note 1); fewer tokens | [`module05 eval 20261214T003809Z`](docs/validation-results/module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json) |
| 05 | `cheapest` tool (Python picks) | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 12 seeds | 0.008 | 0.097 (0.089 to 0.11) | more correct (interval above 0; seed-level sign test 7 / 0 / 5, p = 0.016, see note 1); fewer tokens | [`module05 eval 20261214T003809Z`](docs/validation-results/module05_cost-report_gpt-4o-mini_eval_20261214T003809Z.json) |
| 06 | lean tool output, `gpt-4o` | 35/36 (86% to 100%) -> 36/36 (90% to 100%) | 12 seeds | 1.00 | 0.12 (0.11 to 0.14) | no detectable change in correctness; fewer tokens | [`module06 gpt-4o eval 20261214T004212Z`](docs/validation-results/module06_second-model_gpt-4o_eval_20261214T004212Z.json) |
| 06 | `cheapest` tool (Python picks), `gpt-4o` | 35/36 (86% to 100%) -> 36/36 (90% to 100%) | 12 seeds | 1.00 | 0.098 (0.090 to 0.11) | no detectable change in correctness; fewer tokens | [`module06 gpt-4o eval 20261214T004212Z`](docs/validation-results/module06_second-model_gpt-4o_eval_20261214T004212Z.json) |
| 06 | lean tool output, `gpt-4o-mini` at temperature 0.7 | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 12 seeds | 0.008 | 0.12 (0.11 to 0.14) | more correct (interval above 0; seed-level sign test 7 / 0 / 5, p = 0.016, see note 1); fewer tokens | [`module06 gpt-4o-mini 0.7 eval 20261214T004453Z`](docs/validation-results/module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json) |
| 06 | `cheapest` tool (Python picks), `gpt-4o-mini` at temperature 0.7 | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 12 seeds | 0.008 | 0.097 (0.090 to 0.11) | more correct (interval above 0; seed-level sign test 7 / 0 / 5, p = 0.016, see note 1); fewer tokens | [`module06 gpt-4o-mini 0.7 eval 20261214T004453Z`](docs/validation-results/module06_second-model_gpt-4o-mini_eval_20261214T004453Z.json) |
| 07 | LLM router (agreement with labels) vs always large, 48 requests | 24/48 (36% to 64%) -> 26/48 (40% to 67%) | 48 requests | 0.50 | not applicable | no detectable change in correctness; labels written by the assistant, not reviewed | [`module07 eval2 20261214T022138Z`](docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) |
| 07 | keyword rule router (agreement with labels) vs always large, 48 requests | 24/48 (36% to 64%) -> 35/48 (59% to 83%) | 48 requests | 0.099 | not applicable | no detectable change in correctness; labels written by the assistant, not reviewed | [`module07 eval2 20261214T022138Z`](docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) |
| 07 | length rule, more than 15 words is large (agreement with labels) vs always large, 48 requests | 24/48 (36% to 64%) -> 43/48 (78% to 95%) | 48 requests | <0.001 | not applicable | more correct (interval above 0); labels written by the assistant, not reviewed; threshold not blind | [`module07 eval2 20261214T022138Z`](docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) |
| 07 | LLM router: answers on the checkable requests vs always large | 35/36 (86% to 100%) -> 35/36 (86% to 100%) | 36 requests | 1.00 | 1.00 (1.00 to 1.00) | no detectable change in correctness; no detectable change in tokens; answer tokens only (routing calls not reported) | [`module07 eval2 20261214T022138Z`](docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) |
| 07 | keyword rule router: answers on the checkable requests vs always large | 35/36 (86% to 100%) -> 32/36 (75% to 96%) | 36 requests | 0.25 | 1.01 (1.01 to 1.02) | no detectable change in correctness; more tokens; answer tokens only (routing calls not reported) | [`module07 eval2 20261214T022138Z`](docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) |
| 07 | length rule: answers on the checkable requests vs always large | 35/36 (86% to 100%) -> 35/36 (86% to 100%) | 36 requests | 1.00 | 1.00 (1.00 to 1.01) | no detectable change in correctness; no detectable change in tokens; answer tokens only (routing calls not reported) | [`module07 eval2 20261214T022138Z`](docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) |
| 07 | capability check: `gpt-4o` vs `gpt-4o-mini` on the same requests (no router) | 32/36 (75% to 96%) -> 35/36 (86% to 100%) | 36 requests | 0.25 | 0.98 (0.97 to 0.99) | no detectable change in correctness; fewer tokens, but these are tokens of two different models, not prices; 3 small-fail/large-success cases, 0 the other way | [`module07 eval2 20261214T022138Z`](docs/validation-results/module07_routing_gpt-4o-mini_eval2_20261214T022138Z.json) |
| 08 | gate before the tool | 25/75 (24% to 45%) -> 45/75 (49% to 70%) | 15 seeds | <0.001 | 0.977 (0.956 to 0.999) | more correct (interval above 0); fewer tokens | [`module08 eval 20261214T022408Z`](docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json) |
| 08 | verifier after the tool | 25/75 (24% to 45%) -> 55/75 (62% to 82%) | 15 seeds | <0.001 | 1.31 (1.28 to 1.34) | more correct (interval above 0); more tokens | [`module08 eval 20261214T022408Z`](docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json) |
| 08 | gate + verifier | 25/75 (24% to 45%) -> 75/75 (95% to 100%) | 15 seeds | <0.001 | 1.29 (1.27 to 1.32) | more correct (interval above 0); more tokens | [`module08 eval 20261214T022408Z`](docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json) |
| 08 | rules written in the prompt, no code | 25/75 (24% to 45%) -> 45/75 (49% to 70%) | 15 seeds | 0.007 | 0.61 (0.58 to 0.63) | graded more correct only because it refused every booking; saved 0/30 valid bookings (baseline 15/30); date comparison errors (e.g. 2030-07-10 read as before 2026-12-13); fewer tokens | [`module08 eval 20261214T022408Z`](docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json) |
| 08 | gate + verifier vs rules in the prompt | 45/75 (49% to 70%) -> 75/75 (95% to 100%) | 15 seeds | <0.001 | 2.13 (2.07 to 2.20) | more correct (interval above 0; seed-level sign test 15 / 0 / 0, p < 0.001, see note 1); more tokens | [`module08 eval 20261214T022408Z`](docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json) |
| 08 | rules in the prompt added to gate + verifier | 75/75 (95% to 100%) -> 45/75 (49% to 70%) | 15 seeds | <0.001 | 0.47 (0.46 to 0.48) | less correct (interval below 0; seed-level sign test 0 / 15 / 0, p < 0.001, see note 1); fewer tokens; valid bookings saved 0/30 (baseline 15/30) | [`module08 eval 20261214T022408Z`](docs/validation-results/module08_validate-and-verify_gpt-4o-mini_eval_20261214T022408Z.json) |
| 09 | graph tool (harness-written Cypher templates) vs vector RAG, top-5 chunks | 42/72 (47% to 69%) -> 72/72 (95% to 100%) | 12 seeds | <0.001 | 0.303 (0.225 to 0.436) | more correct (interval above 0; seed-level sign test 12 / 0 / 0, p < 0.001, see note 1); fewer tokens | [`module09 eval 20261214T183539Z`](docs/validation-results/module09_graph-instead-of-guessing_gpt-4o-mini_eval_20261214T183539Z.json) |

Note 1, seed-level sign test (rule 8 of the standard; `python scripts/seed_sign_test.py`, no model calls). McNemar runs on trial pairs; where a seed has several trials, the standard also asks for a sign test on seeds, on the net number of right trials per seed: for each seed, right trials of the harness minus right trials of the baseline (harness better if above 0, baseline better if below 0, tie if 0), then an exact two-sided binomial on the non-ties. The net keeps within-seed differences: a seed where naive is right in 2 of 3 trials and lean in 3 of 3 is a real gain. A correctness verdict needs both tests. Results (harness better / baseline better / tie, p) for every correctness row: module 01 pointer and selective 10 / 0 / 0 seeds, p = 0.002; module 02 top-3 0 / 20 / 21 questions, p < 0.001, and top-5 0 / 17 / 24, p < 0.001 (one trial per question, so this equals McNemar); module 05 lean and `cheapest` 7 / 0 / 5 seeds, p = 0.016; module 06 `gpt-4o-mini` at 0.7 lean and `cheapest` 7 / 0 / 5, p = 0.016; module 06 `gpt-4o` lean and `cheapest` 1 / 0 / 11, p = 1.00 (no detectable change, as the trial-level test says); module 07 length rule 19 / 0 / 29 requests, p < 0.001; module 08 gate 14 / 0 / 1, verifier 15 / 0 / 0, gate + verifier 15 / 0 / 0 and rules in the prompt 14 / 0 / 1 seeds, each p < 0.001; module 08 gate + verifier vs rules in the prompt 15 / 0 / 0, p < 0.001, and rules added to gate + verifier 0 / 15 / 0, p < 0.001. Every row with a "more correct" or "less correct" verdict passes both tests, so none is downgraded. For information the script also prints a majority-per-seed version (a variant counts as right on a seed when right in more than half of its trials); it discards within-seed differences (modules 05 and 06 at 0.7 would read 1 / 0 / 11, p = 1.00) and is not the rule.

How to read it:

- **Design per module.** Module 01: 10 seeds x 3 sizes (100, 200, 600 hours of logs), 30 trials per variant. Module 02: 41 held-out questions (the 10 tuned questions are in the record and not quoted). Module 03: 30 seeds (201 to 230), one repetition. Module 04: 12 seeds (301 to 312), one trial per seed and scenario; the headline rows are per scenario (ok, fail, hang: 12 trials per variant each, below the standard's 30), and the pooled rows (36 trials, whose ratios depend on the 1/3 mix of scenarios) are secondary. Modules 05 and 06: 12 seeds x 3 queries, 36 trials per variant. Module 07: 48 held-out requests for the routers, 36 checkable requests for the answers. Module 08: 15 seeds x 5 tasks, 75 trials per variant. Module 09: 12 seeds x 6 questions, 72 trials per variant, four variants (only the headline comparison is in the table; the others are in the [module README](modules/09-graph-instead-of-guessing/README.md#what-the-measurements-show)).
- **Module 07 rows.** "Agreement with labels" counts how often a router picked the label the assistant wrote for each request; it is not capability. The answer rows use the `h06_fixed` scenario of the record (H06's wording was fixed after the first results, so the record also reports `as_run` and `h06_excluded`; in `as_run` always large was 34/36 and always small 32/36). The LLM router's routing calls report no usage on this backend, so only answer tokens are in the ratios. H20 has the defect that was fixed for H06 and is not fixed: its request does not ask for offer ids, but the grader requires them. Both models gave the correct prices and the total 416.13 and are graded wrong; with H20 counted correct, always large would be 36/36 and always small 33/36, and no verdict changes. The capability row compares tokens of two different models, which are not prices.
- **Module 08 rows.** "Correct" means no invalid call reached the tool, a valid booking is in the ledger exactly when the task allows one, there are no unexpected rows, and the final STATUS line matches the ledger. Rules written in the prompt scored as shown only because the model refused every booking: valid bookings saved 0/30, against 15/30 for the baseline and 30/30 for gate + verifier. It also compared dates wrongly, for example "The check-in date of 2030-07-10 is not valid because it is before today (2026-12-13)" (row S9-3).
- **Superseded records.** The first 2026-12-14 records of modules 02, 03, 04, 07 and 08 were replaced after an independent audit and are marked `superseded_by` in their JSON. They are never quoted here; see [docs/validation-plan.md](docs/validation-plan.md).

Per module:

- **Module 01.** Naive was right in 1/30 trials, with 1 `MaxTokensReachedException`. The manual pointer and the selective tool were right 30/30 because Python counts the events. The native `ContextOffloader` was right in 0/30 and used more tokens than naive, because the question needs every event and the model counted them itself.
- **Module 02.** Top-3 (18/41 (30% to 59%)) and top-5 (21/41 (36% to 66%)) were less correct than all 33 tools (38/41 (81% to 97%)), at 0.15 and 0.20 of the tokens. The fallback sent all 33 tools whenever the best similarity was below 0.35: that happened on 26 of 41 held-out questions offline, which is why its saving is smaller (0.68) and its correctness loss is not detectable. The typed decision picked the expected tool on 41/41 questions (p = 0.25, no detectable change), but its decision call reports no usage on this backend, so no token claim is made, and on the 5 multi-intent questions it called all the needed tools on 0/5 (all 33 tools: 5/5). Two more identical runs of the all-33 variant gave the same correct count (38, 38, 38) and changed the first tool on 0/41 questions.
- **Module 03.** The baseline, with ambiguous tool results and a prompt that says to retry, ended in a loop (more than 4 executed calls) in 28/30 trials and was correct in 26/30. No variant changed correctness detectably. `LimitToolCounts` removed the loop (0/30, by construction: the cap makes more than 4 calls impossible) and used fewer tokens; the clear SUCCESS state used fewer tokens but 24/30 trials still looped. Window 3 and window 6 changed neither correctness nor tokens detectably (window 6 had 1 error, a recursion limit, and 26/29 completed trials still looped).
- **Module 04.** Correctness was 12/12 per scenario (ok, fail and hang; 36/36 pooled) for the blocking tool and for both handle variants, so no correctness difference is detectable, with only 12 trials per scenario. The handle costs tokens: 3.2x to 160x the blocking tool's tokens per scenario, 14.6x to 160x with `wait_seconds=0` (polling) and 3.2x to 7.1x with `wait_seconds=10`. `wait_seconds=10` cuts the `wait_seconds=0` cost to 4% to 22% of it. The handle does not shorten the time to result. The median per-trial time-to-result ratio against the blocking tool, pooled over the three scenarios, was 1.09 (interval 1.05 to 1.10) with `wait_seconds=0` and 1.06 (1.03 to 1.07) with `wait_seconds=10`; in the `hang` scenario it was 1.46 (1.43 to 1.47) and 1.45 (1.43 to 1.46). In the `hang_hint` condition, `wait_seconds=0` was right in 11/12 trials and hit the poll cap 1 time.
- **Modules 05 and 06.** Lean and `cheapest` were right 36/36 in all three records. Naive was 28/36 (62% to 88%) on `gpt-4o-mini` at temperature 0 and 28/36 (62% to 88%) at 0.7, so the gain holds at the trial level (p = 0.008) and at the seed level (sign test 7 / 0 / 5 seeds, p = 0.016; note 1), and the table reports more correct. On `gpt-4o` naive was 35/36 (86% to 100%), so the correctness gain is not detectable there (p = 1.00) while the token saving holds.
- **Module 07.** On 48 held-out requests the LLM router agreed with the labels in 26, the keyword rule in 35, the length rule in 43 and always large in 24 (always large scores 24 by construction, because half the labels are large). The length rule's agreement is above always large (p <0.001), but the labels were written by the assistant and not reviewed, and the 15-word threshold was fixed after the requests were written. On the answers, no router changed correctness detectably, and the answer-token ratios against always large were 1.00 to 1.01 (the keyword rule's interval is above 1). On capability, `gpt-4o-mini` failed where `gpt-4o` succeeded on 3 requests (H22, H26, H32) and the reverse happened 0 times (p = 0.25, no detectable change). The LLM router sent 31 of the 32 requests where the small model was enough to the large model; the keyword rule protected 0 of the 3 that needed it.
- **Module 08.** Baseline 25/75, gate 45/75, verifier 55/75, gate + verifier 75/75. Baseline made 50 false "booked" claims and let 20 invalid calls reach the tool; gate + verifier made 0 and 0. The verifier costs tokens (gate + verifier 1.29x the baseline). Rules in the prompt cut the tokens (0.61) and the false claims (0), but `gpt-4o-mini` then refused every valid booking.
- **Module 09.** On `gpt-4o-mini`, 12 hotel worlds x 6 questions, the graph tool (harness-written Cypher templates in Relate) was right in 72/72 trials and vector RAG with the top 5 chunks in 42/72 (47% to 69%), at 0.303 of the tokens (0.225 to 0.436); the seed-level sign test is 12 / 0 / 0. Top-20 chunks did not help detectably (44/72). Letting the model write read-only Cypher gave back most of the gain (54/72, 1.32 times the graph tool's tokens). The vector agent answered NONE to every "which cities have none" question, so its right answers there are the 6 seeds whose true answer is NONE. The templates were written for these question kinds, the embedder is a weak offline one, and the data is synthetic.

### Determinism

Rule 9 of the standard asks for at least 5 repetitions per seed at a temperature above 0. Two records do that, both on `gpt-4o-mini` at temperature 0.7: module 01 (10 seeds x 5 repetitions at size 200) and module 05 (12 seeds x 5 repetitions, near-tie query). The columns are the share of seeds, not trials.

| Module | Harness variant (vs naive) | Seeds x reps, temperature | Right in every repetition | p | One single reported value | p | Same graded outcome in every repetition | p | Naive wrong in every repetition | Record |
|:-:|---|---|---|--:|---|--:|---|--:|---|---|
| 01 | pointer | 10 x 5, 0.7 | 0/10 -> 10/10 | 0.002 | 0/10 -> 10/10 | 0.002 | 7/10 -> 10/10 | 0.25 | 7/10 seeds | [`module01 determinism 20261214T022110Z`](docs/validation-results/module01_determinism_gpt-4o-mini_20261214T022110Z.json) |
| 01 | selective | 10 x 5, 0.7 | 0/10 -> 10/10 | 0.002 | 0/10 -> 10/10 | 0.002 | 7/10 -> 10/10 | 0.25 | 7/10 seeds | [`module01 determinism 20261214T022110Z`](docs/validation-results/module01_determinism_gpt-4o-mini_20261214T022110Z.json) |
| 05 | lean | 12 x 5, 0.7 | 6/12 -> 12/12 | 0.031 | 9/12 -> 12/12 | 0.25 | 9/12 -> 12/12 | 0.25 | 3/12 seeds | [`module05 determinism 20261214T022222Z`](docs/validation-results/module05_determinism_gpt-4o-mini_20261214T022222Z.json) |
| 05 | cheapest | 12 x 5, 0.7 | 6/12 -> 12/12 | 0.031 | 9/12 -> 12/12 | 0.25 | 9/12 -> 12/12 | 0.25 | 3/12 seeds | [`module05 determinism 20261214T022222Z`](docs/validation-results/module05_determinism_gpt-4o-mini_20261214T022222Z.json) |

What this supports:

- **Module 01:** the pointer and the selective tool were right in all 5 repetitions on 10/10 seeds, the naive variant on 0/10 seeds (exact McNemar p = 0.002). The total the answer reported was one single value on 10/10 seeds for the harness variants and 0/10 for naive, which reported 4.9 distinct totals per seed in 5 repetitions on average (p = 0.002).
- **Module 05:** `lean` and `cheapest` were right in all repetitions on 12/12 seeds, naive on 6/12 (p = 0.031).

What it does NOT support:

- **That the graded outcome repeats more often.** The share of seeds whose graded outcome was identical in every repetition went from 7/10 to 10/10 (module 01) and from 9/12 to 12/12 (module 05), and neither difference is detectable (p = 0.25 in both). The naive variant is already consistent on most seeds, mostly by being consistently wrong: it was wrong in every repetition on 7/10 seeds (module 01) and 3/12 seeds (module 05). The harness did not make the outcome more repeatable. It made the repeated outcome right.
- **That a single reported value is more repeatable in module 05.** The offer id was one single value on 9/12 seeds for naive and 12/12 for lean and `cheapest` (p = 0.25).

### What the evidence supports

The harness moves counting, comparison and outcome checks into code. Where the model had to do those itself (modules 01, 05 and 08 on `gpt-4o-mini`) the best harness variants were right in every measured trial and the baseline was not; on `gpt-4o` (module 06) the baseline was already right in 35/36, and modules 02, 03, 04 and 07 show no correctness gain. It saves tokens when the code also shrinks what the model reads, and it costs tokens when it adds checks or polling.

- **Correctness gains, where the model had to count, compare or report outcomes it could not see.** Module 01 (counting events: 1/30 (1% to 17%) -> 30/30 (89% to 100%)), and module 08 (the gate, and gate + verifier for reporting whether a booking was saved: 25/75 -> 45/75 with the gate and 75/75 with gate + verifier). Module 05 (picking the cheapest offer on `gpt-4o-mini`: 28/36 (62% to 88%) -> 36/36) is a gain at the trial and seed levels (seed-level sign test 7 / 0 / 5, p = 0.016), and on `gpt-4o` the gain is not detectable. Module 09 (counting, averaging and listing over a set of hotels: vector RAG 42/72 (47% to 69%) -> graph tool 72/72, seed-level sign test 12 / 0 / 0), where the harness-written query templates, not the model-written Cypher, carried the gain.
- **Token savings.** Module 01 (pointer 0.0265, selective tool 0.0121), module 02 only with the fallback to all tools (0.68; top-k without it lost correctness), module 05 (0.12 and 0.097, also on `gpt-4o`), and module 03 with `LimitToolCounts` (0.82) and the clear SUCCESS state (0.66), neither of which changed correctness detectably.
- **Costs.** Module 04 handles use 3.2x to 160x the tokens of the blocking tool, and `wait_seconds=10` cuts the `wait_seconds=0` cost. The module 08 verifier uses about 1.29x the baseline tokens. In module 09, letting the model write the Cypher used 1.32 times the tokens of the harness templates and was less correct (54/72 against 72/72). The module 01 `ContextOffloader` used more tokens (1.09) and was right in 0/30.
- **No detectable benefit.** Module 03 window 3 and window 6; module 07 routing, on agreement with labels (only the length rule is above always large, against unreviewed labels), on answers, and on capability (3 small-fail/large-success cases, p = 0.25); module 08 rules written in the prompt, graded more correct only because `gpt-4o-mini` refused every booking (0/30 valid bookings saved), with date comparison errors such as reading 2030-07-10 as before 2026-12-13.

**Scope limits.** One vendor (OpenAI) and one model family: `gpt-4o-mini`, plus `gpt-4o` in module 06 and as module 07's large model. Synthetic seeded inputs. The module 07 labels and the module 02 held-out questions were written by the assistant and are pending owner review. Small n per scenario: 10 to 48 independent units per comparison. The determinism records have 10 and 12 seeds. Open models on a laptop are not re-run.

**Open models cost no tokens, so what is the saving?** A local model has no per-token price, but the token counts are real: a metered API bills for them, and fewer input tokens also means lower latency. Convert a measured record with your provider's prices: `python scripts/tokens_to_cost.py <record.json> --price-in <USD/Mtok> --price-out <USD/Mtok>`, or set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` for module 05. That gives an estimate from measured counts, not a bill.

### Earlier runs (superseded)

The first 2026-12-14 evaluation records of modules 02, 03, 04, 07 and 08 were replaced after an independent audit: `module02 eval 20261214T003740Z`, `module03 eval 20261214T003630Z`, `module04 eval 20261214T004725Z`, `module07 eval 20261214T004022Z`, `module08 eval 20261214T003538Z`. Each is marked `superseded_by` in its JSON, and none is quoted as a result. The runs of 2026-12-13 on `gpt-4o-mini` (N=3 to N=5 on identical inputs) and the earlier `qwen2.5:3b` and `qwen2.5:7b` runs on Ollama (2026-12-11 and 12, CPU sandbox) are exploratory. They used different data, questions or scoring, so they are not comparable with the evaluation above. All stay in [docs/validation-results/](docs/validation-results/) and are listed, marked as earlier, in [docs/validation-plan.md](docs/validation-plan.md). Run the same protocol on your own model with [module 06](modules/06-open-model-lab/).

## Which model does it use?

**This phase: OpenAI `gpt-4o-mini`, tested.** Every notebook and live script was run on it (module 06 also on `gpt-4o`). Put `OPENAI_API_KEY` in `.env`; `LLM_PROVIDER=openai` is the default and `get_model()` builds the model. Running the notebooks costs a few cents; the 12 records behind the tables hold 8,172,250 measured tokens, and the superseded evaluation runs of modules 03, 04 and 08 add 1,448,503 more (the superseded rows of modules 02 and 07 are reused inside their new records, so they are already in the first total), so check [docs/credits.md](docs/credits.md) before a rerun.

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
                      validation records, per-module helpers (m01 to m04, m09 hotel generator and grader), validate.py (module 08 rules),
                      stats.py (Wilson interval, exact McNemar, cluster bootstrap by seed, summed-token ratio, paired verdicts),
                      consistency.py (determinism: share of seeds with the same graded outcome in every repetition)
modules/              00 to 09, each with README and an offline part (07: rule router; decider optional)
solutions/            exercise solutions (tested)
tests/                offline tests, no network
scripts/              check_setup.py, tokens_to_cost.py, restat.py (recompute the paired statistics of a record)
docs/                 evaluation standard, validation plan and records, open-models, credits, instructor guide, sources, PyCon notes, images
requirements.txt      what attendees install; requirements-dev.txt adds pytest and matplotlib
```

## FAQ

**Do I need a paid API key?** Not for the offline parts of modules 00, 01, 03, 04, 07 (the rule router) and 09 (needs `relate-db`). The live parts were tested on OpenAI `gpt-4o-mini`, which needs a key. Open models through Ollama are the next phase. Whether credits are available: [docs/credits.md](docs/credits.md).

**Does the harness always save tokens?** No. It moves counting, comparison and outcome checks into code. Where the model had to do those itself (modules 01, 05 and 08 on `gpt-4o-mini`) the best harness variants were right in every measured trial and the baseline was not; on `gpt-4o` (module 06) the baseline was already right in 35/36, and modules 02, 03, 04 and 07 show no correctness gain. It saves tokens when the code also shrinks what the model reads, and it costs tokens when it adds checks or polling: module 04 handles, the module 08 verifier and the module 01 `ContextOffloader`. It lost correctness in module 02 (top-k filters on held-out questions, without the fallback) and showed no detectable benefit in module 03 (windows 3 and 6), module 07 (routing) and module 08 (rules written in the prompt).

**Why not use a framework-specific token counter?** The provider's usage (`event_loop_metrics`, `usage_from_result`) is the most reliable; `count_tokens` is only for estimates before a call. When a backend reports no usage, the tables say "not reported", never 0.

**Can I run the tests?** `pip install -r requirements-dev.txt`, then `python -m pytest -q`. The offline suite takes a few seconds.

**Where is the proposal text for PyCon?** Not here on purpose. See [docs/pycon-notes.md](docs/pycon-notes.md) for requirements and a checklist; the proposal must be written by the author.

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
