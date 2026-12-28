"""Anthropic Messages API adapter."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

import httpx

from .base import (
    ChatMessage,
    ChatRequest,
    ModelInfo,
    ProviderAdapter,
    ProviderError,
    StreamEvent,
    flatten_tool_messages,
    http_error,
    make_client,
    map_transport_error,
)

ANTHROPIC_VERSION = "2023-06-01"


class AnthropicAdapter(ProviderAdapter):
    supports_native_tools = False

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "anthropic-version": ANTHROPIC_VERSION,
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    async def list_models(self) -> list[ModelInfo]:
        url = f"{self.endpoint}/v1/models"
        try:
            async with make_client(self.transport, timeout=30.0) as client:
                response = await client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise map_transport_error(exc) from exc
        if response.status_code >= 400:
            raise http_error(response.status_code, response.text)
        try:
            data = response.json().get("data", [])
            return [
                ModelInfo(id=str(item["id"]), label=str(item.get("display_name") or item["id"]))
                for item in data
                if isinstance(item, dict) and item.get("id")
            ]
        except (ValueError, AttributeError, TypeError) as exc:
            raise ProviderError("malformed_response", "Provider returned an unexpected model list.") from exc

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[StreamEvent]:
        url = f"{self.endpoint}/v1/messages"
        messages = flatten_tool_messages(request.messages)
        system_parts = [m.content for m in messages if m.role == "system" and m.content]
        chat_messages: list[dict[str, Any]] = []
        for message in messages:
            if message.role == "system":
                continue
            role = "assistant" if message.role == "assistant" else "user"
            if chat_messages and chat_messages[-1]["role"] == role:
                chat_messages[-1]["content"] += "\n\n" + message.content
            else:
                chat_messages.append({"role": role, "content": message.content})
        if not chat_messages:
            chat_messages.append({"role": "user", "content": ""})

        params = request.params or {}
        body: dict[str, Any] = {
            "model": request.model,
            "max_tokens": int(params.get("max_tokens") or 4096),
            "messages": chat_messages,
            "stream": True,
        }
        if system_parts:
            body["system"] = "\n\n".join(system_parts)
        if params.get("temperature") is not None:
            body["temperature"] = params["temperature"]

        saw_text = False
        done = False
        try:
            async with make_client(self.transport) as client:
                async with client.stream("POST", url, headers=self._headers(), json=body) as response:
                    if response.status_code >= 400:
                        text = (await response.aread()).decode("utf-8", errors="replace")
                        raise http_error(response.status_code, text)
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if not line or not line.startswith("data:"):
                            continue
                        payload = line[5:].strip()
                        try:
                            event = json.loads(payload)
                        except ValueError as exc:
                            raise ProviderError("malformed_response", "Provider sent invalid JSON in the stream.") from exc
                        if not isinstance(event, dict):
                            continue
                        kind = event.get("type")
                        if kind == "error":
                            err = event.get("error") or {}
                            raise ProviderError("provider_error", str(err.get("message") or "Provider reported an error."))
                        if kind == "content_block_delta":
                            delta = event.get("delta") or {}
                            if delta.get("type") == "text_delta" and delta.get("text"):
                                saw_text = True
                                yield StreamEvent(kind="text_delta", text=str(delta["text"]))
                        elif kind == "message_delta":
                            usage = (event.get("usage") or {})
                            if usage:
                                yield StreamEvent(
                                    kind="usage",
                                    usage={
                                        "prompt_tokens": usage.get("input_tokens"),
                                        "completion_tokens": usage.get("output_tokens"),
                                    },
                                )
                        elif kind == "message_stop":
                            done = True
                            break
        except ProviderError:
            raise
        except httpx.HTTPError as exc:
            raise map_transport_error(exc) from exc

        if not saw_text:
            raise ProviderError("malformed_response", "Provider returned an empty response.")
        if done:
            pass
        yield StreamEvent(kind="done")
