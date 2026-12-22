"""Model provider factory: OpenAI by default, open models via OpenAI-compatible endpoints.

Every module in this tutorial calls ``get_model()`` instead of building a model
by hand, so changing the provider is a matter of environment variables.

Environment variables (all optional except the key for OpenAI):

    LLM_PROVIDER   openai (default) | ollama | vllm | llamacpp | hf | openai_compatible | bedrock
    LLM_MODEL      model id; each provider has a default (see PROVIDER_DEFAULTS)
    LLM_BASE_URL   override the endpoint (required for ``hf`` and ``openai_compatible``)
    LLM_API_KEY    API key for the endpoint (falls back to OPENAI_API_KEY, then a dummy value
                   for local servers that ignore the key)
    LLM_TEMPERATURE  float, default 0 (keeps before/after comparisons stable)

No secrets live in the repository. Put keys in a local ``.env`` file (git-ignored) or export them
in your shell. Real environment variables win over ``.env`` values.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderSpec:
    base_url: str | None
    model: str
    needs_key: bool


# Local OpenAI-compatible servers expose /v1/chat/completions on these default ports.
PROVIDER_DEFAULTS: dict[str, ProviderSpec] = {
    "openai": ProviderSpec(None, "gpt-6-luna", True),
    "ollama": ProviderSpec("http://localhost:11434/v1", "qwen2.5:3b", False),  # measured in docs/validation-plan.md; 1.9 GB download
    "vllm": ProviderSpec("http://localhost:8000/v1", "Qwen/Qwen2.5-7B-Instruct", False),
    "llamacpp": ProviderSpec("http://localhost:8080/v1", "local-model", False),
    # Hugging Face: a TGI container or an Inference Endpoint; both speak the OpenAI Messages API.
    "hf": ProviderSpec(None, "tgi", True),
    "openai_compatible": ProviderSpec(None, "model", False),
}


class ConfigError(RuntimeError):
    """Raised when the provider configuration is incomplete."""


def load_env() -> bool:
    """Load a local ``.env`` file (current directory upwards) if python-dotenv is installed.

    Existing environment variables are NOT overridden. Returns True if a .env file was loaded.
    """
    try:
        from dotenv import find_dotenv, load_dotenv
    except ImportError:  # pragma: no cover
        return False
    path = find_dotenv(usecwd=True)
    return bool(path) and load_dotenv(path)


def resolve_config(env: dict[str, str] | None = None) -> dict:
    """Turn environment variables into a plain dict. Pure function, easy to test."""
    env = dict(os.environ) if env is None else env
    provider = env.get("LLM_PROVIDER", "openai").strip().lower()
    if provider == "bedrock":
        return {
            "provider": "bedrock",
            "model": env.get("LLM_MODEL", "us.anthropic.claude-sonnet-4-5-20250929-v1:0"),
            "temperature": float(env.get("LLM_TEMPERATURE", "0")),
        }
    if provider not in PROVIDER_DEFAULTS:
        valid = ", ".join(sorted([*PROVIDER_DEFAULTS, "bedrock"]))
        raise ConfigError(f"Unknown LLM_PROVIDER '{provider}'. Valid values: {valid}")

    spec = PROVIDER_DEFAULTS[provider]
    base_url = env.get("LLM_BASE_URL") or spec.base_url
    if provider in ("hf", "openai_compatible") and not base_url:
        raise ConfigError(f"LLM_PROVIDER={provider} requires LLM_BASE_URL (for example https://host/v1).")

    api_key = env.get("LLM_API_KEY") or env.get("OPENAI_API_KEY")
    if api_key and api_key.startswith("your-"):  # the untouched .env.example placeholder is not a key
        api_key = None
    if spec.needs_key and not api_key:
        raise ConfigError(
            f"OPENAI_API_KEY is not set (LLM_PROVIDER={provider}). Copy .env.example to .env and put your "
            "key there, or run: export OPENAI_API_KEY=... (never commit it). No key? Use a free local "
            "model with LLM_PROVIDER=ollama (docs/open-models.md) or run only the offline parts."
        )
    return {
        "provider": provider,
        "model": env.get("LLM_MODEL", spec.model),
        "base_url": base_url,
        "api_key": api_key or "not-needed",  # local servers ignore the value but the client requires one
        "temperature": float(env.get("LLM_TEMPERATURE", "0")),
    }


def get_model(**overrides):
    """Return a Strands model for the configured provider.

    Keyword arguments override the environment (for example ``get_model(model="gpt-6.2-sol")``).
    """
    load_env()
    cfg = resolve_config()
    cfg.update({k: v for k, v in overrides.items() if v is not None})

    if cfg["provider"] == "bedrock":
        from strands.models import BedrockModel

        return BedrockModel(model_id=cfg["model"], temperature=cfg["temperature"])

    from strands.models.openai import OpenAIModel

    client_args = {"api_key": cfg["api_key"]}
    if cfg.get("base_url"):
        client_args["base_url"] = cfg["base_url"]
    return OpenAIModel(
        client_args=client_args,
        model_id=cfg["model"],
        params={"temperature": cfg["temperature"]},
    )


def describe() -> str:
    """One-line description of the active configuration, safe to print (never shows the key)."""
    load_env()
    try:
        cfg = resolve_config()
    except ConfigError as exc:
        return f"not configured: {exc}"
    where = cfg.get("base_url") or "api.openai.com" if cfg["provider"] != "bedrock" else "Amazon Bedrock"
    return f"provider={cfg['provider']} model={cfg['model']} endpoint={where}"
