"""Deterministic build step for generated (derived) KB artifacts.

Produces, without ever modifying authoritative sources:

    chatbot/database-knowledge-base/generated/enriched_chunks.jsonl
    chatbot/database-knowledge-base/generated/manifest.json

The manifest records SHA-256 hashes of every source/code file that determines
the output, plus per-chunk content hashes, so production ingestion can detect
stale or tampered artifacts and transparently rebuild from sources.

Regeneration command (from the ``chatbot`` directory):

    python -m jiit_chatbot.retrieval.build_generated_kb

Stale-artifact cleanup: the generated directory is owned by this script; any
file inside it other than the two known outputs is removed on each build.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):  # allow `python src/jiit_chatbot/retrieval/build_generated_kb.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from jiit_chatbot.retrieval.config import RetrievalConfig
from jiit_chatbot.retrieval.ingestion import (
    GENERATED_CHUNKS_FILE,
    GENERATED_DIR,
    GENERATED_MANIFEST_FILE,
    KnowledgeBaseIngestor,
    compute_source_hashes,
)

KNOWN_GENERATED_FILES = {GENERATED_CHUNKS_FILE, GENERATED_MANIFEST_FILE}


def build_generated_kb() -> dict:
    """(Re)build generated artifacts deterministically; return the manifest."""
    config = RetrievalConfig()
    kb_root = config.kb_root
    chatbot_root = kb_root.parent
    gen_dir = kb_root / GENERATED_DIR
    gen_dir.mkdir(parents=True, exist_ok=True)

    # Always build from authoritative sources (never from prior artifacts).
    ingestor = KnowledgeBaseIngestor(config)
    ingestor._ingest_from_sources()  # populates ingestor.chunks_by_id
    chunks_sorted = [ingestor.chunks_by_id[cid] for cid in sorted(ingestor.chunks_by_id)]

    chunks_path = gen_dir / GENERATED_CHUNKS_FILE
    lines = [
        json.dumps(c.to_dict(), ensure_ascii=False, sort_keys=True)
        for c in chunks_sorted
    ]
    chunks_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    manifest = {
        "version": 1,
        "generator": "src/jiit_chatbot/retrieval/build_generated_kb.py",
        "chunk_count": len(chunks_sorted),
        "chunk_ids": [c.id for c in chunks_sorted],
        "chunk_content_hashes": {c.id: c.metadata.content_hash for c in chunks_sorted},
        "source_hashes": compute_source_hashes(chatbot_root),
        "enrichment_errors": ingestor.enrichment_errors,
        "enrichment_skipped": (ingestor.enrichment_report or {}).get("skipped", []),
        "enriched_chunk_count": len((ingestor.enrichment_report or {}).get("enriched", []) or []),
    }
    (gen_dir / GENERATED_MANIFEST_FILE).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    # Stale-artifact cleanup: this directory only ever holds our two outputs.
    for p in gen_dir.iterdir():
        if p.is_file() and p.name not in KNOWN_GENERATED_FILES:
            p.unlink()
    return manifest


def main() -> None:
    manifest = build_generated_kb()
    print(
        json.dumps(
            {
                "generated_dir": str(Path(GENERATED_DIR)),
                "chunk_count": manifest["chunk_count"],
                "enriched_chunk_count": manifest["enriched_chunk_count"],
                "enrichment_errors": manifest["enrichment_errors"],
                "enrichment_skipped_count": len(manifest["enrichment_skipped"]),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
