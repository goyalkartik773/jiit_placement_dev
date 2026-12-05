"""Data structures and models for the JIIT Placement Hybrid Retrieval Engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ChunkType(str, Enum):
    TABLE_DEFINITION = "table_definition"
    COLUMN_DEFINITION = "column_definition"
    FUNCTION_DEFINITION = "function_definition"
    RELATIONSHIP = "relationship"
    JOIN_PATH = "join_path"
    BUSINESS_RULE = "business_rule"
    QUERY_INTENT = "query_intent"
    SYNONYM = "synonym"
    REFUSAL_POLICY = "refusal_policy"
    SECURITY_BOUNDARY = "security_boundary"
    GENERAL_DOCUMENTATION = "general_documentation"


@dataclass
class ChunkMetadata:
    chunk_id: str
    chunk_type: ChunkType
    domain: str
    source_path: str
    source_refs: List[str] = field(default_factory=list)
    verification_status: str = "VERIFIED"
    related_objects: List[str] = field(default_factory=list)
    concepts: List[str] = field(default_factory=list)
    synonyms: List[str] = field(default_factory=list)
    table_names: List[str] = field(default_factory=list)
    function_names: List[str] = field(default_factory=list)
    relationship_ids: List[str] = field(default_factory=list)
    business_rule_ids: List[str] = field(default_factory=list)
    join_path_ids: List[str] = field(default_factory=list)
    intent_ids: List[str] = field(default_factory=list)
    is_refusal: bool = False
    content_hash: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Chunk:
    id: str
    title: str
    text: str
    metadata: ChunkMetadata

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "text": self.text,
            "metadata": {
                "chunk_id": self.metadata.chunk_id,
                "chunk_type": self.metadata.chunk_type.value,
                "domain": self.metadata.domain,
                "source_path": self.metadata.source_path,
                "source_refs": self.metadata.source_refs,
                "verification_status": self.metadata.verification_status,
                "related_objects": self.metadata.related_objects,
                "concepts": self.metadata.concepts,
                "synonyms": self.metadata.synonyms,
                "table_names": self.metadata.table_names,
                "function_names": self.metadata.function_names,
                "relationship_ids": self.metadata.relationship_ids,
                "business_rule_ids": self.metadata.business_rule_ids,
                "join_path_ids": self.metadata.join_path_ids,
                "intent_ids": self.metadata.intent_ids,
                "is_refusal": self.metadata.is_refusal,
                "content_hash": self.metadata.content_hash,
                "extra": self.metadata.extra,
            },
        }

    @property
    def searchable_text(self) -> str:
        """Rich composite string used for dense embedding and text indexing."""
        parts = [
            f"Title: {self.title}",
            f"Type: {self.metadata.chunk_type.value}",
            f"Domain: {self.metadata.domain}",
        ]
        if self.metadata.related_objects:
            parts.append(f"Objects: {', '.join(self.metadata.related_objects)}")
        if self.metadata.concepts:
            parts.append(f"Concepts: {', '.join(self.metadata.concepts)}")
        if self.metadata.synonyms:
            parts.append(f"Aliases: {', '.join(self.metadata.synonyms)}")
        parts.append(f"Content: {self.text}")
        return " | ".join(parts)


def chunk_from_dict(data: Dict[str, Any]) -> Chunk:
    """Deserialize a chunk produced by :meth:`Chunk.to_dict`.

    Inverse of ``to_dict``; used to load persisted generated KB artifacts.
    Unknown/missing metadata fields fall back to safe defaults so older
    artifacts remain loadable.
    """
    md = data.get("metadata", {}) or {}
    try:
        chunk_type = ChunkType(md.get("chunk_type", ChunkType.GENERAL_DOCUMENTATION.value))
    except ValueError:
        chunk_type = ChunkType.GENERAL_DOCUMENTATION
    metadata = ChunkMetadata(
        chunk_id=md.get("chunk_id", data["id"]),
        chunk_type=chunk_type,
        domain=md.get("domain", "general"),
        source_path=md.get("source_path", ""),
        source_refs=list(md.get("source_refs", []) or []),
        verification_status=md.get("verification_status", "VERIFIED"),
        related_objects=list(md.get("related_objects", []) or []),
        concepts=list(md.get("concepts", []) or []),
        synonyms=list(md.get("synonyms", []) or []),
        table_names=list(md.get("table_names", []) or []),
        function_names=list(md.get("function_names", []) or []),
        relationship_ids=list(md.get("relationship_ids", []) or []),
        business_rule_ids=list(md.get("business_rule_ids", []) or []),
        join_path_ids=list(md.get("join_path_ids", []) or []),
        intent_ids=list(md.get("intent_ids", []) or []),
        is_refusal=bool(md.get("is_refusal", False)),
        content_hash=md.get("content_hash", ""),
        extra=dict(md.get("extra", {}) or {}),
    )
    return Chunk(id=data["id"], title=data.get("title", data["id"]), text=data.get("text", ""), metadata=metadata)


@dataclass
class ScoredChunk:
    chunk: Chunk
    rrf_score: float
    bm25_score: Optional[float] = None
    bm25_rank: Optional[int] = None
    dense_score: Optional[float] = None
    dense_rank: Optional[int] = None
    boost_applied: float = 1.0

    @property
    def final_score(self) -> float:
        return self.rrf_score * self.boost_applied


@dataclass
class QueryAnalysis:
    raw_query: str
    cleaned_query: str
    detected_entities: Dict[str, List[str]] = field(default_factory=dict)
    expanded_terms: Dict[str, float] = field(default_factory=dict)
    is_multi_table: bool = False
    is_historical: bool = False
    is_personal_scope: bool = False  # "my", "me", "I"
    is_admin_or_destructive: bool = False
    is_malicious_or_pii: bool = False
    is_unanswerable_topic: bool = False
    unanswerable_reason: Optional[str] = None
    inferred_intent: Optional[str] = None


@dataclass
class RetrievalResult:
    query: str
    analysis: QueryAnalysis
    chunks: List[ScoredChunk]
    is_rejected: bool = False
    rejection_reason: Optional[str] = None
    latency_ms: float = 0.0
    candidate_count: int = 0

    def get_context_for_llm(self) -> str:
        """Produce formatted markdown context block ready to be fed to Text-to-SQL LLM."""
        if self.is_rejected:
            return f"**QUERY CANNOT BE ANSWERED**: {self.rejection_reason}"
        lines = [f"### Relevant Placement Database Context ({len(self.chunks)} items retrieved):\n"]
        for i, sc in enumerate(self.chunks, 1):
            c = sc.chunk
            lines.append(f"#### [{i}] {c.id} ({c.metadata.chunk_type.value}) - {c.title}")
            lines.append(f"- **Domain**: {c.metadata.domain} | **Status**: {c.metadata.verification_status}")
            if c.metadata.related_objects:
                lines.append(f"- **Related Objects**: {', '.join(c.metadata.related_objects)}")
            lines.append(f"\n{c.text}\n")
        return "\n".join(lines)
