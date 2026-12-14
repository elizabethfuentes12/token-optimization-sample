# Using open models instead of OpenAI

Every module calls `token_lab.get_model()`. The provider comes from `.env`, so no code changes are needed. OpenAI (`gpt-4o-mini`) stays the default external provider because it needs only an API key. **For live content in the room, prefer a model that runs on the attendee's laptop:** it is free, works without conference Wi-Fi, and keeps before/after comparisons on one machine. The recommended open-model default is `qwen2.5:3b` on Ollama, the open chat model this repository has run for real.

## Quick table

| `LLM_PROVIDER` | Server | Default endpoint | Notes |
|----------------|--------|------------------|-------|
| `openai` | OpenAI API | api.openai.com | Needs `OPENAI_API_KEY`. Paid |
| `ollama` | [Ollama](https://ollama.com) | `http://localhost:11434/v1` | Recommended laptop path. Default model `qwen2.5:3b`. `ollama pull qwen2.5:3b` once, then work offline |
| `vllm` | [vLLM](https://docs.vllm.ai) | `http://localhost:8000/v1` | GPU server. Set `LLM_MODEL` to the exact model it serves |
| `llamacpp` | [llama.cpp](https://github.com/ggml-org/llama.cpp) `llama-server` | `http://localhost:8080/v1` | Runs GGUF models on CPU |
| `hf` | Hugging Face TGI or an Inference Endpoint | set `LLM_BASE_URL` | Uses the OpenAI-compatible Messages API; token in `LLM_API_KEY` |
| `openai_compatible` | Any other server | set `LLM_BASE_URL` | LM Studio, LiteLLM proxy, a company gateway |
| `bedrock` | Amazon Bedrock | AWS credentials | Optional. No key in `.env` |

## Laptop model tiers

Download sizes come from the [Ollama library tag pages](https://ollama.com/library) and the Hugging Face model card, read on 2026-12-12. For Gemma 4, Ollama shows a range (for example 4.6 GB to 7.5 GB); that is Ollama's own size and usage figure, not a RAM measurement made here. Only the rows marked as measured have a number from this repository, and only on the sandbox described below. The earlier RAM figures for `qwen2.5:3b` are marked not verified (no saved record stores them).

| Tier | Model | Download | Tools (per Ollama library) | Measured here | Use it for |
|---|---|--:|:-:|---|---|
| Tiny | `llama3.2:1b` | 1.3 GB | yes | no | old laptops; expect more loops and wrong tools |
| **Small (default)** | **`qwen2.5:3b`** | **1.9 GB** | yes | **yes, earlier exploratory runs only** (modules 01 to 06 and the module 07 LLM router, N=3 to N=5, before the rework; see validation-plan). The reworked modules are not re-run here | every live part |
| Small | `llama3.2` (3B) | 2.0 GB | yes | no | a second model for module 06 |
| Medium | `gemma4:e2b` | 4.6 GB to 7.5 GB | yes (native function calling, per the library page) | no | better tool use on a 16 GB laptop |
| Medium | `gemma4:e4b` | 6.6 GB to 9.5 GB | yes | no | the larger edge model |
| Decision model | `StrandsAgents/strands-decider-E2B-gemma4-v2-2611` (Hugging Face, not Ollama) | 10.3 GB (bf16) | not a chat model | **yes**: module 07 on CPU, peak resident memory 4.2 GB | routing, classification, guardrail checks |

Anything bigger (Gemma 4 26B and 31B, Qwen 2.5 14B and up, every decider above E2B) is a workstation or GPU-server model, not an attendee-laptop model. The decider model card lists E4B for one 40 GB GPU and the larger sizes for 48 to 80 GB GPUs.

**Sandbox used for every measurement in this repository:** a Linux x86_64 container with 8 vCPUs (Intel Xeon Platinum 8488C), 30 GB RAM and no GPU. It is not a laptop. Laptop timings will differ; memory needs should be close for the same files, but that was not measured on a laptop.

## Smallest model: download and context size

The tutorial is about the harness, so it uses the smallest model that worked in our runs. Nothing here publishes a model; you pull it from the Ollama library.

| Model | Download | RAM | Use |
|---|--:|---|---|
| `qwen2.5:3b` | 1.9 GB | not verified: earlier notes gave about 2.3 GB at 4096 context and about 3.3 GB at 32768, but no saved record stores those figures, so do not rely on them. Check `ollama ps` on your laptop | the default for every live part |
| `qwen2.5:7b` (optional) | 4.7 GB | not measured | compare model sizes (modules 05 and 06) |

**Context size.** Ollama defaults to 4096 tokens and truncates longer prompts without an error. Module 01's naive agent sends about 19,000 tokens, and module 05/06's naive variant about 4,300, so set the context before you trust a "naive is wrong" result:

```bash
OLLAMA_CONTEXT_LENGTH=32768 ollama serve              # for the whole server
ollama ps                                             # the CONTEXT column shows what the loaded model uses
# or bake it into a model variant (verified to load with CONTEXT 32768):
printf 'FROM qwen2.5:3b\nPARAMETER num_ctx 32768\n' > Modelfile
ollama create qwen2.5:3b-32k -f Modelfile             # then LLM_MODEL=qwen2.5:3b-32k
```

The OpenAI-compatible endpoint this repository uses has no per-request context setting here, so it is set on the server or the model. `scripts/check_setup.py` prints this reminder when `LLM_PROVIDER=ollama`.

## From open-model tokens to a metered bill

An open model has no per-token price, so the records in [validation-plan.md](validation-plan.md) are in tokens. Those counts are what a metered API would bill, so the same harness change lowers the bill there and also lowers latency. `python scripts/tokens_to_cost.py <record.json> --price-in <USD per Mtok> --price-out <USD per Mtok>` multiplies the recorded input and output tokens by prices you copy from the provider's pricing page (none are hard-coded). Different models tokenize the same text differently, so treat it as an estimate. No metered model was run for this repository.

## Ollama in three commands

```bash
ollama pull qwen2.5:3b
printf 'LLM_PROVIDER=ollama\nLLM_MODEL=qwen2.5:3b\n' > .env
python scripts/check_setup.py --live
```

## Things that differ with open models

1. **Tool calling.** The agent demos need a model and a server that support tool calls. Pick a tool-capable model. For vLLM you usually must enable tool calling when you start the server (see the vLLM docs for `--enable-auto-tool-choice` and a tool-call parser). For `llama-server`, check the docs for the `--jinja` chat template option.
2. **Usage numbers.** Strands reads token usage from the server response. If a server does not return usage, `totalTokens` prints 0. Use `count_tokens` estimates for that run and label them as estimates. In module 07, `LLMDecisionModel` on Ollama returned no usage, so that row has no token claim.
3. **Results will differ.** Small models loop more, pick wrong tools more often and answer less consistently. That is useful for Modules 02 and 03, but do not compare absolute token counts across providers. Compare before and after on the same provider.
4. **Temperature.** `LLM_TEMPERATURE` defaults to 0 so your before/after runs are as repeatable as the server allows.

## Strands decision models (Strands Decider)

Verified from the [E2B v2 model card](https://huggingface.co/StrandsAgents/strands-decider-E2B-gemma4-v2-2611), the [strands-decider repository](https://github.com/strands-labs/strands-decider), the [Strands SDK decision-model docs](https://strandsagents.com/docs/user-guide/sdk/decision-models/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el) and the installed packages `strands-decider 0.4.0` and `strands-agents 1.69.0`:

- **What it is.** A decision model, not a chat model. You send a `state` (text) and typed questions: `choice` (2 to 255 options), `noul` (yes/no) or `score` (2 to 10 ordered levels). One forward pass returns a probability per option and a calibrated confidence. It generates no text. The card lists model routing, tool selection and argument checking, guardrails, evaluation and triage as direct uses.
- **Models.** Official repos in the [StrandsAgents organization](https://huggingface.co/StrandsAgents): v1 `strands-decider-E2B-gemma4-v1-2610` (also in the `amazon` organization with the same name), and v2 `strands-decider-E2B-gemma4-v2-2611`, `-E4B-gemma4-v2-2611`, `-12B-gemma4-v2-2611`, `-26B-A4B-gemma4-v2-2611`, `-31B-gemma4-v2-2611`. Fine-tunes of `google/gemma-4-*-it`. A community 4-bit quantization of the 26B-A4B exists (`Broadnet/strands-decider-26B-A4B-gemma4-v2-2611-bnb-4bit`); it is unofficial and was not checked.
- **Size and hardware (model card).** E2B v2: 2.3B effective parameters (5.1B with embeddings), 10.3 GB of bf16 weights, "one GPU with 24 GB of memory", and "This size also runs on a CPU, more slowly". E4B v2: 16 GB of weights, one 40 GB GPU.
- **License.** Apache-2.0 (model and code).
- **How to load it.** `pip install strands-decider` (pulls torch and transformers), then `strands_decider.decision.load_decision_engine(repo_or_path, device="cpu")` and `engine.evaluate(Request)`; or `strands-decider ask ...` on the command line; or `strands-decider serve ... --port 8000` for an HTTP endpoint (`POST /v1/systemone`, binds to 127.0.0.1, no authentication).
- **Strands SDK integration.** `strands.decisions` exposes `DecisionModel`, `LLMDecisionModel` (wraps any `Model`, such as `get_model()`, with one forced structured-output call), `SageMakerDecisionModel` (a decider on a SageMaker endpoint) and `DecisionsAPIDecisionModel` (decisionapi.net, `JEV_API_KEY`). strands-agents 1.69.0 has no class that loads the local Hugging Face weights, so module 07 calls `strands-decider` directly. `strands.models.routing` has `ModelRouter` and `ClassifierStrategy`; the package docstring calls this API provisional.

Measured in this repository (module 07, sandbox above, N=3): see [validation-plan.md](validation-plan.md). Latency and accuracy on a laptop or GPU have not been measured here.

## Embeddings for Module 02

The default `HashingEmbedder` is offline. For real embeddings set `EMBED_PROVIDER=openai`, `ollama` (default model `nomic-embed-text`, run `ollama pull nomic-embed-text` first) or `openai_compatible` with `EMBED_BASE_URL`.

## Tested so far

`qwen2.5:3b` on Ollama 0.40.22 (modules 01 to 07; module 03 partial) and `qwen2.5:7b` (modules 00, 05, 06), plus Strands Decider E2B v2 on CPU (module 07). See [validation-plan.md](validation-plan.md). Install note for locked-down machines: the Ollama Linux tarball can be extracted without root; set `HOME` and `OLLAMA_MODELS` to writable folders before `ollama serve`.

## Amazon Ergo: allowed, but not for laptops

Not part of any recommended or default path. Can it be used? Yes. The license file in the [Hugging Face repo](https://huggingface.co/Amazon-FMR/Ergo/blob/main/LICENSE.md) (repo revision `6c3135eb42c8ef2ae46eb693e1a503f57432ff26`) grants permission "to use, run, deploy, copy, fine-tune or otherwise modify, merge, publish, distribute, sublicense, and/or sell copies of the Model", and requires that use "adhere to the Acceptable Use Policy attached as Exhibit A". A Model as a Service business whose "aggregate gross revenue of Licensee and its affiliates exceeds US$20,000,000 (or the equivalent in other currencies) during any consecutive 12 month period" must "enter into a separate written agreement with Amazon"; that section "does not apply to (a) Licensee's internal use, research, or any commercial activity that is not part of a Model as a Service business".

It is impractical for this tutorial: 1.1T parameters (55B active) and 626 GB for the smallest official checkpoint (MXFP4), per the [model card](https://huggingface.co/Amazon-FMR/Ergo), so it needs a multi-GPU server or Amazon Bedrock. No Ergo run has been done for this repository. For an instructor demo, point `LLM_PROVIDER=openai_compatible` at a server that already hosts it.

## Credits and free tiers

See [credits.md](credits.md) for verified findings on provider credits and free tiers.

## Security

Never commit `.env`. Local servers ignore the API key, so `token_lab` sends a dummy value. Do not expose a local model server, or `strands-decider serve`, to a public network without authentication.
