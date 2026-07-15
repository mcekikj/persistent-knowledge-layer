from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any


class KnowledgeModel(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float]: ...

    @abstractmethod
    def extract_knowledge(self, title: str, text: str) -> dict[str, Any]: ...

    @abstractmethod
    def answer(self, question: str, context: str) -> str: ...


class DemoKnowledgeModel(KnowledgeModel):
    """Deterministic fallback so the package can run without Azure credentials."""

    def embed(self, text: str) -> list[float]:
        # Not a semantic embedding. It only keeps the local demo interface compatible.
        values = [0.0] * 16
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            values[hash(token) % len(values)] += 1.0
        magnitude = sum(v * v for v in values) ** 0.5 or 1.0
        return [v / magnitude for v in values]

    def extract_knowledge(self, title: str, text: str) -> dict[str, Any]:
        headings = re.findall(r"^#{1,3}\s+(.+)$", text, flags=re.MULTILINE)
        terms = []
        dictionary = {
            "replacement cost": "Replacement Cost Value",
            "actual cash value": "Actual Cash Value",
            # Legacy and colloquial synonyms map to the same canonical concept, so an
            # ingested document that says "depreciated value" resolves onto the existing
            # actual-cash-value page instead of creating a duplicate.
            "depreciated value": "Actual Cash Value",
            "cash settlement basis": "Actual Cash Value",
            "recoverable depreciation": "Recoverable Depreciation",
            "depreciation holdback": "Recoverable Depreciation",
            "water damage": "Sudden and Accidental Water Damage",
            "roof age": "Roof Age Risk",
            "high-wind": "High-Wind Zone H3",
            "human review": "Human Validation Point",
        }
        lowered = text.lower()
        seen: set[str] = set()
        for needle, label in dictionary.items():
            if needle in lowered and label not in seen:
                seen.add(label)
                terms.append({"name": label, "summary": f"Candidate concept extracted from {title}.", "confidence": 0.65})
        return {
            "summary": " ".join(re.split(r"(?<=[.!?])\s+", text.strip())[:3])[:1200],
            "headings": headings,
            "concepts": terms,
            "relationships": [],
        }

    def answer(self, question: str, context: str) -> str:
        """Deterministic, no model call.

        It is deliberately dumb, but it enforces the one rule that matters: if the context
        carries an unresolved contradiction, the answer leads with that and refuses to pick a
        side. In Azure mode the model writes the prose; the rule is the same.
        """
        parts = []
        if "UNRESOLVED CONTRADICTIONS" in context:
            parts.append(
                "The position is NOT SETTLED. The knowledge base holds an unresolved contradiction "
                "covering this question, so no answer is given. Both conflicting sources are "
                "returned in the `contradictions` field with their effective dates and the "
                "accountable owner. Selecting the more recent document would not be a resolution."
            )
        if "TEMPORAL SCOPE" in context:
            parts.append(
                "This answer is scoped to the supplied as-of date. Sources that had not taken "
                "effect by then were excluded, and a source that is superseded today but was in "
                "force on that date has been retained."
            )
        compact = " ".join(context.split())
        parts.append(f"Retrieved context: {compact[:1400]}")
        parts.append(
            "This demonstration is advisory only. No coverage, underwriting or fraud decision is "
            "made here; that is reserved to an authorized professional."
        )
        return " ".join(parts)


class FoundryKnowledgeModel(KnowledgeModel):
    """Microsoft Foundry / Azure OpenAI v1 client."""

    def __init__(self, base_url: str, chat_model: str, embedding_model: str, api_key: str | None = None):
        from openai import OpenAI

        if api_key:
            credential = api_key
        else:
            from azure.identity import DefaultAzureCredential, get_bearer_token_provider
            credential = get_bearer_token_provider(
                DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
            )
        self.client = OpenAI(base_url=base_url.rstrip("/") + "/", api_key=credential)
        self.chat_model = chat_model
        self.embedding_model = embedding_model

    def embed(self, text: str) -> list[float]:
        result = self.client.embeddings.create(model=self.embedding_model, input=text)
        return result.data[0].embedding

    def extract_knowledge(self, title: str, text: str) -> dict[str, Any]:
        prompt = f"""You maintain a versioned insurance-domain knowledge wiki.
Return JSON only with keys: summary, concepts, relationships, comparison_updates, open_questions.
Each concept needs name, summary, aliases, confidence and evidence_quotes.
Each relationship needs source, relation, target, reason, confidence and evidence_quote.
Never make a coverage decision. Preserve scopes, dates, exceptions and contradictions.

SOURCE TITLE: {title}
SOURCE CONTENT:
{text[:50000]}
"""
        # Two guards, both learned from live seeding runs. gpt-5-family models spend
        # reasoning tokens out of the same output budget, so a tight cap truncates the JSON
        # mid-string: keep extraction reasoning light and give the answer room. And merely
        # asking for JSON is not enough - JSON mode constrains the decoder to emit valid
        # JSON. Strict JSON-Schema structured outputs remain the full production fix.
        last_error: Exception | None = None
        for _ in range(2):
            response = self.client.responses.create(
                model=self.chat_model,
                input=prompt,
                max_output_tokens=16000,
                reasoning={"effort": "low"},
                text={"format": {"type": "json_object"}},
            )
            try:
                return self._parse_json(response.output_text)
            except json.JSONDecodeError as exc:
                last_error = exc
        raise last_error

    def answer(self, question: str, context: str) -> str:
        prompt = f"""Answer the question using only the provided context.

RULES, in priority order:

1. If the context contains an UNRESOLVED CONTRADICTION relevant to the question, you must say
   so first. Present both conflicting statements with their source IDs and effective dates.
   Do NOT choose between them. Do NOT prefer the more recent document - recency is not
   applicability. Name the accountable owner. Then stop; do not answer the underlying question
   as though it were settled.

2. Respect the temporal scope. If an as-of date is given, apply the documentation in force on
   that date, not the documentation in force today. A source that is superseded today may be
   the governing source for an earlier loss.

3. Preserve the scope of every rule you quote. A rule that applies to new business in one zone
   is not a general rule. State the qualifier every time you state the number.

4. Cite source IDs in square brackets. A wiki page is synthesized knowledge and is NEVER a
   source - cite the underlying document instead.

5. Do not make a coverage, underwriting or fraud determination, and do not tell a customer that
   a decision has been made. You may summarize, retrieve, identify gaps, propose and flag.

QUESTION:
{question}

CONTEXT:
{context[:70000]}
"""
        response = self.client.responses.create(model=self.chat_model, input=prompt, max_output_tokens=1800)
        return response.output_text

    @staticmethod
    def _parse_json(value: str) -> dict[str, Any]:
        cleaned = value.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL)
        return json.loads(cleaned)
