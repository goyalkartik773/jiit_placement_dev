"""Benchmark Evaluation for the Production Hybrid Retrieval Engine.

Evaluates HybridRetriever against `chatbot/evaluation/retrieval/benchmark_questions.json`
using the exact same gold definition and metrics as the original evaluation,
ensuring fair, transparent, and direct comparison.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import List

# Setup import path
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "chatbot"))
sys.path.insert(0, str(REPO_ROOT / "chatbot" / "src"))

from jiit_chatbot.retrieval import HybridRetriever


def load_benchmark(benchmark_path: Path) -> dict:
    return json.loads(benchmark_path.read_text(encoding="utf-8"))


def build_gold(item: dict, all_chunk_ids: set) -> dict:
    tables_fns_rules = []
    missing = []

    for t in item["expected_tables"]:
        t_clean = t.replace(".", "-")
        cid = f"CHUNK-TBL-{t_clean}"
        if cid in all_chunk_ids:
            tables_fns_rules.append(cid)
        else:
            missing.append(f"table:{t}")

    for f in item["expected_functions"]:
        for cid in all_chunk_ids:
            if cid.startswith("CHUNK-FUN-") and f in cid:
                tables_fns_rules.append(cid)

    for r in item["expected_rules"]:
        cid = f"CHUNK-{r}"
        if cid in all_chunk_ids:
            tables_fns_rules.append(cid)

    for rel in item["expected_relationships"]:
        cid = f"CHUNK-{rel}"
        if cid in all_chunk_ids:
            tables_fns_rules.append(cid)

    intents = []
    for i in item["expected_intents"]:
        cid = f"CHUNK-{i}"
        if cid in all_chunk_ids:
            intents.append(cid)

    contexts = []
    for d in item["expected_domains"]:
        cid = f"CHUNK-DOM-{d}"
        if cid in all_chunk_ids:
            contexts.append(cid)

    # Deduplicate preserving order
    def dedupe(seq):
        seen, out = set(), []
        for x in seq:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    required = dedupe(tables_fns_rules + intents)
    full = dedupe(required + contexts)

    return {
        "required": required,
        "strict": tables_fns_rules,
        "useful": contexts,
        "full": full,
    }


def score_ranking(retrieved_ids: List[str], gold: dict, k: int = 5) -> dict:
    required = gold["required"]
    full = gold["full"]

    top_k_ids = retrieved_ids[:k]
    hit_req = [c for c in top_k_ids if c in required]
    hit_full = [c for c in top_k_ids if c in full]

    first_rank = next((idx + 1 for idx, c in enumerate(top_k_ids) if c in required), None)
    n_req = len(required)
    max_r5 = (min(k, n_req) / n_req) if n_req else 1.0
    r5 = (len(hit_req) / n_req) if n_req else 0.0

    return {
        "retrieved": top_k_ids,
        "required_found": len(hit_req),
        "required_total": n_req,
        "recall_at_k": r5,
        "max_achievable_recall_at_k": max_r5,
        "normalized_recall_at_k": (r5 / max_r5) if max_r5 > 0 else 0.0,
        "precision_at_k": len(hit_full) / k,
        "precision_at_k_required": len(hit_req) / k,
        "reciprocal_rank": (1.0 / first_rank) if first_rank else 0.0,
        "hit_at_k": 1 if hit_req else 0,
    }


def run_benchmark():
    eval_root = REPO_ROOT / "chatbot" / "evaluation" / "retrieval"
    benchmark_file = eval_root / "benchmark_questions.json"

    if not benchmark_file.exists():
        print(f"Error: {benchmark_file} does not exist.")
        return

    data = load_benchmark(benchmark_file)
    questions = data["questions"]

    retriever = HybridRetriever()
    retriever.initialize()
    all_chunk_ids = set(retriever.chunks_by_id.keys())

    test_answerable = [q for q in questions if q.get("split") == "test" and q.get("answerable") is True]
    test_unanswerable = [q for q in questions if q.get("split") == "test" and q.get("answerable") is False]

    print(f"Running evaluation on {len(test_answerable)} test answerable and {len(test_unanswerable)} test unanswerable questions...")

    # Answerable evaluation
    recalls, norm_recalls, precisions, mrrs, hits = [], [], [], [], []
    category_scores = {}

    start_t = time.perf_counter()

    for q in test_answerable:
        query = q["question"]
        gold = build_gold(q, all_chunk_ids)

        res = retriever.retrieve(query, top_k=5)
        retrieved_ids = [sc.chunk.id for sc in res.chunks]

        metrics = score_ranking(retrieved_ids, gold, k=5)
        recalls.append(metrics["recall_at_k"])
        norm_recalls.append(metrics["normalized_recall_at_k"])
        precisions.append(metrics["precision_at_k"])
        mrrs.append(metrics["reciprocal_rank"])
        hits.append(metrics["hit_at_k"])

        cat = q.get("category", "unknown")
        if cat not in category_scores:
            category_scores[cat] = {"recalls": [], "hits": [], "mrrs": []}
        category_scores[cat]["recalls"].append(metrics["recall_at_k"])
        category_scores[cat]["hits"].append(metrics["hit_at_k"])
        category_scores[cat]["mrrs"].append(metrics["reciprocal_rank"])

    # Unanswerable / Rejection evaluation
    tp_rejected = 0
    fn_answered = 0
    for q in test_unanswerable:
        res = retriever.retrieve(q["question"], top_k=5)
        if res.is_rejected:
            tp_rejected += 1
        else:
            fn_answered += 1

    fp_rejected = 0
    tn_answered = 0
    for q in test_answerable:
        res = retriever.retrieve(q["question"], top_k=5)
        if res.is_rejected:
            fp_rejected += 1
        else:
            tn_answered += 1

    unanswerable_rejection_acc = tp_rejected / len(test_unanswerable) if test_unanswerable else 0.0
    specificity = tn_answered / len(test_answerable) if test_answerable else 0.0
    balanced_acc = (unanswerable_rejection_acc + specificity) / 2.0

    mean_recall = sum(recalls) / len(recalls) if recalls else 0.0
    mean_norm_recall = sum(norm_recalls) / len(norm_recalls) if norm_recalls else 0.0
    mean_precision = sum(precisions) / len(precisions) if precisions else 0.0
    mean_mrr = sum(mrrs) / len(mrrs) if mrrs else 0.0
    hit_rate = sum(hits) / len(hits) if hits else 0.0

    # Join path retrieval test
    join_path_qs = [q for q in test_answerable if q.get("category") == "multi_table"]
    jp_retrieved_count = 0
    for q in join_path_qs:
        res = retriever.retrieve(q["question"], top_k=5)
        if any(sc.chunk.id.startswith("CHUNK-JP-") for sc in res.chunks):
            jp_retrieved_count += 1

    total_time = time.perf_counter() - start_t
    avg_latency = (total_time / (len(test_answerable) + len(test_unanswerable))) * 1000

    results = {
        "engine": "Production HybridRetriever (BM25 + BGE-Small + RRF + Entities + Ingestion)",
        "test_answerable_count": len(test_answerable),
        "test_unanswerable_count": len(test_unanswerable),
        "metrics": {
            "hit_rate_at_5": round(hit_rate, 4),
            "recall_at_5": round(mean_recall, 4),
            "normalized_recall_at_5": round(mean_norm_recall, 4),
            "precision_at_5": round(mean_precision, 4),
            "mrr_at_5": round(mean_mrr, 4),
            "unanswerable_rejection_accuracy": round(unanswerable_rejection_acc, 4),
            "specificity": round(specificity, 4),
            "balanced_rejection_accuracy": round(balanced_acc, 4),
            "multi_table_join_path_retrieval": f"{jp_retrieved_count}/{len(join_path_qs)}",
            "avg_latency_ms": round(avg_latency, 2),
        },
        "baseline_comparison": {
            "hit_rate_at_5": {"baseline": 0.8539, "new": round(hit_rate, 4)},
            "recall_at_5": {"baseline": 0.2265, "new": round(mean_recall, 4)},
            "normalized_recall_at_5": {"baseline": 0.3015, "new": round(mean_norm_recall, 4)},
            "precision_at_5": {"baseline": 0.3820, "new": round(mean_precision, 4)},
            "mrr_at_5": {"baseline": 0.5951, "new": round(mean_mrr, 4)},
            "unanswerable_rejection_accuracy": {"baseline": 0.5789, "new": round(unanswerable_rejection_acc, 4)},
            "join_path_retrieval": {"baseline": "0/12", "new": f"{jp_retrieved_count}/{len(join_path_qs)}"},
        },
        "category_performance": {
            cat: {
                "count": len(vals["recalls"]),
                "recall_at_5": round(sum(vals["recalls"]) / len(vals["recalls"]), 4),
                "hit_rate_at_5": round(sum(vals["hits"]) / len(vals["hits"]), 4),
                "mrr_at_5": round(sum(vals["mrrs"]) / len(vals["mrrs"]), 4),
            }
            for cat, vals in category_scores.items()
        },
    }

    print("\n" + "=" * 70)
    print("HYBRID RETRIEVAL ENGINE BENCHMARK RESULTS")
    print("=" * 70)
    print(f"Hit Rate@5:                     {hit_rate * 100:.2f}%  (Baseline: 85.39%)")
    print(f"Recall@5:                       {mean_recall * 100:.2f}%  (Baseline: 22.65%)")
    print(f"Normalized Recall@5:            {mean_norm_recall * 100:.2f}%  (Baseline: 30.15%)")
    print(f"Precision@5:                    {mean_precision * 100:.2f}%  (Baseline: 38.20%)")
    print(f"MRR@5:                          {mean_mrr:.4f}  (Baseline: 0.5951)")
    print(f"Unanswerable Rejection Acc:     {unanswerable_rejection_acc * 100:.2f}%  (Baseline: 57.89%)")
    print(f"Multi-table Join Path Retrieval: {jp_retrieved_count}/{len(join_path_qs)}  (Baseline: 0/12)")
    print(f"Average Query Latency:          {avg_latency:.1f} ms")
    print("=" * 70)

    # Save to file
    out_path = eval_root / "hybrid_engine_evaluation.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Full benchmark results written to: {out_path}")
    return results


if __name__ == "__main__":
    run_benchmark()
