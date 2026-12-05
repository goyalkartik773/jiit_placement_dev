"""Dense Vector Semantic Search Engine for JIIT Placement Chatbot.

Uses BAAI/bge-small-en-v1.5 with persistent disk caching, SHA-256 incremental
indexing, L2-normalized cosine search, and pluggable vector store architecture.
"""

from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from .config import RetrievalConfig
from .models import Chunk

logger = logging.getLogger(__name__)


class BaseVectorStore(ABC):
    """Abstract interface for dense vector storage and similarity search."""

    @abstractmethod
    def save(self, chunk_ids: List[str], vectors: np.ndarray, metadata: dict) -> None:
        pass

    @abstractmethod
    def load(self) -> Optional[Tuple[List[str], np.ndarray, dict]]:
        pass

    @abstractmethod
    def search(self, query_vector: np.ndarray, top_k: int) -> List[Tuple[str, float]]:
        pass


class NumpyDiskVectorStore(BaseVectorStore):
    """High-performance, zero-external-dependency local vector store.

    Stores normalized float32 embeddings in a NumPy binary (.npy) alongside
    a JSON manifest with SHA-256 content hashes for instant startup and incremental updates.
    """

    def __init__(self, cache_dir: Path):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.vectors_file = self.cache_dir / "dense_embeddings.npy"
        self.manifest_file = self.cache_dir / "dense_manifest.json"
        self.chunk_ids: List[str] = []
        self.vectors: Optional[np.ndarray] = None
        self.manifest: dict = {}

    def save(self, chunk_ids: List[str], vectors: np.ndarray, metadata: dict) -> None:
        self.chunk_ids = chunk_ids
        self.vectors = vectors.astype(np.float32)
        self.manifest = {
            "chunk_ids": chunk_ids,
            "count": len(chunk_ids),
            "updated_at": time.time(),
            **metadata,
        }
        np.save(self.vectors_file, self.vectors)
        self.manifest_file.write_text(json.dumps(self.manifest, indent=2), encoding="utf-8")

    def load(self) -> Optional[Tuple[List[str], np.ndarray, dict]]:
        if not self.vectors_file.exists() or not self.manifest_file.exists():
            return None
        try:
            self.manifest = json.loads(self.manifest_file.read_text(encoding="utf-8"))
            self.chunk_ids = self.manifest.get("chunk_ids", [])
            self.vectors = np.load(self.vectors_file)
            if len(self.chunk_ids) != len(self.vectors):
                return None
            return self.chunk_ids, self.vectors, self.manifest
        except Exception as e:
            logger.warning(f"Failed to load cached dense vectors: {e}")
            return None

    def search(self, query_vector: np.ndarray, top_k: int) -> List[Tuple[str, float]]:
        if self.vectors is None or len(self.chunk_ids) == 0:
            return []
        # Query vector is (D,), self.vectors is (N, D). Both are L2-normalized.
        # Dot product directly equals cosine similarity.
        scores = np.dot(self.vectors, query_vector)
        # Partition top_k
        k = min(top_k, len(scores))
        if k <= 0:
            return []
        top_indices = np.argpartition(-scores, k - 1)[:k]
        top_indices = top_indices[np.argsort(-scores[top_indices])]
        return [(self.chunk_ids[i], float(scores[i])) for i in top_indices]


class DenseRetriever:
    """Singleton/Lazy-loading dense semantic retriever for BAAI/bge-small-en-v1.5."""

    _model_instance = None

    def __init__(self, config: Optional[RetrievalConfig] = None):
        self.config = config or RetrievalConfig()
        self.vector_store = NumpyDiskVectorStore(self.config.index_cache_dir)
        self.chunk_ids: List[str] = []
        self.vectors: Optional[np.ndarray] = None
        self.is_indexed: bool = False

    @classmethod
    def get_embedding_model(cls, model_name: str, device: str = "cpu"):
        if cls._model_instance is None:
            from sentence_transformers import SentenceTransformer
            # Disable symlink warnings on Windows
            import os
            os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
            cls._model_instance = SentenceTransformer(model_name, device=device)
        return cls._model_instance

    def index_chunks(self, chunks: List[Chunk], force_rebuild: bool = False) -> None:
        """Index chunks with incremental caching based on SHA-256 hashes."""
        existing = None if force_rebuild else self.vector_store.load()

        chunk_map = {c.id: c for c in chunks}
        current_ids = sorted(chunk_map.keys())
        current_hashes = {cid: chunk_map[cid].metadata.content_hash for cid in current_ids}

        if existing is not None:
            cached_ids, cached_vectors, manifest = existing
            cached_hashes = manifest.get("content_hashes", {})
            model_matches = manifest.get("model_name") == self.config.dense_model_name

            # Check if all chunks match exactly
            if model_matches and cached_ids == current_ids and cached_hashes == current_hashes:
                self.chunk_ids = cached_ids
                self.vectors = cached_vectors
                self.is_indexed = True
                return

        # Incremental encoding: encode only chunks whose hashes changed or are missing
        model = self.get_embedding_model(self.config.dense_model_name, self.config.device)

        texts_to_encode = []
        cids_to_encode = []

        if existing is not None and manifest.get("model_name") == self.config.dense_model_name:
            cached_id_to_idx = {cid: i for i, cid in enumerate(cached_ids)}
            new_vectors_map: Dict[str, np.ndarray] = {}

            for cid in current_ids:
                ch = current_hashes[cid]
                if cid in cached_id_to_idx and cached_hashes.get(cid) == ch:
                    new_vectors_map[cid] = cached_vectors[cached_id_to_idx[cid]]
                else:
                    cids_to_encode.append(cid)
                    texts_to_encode.append(chunk_map[cid].searchable_text)

            if texts_to_encode:
                encoded = model.encode(
                    texts_to_encode,
                    batch_size=self.config.batch_size,
                    normalize_embeddings=self.config.normalize_embeddings,
                    show_progress_bar=False,
                )
                for cid, vec in zip(cids_to_encode, encoded):
                    new_vectors_map[cid] = vec

            final_vectors = np.array([new_vectors_map[cid] for cid in current_ids], dtype=np.float32)
        else:
            # Full encode
            texts = [chunk_map[cid].searchable_text for cid in current_ids]
            final_vectors = model.encode(
                texts,
                batch_size=self.config.batch_size,
                normalize_embeddings=self.config.normalize_embeddings,
                show_progress_bar=False,
            ).astype(np.float32)

        # Normalize if not already done
        if not self.config.normalize_embeddings:
            norms = np.linalg.norm(final_vectors, axis=1, keepdims=True)
            final_vectors = final_vectors / np.maximum(norms, 1e-12)

        # Persist
        meta = {
            "model_name": self.config.dense_model_name,
            "dimension": final_vectors.shape[1],
            "content_hashes": current_hashes,
        }
        self.vector_store.save(current_ids, final_vectors, meta)
        self.chunk_ids = current_ids
        self.vectors = final_vectors
        self.is_indexed = True

    def retrieve(self, query: str, top_k: int = 20) -> List[Tuple[str, float]]:
        """Retrieve top_k chunks by cosine similarity."""
        if not self.is_indexed or self.vectors is None:
            raise RuntimeError("DenseRetriever has not been indexed yet.")

        model = self.get_embedding_model(self.config.dense_model_name, self.config.device)
        # BGE query instruction prefix (standard for BGE models)
        q_text = f"Represent this sentence for searching relevant passages: {query}"
        q_vec = model.encode(
            [q_text],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0].astype(np.float32)

        return self.vector_store.search(q_vec, top_k)
