from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from agenthat.backend.providers.anthropic import AnthropicAdapter
from agenthat.backend.providers.base import ChatMessage, ChatRequest, ProviderError
from agenthat.backend.providers.gemini import GeminiAdapter
from agenthat.backend.providers.ollama import OllamaAdapter
from agenthat.backend.providers.openai_compat import OpenAICompatAdapter


async def collect(adapter, request: ChatRequest):
    events = []
    async for event in adapter.chat_stream(request):
        events.append(event)
    return events


def sse(*chunks: Any) -> bytes:
    lines = []
    for chunk in chunks:
        payload = chunk if isinstance(chunk, str) else json.dumps(chunk)
        lines.append(f"data: {payload}\n\n")
    return "".join(lines).encode("utf-8")


def request(model: str = "test-model") -> ChatRequest:
    return ChatRequest(model=model, messages=[ChatMessage(role="user", content="Hi")])


async def test_openai_compat_text_stream():
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["authorization"] == "Bearer sk-test"
        body = json.loads(req.content)
        assert body["stream"] is True
        return httpx.Response(
            200,
            content=sse(
                {"choices": [{"delta": {"content": "Hello"}}]},
                {"choices": [{"delta": {"content": " world"}}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
                "[DONE]",
            ),
            headers={"content-type": "text/event-stream"},
        )

    adapter = OpenAICompatAdapter("https://api.example.com/v1", "sk-test", transport=httpx.MockTransport(handler))
    events = await collect(adapter, request())
    assert "".join(e.text for e in events if e.kind == "text_delta") == "Hello world"
    assert events[-1].kind == "done"


async def test_openai_compat_tool_call_stream():
    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=sse(
                {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "call_1", "function": {"name": "http_request", "arguments": "{\"url\":"}}]}}]},
                {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": "\"https://example.com\"}"}}]}}]},
                {"choices": [{"delta": {}, "finish_reason": "tool_calls"}]},
                "[DONE]",
            ),
        )

    adapter = OpenAICompatAdapter("https://api.example.com/v1", "sk-test", transport=httpx.MockTransport(handler))
    events = await collect(adapter, request())
    calls = [e.tool_call for e in events if e.kind == "tool_call"]
    assert calls == [{"id": "call_1", "name": "http_request", "arguments": {"url": "https://example.com"}}]


@pytest.mark.parametrize(
    "response_or_exc, expected_code",
    [
        (httpx.Response(401, json={"error": {"message": "bad key"}}), "invalid_credential"),
        (httpx.Response(429, json={"error": {"message": "slow down"}}), "rate_limited"),
        (httpx.Response(500, text="boom"), "provider_unavailable"),
        (httpx.Response(200, content=b"data: not-json\n\n"), "malformed_response"),
        (httpx.Response(200, content=b"data: [DONE]\n\n"), "malformed_response"),
    ],
)
async def test_openai_compat_error_normalization(response_or_exc, expected_code):
    def handler(req: httpx.Request) -> httpx.Response:
        return response_or_exc

    adapter = OpenAICompatAdapter("https://api.example.com/v1", "sk-test", transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as info:
        await collect(adapter, request())
    assert info.value.code == expected_code


async def test_openai_compat_timeout_is_normalized():
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=req)

    adapter = OpenAICompatAdapter("https://api.example.com/v1", "sk-test", transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as info:
        await collect(adapter, request())
    assert info.value.code == "timeout"
    assert info.value.retryable is True


async def test_openai_compat_list_models():
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/v1/models"
        return httpx.Response(200, json={"data": [{"id": "gpt-a"}, {"id": "gpt-b"}]})

    adapter = OpenAICompatAdapter("https://api.example.com/v1", "sk-test", transport=httpx.MockTransport(handler))
    models = await adapter.list_models()
    assert [m.id for m in models] == ["gpt-a", "gpt-b"]


async def test_anthropic_stream_and_models():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "claude-a", "display_name": "Claude A"}]})
        assert req.headers["x-api-key"] == "ak-test"
        assert "system" in json.loads(req.content)
        return httpx.Response(
            200,
            content=sse(
                {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "Hello"}},
                {"type": "content_block_delta", "delta": {"type": "text_delta", "text": " Claude"}},
                {"type": "message_stop"},
            ),
        )

    adapter = AnthropicAdapter("https://api.anthropic.com", "ak-test", transport=httpx.MockTransport(handler))
    req = ChatRequest(model="claude-a", messages=[ChatMessage(role="system", content="sys"), ChatMessage(role="user", content="Hi")])
    events = await collect(adapter, req)
    assert "".join(e.text for e in events if e.kind == "text_delta") == "Hello Claude"
    models = await adapter.list_models()
    assert models[0].id == "claude-a"


async def test_gemini_stream_and_models():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/models"):
            assert req.headers["x-goog-api-key"] == "gk-test"
            return httpx.Response(200, json={"models": [{"name": "models/gemini-a", "displayName": "Gemini A"}]})
        assert ":streamGenerateContent" in req.url.path
        return httpx.Response(
            200,
            content=sse(
                {"candidates": [{"content": {"parts": [{"text": "Hello"}]}}]},
                {"candidates": [{"content": {"parts": [{"text": " Gemini"}]}}]},
            ),
        )

    adapter = GeminiAdapter("https://generativelanguage.googleapis.com", "gk-test", transport=httpx.MockTransport(handler))
    events = await collect(adapter, request("gemini-a"))
    assert "".join(e.text for e in events if e.kind == "text_delta") == "Hello Gemini"
    models = await adapter.list_models()
    assert models[0].id == "gemini-a"


async def test_ollama_tags_and_chat_stream():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "llama3:8b"}]})
        body = json.loads(req.content)
        assert body["stream"] is True
        content = (
            json.dumps({"message": {"content": "Local "}, "done": False})
            + "\n"
            + json.dumps({"message": {"content": "model"}, "done": True, "prompt_eval_count": 4, "eval_count": 2})
            + "\n"
        )
        return httpx.Response(200, content=content.encode("utf-8"))

    adapter = OllamaAdapter("http://127.0.0.1:11434", None, transport=httpx.MockTransport(handler))
    events = await collect(adapter, request("llama3:8b"))
    assert "".join(e.text for e in events if e.kind == "text_delta") == "Local model"
    assert any(e.kind == "usage" for e in events)
    models = await adapter.list_models()
    assert models[0].id == "llama3:8b"
