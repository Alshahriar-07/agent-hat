"""OpenAI-compatible adapter (OpenAI, DeepSeek, OpenRouter, Groq, llama.cpp, custom)."""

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
    http_error,
    make_client,
    map_transport_error,
)


def _to_openai_messages(messages: list[ChatMessage]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for message in messages:
        if message.role == "assistant" and message.tool_calls:
            calls = []
            for call in message.tool_calls:
                args = call.get("arguments", "")
                if not isinstance(args, str):
                    args = json.dumps(args)
                calls.append(
                    {
                        "id": call.get("id") or "call_0",
                        "type": "function",
                        "function": {"name": call.get("name", ""), "arguments": args},
                    }
                )
            out.append({"role": "assistant", "content": message.content or None, "tool_calls": calls})
        elif message.role == "tool":
            out.append(
                {
                    "role": "tool",
                    "tool_call_id": message.tool_call_id or "call_0",
                    "content": message.content,
                }
            )
        else:
            out.append({"role": message.role, "content": message.content})
    return out


class OpenAICompatAdapter(ProviderAdapter):
    supports_native_tools = True

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def list_models(self) -> list[ModelInfo]:
        url = f"{self.endpoint}/models"
        try:
            async with make_client(self.transport, timeout=30.0) as client:
                response = await client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise map_transport_error(exc) from exc
        if response.status_code >= 400:
            raise http_error(response.status_code, response.text)
        try:
            payload = response.json()
            data = payload.get("data", [])
            models: list[ModelInfo] = []
            for item in data:
                if isinstance(item, dict) and item.get("id"):
                    models.append(ModelInfo(id=str(item["id"]), label=str(item.get("id"))))
            return models
        except (ValueError, AttributeError, TypeError) as exc:
            raise ProviderError("malformed_response", "Provider returned an unexpected model list.") from exc

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[StreamEvent]:
        url = f"{self.endpoint}/chat/completions"
        body: dict[str, Any] = {
            "model": request.model,
            "messages": _to_openai_messages(request.messages),
            "stream": True,
        }
        params = request.params or {}
        if params.get("temperature") is not None:
            body["temperature"] = params["temperature"]
        if params.get("max_tokens") is not None:
            body["max_tokens"] = params["max_tokens"]
        if request.tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool.get("description", ""),
                        "parameters": tool.get("parameters", {"type": "object", "properties": {}}),
                    },
                }
                for tool in request.tools
            ]

        headers = self._headers()
        pending_calls: dict[int, dict[str, Any]] = {}
        saw_event = False
        finished = False
        usage: dict[str, Any] | None = None

        try:
            async with make_client(self.transport) as client:
                async with client.stream("POST", url, headers=headers, json=body) as response:
                    if response.status_code >= 400:
                        text = (await response.aread()).decode("utf-8", errors="replace")
                        raise http_error(response.status_code, text)
                    async for line in response.aiter_lines():
                        line = line.strip()
                        if not line or line.startswith(":"):
                            continue
                        if not line.startswith("data:"):
                            continue
                        payload = line[5:].strip()
                        if payload == "[DONE]":
                            finished = True
                            break
                        try:
                            chunk = json.loads(payload)
                        except ValueError as exc:
                            raise ProviderError("malformed_response", "Provider sent invalid JSON in the stream.") from exc
                        if not isinstance(chunk, dict):
                            raise ProviderError("malformed_response", "Provider sent an unexpected stream event.")
                        if chunk.get("error"):
                            err = chunk["error"]
                            message = err.get("message", "Provider reported an error.") if isinstance(err, dict) else str(err)
                            raise ProviderError("provider_error", message)
                        usage_chunk = chunk.get("usage")
                        if isinstance(usage_chunk, dict):
                            usage = {
                                "prompt_tokens": usage_chunk.get("prompt_tokens"),
                                "completion_tokens": usage_chunk.get("completion_tokens"),
                            }
                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        delta = choices[0].get("delta") or {}
                        text = delta.get("content")
                        if isinstance(text, list):
                            text = "".join(part.get("text", "") for part in text if isinstance(part, dict))
                        if isinstance(text, str) and text:
                            saw_event = True
                            yield StreamEvent(kind="text_delta", text=text)
                        for tool_delta in delta.get("tool_calls") or []:
                            index = int(tool_delta.get("index", 0))
                            entry = pending_calls.setdefault(
                                index, {"id": "", "name": "", "arguments": ""}
                            )
                            if tool_delta.get("id"):
                                entry["id"] = tool_delta["id"]
                            fn = tool_delta.get("function") or {}
                            if fn.get("name"):
                                entry["name"] += fn["name"]
                            if fn.get("arguments"):
                                entry["arguments"] += fn["arguments"]
                            saw_event = True
                        if choices[0].get("finish_reason"):
                            finished = True
        except ProviderError:
            raise
        except httpx.HTTPError as exc:
            raise map_transport_error(exc) from exc

        for index in sorted(pending_calls):
            entry = pending_calls[index]
            raw_args = entry["arguments"] or "{}"
            try:
                parsed = json.loads(raw_args) if raw_args.strip() else {}
            except ValueError as exc:
                raise ProviderError("malformed_response", "Provider sent invalid tool arguments.") from exc
            yield StreamEvent(
                kind="tool_call",
                tool_call={
                    "id": entry["id"] or f"call_{index}",
                    "name": entry["name"],
                    "arguments": parsed,
                },
            )
        if usage:
            yield StreamEvent(kind="usage", usage=usage)
        if not saw_event:
            raise ProviderError("malformed_response", "Provider returned an empty response.")
        if not finished:
            # Some providers close the stream without [DONE]; that is acceptable if we saw content.
            pass
        yield StreamEvent(kind="done")
