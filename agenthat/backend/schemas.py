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


class ProjectToolsUpdate(BaseModel):
    enabled: list[str]


class TaskCreate(BaseModel):
    project_id: str
    prompt: str = Field(min_length=1, max_length=8000)
    title: str = Field(default="", max_length=200)


class TaskApproval(BaseModel):
    step_id: str


class TaskMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class ObservationCreate(BaseModel):
    project_id: str
    title: str = Field(min_length=1, max_length=300)
    summary: str = Field(default="", max_length=8000)
    target: str = Field(default="", max_length=2048)
    data: dict[str, Any] = Field(default_factory=dict)
    source: str = Field(default="manual", max_length=40)


class ObservationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    summary: str | None = Field(default=None, max_length=8000)
    data: dict[str, Any] | None = None


class ObservationImportItem(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    summary: str = ""
    target: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    source: str = "import"


class ObservationImport(BaseModel):
    project_id: str
    observations: list[ObservationImportItem]


class FindingCreate(BaseModel):
    project_id: str
    title: str = Field(min_length=1, max_length=300)
    category: str = ""
    severity: str = "info"
    confidence: str = "low"
    status: str = "draft"
    asset: str = ""
    description: str = ""
    impact: str = ""
    remediation: str = ""
    refs: list[str] = Field(default_factory=list)
    observation_ids: list[str] = Field(default_factory=list)


class FindingUpdate(BaseModel):
    title: str | None = None
    category: str | None = None
    severity: str | None = None
    confidence: str | None = None
    status: str | None = None
    asset: str | None = None
    description: str | None = None
    impact: str | None = None
    remediation: str | None = None
    refs: list[str] | None = None
    observation_ids: list[str] | None = None


class ReportGenerate(BaseModel):
    project_id: str
    finding_ids: list[str] | None = None
    title: str | None = None


class ReportUpdate(BaseModel):
    title: str | None = None
    content: str | None = None


class ReportReview(BaseModel):
    reviewed: bool = True


class EvidenceImport(BaseModel):
    project_id: str
    path: str
    finding_id: str | None = None
    source: str = "import"
    notes: str = ""


class EvidenceDerived(BaseModel):
    notes: str = Field(default="", max_length=2000)
    filename: str | None = None
    text_content: str | None = None


class TerminalSessionCreate(BaseModel):
    project_id: str
    shell: str = "powershell"
    cols: int = 100
    rows: int = 30


class TerminalInput(BaseModel):
    data: str = Field(max_length=65536)


class TerminalResize(BaseModel):
    cols: int
    rows: int


class BrowserSessionCreate(BaseModel):
    project_id: str


class BrowserSessionUpdate(BaseModel):
    url: str | None = None
    title: str | None = None


class BrowserHistoryCreate(BaseModel):
    url: str
    title: str = ""


class BrowserObservationCreate(BaseModel):
    title: str | None = None
    summary: str = ""
    target: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
