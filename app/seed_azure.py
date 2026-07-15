from __future__ import annotations

import json

from app.config import settings
from app.main import get_pipeline


def main() -> None:
    if settings.app_mode != "azure":
        raise RuntimeError("Set APP_MODE=azure before running this script")
    pipeline = get_pipeline()
    state = json.loads(settings.demo_state_path.read_text(encoding="utf-8"))
    sources_by_id = {item["id"]: item for item in state["sources"]}

    for source_id, source in sources_by_id.items():
        text = (settings.demo_raw_dir / source["path"]).read_text(encoding="utf-8")
        result = pipeline.ingest(source_id, source["title"], text, source.get("effective_date"))
        print(f"Ingested {source_id}: {len(result['concepts'])} concepts")

    # Overlay the curated wiki so IDs, scopes, contradictions and comparisons are deterministic.
    # Live extraction runs first (above) so the ingestion path is genuinely exercised; this
    # overlay then pins the demo to a known-good graph.
    collections = [
        "sources",
        "concepts",
        "relationships",
        "comparisons",
        "decisions",
        "contradictions",
        "open_questions",
        "processes",
    ]
    total = 0
    for collection in collections:
        for item in state.get(collection, []):
            pipeline.repository.upsert_item(item)
            total += 1
    print(f"Seed completed. {total} wiki objects written across {len(collections)} collections.")


if __name__ == "__main__":
    main()
