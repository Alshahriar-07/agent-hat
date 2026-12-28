"""Bearer token authentication for the local API."""

from __future__ import annotations

import hmac

from fastapi import Request

from ..errors import ApiError


def extract_bearer(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    token = header[7:].strip()
    return token or None


def token_matches(provided: str | None, expected: str) -> bool:
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


async def require_api_token(request: Request) -> None:
    settings = request.app.state.settings
    if not token_matches(extract_bearer(request), settings.api_token):
        raise ApiError(401, "unauthorized", "Missing or invalid API token.")
