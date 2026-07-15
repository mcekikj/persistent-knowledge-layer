from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .repository import WikiRepository


def _fm(pairs: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in pairs.items():
        if value in (None, "", [], {}):
            continue
        if isinstance(value, list):
            lines.append(f"{key}: [{', '.join(str(v) for v in value)}]")
        else:
            lines.append(f"{key}: {value}")
    lines.append("---")
    return "\n".join(lines)


def _safe_name(title: str) -> str:
    """Filesystem-safe page name. Obsidian forbids / \\ : * ? " < > | in note titles."""
    cleaned = re.sub(r'[/\\:*?"<>|]', "-", title)
    return re.sub(r"\s+", " ", cleaned).strip(" .-") or "untitled"


def _source_links(source_ids: list[str], prefix: str = "../Sources/") -> str:
    if not source_ids:
        return "- No sources recorded."
    return "\n".join(f"- [[{prefix}{sid}]]" for sid in source_ids)


class ObsidianExporter:
    """Regenerates the whole vault from the structured wiki store.

    The Markdown is a *view*. Cosmos DB, or the local JSON state in demo mode, is the
    source of truth. Nothing here is hand-written: an object that is not in the store
    does not appear in the vault.
    """

    FOLDERS = ["Concepts", "Sources", "Decisions", "Comparisons", "Contradictions", "Processes"]

    def __init__(self, repository: WikiRepository):
        self.repository = repository

    def export(self, target: Path) -> list[str]:
        target.mkdir(parents=True, exist_ok=True)
        for folder in self.FOLDERS:
            (target / folder).mkdir(exist_ok=True)

        concepts = self.repository.list_items("concept")
        sources = self.repository.list_items("source")
        relationships = self.repository.list_items("relationship")
        comparisons = self.repository.list_items("comparison")
        decisions = self.repository.list_items("decision")
        contradictions = self.repository.list_items("contradiction")
        questions = self.repository.list_items("open_question")
        processes = self.repository.list_items("process")

        titles = {c["id"]: c["title"] for c in concepts}
        written: list[str] = []

        written += self._write_concepts(target, concepts, relationships, contradictions, titles)
        written += self._write_sources(target, sources)
        written += self._write_decisions(target, decisions)
        written += self._write_comparisons(target, comparisons, titles)
        written += self._write_contradictions(target, contradictions, titles)
        written += self._write_processes(target, processes)
        written.append(self._write_open_questions(target, questions, contradictions))
        written.append(
            self._write_home(target, concepts, decisions, comparisons, contradictions, processes, sources)
        )
        return written

    def _write_concepts(self, target, concepts, relationships, contradictions, titles) -> list[str]:
        written = []
        by_con_id = {c["id"]: c for c in contradictions}
        for concept in concepts:
            outgoing, incoming = [], []
            for rel in relationships:
                if rel.get("source_id") == concept["id"] and rel.get("target_id") in titles:
                    outgoing.append(
                        f"- **{rel['relation']}** → [[{_safe_name(titles[rel['target_id']])}]]  \n  {rel.get('reason', '')}"
                    )
                elif rel.get("target_id") == concept["id"] and rel.get("source_id") in titles:
                    incoming.append(f"- [[{_safe_name(titles[rel['source_id']])}]] — **{rel['relation']}**")

            callouts = ""
            for con_id in concept.get("contradiction_ids", []):
                con = by_con_id.get(con_id)
                if con:
                    callouts += (
                        f"\n> [!danger] Contested — {con.get('status', '')}\n"
                        f"> {con['title']}\n>\n"
                        f"> This is **not settled**. The system does not choose between the two positions.\n"
                        f"> See [[../Contradictions/{con['id']}]]. "
                        f"Owner: {con.get('accountable_owner', 'unassigned')}.\n"
                    )
            for key, label in [
                ("misreading_warning", "Common misreading"),
                ("alias_note", "Why the aliases matter"),
                ("ownership_note", "Ownership"),
                ("handling_note", "Handling"),
            ]:
                if concept.get(key):
                    callouts += f"\n> [!note] {label}\n> {concept[key]}\n"

            front = _fm(
                {
                    "type": "concept",
                    "concept_id": concept["id"],
                    "status": concept.get("status"),
                    "confidence": concept.get("confidence"),
                    "aliases": concept.get("aliases"),
                    "last_validated_at": concept.get("last_validated_at"),
                }
            )
            rel_out = chr(10).join(outgoing) if outgoing else "- None recorded."
            rel_in = chr(10).join(incoming) if incoming else "- No inbound relationships."

            body = (
                f"{front}\n\n"
                f"# {concept['title']}\n\n"
                f"{concept.get('summary', '')}\n"
                f"{callouts}\n"
                f"## Relationships\n\n{rel_out}\n\n"
                f"### Referenced by\n\n{rel_in}\n\n"
                f"## Sources\n\n{_source_links(concept.get('source_ids', []))}\n"
            )
            path = target / "Concepts" / f"{_safe_name(concept['title'])}.md"
            path.write_text(body, encoding="utf-8")
            written.append(str(path))
        return written

    def _write_sources(self, target, sources) -> list[str]:
        written = []
        for source in sources:
            superseded = ""
            if source.get("status") == "superseded":
                superseded = (
                    f"\n> [!danger] Superseded\n"
                    f"> Replaced by [[{source.get('superseded_by')}]] on {source.get('superseded_on')}.\n>\n"
                    f"> Retained because a loss with a date of loss while this version was in force is\n"
                    f"> still assessed against it. Do not treat it as current guidance.\n"
                )
            front = _fm(
                {
                    "type": "source",
                    "source_id": source["id"],
                    "doc_class": source.get("doc_class"),
                    "version": source.get("version"),
                    "effective_date": source.get("effective_date"),
                    "status": source.get("status"),
                }
            )
            body = (
                f"{front}\n\n"
                f"# {source['id']} — {source['title']}\n"
                f"{superseded}\n"
                f"{source.get('summary', '')}\n\n"
                f"## Metadata\n\n"
                f"| Field | Value |\n|---|---|\n"
                f"| Class | {source.get('doc_class', '—')} |\n"
                f"| Version | {source.get('version', '—')} |\n"
                f"| Effective date | {source.get('effective_date', '—')} |\n"
                f"| Status | {source.get('status', '—')} |\n"
                f"| Raw file | `demo_data/raw/{source.get('path', '')}` |\n"
            )
            path = target / "Sources" / f"{source['id']}.md"
            path.write_text(body, encoding="utf-8")
            written.append(str(path))
        return written

    def _write_decisions(self, target, decisions) -> list[str]:
        written = []
        for d in decisions:
            front = _fm(
                {
                    "type": "decision",
                    "decision_id": d["id"],
                    "status": d.get("status"),
                    "effective_date": d.get("effective_date"),
                    "accountable_owner": d.get("accountable_owner"),
                }
            )
            scope = f"## Scope\n\n{d['scope']}\n\n" if d.get("scope") else ""
            rationale = ""
            if d.get("rationale"):
                rationale = (
                    f"## Why\n\n{d['rationale']}\n\n"
                    f"*Rationale preserved from [[../Sources/{d.get('rationale_source', '')}]]. "
                    f"It is recorded here because it survives in no policy document.*\n\n"
                )
            why = (
                f"## Why this page exists\n\n{d['why_this_page_exists']}\n\n"
                if d.get("why_this_page_exists")
                else ""
            )
            body = (
                f"{front}\n\n"
                f"# {d['title']}\n\n"
                f"## Decision\n\n{d.get('summary', '')}\n\n"
                f"{scope}{rationale}{why}"
                f"## Sources\n\n{_source_links(d.get('source_ids', []))}\n"
            )
            path = target / "Decisions" / f"{_safe_name(d['title'])}.md"
            path.write_text(body, encoding="utf-8")
            written.append(str(path))
        return written

    def _write_comparisons(self, target, comparisons, titles) -> list[str]:
        written = []
        for comp in comparisons:
            subjects = comp.get("subjects", [])
            headers = [titles.get(s, s) for s in subjects]
            rows = ["| Dimension | " + " | ".join(headers) + " |", "|---" * (len(headers) + 1) + "|"]
            for dim in comp.get("dimensions", []):
                cells = [str(dim.get(s, "—")) for s in subjects]
                rows.append(f"| **{dim.get('name', '')}** | " + " | ".join(cells) + " |")

            why = ""
            if comp.get("why_this_page_exists"):
                why = f"\n> [!tip] Why this page exists\n> {comp['why_this_page_exists']}\n"

            body = (
                f"{_fm({'type': 'comparison', 'comparison_id': comp['id']})}\n\n"
                f"# {comp['title']}\n\n"
                f"{chr(10).join(rows)}\n"
                f"{why}\n"
                f"## Sources\n\n{_source_links(comp.get('source_ids', []))}\n"
            )
            path = target / "Comparisons" / f"{_safe_name(comp['title'])}.md"
            path.write_text(body, encoding="utf-8")
            written.append(str(path))
        return written

    def _write_contradictions(self, target, contradictions, titles) -> list[str]:
        written = []
        for con in contradictions:
            statements = []
            for st in con.get("statements", []):
                statements.append(
                    f"### [[../Sources/{st['source_id']}]] — {st.get('locator', '')}\n\n"
                    f"> {st['statement']}\n\n"
                    f"*Effective {st.get('effective_date', '—')} · status: {st.get('status', '—')}*\n"
                )
            affected = "\n".join(
                f"- [[../Concepts/{_safe_name(titles[cid])}]]" for cid in con.get("concept_ids", []) if cid in titles
            )
            front = _fm(
                {
                    "type": "contradiction",
                    "contradiction_id": con["id"],
                    "status": con.get("status"),
                    "severity": con.get("severity"),
                    "accountable_owner": con.get("accountable_owner"),
                    "raised_on": con.get("raised_on"),
                }
            )
            body = (
                f"{front}\n\n"
                f"# {con['title']}\n\n"
                f"> [!danger] Status: {str(con.get('status', '')).upper()}\n"
                f"> This conflict is **not resolved**. The system does not choose between these statements.\n"
                f"> Accountable owner: **{con.get('accountable_owner', 'unassigned')}**.\n"
                f"> Raised in [[../Sources/{con.get('raised_in', '')}]] on {con.get('raised_on', '—')}.\n\n"
                f"## The conflicting statements\n\n{chr(10).join(statements)}\n"
                f"## Why it is not resolved\n\n{con.get('why_not_resolved', '')}\n\n"
                f"## Consequences\n\n"
                f"{chr(10).join(f'- {c}' for c in con.get('consequences', [])) or '- None recorded.'}\n\n"
                f"## Open actions\n\n"
                f"{chr(10).join(f'- {a}' for a in con.get('open_actions', [])) or '- None recorded.'}\n\n"
                f"## Required system behaviour\n\n{con.get('system_behaviour', '')}\n\n"
                f"## Concepts affected\n\n{affected or '- None recorded.'}\n\n"
                f"## Sources\n\n{_source_links(con.get('source_ids', []))}\n"
            )
            path = target / "Contradictions" / f"{con['id']}.md"
            path.write_text(body, encoding="utf-8")
            written.append(str(path))
        return written

    def _write_processes(self, target, processes) -> list[str]:
        written = []
        for proc in processes:
            steps = "\n".join(f"{i}. {s}" for i, s in enumerate(proc.get("steps", []), start=1))
            levels = ""
            if proc.get("levels"):
                levels = "\n## Levels\n\n" + "\n".join(
                    f"- **{k}** — {v}" for k, v in proc["levels"].items()
                ) + "\n"
            boundary = ""
            if proc.get("boundary"):
                boundary = f"\n> [!caution] Automation boundary\n> {proc['boundary']}\n"
            body = (
                f"{_fm({'type': 'process', 'process_id': proc['id']})}\n\n"
                f"# {proc['title']}\n\n"
                f"{proc.get('summary', '')}\n\n"
                f"## Steps\n\n{steps}\n"
                f"{levels}{boundary}\n"
                f"## Sources\n\n{_source_links(proc.get('source_ids', []))}\n"
            )
            path = target / "Processes" / f"{_safe_name(proc['title'])}.md"
            path.write_text(body, encoding="utf-8")
            written.append(str(path))
        return written

    def _write_open_questions(self, target, questions, contradictions) -> str:
        con_titles = {c["id"]: c["title"] for c in contradictions}
        blocks = []
        for q in questions:
            blocked = ""
            if q.get("blocked_by"):
                blocked = (
                    f"\n**Blocked by:** [[Contradictions/{q['blocked_by']}]] — "
                    f"{con_titles.get(q['blocked_by'], '')}\n"
                )
            note = f"\n> {q['note']}\n" if q.get("note") else ""
            blocks.append(
                f"## {q['title']}\n\n"
                f"{q.get('question', '')}\n"
                f"{blocked}\n"
                f"- **Status:** {q.get('status', '—')}\n"
                f"- **Owner:** {q.get('accountable_owner', 'unassigned')}\n"
                f"- **Raised in:** [[Sources/{q.get('raised_in', '')}]]\n"
                f"{note}"
            )
        body = (
            f"{_fm({'type': 'open-questions'})}\n\n"
            f"# Open Questions\n\n"
            f"These are questions the knowledge base knows it cannot answer. Recording them is the\n"
            f"point: a question that is visibly open is safer than one that gets quietly answered wrong.\n\n"
            f"{chr(10).join(blocks)}\n"
        )
        path = target / "Open Questions.md"
        path.write_text(body, encoding="utf-8")
        return str(path)

    def _write_home(self, target, concepts, decisions, comparisons, contradictions, processes, sources) -> str:
        unresolved = [c for c in contradictions if c.get("status") == "unresolved"]
        alert = ""
        if unresolved:
            alert = (
                "\n> [!danger] Unresolved contradictions\n"
                + "\n".join(
                    f"> - [[Contradictions/{c['id']}]] — {c['title']} "
                    f"(owner: {c.get('accountable_owner', 'unassigned')})"
                    for c in unresolved
                )
                + "\n"
            )

        def links(items, folder):
            return "\n".join(f"- [[{folder}/{_safe_name(i['title'])}]]" for i in items)

        con_list = (
            chr(10).join(
                f"- [[Contradictions/{c['id']}]] — {c['title']} *({c.get('status')})*" for c in contradictions
            )
            or "- None recorded."
        )
        src_list = chr(10).join(
            f"- [[Sources/{s['id']}]] — {s['title']}"
            + (" ⚠️ *superseded*" if s.get("status") == "superseded" else "")
            for s in sources
        )

        body = (
            f"{_fm({'type': 'index', 'workspace': 'ostermere-insurance-demo', 'status': 'synthetic'})}\n\n"
            f"# Ostermere Insurance Knowledge Wiki\n\n"
            f"A **synthetic demonstration** of an agent-maintained knowledge layer sitting alongside a\n"
            f"RAG evidence layer. Every page here was generated from the structured wiki store. None of\n"
            f"it was written by hand.\n\n"
            f"Ostermere Mutual does not exist. No policy, claim, rule, figure or person on any page is real.\n"
            f"{alert}\n"
            f"## Contradictions\n\n{con_list}\n\n"
            f"## Decisions\n\n{links(decisions, 'Decisions')}\n\n"
            f"## Comparisons\n\n{links(comparisons, 'Comparisons')}\n\n"
            f"## Concepts\n\n{links(concepts, 'Concepts')}\n\n"
            f"## Processes\n\n{links(processes, 'Processes')}\n\n"
            f"## Open questions\n\n- [[Open Questions]]\n\n"
            f"## Source summaries\n\n{src_list}\n\n"
            f"---\n\n"
            f"*The wiki is synthesized knowledge. Exact wording and final validation come from the raw\n"
            f"evidence layer. A page here is never a source.*\n"
        )
        path = target / "Home.md"
        path.write_text(body, encoding="utf-8")
        return str(path)
