"""Canonical reproducible evaluation for retrieval/combined pipeline.

Fixed: benchmark hash, split, gold builder, k/candidate_k, hints off/on, session config,
no cache reuse across runs (fresh HybridRetriever unless passed), no context-assembly scoring.
Reports recall@5/10/15/20, P@5, MRR@5, hit@5, join-path/rule/function/rel/table hit rates.

Added (validation stage, same denominators/definitions):
- candidate coverage at top 20/50/100 (separate deep pass, fixed candidate pool)
- function recall @5/10/15/20 (denominator: answerable questions with >=1 function gold)
- answerable false-refusal count, unsupported false-acceptance count
- per-category recall, per-chunk-type recall at every K
- latency avg/p50/p95 (headline pass only, unchanged)

Original canonical metric keys and values are unchanged by the additions.
"""
from __future__ import annotations

import argparse
import json
import hashlib
import sys
import time
import statistics
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CHATBOT = REPO / "chatbot"
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from jiit_chatbot.retrieval import HybridRetriever
from jiit_chatbot.query_understanding.router import QueryRouter


def benchmark_hash(questions):
    return hashlib.sha256(json.dumps(questions, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def build_gold(item, all_ids):
    tf = []
    for t in item.get("expected_tables", []):
        cid = f"CHUNK-TBL-{t.replace('.', '-')}"
        if cid in all_ids:
            tf.append(cid)
    for f in item.get("expected_functions", []):
        for cid in all_ids:
            if cid.startswith("CHUNK-FUN-") and f in cid:
                tf.append(cid)
    for r in item.get("expected_rules", []):
        cid = f"CHUNK-{r}"
        if cid in all_ids:
            tf.append(cid)
    for rel in item.get("expected_relationships", []):
        cid = f"CHUNK-{rel}"
        if cid in all_ids:
            tf.append(cid)
    intents = [f"CHUNK-{i}" for i in item.get("expected_intents", []) if f"CHUNK-{i}" in all_ids]
    seen = set()
    out = []
    for x in tf + intents:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def type_of(cid):
    if "-TBL-" in cid:
        return "table"
    if "-FUN-" in cid:
        return "function"
    if cid.startswith("CHUNK-R-") and not cid.startswith("CHUNK-REL-"):
        return "rule"
    if "-INT-" in cid:
        return "intent"
    if any(x in cid for x in ["JP-", "IR-", "FK-"]):
        return "relationship"
    return "other"


CHUNK_TYPES = ["table", "function", "rule", "relationship", "intent"]

_FUNCTION_NAME_TO_CHUNK = None


def function_name_to_chunk():
    """Map function name (fn_*) -> CHUNK-FUN-* id via the source catalog.

    The frozen headline gold builder matches `expected_functions` entries
    against chunk IDs literally, which never matches (names vs FUN-00x ids);
    its denominators are therefore left untouched. This mapping powers the
    separate, explicitly-denominated function Recall@K metric only.
    """
    global _FUNCTION_NAME_TO_CHUNK
    if _FUNCTION_NAME_TO_CHUNK is None:
        path = CHATBOT / "database-knowledge-base" / "functions" / "function_catalog.json"
        mapping = {}
        if path.exists():
            for entry in json.loads(path.read_text(encoding="utf-8")):
                name, fid = entry.get("name"), entry.get("id")
                if name and fid:
                    mapping[name] = f"CHUNK-{fid}"
        _FUNCTION_NAME_TO_CHUNK = mapping
    return _FUNCTION_NAME_TO_CHUNK


def function_gold(item, all_ids):
    """Function chunk gold for the dedicated function Recall@K metric."""
    mapping = function_name_to_chunk()
    out = []
    for f in item.get("expected_functions", []):
        cid = mapping.get(f)
        if cid and cid in all_ids and cid not in out:
            out.append(cid)
    return out


def eval_rows(items, all_ids, retrieve_fn, ks=(5, 10, 15, 20)):
    out = []
    for item in items:
        required = build_gold(item, all_ids)
        req_set = set(required)
        fun_req = function_gold(item, all_ids)
        ids, rejected, latency_ms = retrieve_fn(item)
        row = {"id": item["id"], "category": item.get("category"), "answerable": item.get("answerable", True),
               "required": required, "retrieved": ids, "rejected": rejected, "latency_ms": latency_ms}
        # Dedicated function gold (name->chunk mapping); explicit denominator
        # = answerable questions with >=1 mapped function chunk.
        row["function_required"] = fun_req
        if fun_req and item.get("answerable", True):
            fun_set = set(fun_req)
            for k in ks:
                row[f"function_recall@{k}"] = len(set(ids[:k]) & fun_set) / len(fun_set)
        for k in ks:
            got = set(ids[:k])
            inter = req_set & got
            row[f"recall@{k}"] = len(inter) / len(req_set) if req_set else None
            row[f"precision@{k}"] = len(inter) / k if k else 0.0
            row[f"hit@{k}"] = 1.0 if inter else 0.0
        # MRR@5
        rr = 0.0
        for i, cid in enumerate(ids[:5], 1):
            if cid in req_set:
                rr = 1.0 / i
                break
        row["mrr@5"] = rr
        # per-type recall at every K (function gold denominator handled in aggregate)
        for t in CHUNK_TYPES:
            t_req = [c for c in required if type_of(c) == t]
            if t_req:
                t_req_set = set(t_req)
                for k in ks:
                    row[f"{t}_recall@{k}"] = len(set(ids[:k]) & t_req_set) / len(t_req_set)
        out.append(row)
    return out


def attach_candidate_coverage(rows, deep_ids_by_id, ks=(20, 50, 100)):
    """Attach candidate-pool coverage from a separate deep (top-100) pass.

    Only answerable rows with required gold are covered; others get None.
    """
    for row in rows:
        if not row["answerable"] or not row["required"]:
            for k in ks:
                row[f"gold_in_top{k}"] = None
                row[f"zero_gold_at_{k}"] = None
            continue
        deep = deep_ids_by_id.get(row["id"], [])
        req_set = set(row["required"])
        for k in ks:
            found = len(req_set & set(deep[:k]))
            row[f"gold_in_top{k}"] = found
            row[f"zero_gold_at_{k}"] = 1 if found == 0 else 0
    return rows


def aggregate(rows, ks=(5, 10, 15, 20), coverage_ks=(20, 50, 100)):
    ans = [r for r in rows if r["answerable"] and r["required"]]
    unans = [r for r in rows if not r["answerable"]]
    m = {"n_answerable": len(ans), "n_unanswerable": len(unans)}
    for k in ks:
        vals = [r[f"recall@{k}"] for r in ans if r[f"recall@{k}"] is not None]
        m[f"recall@{k}"] = round(sum(vals)/len(vals), 4) if vals else None
        m[f"precision@{k}"] = round(sum(r[f"precision@{k}"] for r in ans)/len(ans), 4) if ans else None
        m[f"hit@{k}"] = round(sum(r[f"hit@{k}"] for r in ans)/len(ans), 4) if ans else None
    m["mrr@5"] = round(sum(r["mrr@5"] for r in ans)/len(ans), 4) if ans else None
    if unans:
        m["unanswerable_rejection"] = round(sum(1 for r in unans if r["rejected"]) / len(unans), 4)
    lats = [r["latency_ms"] for r in rows]
    m["latency_avg_ms"] = round(statistics.mean(lats), 2)
    m["latency_p50_ms"] = round(statistics.median(lats), 2)
    m["latency_p95_ms"] = round(sorted(lats)[int(0.95*len(lats))-1], 2)
    for t in CHUNK_TYPES:
        for k in ks:
            vals = [r[f"{t}_recall@{k}"] for r in ans if f"{t}_recall@{k}" in r]
            if vals:
                m[f"{t}_recall@{k}"] = round(sum(vals)/len(vals), 4)
                m[f"{t}_n@{k}"] = len(vals)
        # Backward-compatible denominator key (historical reports used "<type>_n").
        if f"{t}_n@20" in m:
            m[f"{t}_n"] = m[f"{t}_n@20"]

    # --- Added metrics (do not alter keys above) ---
    # Answerable false refusals / unsupported false acceptances (counts).
    m["answerable_false_refusals"] = sum(1 for r in ans if r["rejected"])
    m["unsupported_false_acceptances"] = sum(1 for r in unans if not r["rejected"])

    # Per-category recall@5 / @20 over answerable rows.
    cats = {}
    for r in ans:
        cats.setdefault(r.get("category") or "unknown", []).append(r)
    m["per_category"] = {
        cat: {
            "n": len(rs),
            "recall@5": round(sum(x["recall@5"] for x in rs if x["recall@5"] is not None) / max(1, len([x for x in rs if x["recall@5"] is not None])), 4),
            "recall@20": round(sum(x["recall@20"] for x in rs if x["recall@20"] is not None) / max(1, len([x for x in rs if x["recall@20"] is not None])), 4),
        }
        for cat, rs in sorted(cats.items())
    }

    # Candidate coverage from the deep pass (denominator: answerable rows with gold).
    cov_rows = [r for r in ans
                if any(r.get(f"gold_in_top{k}") is not None for k in coverage_ks)]
    if cov_rows:
        cov = {"n_answerable": len(cov_rows)}
        for k in coverage_ks:
            if not any(f"gold_in_top{k}" in r for r in cov_rows):
                continue
            total_gold = sum(len(r["required"]) for r in cov_rows)
            found = sum(r.get(f"gold_in_top{k}") or 0 for r in cov_rows)
            zero = sum(r.get(f"zero_gold_at_{k}") or 0 for r in cov_rows)
            cov[f"chunks_found_at_{k}"] = found
            cov["chunks_total"] = total_gold
            cov[f"coverage_at_{k}"] = round(found / total_gold, 4) if total_gold else None
            cov[f"questions_zero_gold_at_{k}"] = zero
            cov[f"questions_zero_gold_pct_at_{k}"] = round(zero / len(cov_rows), 4)
        m["candidate_coverage"] = cov
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["baseline","qi"], default="baseline")
    ap.add_argument("--split", default="test")
    ap.add_argument("--out", default=None)
    ap.add_argument("--top-k", type=int, default=20)
    ap.add_argument("--no-coverage", action="store_true",
                    help="skip the deep top-100 candidate-coverage pass")
    args = ap.parse_args()

    bench = json.loads((CHATBOT/"evaluation"/"retrieval"/"benchmark_questions.json").read_text(encoding="utf-8"))
    items = [q for q in bench["questions"] if q["split"]==args.split]
    bh = benchmark_hash(bench["questions"])

    retriever = HybridRetriever()
    retriever.initialize()
    all_ids = set(retriever.chunks_by_id.keys())
    router = None
    if args.mode == "qi":
        router = QueryRouter(retriever=retriever)
        router.initialize()

    # Fixed candidate pool for the deep pass = headline default pool (top_k*8).
    deep_candidate_k = max(40, args.top_k * 8)

    def retrieve_fn(item):
        t0 = time.perf_counter()
        if args.mode == "baseline":
            res = retriever.retrieve(item["question"], top_k=args.top_k)
            ids = [sc.chunk.id for sc in res.chunks]
            rej = res.is_rejected
        else:
            ctx = router.process_query(item["question"], frontend_session="2026-27", execute_retrieval=True, top_k=args.top_k)
            ids = list(ctx.retrieved_chunk_ids)
            rej = ctx.is_refusal
        return ids, rej, (time.perf_counter()-t0)*1000

    def deep_retrieve_fn(item):
        if args.mode == "baseline":
            res = retriever.retrieve(item["question"], top_k=100, candidate_k=deep_candidate_k)
            return [sc.chunk.id for sc in res.chunks]
        ctx = router.process_query(
            item["question"], frontend_session="2026-27", execute_retrieval=True,
            top_k=100, candidate_k=deep_candidate_k,
        )
        return list(ctx.retrieved_chunk_ids)

    rows = eval_rows(items, all_ids, retrieve_fn)

    if not args.no_coverage:
        deep_ids = {}
        for item in items:
            if item.get("answerable", True):
                deep_ids[item["id"]] = deep_retrieve_fn(item)
        attach_candidate_coverage(rows, deep_ids)

    metrics = aggregate(rows)
    report = {
        "config": {
            "mode": args.mode, "split": args.split, "top_k": args.top_k,
            "candidate_k_headline": "default(max(top_k*8,40))",
            "candidate_k_deep": deep_candidate_k,
            "deep_pass": not args.no_coverage,
            "benchmark_hash": bh,
            "gold_builder": "combined_tables_funcs_rules_rels_intents_present_in_prod_chunks",
            "function_gold": ("dedicated metric: expected_functions names mapped to CHUNK-FUN-* "
                              "via function_catalog.json; headline gold/denominators unchanged"),
            "session": "2026-27 fixed", "cache": "fresh retriever",
        },
        "metrics": metrics,
        "per_question": [
            {kk: r.get(kk) for kk in (
                "id", "category", "answerable", "required", "retrieved", "rejected",
                "recall@5", "recall@10", "recall@15", "recall@20", "mrr@5",
                "function_required", "function_recall@5", "function_recall@10",
                "function_recall@15", "function_recall@20",
                "gold_in_top20", "gold_in_top50", "gold_in_top100",
            ) if kk in r}
            for r in rows
        ],
    }
    out = Path(args.out) if args.out else CHATBOT/"evaluation"/"query_understanding"/f"repro_{args.mode}_{args.split}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"out": str(out), **metrics}, indent=2))


if __name__ == "__main__":
    main()
