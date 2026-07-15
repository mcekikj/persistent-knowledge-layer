from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    mode: Literal["auto", "wiki", "evidence", "hybrid"] = "auto"
    top_k: int = Field(default=5, ge=1, le=20)
    as_of: str | None = Field(
        default=None,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description=(
            "The date the question is ABOUT, not the date it is asked. For a claim, the date of "
            "loss. Selects the documentation in force on that date."
        ),
        examples=["2026-02-20"],
    )


class Citation(BaseModel):
    source_id: str
    title: str
    excerpt: str | None = None
    page: int | None = None


class QueryResponse(BaseModel):
    mode_used: str
    answer: str
    as_of: str | None = None
    wiki_items: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    contradictions: list[dict[str, Any]] = []
    warnings: list[str] = []
    citations: list[Citation] = []


class CostEstimateRequest(BaseModel):
    documents: int = Field(default=50, ge=1)
    average_document_tokens: int = Field(default=6000, ge=100)
    questions: int = Field(default=1000, ge=1)
    rag_context_tokens_per_question: int = Field(default=6000, ge=0)
    wiki_context_tokens_per_question: int = Field(default=1350, ge=0)
    verification_share: float = Field(default=0.25, ge=0, le=1)
    verification_tokens: int = Field(default=1500, ge=0)
    compilation_multiplier: float = Field(default=1.67, ge=0)


class IngestTextRequest(BaseModel):
    document_id: str = Field(min_length=3, max_length=100)
    title: str = Field(min_length=3, max_length=300)
    text: str = Field(min_length=20)
    effective_date: str | None = None
