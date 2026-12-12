# Using open models instead of OpenAI

Every module calls `token_lab.get_model()`. The provider comes from `.env`, so no code changes are needed. OpenAI (`gpt-4o-mini`) is the default because it needs only an API key. Open models run for free on your machine and work without conference Wi-Fi.

## Quick table

| `LLM_PROVIDER` | Server | Default endpoint | Notes |
|----------------|--------|------------------|-------|
| `openai` | OpenAI API | api.openai.com | Needs `OPENAI_API_KEY`. Paid |
| `ollama` | [Ollama](https://ollama.com) | `http://localhost:11434/v1` | Easiest local option. `ollama pull llama3.2` once, then work offline |
| `vllm` | [vLLM](https://docs.vllm.ai) | `http://localhost:8000/v1` | GPU server. Set `LLM_MODEL` to the exact model it serves |
| `llamacpp` | [llama.cpp](https://github.com/ggml-org/llama.cpp) `llama-server` | `http://localhost:8080/v1` | Runs GGUF models on CPU |
| `hf` | Hugging Face TGI or an Inference Endpoint | set `LLM_BASE_URL` | Uses the OpenAI-compatible Messages API; token in `LLM_API_KEY` |
| `openai_compatible` | Any other server | set `LLM_BASE_URL` | LM Studio, LiteLLM proxy, a company gateway |
| `bedrock` | Amazon Bedrock | AWS credentials | Optional. No key in `.env` |

## Ollama in three commands

```bash
ollama pull llama3.2
echo "LLM_PROVIDER=ollama" > .env
python scripts/check_setup.py --live
```

## Things that differ with open models

1. **Tool calling.** The agent demos need a model and a server that support tool calls. Pick a tool-capable model. For vLLM you usually must enable tool calling when you start the server (see the vLLM docs for `--enable-auto-tool-choice` and a tool-call parser). For `llama-server`, check the docs for the `--jinja` chat template option.
2. **Usage numbers.** Strands reads token usage from the server response. If a server does not return usage, `totalTokens` prints 0. Use `count_tokens` estimates for that run and label them as estimates.
3. **Results will differ.** Small models loop more, pick wrong tools more often and answer less consistently. That is useful for Modules 02 and 03, but do not compare absolute token counts across providers. Compare before and after on the same provider.
4. **Temperature.** `LLM_TEMPERATURE` defaults to 0 so your before/after runs are as repeatable as the server allows.

## Optional: Amazon Ergo (instructor demo or stretch exercise)

Not required. The required path stays offline parts plus a small Ollama model. Ergo is an AWS-linked model, so treat it as one more open-weight option, not as a recommendation to use AWS.

**Verified facts** (from the [Hugging Face model card](https://huggingface.co/Amazon-FMR/Ergo) and the [AWS Ergo page](https://aws.amazon.com/products/ergo/?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el), read on the day this section was written):

| Item | Value | Source |
|---|---|---|
| Developer | Amazon Frontier Model Research (FMR) | model card |
| Release date | December 1, 2026 | model card |
| Architecture | Mixture-of-experts transformer, 256 routed experts (8 active per token) plus 1 shared | model card |
| Parameters | 1.1T total, 55B active per token | model card |
| Context window / max output | 1M tokens (1,048,576) / 128K tokens | model card |
| Input | Text only, always reasons (no setting to turn reasoning off) | model card |
| Download size | MXFP4 626 GB (`Amazon-FMR/Ergo`), MXFP8 1.17 TB (`Amazon-FMR/Ergo-mxfp8`), BF16 2.22 TB (`Amazon-FMR/Ergo-bf16`) | model card |
| Recommended sampling | temperature 1.0, top_p 0.99 | model card |
| Self-hosting | SGLang and vLLM supported; use the BF16 checkpoint for Transformers | model card |
| Bedrock price | $1 / $0.03 cached / $3 per million input / cached input / output tokens | model card |
| License | Amazon Ergo Open-Weights License: free to download, run, fine-tune, modify, redistribute and use commercially under its Acceptable Use Policy. A separate written agreement is needed only for Model-as-a-Service businesses with combined gross revenue above US$20 million in any 12 months. On Bedrock, AWS Customer Agreement and Service Terms apply | AWS page |

**Not verified** (the pages above do not state them; check before telling attendees): tool-calling support and the vLLM/SGLang tool parser to use, the exact Bedrock model id and the regions where it is available, and minimum GPU configuration. The model card's `temperature 1.0` differs from this repo's default `LLM_TEMPERATURE=0`; for Ergo set it explicitly and note that before/after comparisons stay valid only within one setting.

**Hardware reality.** At 626 GB for the smallest official checkpoint, Ergo does not fit on attendee laptops or on a CPU-only sandbox. Self-hosting needs a multi-GPU server. Do not plan on running it in the room. Use a Bedrock endpoint or a pre-started server for an instructor demo.

**Three access paths**

1. Official weights on Hugging Face, served with vLLM or SGLang through an OpenAI-compatible endpoint. Works with the existing settings:
   ```bash
   LLM_PROVIDER=openai_compatible
   LLM_BASE_URL=http://your-server:8000/v1
   LLM_MODEL=<name your server registers, for example the repo id>
   LLM_API_KEY=<only if your server requires one>
   LLM_TEMPERATURE=1.0
   ```
2. Amazon Bedrock through the optional `bedrock` provider in `src/token_lab/llm.py` (`LLM_PROVIDER=bedrock`, `LLM_MODEL=<Bedrock model id>`, your own AWS credentials). Look up the model id in the Bedrock console; it is not recorded here. Bedrock usage is billed to your account.
3. Community GGUF quantizations (for example `ggml-org/Ergo-GGUF`). These are UNOFFICIAL, were not checked for this repo, and may behave differently from the official weights. Even heavily quantized, a 1.1T-parameter model is far larger than a laptop. Their names and licenses are the uploaders' responsibility.

Any Ergo result goes through the same protocol as every other model: record it with `modules/06-open-model-lab/benchmark.py` and add a row in [validation-plan.md](validation-plan.md). No Ergo run has been done for this repository.

## Strands decision models and open models

Read from the installed `strands` package source (not run in this repo): a decision model is an SDK primitive for closed questions, not a model with its own weights. `strands.decisions.LLMDecisionModel` wraps any `Model` and answers through one forced structured-output call, so the model returned by `token_lab.get_model()` (for example a small Ollama model) can back it. `strands.models.routing` has a classifier strategy that can use a decision model to pick among candidate models, which relates to token cost (send easy requests to a cheaper model). The package also contains `SageMakerDecisionModel` and `DecisionsAPIDecisionModel`. This API looks new; check the Strands docs for its stability and exact usage before building an exercise. No module or test here uses it yet, and no result has been measured.

## Embeddings for Module 02

The default `HashingEmbedder` is offline. For real embeddings set `EMBED_PROVIDER=openai`, `ollama` (default model `nomic-embed-text`, run `ollama pull nomic-embed-text` first) or `openai_compatible` with `EMBED_BASE_URL`.

## Tested so far

Only `qwen2.5:3b` on Ollama 0.40.22 (see [validation-plan.md](validation-plan.md)). Install note for locked-down machines: the Ollama Linux tarball can be extracted without root; set `HOME` and `OLLAMA_MODELS` to writable folders before `ollama serve`.

## Credits and free tiers

See [credits.md](credits.md) for verified findings on provider credits and free tiers.

## Security

Never commit `.env`. Local servers ignore the API key, so `token_lab` sends a dummy value. Do not expose a local model server to a public network without authentication.
