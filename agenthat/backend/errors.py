"""Application error types with a uniform API error envelope."""

from __future__ import annotations

from typing import Any


class ApiError(Exception):
    """An error that maps directly to an HTTP error envelope."""

    def __init__(self, status: int, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details

    def envelope(self) -> dict:
        body: dict[str, Any] = {"error": {"code": self.code, "message": self.message}}
        if self.details is not None:
            body["error"]["details"] = self.details
        return body


def not_found(resource: str, resource_id: str) -> ApiError:
    return ApiError(404, "not_found", f"{resource} not found: {resource_id}")


def validation_error(message: str, details: Any = None) -> ApiError:
    return ApiError(422, "validation_error", message, details)
