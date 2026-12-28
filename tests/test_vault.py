from __future__ import annotations

import pytest

from agenthat.backend.security.vault import KeyringVault, MemoryVault, VaultUnavailable


def test_memory_vault_roundtrip():
    vault = MemoryVault()
    vault.set("provider:a", "secret-1")
    assert vault.get("provider:a") == "secret-1"
    vault.delete("provider:a")
    assert vault.get("provider:a") is None


def test_keyring_vault_unavailable_is_reported(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "keyring", None)
    vault = KeyringVault("AgentHat")
    with pytest.raises(VaultUnavailable):
        vault.set("provider:x", "secret")
