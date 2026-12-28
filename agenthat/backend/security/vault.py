"""Credential vault: OS-protected secret storage (Windows Credential Manager via keyring)."""

from __future__ import annotations

from typing import Protocol


class VaultUnavailable(RuntimeError):
    """Raised when the OS credential store cannot be used."""


class CredentialVault(Protocol):
    def set(self, ref: str, secret: str) -> None: ...
    def get(self, ref: str) -> str | None: ...
    def delete(self, ref: str) -> None: ...


class KeyringVault:
    """Stores secrets in the operating system credential vault. Never falls back to plaintext."""

    def __init__(self, service: str = "AgentHat") -> None:
        self.service = service

    def _keyring(self):
        try:
            import keyring
            from keyring.errors import KeyringError
        except Exception as exc:  # pragma: no cover - import guard
            raise VaultUnavailable("OS credential vault library is not available.") from exc
        return keyring, KeyringError

    def set(self, ref: str, secret: str) -> None:
        keyring, KeyringError = self._keyring()
        try:
            keyring.set_password(self.service, ref, secret)
        except Exception as exc:
            raise VaultUnavailable("Could not save the secret to the OS credential vault.") from exc

    def get(self, ref: str) -> str | None:
        keyring, KeyringError = self._keyring()
        try:
            return keyring.get_password(self.service, ref)
        except Exception as exc:
            raise VaultUnavailable("Could not read the secret from the OS credential vault.") from exc

    def delete(self, ref: str) -> None:
        keyring, KeyringError = self._keyring()
        try:
            keyring.delete_password(self.service, ref)
        except Exception as exc:
            if type(exc).__name__ == "PasswordDeleteError":
                return
            raise VaultUnavailable("Could not delete the secret from the OS credential vault.") from exc


class MemoryVault:
    """In-memory vault used only by tests."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def set(self, ref: str, secret: str) -> None:
        self._data[ref] = secret

    def get(self, ref: str) -> str | None:
        return self._data.get(ref)

    def delete(self, ref: str) -> None:
        self._data.pop(ref, None)


_vault: CredentialVault | None = None


def get_vault() -> CredentialVault:
    global _vault
    if _vault is None:
        _vault = KeyringVault("AgentHat")
    return _vault


def set_vault(vault: CredentialVault | None) -> None:
    """Override the process vault (tests)."""
    global _vault
    _vault = vault
