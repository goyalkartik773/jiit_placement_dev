"""Production-Grade Hybrid Retrieval Engine for JIIT Placement Chatbot.

Combines structure-aware chunking, enhanced BM25 keyword retrieval,
dense vector semantic search (BAAI/bge-small-en-v1.5), disambiguated synonym
expansion, named-entity boosting, and Reciprocal Rank Fusion (RRF).
"""

from .config import RetrievalConfig
from .models import Chunk, ChunkMetadata, ChunkType, RetrievalResult, ScoredChunk, chunk_from_dict
from .hybrid import HybridRetriever

__all__ = [
    "RetrievalConfig",
    "Chunk",
    "ChunkMetadata",
    "ChunkType",
    "RetrievalResult",
    "ScoredChunk",
    "chunk_from_dict",
    "HybridRetriever",
]
