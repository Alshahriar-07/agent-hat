"""Google Gemini API adapter."""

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


class GeminiAdapter(ProviderAdapter):
    supports_native_tools = False

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
        if self.api_key:
            headers["x-goog-api-key"] = self.api_key
        return headers

    async def list_models(self) -> list[ModelInfo]:
        url = f"{self.endpoint}/v1beta/models"
        try:
            async with make_client(self.transport, timeout=30.0) as client:
                response = await client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise map_transport_error(exc) from exc
        if response.status_code >= 400:
            raise http_error(response.status_code, response.text)
        try:
            data = response.json().get("models", [])
            models: list[ModelInfo] = []
            for item in data:
                if isinstance(item, dict) and item.get("name"):
                    model_id = str(item["name"]).split("/", 1)[-1]
                    models.append(ModelInfo(id=model_id, label=str(item.get("displayName") or model_id)))
            return models
        except (ValueError, AttributeError, TypeError) as exc:
            raise ProviderError("malformed_response", "Provider returned an unexpected model list.") from exc

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[StreamEvent]:
        url = f"{self.endpoint}/v1beta/models/{request.model}:streamGenerateContent?alt=sse"
        messages = flatten_tool_messages(request.messages)
        system_parts = [m.content for m in messages if m.role == "system" and m.content]
        contents: list[dict[str, Any]] = []
        for message in messages:
            if message.role == "system":
                continue
            role = "model" if message.role == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": message.content}]})
        if not contents:
            contents.append({"role": "user", "parts": [{"text": ""}]})

        params = request.params or {}
        body: dict[str, Any] = {"contents": contents}
        if system_parts:
            body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        generation: dict[str, Any] = {}
        if params.get("temperature") is not None:
            generation["temperature"] = params["temperature"]
        if params.get("max_tokens") is not None:
            generation["maxOutputTokens"] = params["max_tokens"]
        if generation:
            body["generationConfig"] = generation

        saw_text = False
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
                        if payload == "[DONE]":
                            break
                        try:
                            chunk = json.loads(payload)
                        except ValueError as exc:
                            raise ProviderError("malformed_response", "Provider sent invalid JSON in the stream.") from exc
                        if isinstance(chunk, dict) and chunk.get("error"):
                            err = chunk["error"]
                            raise ProviderError("provider_error", str(err.get("message") or "Provider reported an error."))
                        candidates = chunk.get("candidates") or [] if isinstance(chunk, dict) else []
                        if not candidates:
                            continue
                        parts = ((candidates[0].get("content") or {}).get("parts")) or []
                        for part in parts:
                            if isinstance(part, dict) and part.get("text"):
                                saw_text = True
                                yield StreamEvent(kind="text_delta", text=str(part["text"]))
                        usage = chunk.get("usageMetadata")
                        if isinstance(usage, dict):
                            yield StreamEvent(
                                kind="usage",
                                usage={
                                    "prompt_tokens": usage.get("promptTokenCount"),
                                    "completion_tokens": usage.get("candidatesTokenCount"),
                                },
                            )
        except ProviderError:
            raise
        except httpx.HTTPError as exc:
            raise map_transport_error(exc) from exc

        if not saw_text:
            raise ProviderError("malformed_response", "Provider returned an empty response.")
        yield StreamEvent(kind="done")
