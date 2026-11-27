"""Pydantic request models and validation boundaries."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Status = Literal["open", "in_progress", "closed"]
Category = Literal[
    "schedule", "cost", "quality", "resource", "technical",
    "external", "compliance", "scope", "other",
]
Priority = Literal["P1", "P2", "P3", "P4"]


class RiskCreate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title_zh: str = Field(min_length=1, max_length=160)
    title_en: str = Field(default="", max_length=220)
    description_zh: str = Field(default="", max_length=8000)
    description_en: str = Field(default="", max_length=8000)
    category: Category = "other"
    owner: str = Field(default="", max_length=100)
    status: Status = "open"
    likelihood: int = Field(default=3, ge=1, le=5)
    impact: int = Field(default=3, ge=1, le=5)
    mitigation_zh: str = Field(default="", max_length=5000)
    mitigation_en: str = Field(default="", max_length=5000)
    due_date: str | None = Field(default=None, max_length=32)
    tags: list[str] = Field(default_factory=list)

    @field_validator(
        "title_zh", "title_en", "description_zh", "description_en", "owner",
        "mitigation_zh", "mitigation_en", mode="before",
    )
    @classmethod
    def strip_strings(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for tag in value:
            tag = str(tag).strip()[:30]
            if tag and tag not in cleaned:
                cleaned.append(tag)
        return cleaned[:10]


class RiskUpdate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title_zh: str | None = Field(default=None, min_length=1, max_length=160)
    title_en: str | None = Field(default=None, max_length=220)
    description_zh: str | None = Field(default=None, max_length=8000)
    description_en: str | None = Field(default=None, max_length=8000)
    category: Category | None = None
    owner: str | None = Field(default=None, max_length=100)
    status: Status | None = None
    likelihood: int | None = Field(default=None, ge=1, le=5)
    impact: int | None = Field(default=None, ge=1, le=5)
    mitigation_zh: str | None = Field(default=None, max_length=5000)
    mitigation_en: str | None = Field(default=None, max_length=5000)
    due_date: str | None = Field(default=None, max_length=32)
    tags: list[str] | None = None

    @field_validator(
        "title_zh", "title_en", "description_zh", "description_en", "owner",
        "mitigation_zh", "mitigation_en", mode="before",
    )
    @classmethod
    def strip_strings(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        cleaned: list[str] = []
        for tag in value:
            tag = str(tag).strip()[:30]
            if tag and tag not in cleaned:
                cleaned.append(tag)
        return cleaned[:10]


class RiskAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    risk_id: int | None = None
    title_zh: str = Field(min_length=1, max_length=160)
    title_en: str = Field(default="", max_length=220)
    description_zh: str = Field(default="", max_length=8000)
    description_en: str = Field(default="", max_length=8000)
    category: Category = "other"
    owner: str = Field(default="", max_length=100)
    status: Status = "open"
    likelihood: int = Field(default=3, ge=1, le=5)
    impact: int = Field(default=3, ge=1, le=5)
    mitigation_zh: str = Field(default="", max_length=5000)
    mitigation_en: str = Field(default="", max_length=5000)
    due_date: str | None = None


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_name_zh: str | None = Field(default=None, max_length=120)
    project_name_en: str | None = Field(default=None, max_length=160)
    report_title_zh: str | None = Field(default=None, max_length=120)
    report_title_en: str | None = Field(default=None, max_length=160)
    prepared_by: str | None = Field(default=None, max_length=120)

    @field_validator("*", mode="before")
    @classmethod
    def strip_strings(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class StatusUpdate(BaseModel):
    status: Status