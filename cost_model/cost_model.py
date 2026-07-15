"""Illustrative token-volume model for simple RAG versus a wiki + RAG hybrid.

The script intentionally avoids hard-coding Azure prices. Insert current model prices,
search capacity, storage and compute costs from the Azure Pricing Calculator.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import json


@dataclass
class Assumptions:
    documents: int = 50
    average_document_tokens: int = 6_000
    questions: int = 1_000
    rag_context_tokens_per_question: int = 6_000
    wiki_context_tokens_per_question: int = 1_350
    verification_share: float = 0.25
    verification_tokens: int = 1_500
    compilation_multiplier: float = 1.67


def estimate(a: Assumptions) -> dict[str, float | int | None]:
    corpus_tokens = a.documents * a.average_document_tokens
    compilation_tokens = corpus_tokens * a.compilation_multiplier
    rag_context = a.questions * a.rag_context_tokens_per_question
    hybrid_per_question = a.wiki_context_tokens_per_question + a.verification_share * a.verification_tokens
    hybrid_context = a.questions * hybrid_per_question
    saving_per_question = a.rag_context_tokens_per_question - hybrid_per_question
    break_even = compilation_tokens / saving_per_question if saving_per_question > 0 else None
    return {
        "corpus_tokens": corpus_tokens,
        "wiki_compilation_tokens": round(compilation_tokens),
        "rag_query_context_tokens": round(rag_context),
        "hybrid_query_context_tokens": round(hybrid_context),
        "context_tokens_saved": round(rag_context - hybrid_context),
        "estimated_break_even_questions": round(break_even, 1) if break_even else None,
    }


if __name__ == "__main__":
    assumptions = Assumptions()
    print(json.dumps({"assumptions": asdict(assumptions), "result": estimate(assumptions)}, indent=2))
