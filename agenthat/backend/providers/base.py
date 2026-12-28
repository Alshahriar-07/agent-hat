"""Provider-neutral types and adapter interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Literal

import httpx

EventKind = Literal["text_delta", "tool_call", "usage", "done"]


class ProviderError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


@dataclass
class ChatMessage:
    role: str  # system | user | assistant | tool
    content: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_calls:
            data["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            data["tool_call_id"] = self.tool_call_id
        if self.name:
            data["name"] = self.name
        return data


@dataclass
class ChatRequest:
    model: str
    messages: list[ChatMessage]
    params: dict[str, Any] = field(default_factory=dict)
    tools: list[dict[str, Any]] | None = None


@dataclass
class StreamEvent:
    kind: EventKind
    text: str = ""
    tool_call: dict[str, Any] | None = None
    usage: dict[str, Any] | None = None


@dataclass
class ModelInfo:
    id: str
    label: str | None = None


@dataclass
class ConnectionResult:
    ok: bool
    code: str
    message: str
    models_count: int | None = None
    latency_ms: int | None = None


def http_error(status: int, body: str = "") -> ProviderError:
    snippet = (body or "").strip().replace("\n", " ")[:200]
    if status in (401, 403):
        return ProviderError("invalid_credential", f"Provider rejected the credential (HTTP {status}).")
    if status == 429:
        return ProviderError("rate_limited", "Provider rate limit reached (HTTP 429).", retryable=True)
    if status == 404:
        return ProviderError("model_not_found", "Provider returned 404 (model or endpoint not found).")
    if status >= 500:
        return ProviderError("provider_unavailable", f"Provider error (HTTP {status}).", retryable=True)
    detail = f": {snippet}" if snippet else ""
    return ProviderError("provider_error", f"Provider request failed (HTTP {status}){detail}")


def make_client(transport: httpx.AsyncBaseTransport | None = None, timeout: float = 90.0) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=transport, timeout=httpx.Timeout(timeout, connect=10.0))


def map_transport_error(exc: Exception) -> ProviderError:
    if isinstance(exc, httpx.TimeoutException):
        return ProviderError("timeout", "The provider did not respond in time.", retryable=True)
    if isinstance(exc, httpx.TransportError):
        return ProviderError("provider_unavailable", "Could not reach the provider endpoint.", retryable=True)
    return ProviderError("provider_error", "Provider request failed.")


class ProviderAdapter(ABC):
    """Adapter for one provider type. Provider-specific logic lives only here."""

    supports_native_tools: bool = False

    def __init__(self, endpoint: str, api_key: str | None = None, metadata: dict[str, Any] | None = None,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.endpoint = (endpoint or "").rstrip("/")
        self.api_key = api_key or ""
        self.metadata = metadata or {}
        self.transport = transport

    @abstractmethod
    async def list_models(self) -> list[ModelInfo]: ...

    @abstractmethod
    def chat_stream(self, request: ChatRequest) -> AsyncIterator[StreamEvent]: ...

    async def test_connection(self) -> ConnectionResult:
        import time

        started = time.perf_counter()
        try:
            models = await self.list_models()
            latency = int((time.perf_counter() - started) * 1000)
            return ConnectionResult(
                ok=True,
                code="ok",
                message=f"Connected. {len(models)} model(s) available." if models else "Connected.",
                models_count=len(models),
                latency_ms=latency,
            )
        except ProviderError as exc:
            return ConnectionResult(ok=False, code=exc.code, message=exc.message)


def _merge_role_content(role: str, content: str) -> dict[str, Any]:
    return {"role": role, "content": content}


def flatten_tool_messages(messages: list[ChatMessage]) -> list[ChatMessage]:
    """Convert tool-role messages into plain text for providers without native tool messages."""
    out: list[ChatMessage] = []
    for message in messages:
        if message.role == "tool":
            label = message.name or message.tool_call_id or "tool"
            out.append(
                ChatMessage(
                    role="user",
                    content=f"[Tool result for {label}]\n{message.content}\n[End of tool result]",
                )
            )
        elif message.role == "assistant" and message.tool_calls:
            calls = ", ".join(str(call.get("name", "")) for call in message.tool_calls)
            out.append(ChatMessage(role="assistant", content=(message.content + f"\n[called tools: {calls}]").strip()))
        else:
            out.append(message)
    return out
