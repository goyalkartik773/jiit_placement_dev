"""Read-only loader + lexical index for the JIIT Placement Database Knowledge Base.

Scope
-----
This module is part of an *evaluation-only* harness. It reads, and never writes,
two files from the knowledge base:

    chatbot/database-knowledge-base/retrieval_chunks.jsonl
    chatbot/database-knowledge-base/business_knowledge/synonyms.json

No production chatbot code is imported, and no SQL is executed anywhere in this
package. The knowledge base itself is never modified by these scripts.

Author: retrieval evaluation harness (evaluation scope only)
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Sequence, Set, Tuple

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------

EVAL_ROOT = Path(__file__).resolve().parents[1]          # chatbot/evaluation/retrieval
REPO_ROOT = EVAL_ROOT.parents[2]                          # repo root
KB_ROOT = REPO_ROOT / "chatbot" / "database-knowledge-base"
KB_CHUNKS = KB_ROOT / "retrieval_chunks.jsonl"
KB_SYNONYMS = KB_ROOT / "business_knowledge" / "synonyms.json"
KB_TABLES = KB_ROOT / "tables" / "table_catalog.json"
KB_FUNCTIONS = KB_ROOT / "functions" / "function_catalog.json"
KB_RELATIONSHIPS = KB_ROOT / "relationships" / "relationship_catalog.json"
KB_INTENTS = KB_ROOT / "business_knowledge" / "intent_catalog.json"
KB_INTENT_TO_TABLES = KB_ROOT / "query_knowledge" / "intent_to_tables.json"

AUDIT_ROOT = REPO_ROOT / "docs" / "system-audit"


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> List[dict]:
    out: List[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


# --------------------------------------------------------------------------
# Tokenisation
# --------------------------------------------------------------------------

# Deliberately tiny: evaluation stop-list only, no stemming, no lemmatiser.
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
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _strip_once(t: str) -> str:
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


def stem(token: str) -> str:
    """Conservative suffix stripper so `companies`/`company`, `jobs`/`job`,
    `packages`/`package`, `hiring`/`hire` collapse to one key.

    Deliberately NOT a full Porter implementation: it only handles the plural,
    gerund, past-tense, adverb and silent-e suffixes that occur in this corpus.
    Rules are applied iteratively so ``packages -> package -> packag`` reaches
    the same key as ``package -> packag``. Both documents and queries pass
    through it, so the mapping is consistent on both sides.
    """
    t = token
    for _ in range(3):
        nxt = _strip_once(t)
        if nxt == t:
            break
        t = nxt
    return t


def tokenize(text: str, *, keep_stop: bool = False) -> List[str]:
    """Lower-case, split camelCase, drop punctuation, stem, drop stop-words."""
    if not text:
        return []
    text = unicodedata.normalize("NFKC", str(text))
    text = _CAMEL.sub(" ", text)
    text = text.lower()
    text = _NON_ALNUM.sub(" ", text)
    toks = [t for t in text.split() if len(t) >= 2]
    if not keep_stop:
        toks = [t for t in toks if t not in _STOP]
    return [stem(t) for t in toks]


# --------------------------------------------------------------------------
# Chunk model
# --------------------------------------------------------------------------

@dataclass
class Chunk:
    id: str
    object_type: str
    domain: str
    text: str
    related_objects: List[str]
    concepts: List[str]
    synonyms: List[str]
    source_refs: List[str]
    verification_status: str
    # derived
    weighted_terms: Dict[str, float] = field(default_factory=dict)
    length: float = 0.0


class KBIndex:
    """Read-only view over the knowledge base retrieval chunks."""

    def __init__(self, kb_root: Path | None = None) -> None:
        root = Path(kb_root) if kb_root else KB_ROOT
        self.root = root
        chunks_path = root / "retrieval_chunks.jsonl"
        syn_path = root / "business_knowledge" / "synonyms.json"

        if not chunks_path.is_file():
            raise FileNotFoundError(f"knowledge base chunks not found: {chunks_path}")

        self.chunks: List[Chunk] = []
        for raw in _read_jsonl(chunks_path):
            self.chunks.append(
                Chunk(
                    id=raw["id"],
                    object_type=raw.get("object_type", ""),
                    domain=raw.get("domain", ""),
                    text=raw.get("text", ""),
                    related_objects=list(raw.get("related_objects", [])),
                    concepts=list(raw.get("concepts", [])),
                    synonyms=list(raw.get("synonyms", [])),
                    source_refs=list(raw.get("source_refs", [])),
                    verification_status=raw.get("verification_status", ""),
                )
            )

        self.by_id: Dict[str, Chunk] = {c.id: c for c in self.chunks}

        self.synonym_groups: List[dict] = []
        if syn_path.is_file():
            self.synonym_groups = _read_json(syn_path)

        self.tables = _read_json(root / "tables" / "table_catalog.json")
        self.functions = _read_json(root / "functions" / "function_catalog.json")
        self.relationships = _read_json(root / "relationships" / "relationship_catalog.json")
        self.intents = _read_json(root / "business_knowledge" / "intent_catalog.json")

        self._build_id_maps()
        self._build_document_index()

    # -- id maps ----------------------------------------------------------

    def _build_id_maps(self) -> None:
        self.table_name_to_id: Dict[str, str] = {}
        for t in self.tables:
            qualified = f"{t.get('schema')}.{t.get('name')}"
            self.table_name_to_id[qualified] = t["id"]

        self.function_name_to_ids: Dict[str, List[str]] = {}
        for f in self.functions:
            self.function_name_to_ids.setdefault(f["name"], []).append(f["id"])

        self.rule_ids: Set[str] = {
            c.id.replace("CHUNK-", "") for c in self.chunks if c.object_type == "rule"
        }
        self.intent_ids: Set[str] = {
            c.id.replace("CHUNK-", "") for c in self.chunks if c.object_type == "intent"
        }
        self.domain_ids: Set[str] = {
            c.id.replace("CHUNK-DOM-", "")
            for c in self.chunks
            if c.object_type == "domain"
        }
        self.relationship_ids: Set[str] = {
            c.id.replace("CHUNK-", "")
            for c in self.chunks
            if "relationship" in c.object_type
        }

    def table_chunk(self, qualified_name: str) -> str | None:
        tid = self.table_name_to_id.get(qualified_name)
        return f"CHUNK-{tid}" if tid else None

    def function_chunks(self, name: str) -> List[str]:
        return [f"CHUNK-{i}" for i in self.function_name_to_ids.get(name, [])]

    # -- index ------------------------------------------------------------

    def _build_document_index(self) -> None:
        """Weighted bag-of-words: structured fields outrank prose."""
        weights = (
            ("synonyms", 4.0),
            ("concepts", 3.0),
            ("related_objects", 3.0),
            ("id", 2.0),
            ("domain", 1.0),
            ("object_type", 1.0),
            ("text", 1.0),
        )
        self.doc_len: Dict[str, float] = {}
        self.doc_freq: Dict[str, int] = {}
        self.doc_tf: Dict[str, Dict[str, float]] = {}

        for c in self.chunks:
            tf: Dict[str, float] = {}
            sources: Sequence[Tuple[str, float]] = (
                ("synonyms", c.synonyms),
                ("concepts", c.concepts),
                ("related_objects", c.related_objects),
                ("id", [c.id]),
                ("domain", [c.domain]),
                ("object_type", [c.object_type]),
                ("text", [c.text]),
            )
            weight_of = dict(weights)
            for field_name, value in sources:
                weight = weight_of[field_name]
                text = value if isinstance(value, str) else " ".join(value)
                for tok in tokenize(text):
                    tf[tok] = tf.get(tok, 0.0) + weight
            self.doc_tf[c.id] = tf
            self.doc_len[c.id] = sum(tf.values())
            for tok in tf:
                self.doc_freq[tok] = self.doc_freq.get(tok, 0) + 1

        self.avg_len = (sum(self.doc_len.values()) / len(self.doc_len)) if self.doc_len else 0.0
        self.n_docs = len(self.chunks)

    # -- query expansion ---------------------------------------------------

    def expand_query(self, query: str) -> Dict[str, float]:
        """Synonym expansion using only the KB's own ``synonyms.json`` groups.

        A group fires only when a *complete* canonical term or alias is present
        in the question (compared on stemmed tokens). Requiring the whole term
        keeps a single shared word such as ``students`` from dragging in every
        alias of an unrelated group. Expansion terms are weighted below the
        original question terms because they are inferred, not stated.
        """
        q_tokens = set(tokenize(query))
        expanded: Dict[str, float] = {}
        for group in self.synonym_groups:
            aliases = [group.get("canonical", "")] + list(group.get("aliases", []))
            alias_token_sets = []
            for alias in aliases:
                toks = tokenize(alias)
                if toks:
                    alias_token_sets.append((alias, set(toks)))
            fired = any(toks <= q_tokens for _alias, toks in alias_token_sets)
            if not fired:
                continue
            for alias, _ in alias_token_sets:
                for tok in tokenize(alias):
                    if tok not in q_tokens:
                        expanded[tok] = max(expanded.get(tok, 0.0), 0.5)
        return expanded

    def exact_object_boost(self, query: str) -> Dict[str, float]:
        """Small boost when a chunk's ``related_objects`` are actually named in
        the question (compared on stemmed tokens, whole-object match)."""
        q_tokens = set(tokenize(query))
        boost: Dict[str, float] = {}
        for c in self.chunks:
            hit = 0
            for obj in c.related_objects:
                if not obj:
                    continue
                tail = obj.rsplit(".", 1)[-1]
                obj_tokens = set(tokenize(tail))
                if obj_tokens and obj_tokens <= q_tokens:
                    hit += 1
            if hit:
                boost[c.id] = min(3.0, 1.0 * hit)
        return boost


# --------------------------------------------------------------------------
# BM25
# --------------------------------------------------------------------------

def bm25_scores(
    index: KBIndex,
    query_tf: Dict[str, float],
    *,
    k1: float = 1.2,
    b: float = 0.75,
) -> Dict[str, float]:
    scores: Dict[str, float] = {}
    if not query_tf:
        return scores
    for chunk in index.chunks:
        tf_map = index.doc_tf[chunk.id]
        score = 0.0
        for term, qweight in query_tf.items():
            dtf = tf_map.get(term)
            if not dtf:
                continue
            df = index.doc_freq.get(term, 0)
            idf = max(
                0.0,
                math.log(1.0 + (index.n_docs - df + 0.5) / (df + 0.5)),
            )
            denom = dtf + k1 * (1.0 - b + b * (index.doc_len[chunk.id] / (index.avg_len or 1.0)))
            score += idf * (dtf * (k1 + 1.0) / denom) * qweight
        if score:
            scores[chunk.id] = score
    return scores
