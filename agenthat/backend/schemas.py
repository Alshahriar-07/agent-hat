"""Pydantic request models for API boundaries."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    program: str = Field(default="", max_length=200)
    description: str = Field(default="", max_length=4000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Project name is required.")
        return value


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    program: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    status: Literal["active", "archived"] | None = None


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(default="", max_length=200_000)


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, max_length=200_000)


class ScopeVersionCreate(BaseModel):
    allow_rules: list[str] = Field(default_factory=list)
    deny_rules: list[str] = Field(default_factory=list)
    constraints: dict[str, Any] = Field(default_factory=dict)


class SettingsUpdate(BaseModel):
    values: dict[str, Any]


class ProviderCreate(BaseModel):
    provider_type: str
    display_name: str = ""
    endpoint: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProviderUpdate(BaseModel):
    display_name: str | None = None
    endpoint: str | None = None
    metadata: dict[str, Any] | None = None


class CredentialSet(BaseModel):
    api_key: str = Field(min_length=1)


class ModelDefaultsUpdate(BaseModel):
    provider_profile_id: str = ""
    model: str = ""


class AssignmentItem(BaseModel):
    role: str
    provider_profile_id: str | None = None
    model_id: str = ""
    settings: dict[str, Any] = Field(default_factory=dict)


class AssignmentsUpdate(BaseModel):
    assignments: list[AssignmentItem]
