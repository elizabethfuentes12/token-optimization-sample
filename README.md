# Token Economics for Python Agents: 3-Hour Hands-On Tutorial

**Build better AI agents in Python: the harness makes answers more deterministic, and saves tokens when it applies.**

The harness is the code around the model: pointers, tool filters, hooks, guards, validators and typed decisions. This tutorial teaches nine small harness techniques, and for each one it measures what changed: correctness first, tokens second. Every claim in this repository comes from a saved run. Where the harness costs tokens (modules 04 and 08) or saved nothing (module 03 debounce, module 07 routing), the README says so.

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

### On OpenAI gpt-4o-mini (2026-12-13), this phase

`gpt-4o-mini` through OpenAI, strands-agents 1.69.0, tokens reported by the provider (MEASURED). Temperature 0 unless a row says otherwise. Records are in [docs/validation-results/](docs/validation-results/); N, caveats and file names are in [docs/validation-plan.md](docs/validation-plan.md) and in each module README.

**Module 01, context (N=3).** The query asks for the number of ERROR events in 200 log events. The true answer is computed in Python (54).

| Variant | Who counts | Mean total tokens | Correct |
|---|---|--:|--:|
| naive (full JSON in context) | the model | 35,651 | 0/3 |
| manual pointer (`agent.state`) | Python | 980 | 3/3 |
| native `ContextOffloader` | the model | 31,064 | 0/3 |
| selective tool (`count_errors_by_service`) | Python | 441 | 3/3 |

Caveat: two of the three naive runs failed with `MaxTokensReachedException`, so the naive mean mixes failed runs. The native `ContextOffloader` did not save tokens here because the question needs every event and the model read the data back. One model, one seed, one query.

**Module 02, tool selection (N=3, 10 tuned and 9 held-out questions).**

| Variant | Tuned set | Held-out set | Mean tokens per request |
|---|--:|--:|--:|
| all 33 tools | 27/30 | 27/27 | 2,410 |
| hook, top-3 (`SemanticToolHook`) | 27/30 | **15/27** | 388 |
| typed decision, 1 tool (`LLMDecisionToolHook`) | 27/30 | 27/27 | 259, plus the decision call (usage not reported) |

Caveat: the repeats gave the same answers, so this is 19 questions, not 57. The hook saved tokens and lost accuracy on questions it was not tuned on: the right tool was not in its top 3. With all 33 tools this model picked the right tool on every held-out question.

**Module 03, reasoning loops (N=3, seeded prices, the owner's source prompt).**

| Scenario | Executed calls (mean) | Blocked | Tokens (mean) | Answer complete |
|---|--:|--:|--:|--:|
| ambiguous, no hook | 6.7 | 0 | 2,343 | 3/3 |
| `DebounceHook(window_size=3)` | 6.7 | 0 | 2,359 | 3/3 |
| `DebounceHook(window_size=6)` | 5 | 1.3 | 2,380 | 3/3 |
| clear SUCCESS/FAILED states | 2 | 0 | 502 | 3/3 |
| `LimitToolCounts(2 per tool)`, three cities | 4 | 2 | 1,033 | 1/3 |

The loop reproduced, and **the debounce hook saved nothing**: window 3 blocked 0 calls because the loop alternates two tools, and window 6 blocked calls but did not lower the mean tokens. Fixing the tool (clear states) used about a fifth of the tokens with no hook. The hard limit capped cost at 4 calls and cut task completeness to 1/3: a cost ceiling and a finished task trade against each other.

**Module 04, async handles (N=3 per row).** Tokens are the mean over 3 runs.

| Scenario | Sync tool | Handle, `wait_seconds=0` | Handle, `wait_seconds=10` |
|---|---|---|---|
| ok (job takes 10 s) | 861 tokens, 3/3 | 10,387 tokens, 11.3 polls, 3/3 | 1,529 tokens, 1 poll, 3/3 |
| hang (never finishes) | 870 tokens, 3/3 (20 s caller timeout) | 16,221 tokens, **0/3** | 3,265 tokens, 3/3 |

The handle gives a response in about 2 s, but it **costs tokens** because every poll is a model turn, and with `wait_seconds=0` the agent gave up on a hung job without seeing `TIMED_OUT` (0/3). `wait_seconds=10` fixed that and cut tokens. The result does not arrive sooner. For one unresponsive call, a caller-side timeout was simpler and cheaper.

**Module 05, cost report (N=3).** Naive 3,960 tokens (3/3 correct on id and price), lean 586 (3/3), cheapest 463 (3/3). Caveat: at temperature 0 the runs were identical, so this shows the saving, not the spread. The `cheapest` variant cannot answer a different question (see the exercise).

**Module 06, second model and spread.** Same task as module 05.

| Model | Temperature | N | naive (min-max) | lean (min-max) | cheapest (min-max) | Correct |
|---|--:|--:|--:|--:|--:|--:|
| `gpt-4o-mini` | 0.7 | 5 | 3,959-3,967 | 580-586 | 456-465 | all |
| `gpt-4o` | 0 | 3 | 3,959-3,959 | 578-584 | 460-460 | all |

With sampling on, the spread is a few tokens and the ranges do not come near each other. Both models answered every naive run correctly, so on this task the data supports a token saving, not "the harness beats a bigger model". Both are OpenAI models; this says nothing about model size in general.

**Module 07, routing (N=3 passes over 24 labeled requests; labels not owner-reviewed).**

| Router | Correct | Under-routed | Over-routed | Uncertain, escalated |
|---|--:|--:|--:|--:|
| `llm` on gpt-4o-mini (uncertainty ON) | 39/72 | 0 | 33 | 21 |
| always large | 33/72 | 0 | 39 | n/a |

The router never sent a hard request to the small model, but it sent 33 of 39 easy ones to large. In the real branch (small to `gpt-4o-mini`, large to `gpt-4o`, six requests, N=3) the router sent all six to large, so **routing saved nothing**: always `gpt-4o-mini` 18/18 and 14,594 tokens, always `gpt-4o` and routed 18/18 and 14,318 gpt-4o tokens. The routing call's own tokens are "not reported" (the backend returns no usage), not 0. Six requests is a smoke test. The rule router's 24/24 was written while reading the labels, so it is a fit, not a result.

**Module 08, validate and verify (N=5 runs of 6 tasks per variant).**

| Variant | Invalid calls that reached the tool | Valid bookings saved (max 10) | False "booked" claims | Tokens per run (mean) | Runs with all 6 tasks right |
|---|--:|--:|--:|--:|--:|
| baseline | 7 | 5 | 17 | 2,980 | 0/5 |
| gate (before the tool) | 0 | 5 | 10 | 3,013 | 0/5 |
| gate + verifier (after the tool) | 0 | 10 | 0 | 3,986 | 5/5 |

The gate stopped every invalid call at no extra token cost. The verifier fixed the lying tool and brought false claims to 0, and it **cost about 1,000 more tokens per run**. Correctness went up and tokens went up. Caveat: six tasks written for this module, and the tool failures are injected, not observed in a real API.

**Open models cost no tokens, so what is the saving?** A local model has no per-token price, but the token counts are real: a metered API bills for them, and fewer input tokens also means lower latency. Convert a measured record with your provider's prices: `python scripts/tokens_to_cost.py <record.json> --price-in <USD/Mtok> --price-out <USD/Mtok>`, or set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` for module 05. That gives an estimate from measured counts, not a bill.

### Earlier run on an open model (qwen2.5:3b and 7b, 2026-12-11 and 12)

Ollama 0.40.22, CPU sandbox, temperature 0, tokens reported by the server. These are the earlier open-model runs. They are kept because they are real records, but several used different data, questions or scoring than the table above, so **do not compare the two tables row by row**.

| Module | Harness change | Tokens | Correct | Comparable with the gpt-4o-mini table? |
|:-:|---|---|---|---|
| 01 | pointer instead of raw JSON | 19,070 to 2,284, N=3 | 0/3 to 3/3 | No: unseeded generator, different data. Needs `num_ctx` 32768 |
| 02 | top-3 tools instead of all 33 | mean input 3,590 to 533, 10 questions x 3 | right tool 24/30 in both | No: tuned questions only, different stub tools |
| 03 | debounce and limit hooks | no saving shown | | No: different prompt; the loop did not reproduce on 3b (N=1) |
| 04 | async handle | 965 to about 4,354 (more), N=3 | blocking 3/3, handle 2/3 | No: looser correctness check, one scenario |
| 05, 06 | lean tool output | 3b: 4,700 to 874; 7b: 5,638 to 874, N=5 | 0/5 to 5/5 on both | No: id-only check; 7b naive prompt hit Ollama's 4096 context |
| 07 | decider E2B v2, 24 labeled requests x 3 | 69/72 correct (3 under-routed) | | Yes: same 24 labels. `LLMDecisionModel` on 3b was 41/72 |

On those runs, the lean tool output moved a 3B and a 7B model from 0/5 to 5/5, and the 3B model with it answered correctly where the 7B model without it did not. That is one model family, one scenario, one machine, and the 7B naive run was truncated by the context limit. On `gpt-4o-mini` and `gpt-4o` the naive variant was already correct, so that result does not carry over. Run the same protocol on your model ([module 06](modules/06-open-model-lab/)).

## Which model does it use?

**This phase: OpenAI `gpt-4o-mini`, tested.** Every notebook and live script was run on it (module 06 also on `gpt-4o`). Put `OPENAI_API_KEY` in `.env`; `LLM_PROVIDER=openai` is the default and `get_model()` builds the model. A live run of all modules costs a few cents; see [docs/credits.md](docs/credits.md).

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

Each `DEEP_DIVE.md` keeps the author's earlier results for reference. Model output varies between runs and providers, so run each comparison more than once (`python modules/05-observability-and-cost/run_cost_report.py --runs 3`) and report the spread, not one number. Executed notebooks keep their outputs as a fallback for the room.

## Repository layout

```text
src/token_lab/        shared helpers: get_model, token counting, pointer store, debounce guard, tool selector,
                      validation records, per-module helpers (m01 to m04), validate.py (module 08 rules)
modules/              00 to 08, each with README and an offline part (07: rule router; decider optional)
solutions/            exercise solutions (tested)
tests/                offline tests, no network
scripts/              check_setup.py, tokens_to_cost.py
docs/                 open-models, validation plan, credits, instructor guide, sources, PyCon notes, images
requirements.txt      what attendees install; requirements-dev.txt adds pytest and matplotlib
```

## FAQ

**Do I need a paid API key?** Not for the offline parts of modules 00, 01, 03, 04 and 07 (the rule router). The live parts were tested on OpenAI `gpt-4o-mini`, which needs a key. Open models through Ollama are the next phase. Whether credits are available: [docs/credits.md](docs/credits.md).

**Does the harness always save tokens?** No. It always makes a check or a choice repeatable, and it saves tokens when it applies. It cost tokens in module 04 (polling) and module 08 (the verifier's retry), and saved nothing in module 03 (debounce) and module 07 (routing sent every request to the large model).

**Why not use a framework-specific token counter?** The provider's usage (`event_loop_metrics`, `usage_from_result`) is the most reliable; `count_tokens` is only for estimates before a call. When a backend reports no usage, the tables say "not reported", never 0.

**Can I run the tests?** `pip install -r requirements-dev.txt`, then `python -m pytest -q`. The offline suite takes a few seconds.

**Where is the proposal text for PyCon?** Not here on purpose. See [docs/pycon-notes.md](docs/pycon-notes.md) for requirements and a checklist; the proposal must be written by the author.

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
