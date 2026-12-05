"""Candidate-level failure analysis for HybridRetriever on test benchmark.

Writes candidate_failures_test.json with per-question candidate/ranking details
and a failure taxonomy summary. Read-only over benchmark; no gold modification.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
CHATBOT = REPO_ROOT / "chatbot"
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from jiit_chatbot.retrieval import HybridRetriever
from evaluation.retrieval.scripts.kb_index import KBIndex
from evaluation.retrieval.scripts.evaluate import gold_sets, score_ranking
from jiit_chatbot.query_understanding.router import QueryRouter


def locate(required, ids):
    found = {c: i + 1 for i, c in enumerate(ids) if c in required}
    missing = [c for c in required if c not in found]
    return found, missing


def classify(row):
    # row has base/qi found ranks in top20 and missing
    req = row["gold_required"]
    if not req:
        return "no_gold"
    bmiss = row["base_missing_top20"]
    bfound = row["base_found_ranks"]
    qfound = row["qi_found_ranks"]
    # if all found in top5
    all_top5 = all(bfound.get(c, 999) <= 5 for c in req)
    if all_top5:
        return "ok"
    # missing from candidate pool entirely (top20)
    if bmiss:
        # check if in qi pool
        if any(c in qfound for c in bmiss):
            return "retrieval_hint_recovered"
        return "missing_from_candidate_pool"
    # present but ranked below 5
    if any(bfound.get(c, 999) > 5 for c in req):
        # was it in qi top5?
        if all(qfound.get(c, 999) <= 5 for c in req):
            return "ranking_failure_recovered_by_qi"
        return "ranking_failure"
    return "other"


def main():
    bench = json.loads((CHATBOT / "evaluation" / "retrieval" / "benchmark_questions.json").read_text(encoding="utf-8"))
    idx = KBIndex()
    retriever = HybridRetriever()
    retriever.initialize()
    router = QueryRouter(retriever=retriever)
    router.initialize()

    rows = []
    for q in bench["questions"]:
        if q["split"] != "test" or not q["answerable"]:
            continue
        gold = gold_sets(idx, q)
        req = list(gold["required"])
        # full candidate detail for baseline
        base = retriever.retrieve(q["question"], top_k=20)
        base_ranked = []
        for i, sc in enumerate(base.chunks, start=1):
            base_ranked.append({
                "rank": i,
                "chunk_id": sc.chunk.id,
                "rrf": sc.rrf_score,
                "bm25": sc.bm25_score,
                "bm25_rank": sc.bm25_rank,
                "dense": sc.dense_score,
                "dense_rank": sc.dense_rank,
                "boost": sc.boost_applied,
                "final": sc.final_score,
                "is_gold": sc.chunk.id in req,
            })
        base_ids = [sc.chunk.id for sc in base.chunks]
        base_m5 = score_ranking([{"chunk_id": c, "rank": i + 1, "score": 0} for i, c in enumerate(base_ids[:5])], gold)
        bfound, bmiss = locate(req, base_ids)

        ctx = router.process_query(q["question"], frontend_session="2026-27", execute_retrieval=True, top_k=20)
        qi_ids = list(ctx.retrieved_chunk_ids[:20])
        qi_m5 = score_ranking([{"chunk_id": c, "rank": i + 1, "score": 0} for i, c in enumerate(qi_ids[:5])], gold)
        qfound, qmiss = locate(req, qi_ids)

        row = {
            "id": q["id"],
            "category": q["category"],
            "question": q["question"],
            "normalized_question": ctx.normalized_question,
            "qi_intent": ctx.intent_id,
            "qi_confidence": ctx.confidence,
            "qi_refusal": ctx.is_refusal,
            "session": ctx.session_context.target_schema,
            "expected_tables": q["expected_tables"],
            "expected_relationships": q["expected_relationships"],
            "gold_required": req,
            "gold_full": gold["full"],
            "base_recall5": base_m5["recall_at_k"],
            "base_hit5": base_m5["hit_at_k"],
            "qi_recall5": qi_m5["recall_at_k"],
            "qi_hit5": qi_m5["hit_at_k"],
            "base_found_ranks": bfound,
            "base_missing_top20": bmiss,
            "qi_found_ranks": qfound,
            "qi_missing_top20": qmiss,
            "base_candidates": base_ranked,
            "qi_candidates": qi_ids,
        }
        row["failure_class"] = classify(row)
        rows.append(row)

    # taxonomy summary
    from collections import Counter
    classes = Counter(r["failure_class"] for r in rows)
    by_cat = {}
    for r in rows:
        by_cat.setdefault(r["category"], Counter())[r["failure_class"]] += 1

    out = {
        "n_answerable_test": len(rows),
        "taxonomy": dict(classes),
        "by_category": {k: dict(v) for k, v in by_cat.items()},
        "rows": rows,
    }
    out_path = CHATBOT / "evaluation" / "query_understanding" / "candidate_failures_test.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote", out_path)
    print("taxonomy", dict(classes))
    # show missing-from-pool
    for r in rows:
        if r["failure_class"] == "missing_from_candidate_pool":
            print("MISSPOOL", r["id"], r["category"], "missing", r["base_missing_top20"][:4], "intent", r["qi_intent"])


if __name__ == "__main__":
    main()
