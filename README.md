# Build a Token-Efficient, Reliable AI Agent Harness in Python

[![Python](https://img.shields.io/badge/Python-3.10+-green.svg)](https://python.org) [![License: MIT-0](https://img.shields.io/badge/License-MIT--0-blue.svg)](LICENSE) [![Model](https://img.shields.io/badge/Model-OpenAI%20default%20%7C%20any%20OpenAI--compatible%20server-412991.svg)](docs/open-models.md)

A harness is the code around the model: pointers, tool filters, hooks, validators and typed decisions. This repository is the companion code for a hands-on tutorial that builds ten small harness pieces in Python and measures each one, correctness first and tokens second. Every module has an offline part that needs no key and a live part that was measured on OpenAI `gpt-4o-mini`. Every claim comes from a saved evaluation record, including the results where the harness cost tokens or changed nothing.

> Sample code, provided "as is" and not officially supported by Amazon. It uses [Strands Agents](https://strandsagents.com/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) and, optionally, [Amazon Bedrock](https://aws.amazon.com/bedrock/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el). The patterns are framework independent in principle, but only Strands was tested.

## What is an agent harness?

```mermaid
flowchart LR
    U["User request"] --> R{"Router, module 07: RuleRouter or LLMRouter"}
    R -->|small| MS["gpt-6-luna"]
    R -->|large| ML["gpt-6.2-sol"]
    subgraph H["Harness: code around the model"]
        B1["BeforeInvocationEvent: SemanticToolHook, FallbackToolHook, LLMDecisionToolHook (02), DebounceHook.reset (03)"]
        B2["BeforeToolCallEvent: DebounceHook, LimitToolCounts (03), BookingGate (08), sets event.cancel_tool"]
        T["Tools run in Python: pointer tools and agent.state (01), search_flights_lean (05), start_long_job and check_job_status (04), hotel_query on HotelStore (09)"]
        B3["AfterToolCallEvent: BookingVerifier checks BookingLedger (08)"]
        B1 --> B2 --> T --> B3
    end
    MS --> H
    ML --> H
    H --> A["Answer"]
    A --> G["Grader in Python, truth computed from the seed"]
    H -. "usage_from_result: MEASURED tokens" .-> S["token_lab.stats: Wilson, McNemar, cluster bootstrap by seed"]
    G --> S
    S --> REC[("docs/validation-results/*.json")]
```

## What will I learn?

| Technique | Baseline -> harness, correct k/n (95% Wilson) | Tokens, harness / baseline | Verdict |
|---|---|---|---|
| [01](modules/01-context-overflow/) manual pointer in `agent.state` | 1/30 (1% to 17%) -> 30/30 (89% to 100%) | 0.0265 | more correct, fewer tokens |
| [05](modules/05-observability-and-cost/) lean tool output | 28/36 (62% to 88%) -> 36/36 (90% to 100%) | 0.123 | more correct, fewer tokens |
| [09](modules/09-graph-instead-of-guessing/) graph tool vs vector RAG | 42/72 (47% to 69%) -> 72/72 (95% to 100%) | 0.303 | more correct, fewer tokens |
| [08](modules/08-validate-and-verify/) gate + verifier | 25/75 (24% to 45%) -> 75/75 (95% to 100%) | 1.29 | more correct, more tokens |
| [02](modules/02-tool-selection/) top-3 tool filter, no fallback | 38/41 (81% to 97%) -> 18/41 (30% to 59%) | 0.15 | less correct, fewer tokens |
| [01](modules/01-context-overflow/) native `ContextOffloader` | 1/30 (1% to 17%) -> 0/30 (0% to 11%) | 1.09 | no detectable change, more tokens |
| [03](modules/03-reasoning-loops/) `DebounceHook` window 3 | 26/30 (70% to 95%) -> 28/30 (79% to 98%) | 1.03 | no detectable change |
| [04](modules/04-mcp-async/) async handle, `wait_seconds=0`, scenario `hang` | 12/12 (76% to 100%) -> 12/12 (76% to 100%) | 160 | no detectable change, more tokens |

The harness moves counting, comparison and outcome checks into code. It saves tokens when the code also shrinks what the model reads, and it costs tokens when it adds checks or polling. Every comparison, with McNemar p, the seed-level sign test and record links, is in [docs/results.md](docs/results.md), which is generated from the records.

`ContextOffloader` is deprecated in Strands and removed in v2.0.0. Module 01 now also has a `context_manager` variant, its GA replacement (`Offload.truncate` plus an archive and `retrieve_context`). It has no evaluation record yet, so it has no row above (TODO: one live run of module 01).

## How do I run it?

You need Python 3.10 or newer.

```bash
git clone https://github.com/elizabethfuentes12/token-optimization-sample.git
cd token-optimization-sample
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .                                       # token_lab helpers, standard library only
python scripts/check_setup.py                          # offline checks
python modules/01-context-overflow/offline_demo.py     # first offline demo, no key
```

For the notebooks and live demos, run `pip install -r requirements.txt` (pinned versions), `cp .env.example .env` and put `OPENAI_API_KEY` in `.env` (`.env` is git-ignored; an exported variable wins). `python scripts/check_setup.py --live` makes one tiny model call. For the tests, run `pip install -r requirements-dev.txt && python -m pytest -q` (offline, no key).

## Which model and key does it need?

OpenAI `gpt-6-luna` is the default (OpenAI retires `gpt-4o` and `gpt-4.1` on 2027-01-14). The recorded results were measured on `gpt-4o-mini` (module 06 also on `gpt-4o`) and are kept as history, not re-run. The framework is model agnostic: `token_lab.get_model()` builds the model from `LLM_PROVIDER`, so Ollama, vLLM, llama.cpp, Hugging Face TGI, any OpenAI-compatible server and Amazon Bedrock work by changing `.env`. Local models are supported in code but not yet measured. Setup, context sizes and laptop model tiers: [docs/open-models.md](docs/open-models.md). Rerun costs: [token budget](docs/results.md#token-budget-of-the-records).

## Where do I start?

| Block | Modules | What you do |
|---|---|---|
| A. What a harness is and how to measure it | [00 setup](modules/00-setup-and-token-basics/), [05 cost report](modules/05-observability-and-cost/) | Count tokens, run one task with three tool outputs, label MEASURED against ESTIMATE |
| B. Show the model less | [01 context overflow](modules/01-context-overflow/), [02 tool selection](modules/02-tool-selection/), [09 graph instead of guessing](modules/09-graph-instead-of-guessing/) | Keep big data out of the context, send only the tools a request needs, ask a graph instead of making the model count chunks |
| C. Decide and check in code | [03 reasoning loops](modules/03-reasoning-loops/), [08 validate and verify](modules/08-validate-and-verify/), [07 decision routing](modules/07-decision-routing/), [04 MCP async handles](modules/04-mcp-async/) | Guard calls, validate arguments, verify results, route on a typed decision, hand back slow jobs |
| D. Prove it and apply it | [06 second model and sampling](modules/06-open-model-lab/), then your own agent | Repeat a comparison on a second model with sampling on, then apply one technique to your agent |

Suggested order: 00, 05, 01, 02, 09, 03, 08, 07, 04, 06. You should be able to write Python classes, use a virtual environment and have called an LLM API with tool calling once. Each module README has an idea, an offline experiment, a live experiment and an exercise (solutions in [solutions/](solutions/)). Modules 05 and 06 need a key. Module 04 needs `requirements.txt` and module 09 needs `relate-db`. To teach this as a 3-hour session, see the [teaching guide](docs/instructor-guide.md).

## How do I know a result is real?

Seeds generate the inputs, every variant runs the same trials (paired), and the correct answer is computed in Python, never by a model. Success is k/n with a 95% Wilson interval, tested with exact McNemar and a seed-level sign test. Tokens are provider-reported (MEASURED) and compared as a ratio of sums with a cluster bootstrap by seed. Anything tuned is also checked on held-out data, and a claim of determinism needs at least 5 repetitions per seed above temperature 0. Otherwise the text says "no detectable change". Full rules and known limits: [docs/evaluation-standard.md](docs/evaluation-standard.md). Records and open items: [docs/validation-plan.md](docs/validation-plan.md). History: [docs/CHANGELOG.md](docs/CHANGELOG.md).

## What is in this repository?

```text
src/token_lab/   shared helpers: get_model, token counting, hooks helpers, stats (Wilson, McNemar, bootstrap), per-module graders
modules/         00 to 09: README, offline part, live notebook or script, exercise
solutions/       exercise solutions (tested)
tests/           offline tests, no network, no key
scripts/         check_setup.py, make_results.py (generates docs/results.md), restat.py, seed_sign_test.py, tokens_to_cost.py
docs/            evaluation standard, results (generated), validation plan, records, open models, teaching guide, sources
```

## Contributing

Contributions are welcome. See [CONTRIBUTING](CONTRIBUTING.md) for more information.

## Security

If you discover a potential security issue in this project, notify AWS/Amazon Security via the [vulnerability reporting page](https://aws.amazon.com/security/vulnerability-reporting/). Please do **not** create a public GitHub issue. See [SECURITY.md](SECURITY.md).

## License

This library is licensed under the MIT-0 License. See the [LICENSE](LICENSE) file for details.
