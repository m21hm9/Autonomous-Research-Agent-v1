from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


ExpertiseLevel = Literal["beginner", "intermediate", "expert"]
InteractionType = Literal["viewed", "selected", "rejected", "saved", "read", "rated"]
InsightType = Literal["contribution", "methodology", "result", "limitation", "future_work"]


class UserProfile(BaseModel):
    id: UUID
    email: str | None = None
    expertise_level: ExpertiseLevel = "intermediate"
    research_interests: dict[str, Any] = Field(default_factory=dict)
    settings: dict[str, Any] = Field(default_factory=dict)


class UserPreferences(BaseModel):
    user_id: UUID
    topic_weights: dict[str, float] = Field(default_factory=dict)
    author_weights: dict[str, float] = Field(default_factory=dict)
    venue_weights: dict[str, float] = Field(default_factory=dict)
    keyword_blacklist: list[str] = Field(default_factory=list)


class Session(BaseModel):
    id: UUID
    user_id: UUID | None = None
    current_query: str | None = None
    selected_papers: list[UUID] = Field(default_factory=list)
    search_history: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime | None = None


class Paper(BaseModel):
    id: UUID | None = None
    arxiv_id: str | None = None
    doi: str | None = None
    title: str
    authors: list[str] = Field(default_factory=list)
    abstract: str | None = None
    venue: str | None = None
    year: int | None = None
    citation_count: int = 0
    pdf_url: str | None = None
    source: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    embedding: list[float] | None = None


class RankedPaper(BaseModel):
    paper_id: UUID
    title: str
    score: float
    score_components: dict[str, float]
    paper_data: dict[str, Any]
    explanation: str


class Insight(BaseModel):
    id: UUID | None = None
    paper_id: UUID
    insight_text: str
    insight_type: InsightType
    confidence_score: float | None = None
    citation_impact_score: float | None = None
    created_at: datetime | None = None


class Interaction(BaseModel):
    id: UUID | None = None
    user_id: UUID
    paper_id: UUID
    interaction_type: InteractionType
    rating: int | None = None
    feedback_text: str | None = None
    rejection_reason: str | None = None
    session_id: UUID | None = None
    created_at: datetime | None = None

