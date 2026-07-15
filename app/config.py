from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Runtime configuration loaded from environment variables."""

    app_mode: str = os.getenv("APP_MODE", "demo").lower()
    workspace_id: str = os.getenv("WORKSPACE_ID", "ostermere-insurance-demo")
    base_dir: Path = Path(__file__).resolve().parents[1]

    azure_openai_base_url: str | None = os.getenv("AZURE_OPENAI_BASE_URL")
    azure_openai_api_key: str | None = os.getenv("AZURE_OPENAI_API_KEY")
    chat_model: str = os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-5-mini")
    embedding_model: str = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "embed-3-small")
    embedding_dimensions: int = int(os.getenv("EMBEDDING_DIMENSIONS", "1536"))

    search_endpoint: str | None = os.getenv("AZURE_SEARCH_ENDPOINT")
    search_index: str = os.getenv("AZURE_SEARCH_INDEX", "insurance-evidence")

    cosmos_endpoint: str | None = os.getenv("AZURE_COSMOS_ENDPOINT")
    cosmos_database: str = os.getenv("AZURE_COSMOS_DATABASE", "knowledge")
    cosmos_container: str = os.getenv("AZURE_COSMOS_CONTAINER", "wiki")

    storage_account_url: str | None = os.getenv("AZURE_STORAGE_ACCOUNT_URL")
    raw_container: str = os.getenv("AZURE_STORAGE_RAW_CONTAINER", "raw-sources")
    wiki_export_container: str = os.getenv("AZURE_STORAGE_WIKI_CONTAINER", "wiki-export")

    @property
    def demo_state_path(self) -> Path:
        return self.base_dir / "demo_data" / "demo_state.json"

    @property
    def demo_raw_dir(self) -> Path:
        """The curated corpus. Read-only in spirit: ingestion never writes here."""
        return self.base_dir / "demo_data" / "raw"

    @property
    def demo_uploads_dir(self) -> Path:
        """Local stand-in for the Blob Storage raw-sources container."""
        return self.base_dir / "demo_data" / "uploads"

    def validate_azure(self) -> None:
        missing = []
        for name, value in {
            "AZURE_OPENAI_BASE_URL": self.azure_openai_base_url,
            "AZURE_SEARCH_ENDPOINT": self.search_endpoint,
            "AZURE_COSMOS_ENDPOINT": self.cosmos_endpoint,
            "AZURE_STORAGE_ACCOUNT_URL": self.storage_account_url,
        }.items():
            if not value:
                missing.append(name)
        if missing:
            raise RuntimeError(f"Missing Azure configuration: {', '.join(missing)}")


settings = Settings()
