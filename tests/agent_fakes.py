from __future__ import annotations

import asyncio
import time

from agenthat.backend.providers.base import ProviderError, StreamEvent
from agenthat.backend.security.vault import MemoryVault

PLAN = '{"steps":[{"label":"Fetch home page"},{"label":"Summarize"},{"label":"Report"}]}'


class FakeAdapter:
    supports_native_tools = False

    def __init__(self, script):
        self.script = list(script)
        self.requests = []

    async def list_models(self):
        return []

    async def chat_stream(self, request):
        self.requests.append(request)
        if not self.script:
            raise ProviderError("malformed_response", "FakeAdapter: no scripted replies left.")
        item = self.script.pop(0)
        if callable(item):
            item = item(request)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, dict):
            if item.get("sleep"):
                await asyncio.sleep(item["sleep"])
            if isinstance(item.get("raise"), Exception):
                raise item["raise"]
            for call in item.get("tool_calls", []):
                yield StreamEvent(kind="tool_call", tool_call=call)
            text = item.get("text", "")
            if text:
                yield StreamEvent(kind="text_delta", text=text)
            yield StreamEvent(kind="done")
            return
        text = str(item)
        for index in range(0, len(text), 16):
            yield StreamEvent(kind="text_delta", text=text[index : index + 16])
        yield StreamEvent(kind="done")


def setup_model(client, adapter, auth_headers, model="fake-model"):
    svc = client.app.state.services
    svc.vault = MemoryVault()
    svc.providers.vault = svc.vault
    svc.providers.adapter_factory = lambda *args, **kwargs: adapter
    svc.agent.retry_delay = 0.01
    pid = client.post(
        "/api/providers", json={"provider_type": "ollama", "display_name": "Fake"}, headers=auth_headers
    ).json()["id"]
    client.put(
        "/api/model-defaults", json={"provider_profile_id": pid, "model": model}, headers=auth_headers
    )
    return svc, pid


def make_project(client, auth_headers, allow=("*.example.com",)):
    pid = client.post("/api/projects", json={"name": "Agent Test"}, headers=auth_headers).json()["id"]
    version = client.post(
        f"/api/projects/{pid}/scope/versions",
        json={"allow_rules": list(allow), "deny_rules": []},
        headers=auth_headers,
    ).json()
    client.post(f"/api/projects/{pid}/scope/versions/{version['id']}/confirm", headers=auth_headers)
    return pid


def create_task(client, auth_headers, project_id, prompt="Check the app home page"):
    return client.post(
        "/api/agent/tasks", json={"project_id": project_id, "prompt": prompt}, headers=auth_headers
    ).json()


def wait_for(client, auth_headers, task_id, states, timeout=8.0):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = client.get(f"/api/agent/tasks/{task_id}", headers=auth_headers).json()
        if last.get("state") in states:
            return last
        time.sleep(0.02)
    raise AssertionError(f"Task did not reach {states}; last state: {last and last.get('state')}")
