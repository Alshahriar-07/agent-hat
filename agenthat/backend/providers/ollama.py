"""Ollama native API adapter."""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

import httpx

from .base import (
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


class OllamaAdapter(ProviderAdapter):
    supports_native_tools = False

    async def list_models(self) -> list[ModelInfo]:
        url = f"{self.endpoint}/api/tags"
        try:
            async with make_client(self.transport, timeout=10.0) as client:
                response = await client.get(url)
        except httpx.HTTPError as exc:
            raise map_transport_error(exc) from exc
        if response.status_code >= 400:
            raise http_error(response.status_code, response.text)
        try:
            data = response.json().get("models", [])
            return [
                ModelInfo(id=str(item["name"]), label=str(item["name"]))
                for item in data
                if isinstance(item, dict) and item.get("name")
            ]
        except (ValueError, AttributeError, TypeError) as exc:
            raise ProviderError("malformed_response", "Ollama returned an unexpected model list.") from exc

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[StreamEvent]:
        url = f"{self.endpoint}/api/chat"
        messages = flatten_tool_messages(request.messages)
        params = request.params or {}
        body: dict[str, Any] = {
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
        }
        options: dict[str, Any] = {}
        if params.get("temperature") is not None:
            options["temperature"] = params["temperature"]
        if params.get("max_tokens") is not None:
            options["num_predict"] = params["max_tokens"]
        if options:
            body["options"] = options

        saw_text = False
        try:
            async with make_client(self.transport, timeout=300.0) as client:
                async with client.stream("POST", url, json=body) as response:
                    if response.status_code >= 400:
                        text = (await response.aread()).decode("utf-8", errors="replace")
                        raise http_error(response.status_code, text)
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line)
                        except ValueError as exc:
                            raise ProviderError("malformed_response", "Ollama sent invalid JSON in the stream.") from exc
                        if not isinstance(chunk, dict):
                            continue
                        if chunk.get("error"):
                            raise ProviderError("provider_error", str(chunk["error"]))
                        message = chunk.get("message") or {}
                        text = message.get("content")
                        if isinstance(text, str) and text:
                            saw_text = True
                            yield StreamEvent(kind="text_delta", text=text)
                        if chunk.get("done"):
                            usage = {}
                            if chunk.get("prompt_eval_count") is not None:
                                usage["prompt_tokens"] = chunk.get("prompt_eval_count")
                            if chunk.get("eval_count") is not None:
                                usage["completion_tokens"] = chunk.get("eval_count")
                            if usage:
                                yield StreamEvent(kind="usage", usage=usage)
                            break
        except ProviderError:
            raise
        except httpx.HTTPError as exc:
            raise map_transport_error(exc) from exc

        if not saw_text:
            raise ProviderError("malformed_response", "Ollama returned an empty response.")
        yield StreamEvent(kind="done")
