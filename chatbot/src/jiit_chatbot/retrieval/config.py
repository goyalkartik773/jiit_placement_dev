"""Configuration parameters for the JIIT Placement Hybrid Retrieval Engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..core import paths


@dataclass
class RetrievalConfig:
    # -------------------------------------------------------------------------
    # Paths
    # -------------------------------------------------------------------------
    repo_root: Path = field(default_factory=lambda: paths.REPO_ROOT)
    kb_root: Path = field(default_factory=lambda: paths.KNOWLEDGE_BASE_ROOT)
    index_cache_dir: Path = field(default_factory=lambda: paths.RETRIEVAL_CACHE_DIR)

    # -------------------------------------------------------------------------
    # Dense Vector Model
    # -------------------------------------------------------------------------
    dense_model_name: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384
    normalize_embeddings: bool = True
    batch_size: int = 32
    device: str = "cpu"  # CPU default, auto-detects CUDA if available

    # -------------------------------------------------------------------------
    # BM25 Keyword Search
    # -------------------------------------------------------------------------
    bm25_k1: float = 1.2
    bm25_b: float = 0.75
    # Field weights for weighted BM25
    weight_synonyms: float = 4.0
    weight_concepts: float = 3.0
    weight_related_objects: float = 3.5
    weight_id: float = 2.5
    weight_domain: float = 1.0
    weight_text: float = 1.0

    # -------------------------------------------------------------------------
    # Reciprocal Rank Fusion (RRF) & Hybrid Weights
    # -------------------------------------------------------------------------
    rrf_k: int = 60  # Standard RRF smoothing constant
    weight_bm25: float = 0.5
    weight_dense: float = 0.5

    # -------------------------------------------------------------------------
    # Entity & Metadata Boosting
    # -------------------------------------------------------------------------
    enable_entity_boost: bool = True
    entity_boost_multiplier: float = 1.25  # Controlled: max 25% boost on RRF score
    join_path_boost_on_multitable: float = 1.20
    rule_boost_on_policy_query: float = 1.15

    # -------------------------------------------------------------------------
    # Retrieval Output & Refusal Policy
    # -------------------------------------------------------------------------
    default_top_k: int = 5
    max_top_k: int = 20
    # Refusal score floor (queries with max dense/BM25 similarity below this are flagged)
    min_confidence_floor: float = 0.15
