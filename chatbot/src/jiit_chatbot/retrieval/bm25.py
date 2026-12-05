"""Enhanced BM25 Keyword Retrieval Engine for JIIT Placement Chatbot.

Preserves exact database identifiers (table names, column names, function names,
rule IDs, join path IDs) while supporting camelCase/snake_case sub-tokenization,
suffix stemming, and weighted multi-field scoring.
"""

from __future__ import annotations

import math
import re
from typing import Dict, List, Optional, Tuple

from .config import RetrievalConfig
from .models import Chunk
from .synonyms import SynonymManager

_STOP = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "by", "is",
    "are", "was", "were", "be", "been", "do", "does", "did", "how", "what",
    "which", "who", "whom", "whose", "when", "where", "why", "this", "that",
    "these", "those", "it", "its", "as", "at", "from", "with", "into", "my",
    "me", "i", "we", "our", "you", "your", "their", "they", "them", "he",
    "she", "his", "her", "can", "could", "should", "would", "will", "shall",
    "may", "might", "must", "have", "has", "had", "not", "no", "so", "if",
    "than", "then", "there", "here", "all", "any", "some", "more", "most",
    "many", "much", "about", "show", "list", "give", "tell", "find", "get",
    "please", "need", "want", "us", "out", "up", "over", "also", "just",
}

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_IDENTIFIER = re.compile(r"^(?:(?:public|hist)\.[a-zA-Z0-9_]+|fn_[a-zA-Z0-9_]+|(?:JP|CHUNK|IR|R)-\d+)$", re.IGNORECASE)


def stem_suffix(t: str) -> str:
    """Conservative suffix stemming for placement terminology."""
    if len(t) <= 3:
        return t
    if t.endswith("ies") and len(t) > 4:
        return t[:-3] + "y"
    if t.endswith("sses"):
        return t[:-2]
    if t.endswith(("xes", "ches", "shes", "ses")):
        return t[:-2]
    if t.endswith("ing") and len(t) > 5:
        return t[:-3]
    if t.endswith("ed") and len(t) > 4:
        return t[:-2]
    if t.endswith("ly") and len(t) > 4:
        return t[:-2]
    if t.endswith("s") and not t.endswith(("ss", "us", "is")):
        return t[:-1]
    if t.endswith("e") and len(t) > 3:
        return t[:-1]
    return t


def tokenize_preserving_identifiers(text: str) -> List[str]:
    """Tokenize text while strictly preserving exact schema identifiers."""
    tokens: List[str] = []

    # Replace syntax delimiters like ()[]{},;= with space to cleanly isolate identifiers
    cleaned_text = re.sub(r"[\(\)\[\]\{\}\,;=\'\"`]", " ", text)
    raw_words = cleaned_text.split()

    for word in raw_words:
        cleaned_word = word.strip(".,;:?!")
        if not cleaned_word:
            continue

        # If it's a qualified schema identifier (e.g. public.jobs, fn_norm_company_v1, JP-01, R-08)
        if _IDENTIFIER.match(cleaned_word):
            lower_id = cleaned_word.lower()
            tokens.append(lower_id)
            # Also add subcomponents (e.g. 'jobs' from 'public.jobs')
            if "." in lower_id:
                parts = lower_id.split(".")
                tokens.extend(parts)
            if "_" in lower_id:
                parts = lower_id.split("_")
                tokens.extend(parts)
            continue

        # Split on snake_case
        snake_parts = cleaned_word.split("_") if "_" in cleaned_word else [cleaned_word]

        for sp in snake_parts:
            # Split camelCase
            camel_parts = _CAMEL.split(sp)
            for part in camel_parts:
                clean = re.sub(r"[^a-zA-Z0-9]+", "", part).lower()
                if not clean:
                    continue
                if clean not in _STOP:
                    stemmed = stem_suffix(clean)
                    tokens.append(stemmed)
                    # Also keep unstemmed if different
                    if stemmed != clean:
                        tokens.append(clean)

    return tokens


class BM25Retriever:
    """Production BM25 keyword index with weighted field matching."""

    def __init__(self, config: Optional[RetrievalConfig] = None):
        self.config = config or RetrievalConfig()
        self.synonym_manager = SynonymManager(self.config.kb_root / "business_knowledge" / "synonyms.json")
        self.chunks_by_id: Dict[str, Chunk] = {}
        self.doc_lengths: Dict[str, float] = {}
        self.avg_doc_length: float = 1.0
        self.postings: Dict[str, Dict[str, float]] = {}
        self.idf: Dict[str, float] = {}
        self.is_indexed: bool = False

    def index_chunks(self, chunks: List[Chunk]) -> None:
        self.chunks_by_id = {c.id: c for c in chunks}
        self.postings.clear()
        self.doc_lengths.clear()
        total_len = 0.0

        for chunk in chunks:
            cid = chunk.id
            tf: Dict[str, float] = {}

            # 1. Chunk ID (weight: 2.5)
            for tok in tokenize_preserving_identifiers(cid):
                tf[tok] = tf.get(tok, 0.0) + self.config.weight_id

            # 2. Domain (weight: 1.0)
            for tok in tokenize_preserving_identifiers(chunk.metadata.domain):
                tf[tok] = tf.get(tok, 0.0) + self.config.weight_domain

            # 3. Related objects & Table names (weight: 3.5)
            for obj in chunk.metadata.related_objects:
                for tok in tokenize_preserving_identifiers(obj):
                    tf[tok] = tf.get(tok, 0.0) + self.config.weight_related_objects

            # 4. Concepts (weight: 3.0)
            for conc in chunk.metadata.concepts:
                for tok in tokenize_preserving_identifiers(conc):
                    tf[tok] = tf.get(tok, 0.0) + self.config.weight_concepts

            # 5. Synonyms (weight: 4.0)
            for syn in chunk.metadata.synonyms:
                for tok in tokenize_preserving_identifiers(syn):
                    tf[tok] = tf.get(tok, 0.0) + self.config.weight_synonyms

            # 6. Body text (weight: 1.0)
            for tok in tokenize_preserving_identifiers(chunk.text):
                tf[tok] = tf.get(tok, 0.0) + self.config.weight_text

            doc_len = sum(tf.values())
            self.doc_lengths[cid] = doc_len
            total_len += doc_len

            for tok, weight in tf.items():
                if tok not in self.postings:
                    self.postings[tok] = {}
                self.postings[tok][cid] = self.postings[tok].get(cid, 0.0) + weight

        n_docs = len(chunks)
        self.avg_doc_length = (total_len / n_docs) if n_docs > 0 else 1.0

        # Precompute Lucene/BM25 IDF
        self.idf = {}
        for tok, post in self.postings.items():
            df = len(post)
            self.idf[tok] = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))

        self.is_indexed = True

    def retrieve(self, query: str, top_k: int = 20) -> List[Tuple[str, float]]:
        if not self.is_indexed:
            raise RuntimeError("BM25Retriever has not been indexed.")

        query_terms: Dict[str, float] = {}
        for tok in tokenize_preserving_identifiers(query):
            query_terms[tok] = query_terms.get(tok, 0.0) + 1.0

        # Add controlled synonyms with weight 0.5
        expanded = self.synonym_manager.expand_query(query)
        for syn_tok, w in expanded.items():
            syn_tok_stem = stem_suffix(syn_tok)
            if syn_tok_stem not in query_terms:
                query_terms[syn_tok_stem] = w

        k1 = self.config.bm25_k1
        b = self.config.bm25_b
        avg_dl = self.avg_doc_length

        scores: Dict[str, float] = {}

        for tok, q_weight in query_terms.items():
            if tok not in self.postings:
                continue
            idf_val = self.idf[tok]
            posting = self.postings[tok]

            for cid, tf in posting.items():
                dl = self.doc_lengths[cid]
                denom = tf + k1 * (1.0 - b + b * (dl / avg_dl))
                num = tf * (k1 + 1.0)
                term_score = idf_val * (num / denom) * q_weight
                scores[cid] = scores.get(cid, 0.0) + term_score

        # Exact related_object match bonus (when query explicitly names a table/function)
        q_lower = query.lower()
        for cid, chunk in self.chunks_by_id.items():
            for obj in chunk.metadata.related_objects:
                obj_l = obj.lower()
                if len(obj_l) > 3 and obj_l in q_lower:
                    scores[cid] = scores.get(cid, 0.0) + 4.0

        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        return ranked
