from __future__ import annotations

import re
from typing import Any

from .llm import KnowledgeModel
from .repository import WikiRepository
from .retrieval import EvidenceStore, chunk_text
from .storage import BlobSourceStore, LocalSourceStore

# Object types the wiki search ranks. Relationships are traversed, not ranked directly.
SEARCHABLE_TYPES = {"concept", "decision", "comparison", "contradiction", "process", "open_question"}

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "of", "for", "to", "in", "on", "and", "or",
    "what", "which", "how", "does", "do", "did", "this", "that", "it", "be", "with", "at", "by",
    "our", "we", "i", "can", "should", "would", "if", "not", "there", "has", "have", "had",
}


class KnowledgePipeline:
    def __init__(
        self,
        repository: WikiRepository,
        evidence: EvidenceStore,
        model: KnowledgeModel,
        source_store: BlobSourceStore | LocalSourceStore | None = None,
        workspace_id: str = "default",
    ):
        self.repository = repository
        self.evidence = evidence
        self.model = model
        self.source_store = source_store
        self.workspace_id = workspace_id

    # ------------------------------------------------------------------ routing

    def choose_mode(self, question: str, requested: str) -> str:
        if requested != "auto":
            return requested
        lowered = question.lower()
        evidence_markers = ["exact", "quote", "source", "document", "what does", "page", "wording", "clause"]
        synthesis_markers = ["compare", "why", "relationship", "decision", "recommend", "across", "differ"]
        has_evidence = any(m in lowered for m in evidence_markers)
        has_synthesis = any(m in lowered for m in synthesis_markers)
        if has_evidence and has_synthesis:
            return "hybrid"
        if has_evidence:
            return "evidence"
        if has_synthesis:
            return "hybrid"
        return "wiki"

    # -------------------------------------------------------------------- query

    def query(
        self,
        question: str,
        requested_mode: str,
        top_k: int,
        as_of: str | None = None,
    ) -> dict[str, Any]:
        """Answer a question.

        `as_of` is the date the question is *about* - for a claim, the date of loss. It is not
        the date the question is asked. Sources that had not taken effect by then are dropped,
        and a superseded source that was still in force on that date is kept and marked.
        """
        mode = self.choose_mode(question, requested_mode)

        wiki_items = self._search_wiki(question, top_k) if mode in {"wiki", "hybrid"} else []
        evidence = self.evidence.search(question, top_k) if mode in {"evidence", "hybrid"} else []

        if as_of:
            evidence = self._filter_by_date(evidence, as_of)

        contradictions = self._contradictions_for(wiki_items)
        warnings = self._warnings(evidence, contradictions, as_of)

        context = self._build_context(wiki_items, evidence, contradictions, as_of)
        answer = self.model.answer(question, context)

        return {
            "mode_used": mode,
            "as_of": as_of,
            "answer": answer,
            "wiki_items": wiki_items,
            "evidence": evidence,
            "contradictions": contradictions,
            "warnings": warnings,
            "citations": self._citations(evidence, wiki_items),
        }

    # ---------------------------------------------------------------- ingestion

    def ingest(
        self, document_id: str, title: str, text: str, effective_date: str | None = None
    ) -> dict[str, Any]:
        extracted = self.model.extract_knowledge(title, text)

        source_uri = None
        if self.source_store:
            source_uri = self.source_store.upload_text(
                self.workspace_id, document_id, f"{document_id}.txt", text
            )

        source = {
            "id": document_id,
            "type": "source",
            "title": title,
            "summary": extracted.get("summary", ""),
            "effective_date": effective_date,
            "status": "current",
            "source_uri": source_uri,
        }
        self.repository.upsert_item(source)
        self.evidence.index_document(source, chunk_text(text))

        created_concepts = []
        for candidate in extracted.get("concepts", []):
            name = (candidate.get("name") or "").strip()
            if not name:
                continue
            existing = self._resolve_concept(name, candidate.get("aliases", []))
            item_id = existing["id"] if existing else slugify(name)
            prior = existing or {}

            merged_aliases = sorted(
                {*(prior.get("aliases") or []), *(candidate.get("aliases") or [])}
                - {prior.get("title", ""), name}
            )
            concept = {
                "id": item_id,
                "type": "concept",
                "title": prior.get("title", name),
                "summary": candidate.get("summary") or prior.get("summary", ""),
                "aliases": merged_aliases,
                "source_ids": sorted({*(prior.get("source_ids") or []), document_id}),
                "confidence": candidate.get("confidence", prior.get("confidence", 0.6)),
                "status": prior.get("status", "provisional"),
            }
            self.repository.upsert_item(concept)
            created_concepts.append({**concept, "resolved_to_existing": bool(existing)})

        return {"source": source, "concepts": created_concepts, "extraction": extracted}

    def _resolve_concept(self, name: str, aliases: list[str]) -> dict[str, Any] | None:
        """Entity resolution: exact id, then title, then alias.

        Without this, 'cash settlement basis', 'depreciated value' and 'ACV' each become their
        own page and the wiki fragments into synonyms. The demo stops at alias matching. A
        production system would add embedding similarity and an LLM adjudication step for the
        ambiguous middle, which is where the interesting failures live.
        """
        candidates = {name.lower(), *(a.lower() for a in aliases)}
        for concept in self.repository.list_items("concept"):
            if concept["id"] == slugify(name):
                return concept
            known = {concept["title"].lower(), *(a.lower() for a in concept.get("aliases", []))}
            if candidates & known:
                return concept
        return None

    # ---------------------------------------------------------------- internals

    def _search_wiki(self, question: str, top_k: int) -> list[dict[str, Any]]:
        terms = {t for t in re.findall(r"[a-z0-9]+", question.lower()) if t not in STOPWORDS}
        lowered = question.lower()
        ranked = []
        for item in self.repository.list_items():
            if item.get("type") not in SEARCHABLE_TYPES:
                continue
            haystack = " ".join(
                str(item.get(k, ""))
                for k in ["title", "summary", "aliases", "question", "rationale", "scope", "why_not_resolved"]
            ).lower()
            score = sum(1 for t in re.findall(r"[a-z0-9]+", haystack) if t in terms)

            # An alias hit is a strong signal: the user reached for a synonym the wiki knows.
            for alias in item.get("aliases", []):
                if alias.lower() in lowered:
                    score += 5
            # A contested concept must not be quietly outranked by a clean one.
            if item.get("status") == "contested" and score:
                score += 3
            if score:
                ranked.append((score, item))
        ranked.sort(key=lambda pair: pair[0], reverse=True)
        return [{**item, "wiki_score": score} for score, item in ranked[:top_k]]

    def _contradictions_for(self, wiki_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Pull in every contradiction touching a retrieved concept, even where the contradiction
        object itself did not rank. Someone asking about trace and access gets the conflict
        whether or not they used the word 'contradiction'."""
        wanted: set[str] = set()
        for item in wiki_items:
            if item.get("type") == "contradiction":
                wanted.add(item["id"])
            wanted.update(item.get("contradiction_ids", []))
        concept_ids = {i["id"] for i in wiki_items if i.get("type") == "concept"}

        found = []
        for con in self.repository.list_items("contradiction"):
            if con["id"] in wanted or (set(con.get("concept_ids", [])) & concept_ids):
                found.append(con)
        return found

    def _filter_by_date(self, evidence: list[dict[str, Any]], as_of: str) -> list[dict[str, Any]]:
        sources = {s["id"]: s for s in self.repository.list_items("source")}
        kept = []
        for chunk in evidence:
            source = sources.get(chunk.get("source_id"))
            if not source:
                kept.append(chunk)
                continue

            effective = source.get("effective_date")
            superseded_on = source.get("superseded_on")

            # Not yet in force at the date in question.
            if effective and effective > as_of:
                continue
            # Already replaced by the date in question.
            if superseded_on and superseded_on <= as_of:
                continue

            if source.get("status") == "superseded":
                chunk = {
                    **chunk,
                    "in_force_at_as_of": True,
                    "note": (
                        f"superseded today, but in force on {as_of} - this is the version that "
                        f"governs a loss on that date"
                    ),
                }
            kept.append(chunk)
        return kept

    def _warnings(
        self, evidence: list[dict[str, Any]], contradictions: list[dict[str, Any]], as_of: str | None
    ) -> list[str]:
        warnings = []
        for con in contradictions:
            if con.get("status") == "unresolved":
                warnings.append(
                    f"UNRESOLVED CONTRADICTION ({con['id']}): {con['title']} "
                    f"The system will not choose between the conflicting sources. "
                    f"Owner: {con.get('accountable_owner', 'unassigned')}."
                )
        sources = {s["id"]: s for s in self.repository.list_items("source")}
        for chunk in evidence:
            source = sources.get(chunk.get("source_id"), {})
            if source.get("status") == "superseded" and not chunk.get("in_force_at_as_of"):
                warnings.append(
                    f"SUPERSEDED SOURCE: {source['id']} was replaced by "
                    f"{source.get('superseded_by')} on {source.get('superseded_on')}."
                )
        if as_of:
            warnings.append(f"Answered as at {as_of}, not as at today.")
        return sorted(set(warnings))

    @staticmethod
    def _build_context(
        wiki_items: list[dict[str, Any]],
        evidence: list[dict[str, Any]],
        contradictions: list[dict[str, Any]],
        as_of: str | None,
    ) -> str:
        sections = []

        if as_of:
            sections.append(
                f"TEMPORAL SCOPE: answer as at {as_of}. Apply the documentation in force on that "
                f"date, not the documentation in force today."
            )

        if contradictions:
            lines = []
            for con in contradictions:
                lines.append(f"[{con['id']}] {con['title']} - STATUS: {str(con.get('status', '')).upper()}")
                for st in con.get("statements", []):
                    lines.append(
                        f"    - {st['source_id']} ({st.get('locator', '')}, effective "
                        f"{st.get('effective_date', '?')}): {st['statement']}"
                    )
                lines.append(f"    - Accountable owner: {con.get('accountable_owner', 'unassigned')}")
            sections.append(
                "UNRESOLVED CONTRADICTIONS. You MUST present both positions with their sources and "
                "state that the position is unresolved. You MUST NOT choose between them, and you "
                "MUST NOT prefer the more recent document - recency is not applicability:\n"
                + "\n".join(lines)
            )

        if wiki_items:
            lines = []
            for item in wiki_items:
                label = item.get("title", item.get("id"))
                summary = item.get("summary") or item.get("question", "")
                flag = " [CONTESTED]" if item.get("status") == "contested" else ""
                lines.append(
                    f"- [{item.get('type')}]{flag} {label}: {summary} Sources={item.get('source_ids', [])}"
                )
            sections.append("MAINTAINED WIKI (synthesized - never cite a wiki page as a source):\n" + "\n".join(lines))

        if evidence:
            lines = []
            for item in evidence:
                note = f" [{item['note']}]" if item.get("note") else ""
                lines.append(
                    f"- [{item.get('source_id')}]{note} {item.get('title')}: {item.get('content', '')[:1800]}"
                )
            sections.append("RAW EVIDENCE (authoritative - cite these):\n" + "\n".join(lines))

        return "\n\n".join(sections) or "No relevant context was found."

    @staticmethod
    def _citations(
        evidence: list[dict[str, Any]], wiki_items: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        citations: dict[str, dict[str, Any]] = {}
        for item in evidence:
            source_id = item.get("source_id")
            citations[source_id] = {
                "source_id": source_id,
                "title": item.get("title", source_id),
                "excerpt": item.get("content", "")[:300],
                "page": None,
            }
        for item in wiki_items:
            for source_id in item.get("source_ids", []):
                citations.setdefault(
                    source_id,
                    {"source_id": source_id, "title": source_id, "excerpt": None, "page": None},
                )
        return list(citations.values())


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
