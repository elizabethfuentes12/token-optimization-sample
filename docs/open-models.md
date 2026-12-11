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

## Embeddings for Module 02

The default `HashingEmbedder` is offline. For real embeddings set `EMBED_PROVIDER=openai`, `ollama` (default model `nomic-embed-text`, run `ollama pull nomic-embed-text` first) or `openai_compatible` with `EMBED_BASE_URL`.

## Tested so far

Only `qwen2.5:3b` on Ollama 0.40.22 (see [validation-plan.md](validation-plan.md)). Install note for locked-down machines: the Ollama Linux tarball can be extracted without root; set `HOME` and `OLLAMA_MODELS` to writable folders before `ollama serve`.

## Credits and free tiers

See [credits.md](credits.md) for verified findings on provider credits and free tiers.

## Security

Never commit `.env`. Local servers ignore the API key, so `token_lab` sends a dummy value. Do not expose a local model server to a public network without authentication.
