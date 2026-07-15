from __future__ import annotations

import shutil
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .config import settings
from .models import CostEstimateRequest, IngestTextRequest, QueryRequest, QueryResponse
from .services.llm import DemoKnowledgeModel, FoundryKnowledgeModel
from .services.obsidian_exporter import ObsidianExporter
from .services.pipeline import KnowledgePipeline
from .services.repository import CosmosWikiRepository, LocalWikiRepository
from .services.retrieval import AzureSearchEvidenceStore, LocalEvidenceStore
from .services.storage import BlobSourceStore, LocalSourceStore


app = FastAPI(
    title="Azure Wiki + RAG Insurance Demo",
    version="1.0.0",
    description="Synthetic demo of an Azure-native evidence retrieval and maintained wiki architecture.",
)


@lru_cache
def get_pipeline() -> KnowledgePipeline:
    if settings.app_mode == "azure":
        settings.validate_azure()
        model = FoundryKnowledgeModel(
            base_url=settings.azure_openai_base_url,
            api_key=settings.azure_openai_api_key,
            chat_model=settings.chat_model,
            embedding_model=settings.embedding_model,
        )
        repository = CosmosWikiRepository(
            settings.cosmos_endpoint,
            settings.cosmos_database,
            settings.cosmos_container,
            settings.workspace_id,
        )
        evidence = AzureSearchEvidenceStore(
            settings.search_endpoint,
            settings.search_index,
            model,
            settings.workspace_id,
        )
        source_store = BlobSourceStore(settings.storage_account_url, settings.raw_container)
    else:
        model = DemoKnowledgeModel()
        repository = LocalWikiRepository(settings.demo_state_path)
        evidence = LocalEvidenceStore(settings.demo_raw_dir)
        source_store = LocalSourceStore(settings.demo_uploads_dir)
    return KnowledgePipeline(repository, evidence, model, source_store, settings.workspace_id)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": settings.app_mode, "workspace": settings.workspace_id}


@app.get("/wiki")
def list_wiki(item_type: str | None = None):
    return get_pipeline().repository.list_items(item_type)


# Declared before /wiki/{item_id} so the literal path wins over the path parameter.
@app.get("/wiki/contradictions")
def list_contradictions(status: str | None = None):
    """The contradiction register.

    A knowledge base that cannot say "these two documents disagree and nobody has decided yet"
    will instead say something confident and wrong.
    """
    items = get_pipeline().repository.list_items("contradiction")
    if status:
        items = [item for item in items if item.get("status") == status]
    return {
        "count": len(items),
        "unresolved": sum(1 for item in items if item.get("status") == "unresolved"),
        "items": items,
    }


@app.get("/wiki/{item_id}")
def get_wiki_item(item_id: str):
    item = get_pipeline().repository.get_item(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Wiki item not found")
    return item


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    return get_pipeline().query(request.question, request.mode, request.top_k, request.as_of)


@app.post("/ingest/text")
def ingest_text(request: IngestTextRequest):
    return get_pipeline().ingest(
        document_id=request.document_id,
        title=request.title,
        text=request.text,
        effective_date=request.effective_date,
    )


@app.post("/ingest/file")
async def ingest_file(
    document_id: str = Form(...),
    title: str = Form(...),
    effective_date: str | None = Form(default=None),
    file: UploadFile = File(...),
):
    if not file.filename or Path(file.filename).suffix.lower() not in {".txt", ".md"}:
        raise HTTPException(status_code=415, detail="The demo file endpoint supports UTF-8 TXT and Markdown files.")
    payload = await file.read()
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="The uploaded file must be UTF-8 encoded.") from exc
    return get_pipeline().ingest(document_id, title, text, effective_date)


@app.post("/cost-estimate")
def estimate_cost(request: CostEstimateRequest):
    corpus_tokens = request.documents * request.average_document_tokens
    compilation_tokens = corpus_tokens * request.compilation_multiplier
    rag_query_tokens = request.questions * request.rag_context_tokens_per_question
    hybrid_query_tokens = request.questions * (
        request.wiki_context_tokens_per_question
        + request.verification_share * request.verification_tokens
    )
    saved_per_question = request.rag_context_tokens_per_question - (
        request.wiki_context_tokens_per_question
        + request.verification_share * request.verification_tokens
    )
    break_even_questions = None
    if saved_per_question > 0:
        break_even_questions = round(compilation_tokens / saved_per_question, 1)
    return {
        "note": "Token-volume model only. Apply current model, search, storage and compute prices separately.",
        "corpus_tokens": corpus_tokens,
        "wiki_compilation_tokens": round(compilation_tokens),
        "rag_query_context_tokens": round(rag_query_tokens),
        "hybrid_query_context_tokens": round(hybrid_query_tokens),
        "context_tokens_saved_over_period": round(rag_query_tokens - hybrid_query_tokens),
        "estimated_break_even_questions": break_even_questions,
    }


@app.post("/export/obsidian")
def export_obsidian():
    target = settings.base_dir / "runtime_obsidian_export"
    paths = ObsidianExporter(get_pipeline().repository).export(target)
    return {"target": str(target), "files": paths}


@app.post("/export/obsidian.zip")
def export_obsidian_zip():
    target = settings.base_dir / "runtime_obsidian_export"
    ObsidianExporter(get_pipeline().repository).export(target)
    archive = shutil.make_archive(str(settings.base_dir / "runtime_obsidian_export"), "zip", target)
    return FileResponse(archive, media_type="application/zip", filename="obsidian-wiki.zip")
