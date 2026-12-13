# Token Economics for Python AI Agents: 3-Hour Hands-On Tutorial

Build a harness that controls an AI agent in code, and measure what it changes: keep big data out of the context window, send only the tools a request needs, guard against reasoning loops, avoid blocking MCP tools. Every module runs offline first, then against a small free open model on your laptop (`qwen2.5:3b` on Ollama) or OpenAI. No AWS service is required. Each claim in this repository comes from a saved run; where a technique did not help, it says so.

> Code in this repository is provided "as is" and is not officially supported by Amazon. This sample works with [Strands Agents](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) and, optionally, [Amazon Bedrock](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). The patterns apply to LangGraph, PydanticAI, AutoGen and other agent frameworks.

[![Python](https://img.shields.io/badge/Python-3.10+-green.svg)](https://python.org) [![License: MIT-0](https://img.shields.io/badge/License-MIT--0-blue.svg)](LICENSE) [![Model](https://img.shields.io/badge/Model-OpenAI%20default%20%7C%20Ollama%20%7C%20vLLM%20%7C%20llama.cpp-412991.svg)](docs/open-models.md)

**Audience: advanced.** You should be comfortable with Python (async, decorators, typing, virtual environments), have called an LLM API with tool calling before, and know what a token and a context window are. The tutorial does not teach those basics. It teaches how to measure and cut token cost, with stretch exercises for those who finish early.

This repository consolidates the token-economics work published across the author's public repositories (see [docs/sources.md](docs/sources.md)) into one structured tutorial. It is designed for a 3-hour, instructor-led or self-paced session.

---

## Modules

| # | Module | Problem it solves | Minutes | Offline part | Live part |
|:-:|--------|-------------------|--------:|:------------:|:---------:|
| 00 | [Setup and token basics](modules/00-setup-and-token-basics/) | You cannot cut what you do not measure | 15 | yes | 1 call |
| 01 | [Context overflow](modules/01-context-overflow/) | A tool result of hundreds of KB is billed on every later call | 25 | yes | yes |
| 02 | [Tool selection](modules/02-tool-selection/) | 33 tool definitions are sent with every request | 25 | yes | yes |
| 03 | [Reasoning loops](modules/03-reasoning-loops/) | Retries re-send the whole conversation | 25 | yes | yes |
| 04 | [MCP async handles](modules/04-mcp-async/) | A slow MCP tool blocks the agent and invites retries | 20 | yes | yes |
| 05 | [Cost report capstone](modules/05-observability-and-cost/) | Prove a saving with measured tokens and a correctness check | 20 | no | yes |
| 06 | [Open-model benchmarking lab](modules/06-open-model-lab/) | A claim is only real if the gap beats run-to-run spread on a model you can name | 20 | no | yes |
| 07 | [Decision routing](modules/07-decision-routing/) | Every request goes to the large model, even one-lookup requests | 20 | yes | yes (laptop) |

The thread through all modules: control the agent in code (pointers, tool filters, guards, typed decisions), not with longer prompts. Strands features for that are listed in [docs/strands-harness-features.md](docs/strands-harness-features.md).

A 10-minute break sits between modules 02 and 03. Full schedule, buffers and connectivity plan: [docs/instructor-guide.md](docs/instructor-guide.md).

## How do I get started?

You need Python 3.10 or newer. The offline parts need nothing else.

```bash
git clone https://github.com/elizabethfuentes12/token-optimization-sample.git
cd token-optimization-sample
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .                                       # standard library only
python scripts/check_setup.py                          # offline checks
```

For the live agent demos:

```bash
pip install -r requirements.txt
cp .env.example .env                                   # .env is git-ignored; never commit it
```

Then put your OpenAI key in `.env` as `OPENAI_API_KEY=...` (or run `export OPENAI_API_KEY=...` in your shell; a real environment variable wins over `.env`). Do not paste the key into notebooks, slides or chat.

```bash
python scripts/check_setup.py                          # says clearly if the key is missing; never prints it
python scripts/check_setup.py --live                   # one tiny model call (costs a fraction of a cent)
```

No key? Every module still has an offline part, and `LLM_PROVIDER=ollama` runs the live parts on a free local model. Whether attendees can get credits is covered in [docs/credits.md](docs/credits.md). Verified status and every record: [docs/validation-plan.md](docs/validation-plan.md).

## What do the measurements show?

All on `qwen2.5:3b` unless noted, Ollama 0.40.22, CPU sandbox, temperature 0, tokens reported by the server. Details, N, caveats and the JSON records are in [docs/validation-plan.md](docs/validation-plan.md).

| Module | Harness change | Tokens | Correct | Caveat |
|:-:|---|---|---|---|
| 01 | pointer instead of raw JSON in context | 19,070 to 2,284 (8.3x fewer), N=3 | 0/3 to 3/3 | needs `num_ctx` 32768; 3b only |
| 02 | top-3 tools instead of all 33 | mean input 3,590 to 533 (6.7x fewer), 10 questions x 3 | right tool 24/30 in both | per-question gains and losses |
| 03 | debounce and limit hooks | no saving shown | | **partial**: the loop did not reproduce on 3b (N=1); hook mechanism covered by an offline scripted-model test only |
| 04 | async handle instead of a blocking tool | 965 to about 4,354 (**more**), N=3 | blocking 3/3, handle 2/3 | saves tool blocking time (15 s to 0.01 s), not tokens |
| 05, 06 | lean tool output | 3b: 4,700 to 874; 7b: 5,638 to 874, N=5 each | 3b 0/5 to 5/5; 7b 0/5 to 5/5 | naive prompt hit Ollama's 4096 default context on the 7b run |

**What this supports, and what it does not.** In modules 05 and 06 the same harness change helped a 3B and a 7B model, and the 3B model with the harness answered correctly where the 7B model without it did not. Module 02 kept the right-tool count while sending 6.7x fewer input tokens. That is evidence that a well-built harness can matter more than a bigger model for these tasks. It is not proof that model size does not matter: it is one model family, a handful of scenarios, one machine and no larger models. Run the same protocol on your model ([module 06](modules/06-open-model-lab/)).

**Open models cost no tokens, so what is the saving?** A local model has no per-token price, but the token counts are real: they are what a metered API (OpenAI, Bedrock and others) would bill, and fewer input tokens also means lower latency. Convert a measured record with your provider's prices: `python scripts/tokens_to_cost.py <record.json> --price-in <USD/Mtok> --price-out <USD/Mtok>`, or set `PRICE_IN_PER_MTOK` and `PRICE_OUT_PER_MTOK` for module 05. No metered model was run here, so this is an estimate from measured counts, not a measured bill.

## Which model does it use?

The model is not the point of the tutorial, so the live parts use the smallest model that worked in our runs: `qwen2.5:3b` on Ollama. This repository does not ship or publish any model; you download it yourself:

```bash
ollama pull qwen2.5:3b        # 1.9 GB download; runner used about 2.3 GB RAM at 4096 context (3.3 GB at 32768), measured
ollama pull qwen2.5:7b        # optional, 4.7 GB, to compare model sizes
```

**Ollama context:** the default is 4096 tokens. Module 01's naive agent needs 32768 (`OLLAMA_CONTEXT_LENGTH=32768 ollama serve`), otherwise the server truncates the prompt. See [docs/open-models.md](docs/open-models.md#smallest-model-download-and-context-size).

OpenAI `gpt-4o-mini` is the default external provider (`OPENAI_API_KEY` in `.env`). Laptop tiers and sizes: [docs/open-models.md](docs/open-models.md#laptop-model-tiers).

| Provider | `.env` |
|----------|--------|
| OpenAI (default external) | `LLM_PROVIDER=openai` and `OPENAI_API_KEY=...` |
| Ollama (recommended laptop model) | `LLM_PROVIDER=ollama` and `LLM_MODEL=qwen2.5:3b` |
| vLLM, llama.cpp, Hugging Face TGI, any OpenAI-compatible server | see [docs/open-models.md](docs/open-models.md) |
| Amazon Bedrock (optional, not used by any module by default) | `LLM_PROVIDER=bedrock` (uses AWS credentials) |

## How is each module structured?

1. **Idea** (5 minutes): the problem and the fix, with the source paper or repository.
2. **Offline experiment**: pure Python, no key, no cost, no network.
3. **Live experiment**: the same comparison with a real agent. Tokens come from `result.metrics` and are labelled MEASURED. Pre-call numbers from `count_tokens` are labelled ESTIMATE.
4. **Exercise**: one task, with a solution in [solutions/](solutions/) to check afterwards.

## What does it mean when the numbers differ from the old READMEs?

Each `DEEP_DIVE.md` keeps the author's earlier results for reference. Model output varies between runs and providers, so run each comparison more than once (`python modules/05-observability-and-cost/run_cost_report.py --runs 3`) and report the spread, not one number.

## Repository layout

```text
src/token_lab/        shared helpers: get_model, token counting, pointer store, debounce guard, tool selector, validation records
modules/              00 to 07, each with README and an offline part (07: rule router; decider optional)
solutions/            exercise solutions (tested)
tests/                offline tests, no network
scripts/check_setup.py
docs/                 open-models, validation plan, credits, instructor guide, sources, PyCon notes, images
```

## FAQ

**Do I need a paid API key?** No. Every module has an offline part, and the live parts run on open models through Ollama or another OpenAI-compatible server. OpenAI is the default for live parts: set `OPENAI_API_KEY` in `.env`.

**Are credits available for attendees?** None are confirmed. See [docs/credits.md](docs/credits.md) for what was checked and the recommended plan.

**Why not use a framework-specific token counter?** `result.metrics.accumulated_usage` is provider-reported and the most reliable; `count_tokens` is only for estimates before a call.

**Can I run the tests?** `pytest` runs the offline suite in about a second.

**Where is the proposal text for PyCon?** Not here on purpose. See [docs/pycon-notes.md](docs/pycon-notes.md) for requirements and a checklist; the proposal must be written by the author.

## Contributing

Contributions are welcome! See [CONTRIBUTING](CONTRIBUTING.md) for more information.

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](http://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue.

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
