from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field, HttpUrl, model_validator


class PodcastRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=500)
    target_minutes: float = Field(default=10, ge=1, le=180)
    audience: str = Field(default="general", max_length=200)
    style: str = Field(default="informative", max_length=100)
    voice: str = Field(default="alloy", max_length=100)
    language: str = Field(default="en", min_length=2, max_length=20)
    max_sources: int = Field(default=8, ge=1, le=30)


class Source(BaseModel):
    id: str
    title: str
    url: HttpUrl
    content: str
    published_at: str | None = None


class ResearchClaim(BaseModel):
    text: str
    source_ids: list[str] = Field(min_length=1)


class ResearchBrief(BaseModel):
    summary: str
    claims: list[ResearchClaim]


class OutlineItem(BaseModel):
    title: str
    purpose: str
    claim_ids: list[int] = Field(default_factory=list)


class Outline(BaseModel):
    title: str
    items: list[OutlineItem]


class ScriptSegment(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    speaker: str = "host"
    text: str
    source_ids: list[str] = Field(default_factory=list)
    factual: bool = True
    estimated_seconds: float = Field(default=0, ge=0)


class VerificationResult(BaseModel):
    segment_id: str
    supported: bool
    reason: str = ""
    revised_text: str | None = None
    source_ids: list[str] = Field(default_factory=list)


class Voice(BaseModel):
    id: str
    name: str
    provider: str
    consent_confirmed: bool = False


class JobStatus(StrEnum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class Artifact(BaseModel):
    name: str
    media_type: str
    path: str


class JobState(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    status: JobStatus = JobStatus.queued
    stage: str = "queued"
    request: PodcastRequest
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    error: str | None = None
    artifacts: list[Artifact] = Field(default_factory=list)
    segments: list[ScriptSegment] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SegmentRegeneration(BaseModel):
    text: str | None = Field(default=None, min_length=1)


class LLMResearchPlan(BaseModel):
    queries: list[str] = Field(min_length=1, max_length=10)


class LLMScript(BaseModel):
    segments: list[ScriptSegment]
