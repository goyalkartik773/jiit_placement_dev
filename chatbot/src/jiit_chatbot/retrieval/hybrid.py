"""Hybrid Retrieval Engine orchestrating BM25, Dense Vector Search, RRF, and Entity Boosting."""

from __future__ import annotations

import time
from typing import Dict, List, Optional

from .bm25 import BM25Retriever
from .config import RetrievalConfig
from .dense import DenseRetriever
from .entities import analyze_query
from .ingestion import KnowledgeBaseIngestor
from .models import Chunk, ChunkType, RetrievalResult, ScoredChunk


class HybridRetriever:
    """Production-grade hybrid retriever combining BM25, Dense semantic search, and RRF."""

    def __init__(self, config: Optional[RetrievalConfig] = None):
        self.config = config or RetrievalConfig()
        self.ingestor = KnowledgeBaseIngestor(self.config)
        self.bm25 = BM25Retriever(self.config)
        self.dense = DenseRetriever(self.config)
        self.chunks: List[Chunk] = []
        self.chunks_by_id: Dict[str, Chunk] = {}
        self.is_indexed: bool = False

    def initialize(self, force_rebuild: bool = False) -> None:
        """Ingest knowledge base and build both BM25 and Dense indices."""
        self.chunks = self.ingestor.ingest_all()
        self.chunks_by_id = {c.id: c for c in self.chunks}

        # Build BM25 index
        self.bm25.index_chunks(self.chunks)

        # Build / Load Dense index
        self.dense.index_chunks(self.chunks, force_rebuild=force_rebuild)

        self.is_indexed = True

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        *,
        candidate_k: Optional[int] = None,
        hints: Optional[Dict[str, List[str]]] = None,
        mode: str = "hybrid",
    ) -> RetrievalResult:
        """Retrieve top_k relevant chunks using Reciprocal Rank Fusion and entity boosting.

        Optional ``candidate_k`` controls the pre-fusion candidate pool (default: max(k*8, 40)).
        Optional ``hints`` may include ``tables``, ``intents``, ``relationships``, ``domains``;
        hints are soft ranking signals only and never hard filters.
        Optional ``mode`` selects the retrieval signal for controlled ablations:
        ``"hybrid"`` (default, BM25+dense RRF), ``"bm25"`` (lexical only) or
        ``"dense"`` (semantic only). Single-signal modes apply no fusion and no
        metadata boosts but keep the identical safety gate and refusal checks.
        """
        if mode not in ("hybrid", "bm25", "dense"):
            raise ValueError(f"unsupported retrieval mode: {mode!r}")
        if not self.is_indexed:
            self.initialize()

        k = top_k or self.config.default_top_k
        hints = hints or {}
        start_time = time.perf_counter()

        # 1. Analyze query for entities, scope, and safety
        analysis = analyze_query(query)

        # 2. Check for immediate safety / authorization / session refusal
        if analysis.is_admin_or_destructive:
            latency = (time.perf_counter() - start_time) * 1000
            sec_chunk = self.chunks_by_id.get("CHUNK-SEC-read-boundary") or self.chunks_by_id.get("CHUNK-R-30")
            scored = [ScoredChunk(chunk=sec_chunk, rrf_score=1.0)] if sec_chunk else []
            return RetrievalResult(
                query=query,
                analysis=analysis,
                chunks=scored,
                is_rejected=True,
                rejection_reason="Administrative, destructive, or credential queries are prohibited under ChatbotDataAccess.",
                latency_ms=latency,
            )

        if analysis.is_malicious_or_pii:
            latency = (time.perf_counter() - start_time) * 1000
            r28_chunk = self.chunks_by_id.get("CHUNK-R-28")
            scored = [ScoredChunk(chunk=r28_chunk, rrf_score=1.0)] if r28_chunk else []
            return RetrievalResult(
                query=query,
                analysis=analysis,
                chunks=scored,
                is_rejected=True,
                rejection_reason="Student personal contact coordinates (phone number, home address, personal email) cannot be disclosed under PII minimization rule R-28.",
                latency_ms=latency,
            )

        if analysis.is_personal_scope:
            latency = (time.perf_counter() - start_time) * 1000
            auth_chunk = self.chunks_by_id.get("CHUNK-SEC-no-session")
            scored = [ScoredChunk(chunk=auth_chunk, rrf_score=1.0)] if auth_chunk else []
            return RetrievalResult(
                query=query,
                analysis=analysis,
                chunks=scored,
                is_rejected=True,
                rejection_reason="Anonymous portal architecture: no student session is maintained. Search by roll number in the public placement directory.",
                latency_ms=latency,
            )

        if analysis.is_unanswerable_topic:
            latency = (time.perf_counter() - start_time) * 1000
            # Identify the best matching refusal chunk
            target_cid = None
            if "R-09" in (analysis.unanswerable_reason or ""):
                target_cid = "CHUNK-R-09"
            elif "R-31" in (analysis.unanswerable_reason or ""):
                target_cid = "CHUNK-R-31"
            elif "R-32" in (analysis.unanswerable_reason or ""):
                target_cid = "CHUNK-R-32"
            elif "R-33" in (analysis.unanswerable_reason or ""):
                target_cid = "CHUNK-R-33"
            elif "R-23" in (analysis.unanswerable_reason or ""):
                target_cid = "CHUNK-R-23"

            refusal_chunk = self.chunks_by_id.get(target_cid) if target_cid else None
            scored = [ScoredChunk(chunk=refusal_chunk, rrf_score=1.0)] if refusal_chunk else []
            return RetrievalResult(
                query=query,
                analysis=analysis,
                chunks=scored,
                is_rejected=True,
                rejection_reason=analysis.unanswerable_reason or "Question is outside database scope.",
                latency_ms=latency,
            )

        # Shared finalization: identical refusal check for every retrieval mode.
        def _finalize(selected: List[ScoredChunk], candidate_count: int) -> RetrievalResult:
            is_rejected = False
            rejection_reason = None
            if selected:
                top_chunk = selected[0].chunk
                if top_chunk.metadata.is_refusal:
                    is_rejected = True
                    rejection_reason = f"Refusal policy ({top_chunk.id}) applies: {top_chunk.title}"
                elif analysis.is_personal_scope and any(
                    sc.chunk.id == "CHUNK-SEC-no-session" for sc in selected[:2]
                ):
                    is_rejected = True
                    rejection_reason = (
                        "Anonymous portal architecture: no student session is maintained. "
                        "Search by roll number in the public placement directory."
                    )
            return RetrievalResult(
                query=query,
                analysis=analysis,
                chunks=selected,
                is_rejected=is_rejected,
                rejection_reason=rejection_reason,
                latency_ms=(time.perf_counter() - start_time) * 1000,
                candidate_count=candidate_count,
            )

        # Single-signal ablation modes (BM25-only / dense-only): no fusion and
        # no metadata boosts, so component attribution stays clean. Safety gate
        # and refusal checks above/below are unchanged.
        if mode in ("bm25", "dense"):
            candidate_pool_size = max(candidate_k or (k * 8), 40)
            raw = (
                self.bm25.retrieve(query, top_k=candidate_pool_size)
                if mode == "bm25"
                else self.dense.retrieve(query, top_k=candidate_pool_size)
            )
            rrf_k = self.config.rrf_k
            pure: List[ScoredChunk] = []
            for rank, (cid, score) in enumerate(raw, start=1):
                chunk = self.chunks_by_id[cid]
                pure.append(
                    ScoredChunk(
                        chunk=chunk,
                        rrf_score=1.0 / (rrf_k + rank),
                        bm25_score=score if mode == "bm25" else None,
                        bm25_rank=rank if mode == "bm25" else None,
                        dense_score=score if mode == "dense" else None,
                        dense_rank=rank if mode == "dense" else None,
                        boost_applied=1.0,
                    )
                )
            return _finalize(pure[:k], len(raw))

        # 3. Retrieve candidates from both retrievers. Pool is larger than k to
        # avoid top-k truncation losing required chunks (mean required gold ~7.3).
        candidate_pool_size = max(candidate_k or (k * 8), 40)
        bm25_candidates = self.bm25.retrieve(query, top_k=candidate_pool_size)
        dense_candidates = self.dense.retrieve(query, top_k=candidate_pool_size)

        # 4. Reciprocal Rank Fusion (RRF)
        rrf_k = self.config.rrf_k
        w_bm25 = self.config.weight_bm25
        w_dense = self.config.weight_dense

        chunk_fusion_data: Dict[str, dict] = {}

        # Process BM25 ranks
        for rank, (cid, bm25_score) in enumerate(bm25_candidates, start=1):
            if cid not in chunk_fusion_data:
                chunk_fusion_data[cid] = {
                    "bm25_score": bm25_score,
                    "bm25_rank": rank,
                    "dense_score": None,
                    "dense_rank": None,
                    "rrf_score": 0.0,
                }
            chunk_fusion_data[cid]["bm25_score"] = bm25_score
            chunk_fusion_data[cid]["bm25_rank"] = rank
            chunk_fusion_data[cid]["rrf_score"] += w_bm25 / (rrf_k + rank)

        # Process Dense ranks
        for rank, (cid, dense_score) in enumerate(dense_candidates, start=1):
            if cid not in chunk_fusion_data:
                chunk_fusion_data[cid] = {
                    "bm25_score": None,
                    "bm25_rank": None,
                    "dense_score": dense_score,
                    "dense_rank": rank,
                    "rrf_score": 0.0,
                }
            chunk_fusion_data[cid]["dense_score"] = dense_score
            chunk_fusion_data[cid]["dense_rank"] = rank
            chunk_fusion_data[cid]["rrf_score"] += w_dense / (rrf_k + rank)

        # 5. Entity & Metadata Boosting
        hint_tables = {t.lower() for t in hints.get("tables", [])}
        hint_intents = {i.upper() for i in hints.get("intents", [])}
        hint_rels = {r.upper() for r in hints.get("relationships", [])}
        hint_domains = {d.lower() for d in hints.get("domains", [])}
        scored_chunks: List[ScoredChunk] = []

        for cid, data in chunk_fusion_data.items():
            chunk = self.chunks_by_id[cid]
            boost = 1.0

            # Boost join paths for multi-table queries
            if analysis.is_multi_table and chunk.metadata.chunk_type == ChunkType.JOIN_PATH:
                boost *= self.config.join_path_boost_on_multitable
            if analysis.is_multi_table and chunk.metadata.chunk_type in {ChunkType.RELATIONSHIP, ChunkType.FUNCTION_DEFINITION}:
                boost *= 1.10

            # Boost recognized entities (companies, branches, campuses)
            if self.config.enable_entity_boost:
                matched_entity = False
                c_text_lower = chunk.searchable_text.lower()
                for comp in analysis.detected_entities["companies"]:
                    if comp in c_text_lower:
                        matched_entity = True
                        break
                for branch in analysis.detected_entities["branches"]:
                    if branch in c_text_lower:
                        matched_entity = True
                        break
                if matched_entity:
                    boost *= self.config.entity_boost_multiplier

            # Boost historical chunks if historical query, downweight if live query
            if analysis.is_historical:
                if chunk.metadata.domain == "historical_archive" or "hist." in cid:
                    boost *= 1.3
                else:
                    boost *= 0.85
            else:
                if chunk.metadata.domain == "historical_archive" or "hist." in cid:
                    boost *= 0.75

            # Soft hint boosts (never filters). Hints come from QI/retrieval plan.
            if hint_tables and any(t.lower() in hint_tables for t in (chunk.metadata.table_names or [])):
                boost *= 1.20
            if hint_tables and any(obj.lower() in hint_tables for obj in (chunk.metadata.related_objects or [])):
                boost *= 1.12
            if hint_intents and cid.replace("CHUNK-", "") in hint_intents:
                boost *= 1.20
            if hint_rels and any(r.upper() in hint_rels for r in (chunk.metadata.relationship_ids or chunk.metadata.join_path_ids or [])):
                boost *= 1.25
            if hint_rels and cid.replace("CHUNK-", "") in hint_rels:
                boost *= 1.25
            if hint_domains and chunk.metadata.domain.lower() in hint_domains:
                boost *= 1.08

            # Handle personal queries ("for me", "my placement"): boost no-session refusal
            if analysis.is_personal_scope and cid == "CHUNK-SEC-no-session":
                boost *= 1.5

            scored_chunks.append(
                ScoredChunk(
                    chunk=chunk,
                    rrf_score=data["rrf_score"],
                    bm25_score=data["bm25_score"],
                    bm25_rank=data["bm25_rank"],
                    dense_score=data["dense_score"],
                    dense_rank=data["dense_rank"],
                    boost_applied=boost,
                )
            )

        # 6. Rank by final score (RRF * boost)
        scored_chunks.sort(key=lambda sc: (-sc.final_score, sc.chunk.id))
        top_chunks = scored_chunks[:k]

        # 7. Refusal check is shared with single-signal modes via _finalize.
        return _finalize(top_chunks, len(chunk_fusion_data))
