"""Glossary term schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GlossaryTermCreate(BaseModel):
    term: str = Field(min_length=1, max_length=120)
    preferred_translation: str = Field(default="", max_length=200)
    category: str = Field(default="technical", max_length=64)
    pronunciation_hint: str = Field(default="", max_length=160)
    notes: str = Field(default="", max_length=500)
    preserve_exact: bool = True


class GlossaryTermUpdate(BaseModel):
    term: str | None = Field(default=None, min_length=1, max_length=120)
    preferred_translation: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=64)
    pronunciation_hint: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=500)
    preserve_exact: bool | None = None


class GlossaryTermOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    term: str
    preferred_translation: str
    category: str
    pronunciation_hint: str
    notes: str
    preserve_exact: bool
    created_at: datetime
