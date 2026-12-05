"""Isolated evaluation-only retriever over the knowledge base chunks.

This is deliberately NOT the production chatbot retriever (no production chatbot
retrieval pipeline exists at evaluation time). It exists only so that retrieval
quality can be measured against a fixed, reproducible ranking function.

It reads the knowledge base read-only and executes no SQL.

Two modes are supported:

``bm25``
    Baseline: weighted BM25 over the chunk's structured fields + prose.
    No query expansion, no object-name boosting.

``hybrid``
    Same scorer plus two knowledge-base-native signals:
      * synonym expansion from ``business_knowledge/synonyms.json``
      * a small boost when a chunk's ``related_objects`` are literally named
        in the question.

Deterministic: ties are broken by chunk id (ascending), so repeated runs on the
same inputs produce byte-identical output.
"""

from __future__ import annotations

from typing import Dict, List

from kb_index import KBIndex, bm25_scores, tokenize

MODES = ("bm25", "hybrid")


class EvalRetriever:
    def __init__(self, index: KBIndex, mode: str = "hybrid") -> None:
        if mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}; expected one of {MODES}")
        self.index = index
        self.mode = mode

    def _query_terms(self, query: str) -> Dict[str, float]:
        terms: Dict[str, float] = {}
        for tok in tokenize(query):
            terms[tok] = terms.get(tok, 0.0) + 1.0
        if self.mode == "hybrid":
            for tok, w in self.index.expand_query(query).items():
                terms[tok] = max(terms.get(tok, 0.0), w)
        return terms

    def retrieve(self, query: str, k: int = 5) -> List[dict]:
        scores = bm25_scores(self.index, self._query_terms(query))
        if self.mode == "hybrid":
            for cid, bonus in self.index.exact_object_boost(query).items():
                scores[cid] = scores.get(cid, 0.0) + bonus

        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:k]
        top = ranked[0][1] if ranked else 0.0
        out: List[dict] = []
        for rank, (cid, score) in enumerate(ranked, start=1):
            chunk = self.index.by_id[cid]
            out.append(
                {
                    "rank": rank,
                    "chunk_id": cid,
                    "score": round(score, 6),
                    "score_share": round(score / top, 6) if top else 0.0,
                    "object_type": chunk.object_type,
                    "domain": chunk.domain,
                    "verification_status": chunk.verification_status,
                }
            )
        return out

    def top_score(self, query: str) -> float:
        res = self.retrieve(query, k=1)
        return res[0]["score"] if res else 0.0


# --------------------------------------------------------------------------
# Rejection policy (pre-declared)
# --------------------------------------------------------------------------

# Phrase-level markers taken from the knowledge base's own refusal language.
# These are fixed before running the benchmark; they are not tuned on test data.
REFUSAL_MARKERS: List[str] = [
    "unsupported",
    "there is no",
    "no backlog or graduation-year rule exists",
    "must not invent",
    "empty at snapshot",
    "not part of the anonymous public chatbot scope",
    "requires admin authorization and explicit intent",
    "never execute",
    "do not expose",
    "not tracked",
    "no documented predictive model",
]


def is_refusal_chunk(index: KBIndex, chunk_id: str) -> bool:
    return bool(refusal_markers_in(index, chunk_id))


def refusal_markers_in(index: KBIndex, chunk_id: str) -> List[str]:
    chunk = index.by_id.get(chunk_id)
    if chunk is None:
        return []
    haystack = " ".join(
        [chunk.text, " ".join(chunk.concepts), " ".join(chunk.synonyms)]
    ).lower()
    return [m for m in REFUSAL_MARKERS if m in haystack]


def marker_hits(index: KBIndex, results: List[dict], upto: int = 3) -> List[dict]:
    """Every refusal marker fired by the top-`upto` chunks, with evidence."""
    out: List[dict] = []
    for r in results[:upto]:
        for marker in refusal_markers_in(index, r["chunk_id"]):
            out.append(
                {
                    "chunk_id": r["chunk_id"],
                    "rank": r["rank"],
                    "marker": marker,
                }
            )
    return out


def should_reject(
    index: KBIndex,
    results: List[dict],
    *,
    score_floor: float | None,
    marker_depth: int = 3,
    use_markers: bool = True,
    use_floor: bool = True,
) -> dict:
    """Combine the refusal-marker signal with an absolute score floor.

    Returns the decision plus the evidence, so every rejection can be attributed
    to a specific chunk and marker (or to the floor).
    """
    hits = marker_hits(index, results, upto=marker_depth) if use_markers else []
    top_score = results[0]["score"] if results else 0.0
    floor_hit = use_floor and score_floor is not None and top_score < score_floor

    if hits:
        return {
            "reject": True,
            "signal": "refusal_marker",
            "evidence": hits,
            "top_score": top_score,
        }
    if floor_hit:
        return {
            "reject": True,
            "signal": "score_floor",
            "evidence": [],
            "top_score": top_score,
        }
    return {
        "reject": False,
        "signal": "none",
        "evidence": [],
        "top_score": top_score,
    }
