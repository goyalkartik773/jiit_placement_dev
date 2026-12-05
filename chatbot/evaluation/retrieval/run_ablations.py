"""Controlled retrieval ablations (four configurations, identical conditions).

A. BM25 only
B. Dense retrieval only
C. Hybrid RRF without Query Understanding hints
D. Hybrid RRF with Query Understanding hints (full QI pipeline)

Controls (identical across all four):
- same enriched production chunks (292, generated artifacts)
- same benchmark (sha256 8bc87ee9...), split, gold builder (imported from
  the canonical evaluator — same implementation, same denominators)
- same session (2026-27), same query normalization policy
- candidate pool: 100 for every mode and every sub-query
- final retrieval depth: 20 (headline), plus a top-100 pass for coverage
- same embedding model / BM25 config / evaluation implementation
- a fresh HybridRetriever per configuration; no result caching across modes
  (the on-disk dense index is shared because the chunks/model are identical)

Outputs: chatbot/evaluation/retrieval/ablations/
    bm25_only.json, dense_only.json, hybrid_no_hints.json,
    hybrid_with_hints.json, ablation_comparison.md

Run from the chatbot directory:

    python evaluation/retrieval/run_ablations.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CHATBOT = REPO / "chatbot"
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from jiit_chatbot.retrieval import HybridRetriever
from jiit_chatbot.query_understanding.router import QueryRouter
from evaluation.query_understanding.repro_eval import (
    attach_candidate_coverage,
    benchmark_hash,
    eval_rows,
    aggregate,
)

EVAL_DIR = Path(__file__).resolve().parent
OUT_DIR = EVAL_DIR / "ablations"
FINAL_K = 20
CANDIDATE_K = 100
SESSION = "2026-27"
MODES = ["bm25_only", "dense_only", "hybrid_no_hints", "hybrid_with_hints"]


def run_mode(mode: str, items, bench_hash: str) -> dict:
    """Run one ablation configuration with a fresh retriever/router."""
    retriever = HybridRetriever()
    retriever.initialize()
    all_ids = set(retriever.chunks_by_id.keys())
    router = None
    if mode == "hybrid_with_hints":
        router = QueryRouter(retriever=retriever)
        router.initialize()

    m = "bm25" if mode == "bm25_only" else ("dense" if mode == "dense_only" else "hybrid")

    def headline(item):
        t0 = time.perf_counter()
        if router is not None:
            ctx = router.process_query(item["question"], frontend_session=SESSION,
                                       execute_retrieval=True, top_k=FINAL_K,
                                       candidate_k=CANDIDATE_K)
            ids, rej = list(ctx.retrieved_chunk_ids), ctx.is_refusal
        else:
            res = retriever.retrieve(item["question"], top_k=FINAL_K,
                                     candidate_k=CANDIDATE_K, mode=m)
            ids, rej = [sc.chunk.id for sc in res.chunks], res.is_rejected
        return ids, rej, (time.perf_counter() - t0) * 1000

    def deep(item):
        if router is not None:
            ctx = router.process_query(item["question"], frontend_session=SESSION,
                                       execute_retrieval=True, top_k=100,
                                       candidate_k=CANDIDATE_K)
            return list(ctx.retrieved_chunk_ids)
        res = retriever.retrieve(item["question"], top_k=100,
                                 candidate_k=CANDIDATE_K, mode=m)
        return [sc.chunk.id for sc in res.chunks]

    rows = eval_rows(items, all_ids, headline)
    deep_ids = {}
    mismatch = 0
    for item in items:
        if not item.get("answerable", True):
            continue
        d = deep(item)
        deep_ids[item["id"]] = d
        headline_ids = next(r["retrieved"] for r in rows if r["id"] == item["id"])
        if headline_ids != d[:FINAL_K]:
            mismatch += 1
    attach_candidate_coverage(rows, deep_ids)
    metrics = aggregate(rows)

    # Join-path accuracy: all required relationship chunks in final top-20,
    # measured on the 15 test multi_table cases (same denominator everywhere).
    jp_cases = [q for q in items if q.get("category") == "multi_table"
                and q.get("answerable")]
    jp_hits = 0
    jp_detail = []
    for q in jp_cases:
        req = [f"CHUNK-{r}" for r in q.get("expected_relationships", [])]
        row = next(r for r in rows if r["id"] == q["id"])
        top20 = row["retrieved"][:FINAL_K]
        ok = bool(req) and all(r in top20 for r in req)
        jp_hits += 1 if ok else 0
        jp_detail.append({"id": q["id"], "success": ok,
                          "missing": [r for r in req if r not in top20]})
    metrics["join_path_accuracy"] = round(jp_hits / len(jp_cases), 4) if jp_cases else None
    metrics["join_path_success"] = f"{jp_hits}/{len(jp_cases)}"
    metrics["headline_vs_deep_top20_mismatches"] = mismatch

    return {
        "config": {
            "mode": mode, "candidate_k": CANDIDATE_K, "final_k": FINAL_K,
            "session": SESSION, "benchmark_hash": bench_hash,
            "gold_builder": "combined_tables_funcs_rules_rels_intents_present_in_prod_chunks",
            "fresh_retriever": True, "result_cache": "none",
            "note": ("single-signal modes apply no fusion and no metadata boosts; "
                     "QI mode runs the full router incl. ambiguity/refusal behaviour"),
        },
        "metrics": metrics,
        "join_path_detail": jp_detail,
        "per_question": [
            {k: r.get(k) for k in (
                "id", "category", "answerable", "required", "retrieved", "rejected",
                "recall@5", "recall@10", "recall@15", "recall@20", "mrr@5",
                "gold_in_top20", "gold_in_top50", "gold_in_top100")}
            for r in rows
        ],
    }


def main():
    bench = json.loads((EVAL_DIR / "benchmark_questions.json").read_text(encoding="utf-8"))
    items = [q for q in bench["questions"] if q["split"] == "test"]
    bh = benchmark_hash(bench["questions"])
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    results = {}
    for mode in MODES:
        t0 = time.perf_counter()
        results[mode] = run_mode(mode, items, bh)
        results[mode]["wall_time_s"] = round(time.perf_counter() - t0, 1)
        (OUT_DIR / f"{mode}.json").write_text(
            json.dumps(results[mode], indent=2, ensure_ascii=False), encoding="utf-8")
        m = results[mode]["metrics"]
        print(f"[{mode}] R@5={m['recall@5']} R@20={m['recall@20']} "
              f"hit@5={m['hit@5']} join={m['join_path_success']} "
              f"rej={m.get('unanswerable_rejection')} "
              f"({results[mode]['wall_time_s']}s)", flush=True)

    # ---- Comparison markdown.
    metric_rows = [
        ("Recall@5", "recall@5"), ("Recall@10", "recall@10"),
        ("Recall@15", "recall@15"), ("Recall@20", "recall@20"),
        ("Precision@5", "precision@5"), ("MRR@5", "mrr@5"), ("Hit@5", "hit@5"),
        ("Coverage@20", None), ("Coverage@50", None), ("Coverage@100", None),
        ("Questions zero-gold@100", None),
        ("Rule R@20", "rule_recall@20"), ("Relationship R@20", "relationship_recall@20"),
        ("Function R@20", "function_recall@20"), ("Table R@20", "table_recall@20"),
        ("Intent R@20", "intent_recall@20"),
        ("Join-path accuracy", "join_path_accuracy"),
        ("Join-path success", "join_path_success"),
        ("Unanswerable rejection", "unanswerable_rejection"),
        ("Answerable false-refusals", "answerable_false_refusals"),
        ("Unsupported false-acceptances", "unsupported_false_acceptances"),
        ("Latency avg ms", "latency_avg_ms"), ("Latency p50 ms", "latency_p50_ms"),
        ("Latency p95 ms", "latency_p95_ms"),
    ]

    def val(mode, key, label):
        m = results[mode]["metrics"]
        if label == "Coverage@20":
            return m.get("candidate_coverage", {}).get("coverage_at_20")
        if label == "Coverage@50":
            return m.get("candidate_coverage", {}).get("coverage_at_50")
        if label == "Coverage@100":
            return m.get("candidate_coverage", {}).get("coverage_at_100")
        if label == "Questions zero-gold@100":
            cc = m.get("candidate_coverage", {})
            return f"{cc.get('questions_zero_gold_at_100')}/{cc.get('n_answerable')}"
        return m.get(key)

    lines = [
        "# Retrieval Ablation Comparison",
        "",
        "Identical benchmark (sha256 `8bc87ee9e055e7af0cb04b3744d58e7925f50608fe38225498d0eb6f5329f231`), "
        "gold builder, session `2026-27`, candidate pool 100, final depth 20, fresh retriever "
        "per mode, no result caching. Single-signal modes (BM25/dense) use no fusion and no "
        "metadata boosts; the QI mode runs the full router (hints + ambiguity/refusal behaviour).",
        "",
        "| Metric | BM25 only | Dense only | Hybrid (no hints) | Hybrid + QI hints |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, key in metric_rows:
        cells = []
        for mode in MODES:
            v = val(mode, key, label)
            cells.append("-" if v is None else str(v))
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "Notes:",
        "",
        "- `hybrid_with_hints` runs the full Query Understanding pipeline: ambiguous questions "
        "receive a clarification and no retrieval (by design), so their recall is 0 there.",
        "- Candidate coverage is measured from a separate top-100 pass with the same candidate pool.",
        "- `headline_vs_deep_top20_mismatches` is 0 for single-query modes. In QI mode it can be "
        ">0 (39/89 here) because the router merges multiple sub-query result lists; the merge "
        "order depends on each sub-query's retrieval depth, so the deep pass can reshuffle the "
        "top 20. Headline metrics always use the headline pass; coverage metrics always use the "
        "deep pass — the two are never mixed within a metric.",
        "- Per-question results are stored inside each `*.json` for failure comparison.",
        "",
    ]
    (OUT_DIR / "ablation_comparison.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT_DIR / 'ablation_comparison.md'}")


if __name__ == "__main__":
    main()
