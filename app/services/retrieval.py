from __future__ import annotations

import math
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from .llm import KnowledgeModel


class EvidenceStore(ABC):
    @abstractmethod
    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]: ...

    @abstractmethod
    def index_document(self, document: dict[str, Any], chunks: list[str]) -> None: ...


class LocalEvidenceStore(EvidenceStore):
    def __init__(self, raw_dir: Path):
        self.records: list[dict[str, Any]] = []
        for path in sorted(raw_dir.glob("*")):
            if path.is_file() and path.suffix.lower() in {".md", ".txt"}:
                text = path.read_text(encoding="utf-8")
                document_id = self._document_id(text, path.stem)
                title = self._title(text, path.stem)
                for index, chunk in enumerate(chunk_text(text)):
                    self.records.append({
                        "id": f"{document_id}-{index}",
                        "source_id": document_id,
                        "title": title,
                        "content": chunk,
                        "chunk_number": index,
                    })

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        query_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
        ranked = []
        for record in self.records:
            terms = re.findall(r"[a-z0-9]+", record["content"].lower())
            overlap = sum(1 for term in terms if term in query_terms)
            phrase_bonus = 4 if query.lower() in record["content"].lower() else 0
            score = overlap / math.sqrt(max(len(terms), 1)) + phrase_bonus
            if score > 0:
                ranked.append((score, record))
        ranked.sort(key=lambda item: item[0], reverse=True)
        return [{**record, "score": round(score, 4)} for score, record in ranked[:top_k]]

    def index_document(self, document: dict[str, Any], chunks: list[str]) -> None:
        for index, chunk in enumerate(chunks):
            self.records.append({
                "id": f"{document['id']}-{index}",
                "source_id": document["id"],
                "title": document["title"],
                "content": chunk,
                "chunk_number": index,
            })

    @staticmethod
    def _document_id(text: str, fallback: str) -> str:
        match = re.search(r"(?:document_id:|DOCUMENT ID:)\s*([A-Z0-9-]+)", text)
        return match.group(1) if match else fallback.upper()

    @staticmethod
    def _title(text: str, fallback: str) -> str:
        match = re.search(r"(?:title:|TITLE:)\s*(.+)", text)
        if match:
            return match.group(1).strip()
        heading = re.search(r"^#\s+(.+)$", text, flags=re.MULTILINE)
        return heading.group(1).strip() if heading else fallback.replace("_", " ").title()


class AzureSearchEvidenceStore(EvidenceStore):
    def __init__(self, endpoint: str, index_name: str, model: KnowledgeModel, workspace_id: str):
        from azure.identity import DefaultAzureCredential
        from azure.search.documents import SearchClient

        self.client = SearchClient(endpoint, index_name, DefaultAzureCredential())
        self.model = model
        self.workspace_id = workspace_id

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        from azure.search.documents.models import VectorizedQuery

        vector_query = VectorizedQuery(
            vector=self.model.embed(query),
            k_nearest_neighbors=max(top_k, 10),
            fields="content_vector",
        )
        results = self.client.search(
            search_text=query,
            vector_queries=[vector_query],
            filter=f"workspace_id eq '{self.workspace_id}'",
            select=["id", "source_id", "title", "content", "chunk_number"],
            top=top_k,
        )
        return [{**dict(result), "score": result.get("@search.score")} for result in results]

    def index_document(self, document: dict[str, Any], chunks: list[str]) -> None:
        payload = []
        for index, chunk in enumerate(chunks):
            payload.append({
                "id": f"{document['id']}-{index}",
                "workspace_id": self.workspace_id,
                "source_id": document["id"],
                "title": document["title"],
                "content": chunk,
                "chunk_number": index,
                "content_vector": self.model.embed(chunk),
            })
        if payload:
            self.client.upload_documents(payload)


def chunk_text(text: str, max_chars: int = 2200, overlap: int = 250) -> list[str]:
    cleaned = re.sub(r"\n{3,}", "\n\n", text.strip())
    paragraphs = cleaned.split("\n\n")
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        candidate = f"{current}\n\n{paragraph}".strip()
        if current and len(candidate) > max_chars:
            chunks.append(current)
            current = current[-overlap:] + "\n\n" + paragraph
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks
