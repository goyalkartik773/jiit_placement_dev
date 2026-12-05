"""Combined pipeline evaluation: does query understanding improve retrieval?

Compares:
  1. Baseline: HybridRetriever.retrieve(original query)
  2. With QI: QueryRouter.process_query(...) which normalises, routes and retrieves.

Uses the unchanged test benchmark and the same gold construction as evaluate_engine.py.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
CHATBOT = REPO_ROOT / "chatbot"
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from jiit_chatbot.retrieval import HybridRetriever
from jiit_chatbot.query_understanding.router import QueryRouter

BENCHMARK = CHATBOT / "evaluation" / "retrieval" / "benchmark_questions.json"


def build_gold(item, all_ids):
    tf = []
    missing = []
    for t in item["expected_tables"]:
        cid = f"CHUNK-TBL-{t.replace('.', '-')}"
        if cid in all_ids:
            tf.append(cid)
        else:
            missing.append(f"table:{t}")
    for f in item["expected_functions"]:
        for cid in all_ids:
            if cid.startswith("CHUNK-FUN-") and f in cid:
                tf.append(cid)
    for r in item["expected_rules"]:
        cid = f"CHUNK-{r}"
        if cid in all_ids:
            tf.append(cid)
    for rel in item["expected_relationships"]:
        cid = f"CHUNK-{rel}"
        if cid in all_ids:
            tf.append(cid)
    intents = []
    for i in item["expected_intents"]:
        cid = f"CHUNK-{i}"
        if cid in all_ids:
            intents.append(cid)
    contexts = []
    for d in item["expected_domains"]:
        cid = f"CHUNK-DOM-{d}"
        if cid in all_ids:
            contexts.append(cid)

    def dedupe(seq):
        seen, out = set(), []
        for x in seq:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    required = dedupe(tf + intents)
    full = dedupe(required + contexts)
    return required, full


def metrics_for(items, retrieve_fn):
    hits = 0
    recalls = []
    precisions = []
    rejected_correct = 0
    unans_total = 0
    ans_total = 0
    latencies = []
    for item in items:
        t0 = time.perf_counter()
        retrieved_ids, is_rejected = retrieve_fn(item)
        latencies.append((time.perf_counter() - t0) * 1000)
        required, full = build_gold(item, all_ids_cache)
        is_unans = (not item.get("answerable", True))
        if is_unans:
            unans_total += 1
            if is_rejected:
                rejected_correct += 1
            continue
        ans_total += 1
        req_set = set(required)
        got_set = set(retrieved_ids[:5])
        inter = len(req_set & got_set)
        recall = inter / len(req_set) if req_set else 0.0
        recalls.append(recall)
        precisions.append(inter / 5.0)
        if inter > 0:
            hits += 1
    return {
        "answerable": ans_total,
        "unanswerable": unans_total,
        "recall_at_5": round(sum(recalls) / len(recalls), 4) if recalls else 0.0,
        "precision_at_5": round(sum(precisions) / len(precisions), 4) if precisions else 0.0,
        "hit_rate_at_5": round(hits / ans_total, 4) if ans_total else 0.0,
        "unanswerable_rejection_accuracy": round(rejected_correct / unans_total, 4) if unans_total else 0.0,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 2),
    }


all_ids_cache = set()

def main():
    bench = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    items = [q for q in bench["questions"] if q["split"] == "test"]

    # init retriever
    retriever = HybridRetriever()
    retriever.initialize()
    all_ids_cache.update(c.id for c in retriever.chunks)

    router = QueryRouter(retriever=retriever)
    router.initialize()

    def baseline_fn(item):
        res = retriever.retrieve(item["question"], top_k=5)
        ids = [sc.chunk.id for sc in res.chunks]
        return ids, res.is_rejected

    def qi_fn(item):
        ctx = router.process_query(item["question"], frontend_session="2026-27", execute_retrieval=True, top_k=5)
        return ctx.retrieved_chunk_ids, ctx.is_refusal

    print("Running baseline...")
    base = metrics_for(items, baseline_fn)
    print("Baseline:", base)
    print("Running with QI...")
    qi = metrics_for(items, qi_fn)
    print("With QI:", qi)

    out = {"baseline": base, "with_query_understanding": qi}
    (Path(__file__).resolve().parent / "combined_evaluation.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8"
    )
    print("Wrote combined_evaluation.json")


if __name__ == "__main__":
    main()
