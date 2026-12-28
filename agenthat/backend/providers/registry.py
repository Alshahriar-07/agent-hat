"""Provider type metadata and adapter construction."""

from __future__ import annotations

from typing import Any, Callable

import httpx

from .anthropic import AnthropicAdapter
from .base import ProviderAdapter
from .gemini import GeminiAdapter
from .ollama import OllamaAdapter
from .openai_compat import OpenAICompatAdapter

PROVIDER_TYPES: list[dict[str, Any]] = [
    {
        "id": "openai",
        "label": "OpenAI",
        "default_base_url": "https://api.openai.com/v1",
        "auth": "api_key",
        "supports_model_list": True,
        "local": False,
        "hint": "API key from platform.openai.com.",
    },
    {
        "id": "anthropic",
        "label": "Anthropic",
        "default_base_url": "https://api.anthropic.com",
        "auth": "api_key",
        "supports_model_list": True,
        "local": False,
        "hint": "API key from console.anthropic.com.",
    },
    {
        "id": "gemini",
        "label": "Google Gemini",
        "default_base_url": "https://generativelanguage.googleapis.com",
        "auth": "api_key",
        "supports_model_list": True,
        "local": False,
        "hint": "API key from Google AI Studio.",
    },
    {
        "id": "deepseek",
        "label": "DeepSeek",
        "default_base_url": "https://api.deepseek.com/v1",
        "auth": "api_key",
        "supports_model_list": True,
        "local": False,
        "hint": "OpenAI-compatible API.",
    },
    {
        "id": "openrouter",
        "label": "OpenRouter",
        "default_base_url": "https://openrouter.ai/api/v1",
        "auth": "api_key",
        "supports_model_list": True,
        "local": False,
        "hint": "One key for many models.",
    },
    {
        "id": "groq",
        "label": "Groq",
        "default_base_url": "https://api.groq.com/openai/v1",
        "auth": "api_key",
        "supports_model_list": True,
        "local": False,
        "hint": "OpenAI-compatible API.",
    },
    {
        "id": "ollama",
        "label": "Ollama",
        "default_base_url": "http://127.0.0.1:11434",
        "auth": "none",
        "supports_model_list": True,
        "local": True,
        "hint": "Local Ollama server. No API key needed.",
    },
    {
        "id": "llamacpp",
        "label": "llama.cpp server",
        "default_base_url": "http://127.0.0.1:8080/v1",
        "auth": "optional",
        "supports_model_list": True,
        "local": True,
        "hint": "llama-server OpenAI-compatible endpoint.",
    },
    {
        "id": "custom",
        "label": "Custom OpenAI-compatible API",
        "default_base_url": "",
        "auth": "optional",
        "supports_model_list": True,
        "local": False,
        "hint": "Any endpoint that implements /chat/completions and /models.",
    },
]

PROVIDER_TYPE_MAP: dict[str, dict[str, Any]] = {item["id"]: item for item in PROVIDER_TYPES}

AdapterFactory = Callable[..., ProviderAdapter]


def create_adapter(
    provider_type: str,
    endpoint: str = "",
    api_key: str | None = None,
    metadata: dict[str, Any] | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> ProviderAdapter:
    meta = PROVIDER_TYPE_MAP.get(provider_type)
    if meta is None:
        raise ValueError(f"Unknown provider type: {provider_type}")
    base = (endpoint or meta["default_base_url"] or "").rstrip("/")
    if not base:
        raise ValueError("An endpoint URL is required for this provider type.")
    if provider_type == "anthropic":
        return AnthropicAdapter(base, api_key, metadata, transport)
    if provider_type == "gemini":
        return GeminiAdapter(base, api_key, metadata, transport)
    if provider_type == "ollama":
        return OllamaAdapter(base, api_key, metadata, transport)
    return OpenAICompatAdapter(base, api_key, metadata, transport)
