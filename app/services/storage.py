from __future__ import annotations

from pathlib import Path


class BlobSourceStore:
    def __init__(self, account_url: str, container_name: str):
        from azure.identity import DefaultAzureCredential
        from azure.storage.blob import BlobServiceClient

        service = BlobServiceClient(account_url=account_url, credential=DefaultAzureCredential())
        self.container = service.get_container_client(container_name)
        try:
            self.container.create_container()
        except Exception as exc:
            if getattr(exc, "status_code", None) != 409:
                raise

    def upload_text(self, workspace_id: str, document_id: str, filename: str, text: str) -> str:
        blob_name = f"{workspace_id}/{document_id}/{filename}"
        self.container.upload_blob(blob_name, text.encode("utf-8"), overwrite=True)
        return self.container.get_blob_client(blob_name).url


class LocalSourceStore:
    """Local stand-in for Blob Storage.

    Uploads land in their own directory, never in `demo_data/raw/`. The curated corpus is the
    equivalent of an immutable evidence container: ingestion writes alongside it, not into it.
    """

    def __init__(self, directory: Path):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def upload_text(self, workspace_id: str, document_id: str, filename: str, text: str) -> str:
        target = self.directory / workspace_id / document_id
        target.mkdir(parents=True, exist_ok=True)
        blob = target / filename
        blob.write_text(text, encoding="utf-8")
        return str(blob)
