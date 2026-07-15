from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from threading import RLock
from typing import Any


COLLECTION_BY_TYPE = {
    "source": "sources",
    "concept": "concepts",
    "relationship": "relationships",
    "comparison": "comparisons",
    "decision": "decisions",
    "contradiction": "contradictions",
    "open_question": "open_questions",
    "process": "processes",
}


class WikiRepository(ABC):
    @abstractmethod
    def list_items(self, item_type: str | None = None) -> list[dict[str, Any]]: ...

    @abstractmethod
    def get_item(self, item_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def upsert_item(self, item: dict[str, Any]) -> None: ...


class LocalWikiRepository(WikiRepository):
    def __init__(self, state_path: Path):
        self._path = state_path
        self._lock = RLock()
        self._state = json.loads(state_path.read_text(encoding="utf-8"))

    def _collections(self) -> list[str]:
        return list(COLLECTION_BY_TYPE.values())

    def list_items(self, item_type: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            items = [item for key in self._collections() for item in self._state.get(key, [])]
            if item_type:
                items = [item for item in items if item.get("type") == item_type]
            return [dict(item) for item in items]

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        return next((item for item in self.list_items() if item.get("id") == item_id), None)

    def upsert_item(self, item: dict[str, Any]) -> None:
        collection = COLLECTION_BY_TYPE.get(item.get("type"))
        if not collection:
            raise ValueError(f"Unsupported wiki item type: {item.get('type')}")
        with self._lock:
            existing = self._state.setdefault(collection, [])
            for index, current in enumerate(existing):
                if current.get("id") == item.get("id"):
                    existing[index] = item
                    break
            else:
                existing.append(item)


class CosmosWikiRepository(WikiRepository):
    """Cosmos DB implementation using workspace_id as the partition key."""

    def __init__(self, endpoint: str, database: str, container: str, workspace_id: str):
        from azure.cosmos import CosmosClient, PartitionKey
        from azure.identity import DefaultAzureCredential

        self.workspace_id = workspace_id
        client = CosmosClient(endpoint, credential=DefaultAzureCredential())
        database_client = client.create_database_if_not_exists(database)
        self.container = database_client.create_container_if_not_exists(
            id=container,
            partition_key=PartitionKey(path="/workspace_id"),
        )

    def list_items(self, item_type: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM c WHERE c.workspace_id = @workspace_id"
        params = [{"name": "@workspace_id", "value": self.workspace_id}]
        if item_type:
            query += " AND c.type = @type"
            params.append({"name": "@type", "value": item_type})
        return list(self.container.query_items(query=query, parameters=params, enable_cross_partition_query=False))

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        try:
            return self.container.read_item(item=item_id, partition_key=self.workspace_id)
        except Exception as exc:
            if getattr(exc, "status_code", None) == 404:
                return None
            raise

    def upsert_item(self, item: dict[str, Any]) -> None:
        payload = dict(item)
        payload["workspace_id"] = self.workspace_id
        self.container.upsert_item(payload)
