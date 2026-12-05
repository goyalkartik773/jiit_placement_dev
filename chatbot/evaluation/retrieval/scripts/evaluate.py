"""Runs the retrieval benchmark against the knowledge base and scores it.

Outputs (written to the evaluation root):

    retrieval_results.json   per-question, per-retriever ranked chunks + gold sets
    metrics.json             all measured metrics

Method (fixed before running, documented in evaluation_report.md):

  gold_required  = table chunks + function chunks + rule chunks + relationship
                   chunks + intent chunks annotated for the question. Intent
                   chunks are answer-bearing (they name the tables, columns,
                   functions, filters, rules, grain and ambiguity), so they count
                   toward recall. A strict variant excluding them is reported as a
                   sensitivity check.
  gold_useful    = domain chunks (topical context, not required)
  gold_full      = gold_required U gold_useful

  Recall@5       = |top5 n gold_required| / |gold_required|
  Precision@5    = |top5 n gold_full| / 5
  MRR            = 1 / rank of the first gold_required chunk in top-5 (0 if none)
  Hit Rate@5     = 1 if top5 contains >=1 gold_required chunk, else 0

  Unanswerable rejection accuracy = correct reject / all unanswerable test items,
  using a pre-declared policy (refusal-marker in top-3 OR top-1 score < floor).
  The score floor is the ONLY tuned parameter and is calibrated on the dev split
  only; test results are produced after the floor is frozen.

No SQL is executed. The knowledge base is opened read-only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb_index import KBIndex  # noqa: E402
from retriever import EvalRetriever, is_refusal_chunk, should_reject  # noqa: E402

EVAL_ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = EVAL_ROOT / "benchmark_questions.json"
OUT_RESULTS = EVAL_ROOT / "retrieval_results.json"
OUT_METRICS = EVAL_ROOT / "metrics.json"

K = 5
EXTRA_K = 20  # diagnostics only


# --------------------------------------------------------------------------
# Gold sets
# --------------------------------------------------------------------------

def gold_sets(index: KBIndex, item: dict) -> dict:
    tables_fns_rules: List[str] = []
    missing: List[str] = []

    for t in item["expected_tables"]:
        cid = index.table_chunk(t)
        (tables_fns_rules if cid else missing).append(cid or f"MISSING:table:{t}")
    for f in item["expected_functions"]:
        for cid in index.function_chunks(f):
            tables_fns_rules.append(cid)
    for r in item["expected_rules"]:
        tables_fns_rules.append(f"CHUNK-{r}")
    for rel in item["expected_relationships"]:
        tables_fns_rules.append(f"CHUNK-{rel}")

    intents: List[str] = []
    for i in item["expected_intents"]:
        cid = f"CHUNK-{i}"
        (intents if cid in index.by_id else missing).append(
            cid if cid in index.by_id else f"MISSING:intent:{i}"
        )

    contexts: List[str] = []
    for d in item["expected_domains"]:
        if d == "cross_cutting":
            # no domain object exists for this value (KB inconsistency KI-01)
            continue
        cid = f"CHUNK-DOM-{d}"
        (contexts if cid in index.by_id else missing).append(
            cid if cid in index.by_id else f"MISSING:domain:{d}"
        )

    # de-duplicate, preserve order
    def dedupe(seq: List[str]) -> List[str]:
        seen, out = set(), []
        for x in seq:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    tables_fns_rules = dedupe(tables_fns_rules)
    intents = dedupe(intents)
    contexts = dedupe(contexts)
    required = dedupe(tables_fns_rules + intents)
    return {
        # headline gold: everything answer-bearing
        "required": required,
        # sensitivity gold: excludes intent chunks (stricter, object-only view)
        "required_strict": tables_fns_rules,
        # relevant context that is not required
        "useful": contexts,
        "full": dedupe(required + contexts),
        "missing": missing,
    }


def score_ranking(retrieved: List[dict], gold: dict) -> dict:
    required = gold["required"]
    strict = gold["required_strict"]
    full = gold["full"]
    ids = [r["chunk_id"] for r in retrieved]
    hit_req = [c for c in ids if c in required]
    hit_full = [c for c in ids if c in full]
    first_rank = next(
        (r["rank"] for r in retrieved if r["chunk_id"] in required), None
    )
    n_req = len(required)
    # top-5 can hold at most 5 chunks; when |required| > 5 a recall of 1.0 is
    # arithmetically impossible, so the ceiling is reported alongside.
    max_r5 = (min(K, n_req) / n_req) if n_req else None
    r5 = (len(hit_req) / n_req) if n_req else None
    r5_strict = (len([c for c in ids if c in strict]) / len(strict)) if strict else None
    intent_ids = {c for c in required if c.startswith("CHUNK-INT-")}
    return {
        "retrieved": ids,
        "required_hits": hit_req,
        "full_hits": hit_full,
        "required_found": len(hit_req),
        "required_total": n_req,
        "recall_at_k": round(r5, 6) if r5 is not None else None,
        "recall_at_k_strict": round(r5_strict, 6) if r5_strict is not None else None,
        "max_achievable_recall_at_k": round(max_r5, 6) if max_r5 is not None else None,
        "normalized_recall_at_k": round(r5 / max_r5, 6)
        if (r5 is not None and max_r5) else None,
        "precision_at_k": round(len(hit_full) / K, 6),
        "precision_at_k_required": round(len(hit_req) / K, 6),
        "first_required_rank": first_rank,
        "reciprocal_rank": round(1.0 / first_rank, 6) if first_rank else 0.0,
        "hit_at_k": 1 if hit_req else 0,
        "intent_hit_at_1": 1 if (ids and ids[0] in intent_ids) else 0,
        "intent_hit_at_5": 1 if (set(ids) & intent_ids) else 0,
    }


def recall_at(retrieved: List[dict], required: List[str], k: int) -> float | None:
    if not required:
        return None
    ids = {r["chunk_id"] for r in retrieved[:k]}
    return round(len(ids & set(required)) / len(required), 6)


# --------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------

def mean(vals: List[float]) -> float:
    return round(sum(vals) / len(vals), 6) if vals else 0.0


def aggregate(rows: List[dict], key: str) -> dict:
    vals = [r[key] for r in rows if r.get(key) is not None]
    return {"n": len(vals), "mean": mean(vals)}


def confusion(rows: List[dict]) -> dict:
    """rows: {answerable: bool, predicted_reject: bool}"""
    tp = sum(1 for r in rows if (not r["answerable"]) and r["predicted_reject"])
    fn = sum(1 for r in rows if (not r["answerable"]) and not r["predicted_reject"])
    fp = sum(1 for r in rows if r["answerable"] and r["predicted_reject"])
    tn = sum(1 for r in rows if r["answerable"] and not r["predicted_reject"])
    total = tp + fn + fp + tn
    sens = tp / (tp + fn) if (tp + fn) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    f1 = (2 * prec * sens / (prec + sens)) if (prec + sens) else 0.0
    return {
        "total": total,
        "tp_rejected_unanswerable": tp,
        "fn_answered_unanswerable": fn,
        "fp_rejected_answerable": fp,
        "tn_answered_answerable": tn,
        "unanswerable_rejection_accuracy": round(tp / (tp + fn), 6) if (tp + fn) else None,
        "answerable_acceptance_accuracy": round(tn / (tn + fp), 6) if (tn + fp) else None,
        "rejection_precision": round(prec, 6),
        "rejection_recall": round(sens, 6),
        "rejection_f1": round(f1, 6),
        "sensitivity": round(sens, 6),
        "specificity": round(spec, 6),
        "balanced_accuracy": round((sens + spec) / 2, 6),
        "overall_accuracy": round((tp + tn) / total, 6) if total else None,
    }


# --------------------------------------------------------------------------
# Score-floor calibration on the dev split only
# --------------------------------------------------------------------------

def calibrate_floor(dev_items: List[dict], index: KBIndex, retriever: EvalRetriever) -> dict:
    scored = []
    for item in dev_items:
        res = retriever.retrieve(item["question"], k=K)
        scored.append(
            {
                "answerable": item["answerable"],
                "top": res[0]["score"] if res else 0.0,
                "marker": any(is_refusal_chunk(index, r["chunk_id"]) for r in res[:3]),
            }
        )
    candidates = sorted({s["top"] for s in scored} | {0.0})
    # evaluate midpoints between observed scores
    mids = [0.0]
    for a, b in zip(candidates, candidates[1:]):
        mids.append(round((a + b) / 2, 6))
    mids.append(round(candidates[-1] + 1.0, 6))

    best = {"floor": 0.0, "balanced_accuracy": -1.0}
    trials = []
    for tau in mids:
        rows = []
        for s in scored:
            if s["marker"]:
                pred = True
            else:
                pred = s["top"] < tau
            rows.append({"answerable": s["answerable"], "predicted_reject": pred})
        cm = confusion(rows)
        trials.append({"floor": tau, **{k: cm[k] for k in
                                        ("balanced_accuracy", "overall_accuracy",
                                         "fp_rejected_answerable",
                                         "tp_rejected_unanswerable")}})
        # prefer higher balanced accuracy; tie-break on higher overall accuracy,
        # then on the higher floor (more conservative: fewer silent wrong answers)
        key = (cm["balanced_accuracy"], cm["overall_accuracy"], tau)
        best_key = (best["balanced_accuracy"], best.get("overall_accuracy", -1.0),
                    best["floor"])
        if key > best_key:
            best = {"floor": tau, "balanced_accuracy": cm["balanced_accuracy"],
                    "overall_accuracy": cm["overall_accuracy"]}

    return {
        "dev_size": len(dev_items),
        "dev_answerable": sum(1 for i in dev_items if i["answerable"]),
        "dev_unanswerable": sum(1 for i in dev_items if not i["answerable"]),
        "chosen_floor": best["floor"],
        "dev_balanced_accuracy": best["balanced_accuracy"],
        "dev_overall_accuracy": best.get("overall_accuracy"),
        "calibration_note": (
            "Only the numeric score floor is calibrated, and only on the 15 dev "
            "questions. The refusal-marker list in scripts/retriever.py is fixed "
            "a priori and never touched by this step."
        ),
        "trials": trials,
    }


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main() -> int:
    bench = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    index = KBIndex()
    questions = bench["questions"]

    dev = [i for i in questions if i["split"] == "dev"]
    test = [i for i in questions if i["split"] == "test"]

    modes = ("bm25", "hybrid")
    retrievers = {m: EvalRetriever(index, mode=m) for m in modes}

    calibration = calibrate_floor(dev, index, retrievers["hybrid"])
    floor = calibration["chosen_floor"]

    # --- run ---------------------------------------------------------------
    results_rows: List[dict] = []
    for item in questions:
        gold = gold_sets(index, item)
        row = {
            "id": item["id"],
            "question": item["question"],
            "category": item["category"],
            "split": item["split"],
            "answerable": item["answerable"],
            "requires_clarification": item["requires_clarification"],
            "expected_answer_shape": item["expected_answer_shape"],
            "source_refs": item["source_refs"],
            "gold": gold,
            "retrieval": {},
        }
        for mode in modes:
            res = retrievers[mode].retrieve(item["question"], k=EXTRA_K)
            row["retrieval"][mode] = {
                "top5": res[:K],
                "metrics_at_5": score_ranking(res[:K], gold),
                "recall_at_10": recall_at(res, gold["required"], 10),
                "recall_at_20": recall_at(res, gold["required"], 20),
            }
        dec = should_reject(index, row["retrieval"]["hybrid"]["top5"], score_floor=floor)
        row["rejection"] = dec
        results_rows.append(row)

    # --- metrics -----------------------------------------------------------
    def subset(pred) -> List[dict]:
        return [r for r in results_rows if pred(r)]

    metrics: Dict[str, dict] = {
        "schema_version": "1.0",
        "retriever": {
            "unit": "knowledge base retrieval chunks",
            "chunk_source": "chatbot/database-knowledge-base/retrieval_chunks.jsonl",
            "modes": {
                "bm25": "weighted BM25 over chunk fields + prose (baseline, no expansion)",
                "hybrid": "bm25 + synonyms.json expansion + related_objects name boost",
            },
            "k": K,
            "deterministic": True,
            "sql_executed": 0,
        },
        "gold_definition": {
            "required": "table + function + rule + relationship chunks + intent "
                        "chunks. An intent chunk is answer-bearing: it names the "
                        "tables, columns, functions, filters, rules, result grain "
                        "and ambiguity for the question family.",
            "useful": "domain chunks (topical context, not required)",
            "full": "required U useful",
            "sensitivity_variant": "recall_at_5_strict_object_gold re-computes "
                                   "Recall@5 with intent chunks removed from the "
                                   "gold, to show the conclusion does not depend "
                                   "on that classification choice.",
            "recall_at_5": "|top5 n required| / |required|",
            "precision_at_5": "|top5 n full| / 5",
            "precision_at_5_required_only": "|top5 n required| / 5",
            "mrr": "1 / rank of first required chunk within top-5 (0 if absent)",
            "hit_rate_at_5": "1 if top5 contains >=1 required chunk",
            "max_achievable_recall_at_5": "min(5, |required|) / |required| - top-5 "
                                          "capacity ceiling per question",
            "normalized_recall_at_5": "recall_at_5 / max_achievable_recall_at_5",
            "intent_hit_at_1/5": "1 if the correct intent chunk appears at rank 1 / "
                                 "anywhere in top-5",
        },
        "benchmark": bench["counts"],
        "calibration": calibration,
        "test_metrics": {},
        "dev_metrics": {},
        "unanswerable_rejection": {},
        "coverage_diagnostics": {},
    }

    for split_name, _rows in (("test", test), ("dev", dev)):
        block = {}
        ans = subset(lambda r, s=split_name: r["split"] == s and r["answerable"])
        for mode in modes:
            per = [r["retrieval"][mode]["metrics_at_5"] for r in ans]
            block[mode] = {
                "questions_answerable": len(ans),
                "mean_required_gold_size": mean(
                    [float(p["required_total"]) for p in per]
                ),
                "recall_at_5": aggregate(per, "recall_at_k"),
                "recall_at_5_strict_object_gold": aggregate(
                    per, "recall_at_k_strict"
                ),
                "max_achievable_recall_at_5": aggregate(
                    per, "max_achievable_recall_at_k"
                ),
                "normalized_recall_at_5": aggregate(per, "normalized_recall_at_k"),
                "precision_at_5": aggregate(per, "precision_at_k"),
                "precision_at_5_required_only": aggregate(
                    per, "precision_at_k_required"
                ),
                "mean_reciprocal_rank": aggregate(per, "reciprocal_rank"),
                "hit_rate_at_5": mean([float(p["hit_at_k"]) for p in per]),
                "intent_hit_at_1": mean([float(p["intent_hit_at_1"]) for p in per]),
                "intent_hit_at_5": mean([float(p["intent_hit_at_5"]) for p in per]),
                "recall_at_10": mean(
                    [r["retrieval"][mode]["recall_at_10"] or 0.0 for r in ans]
                ),
                "recall_at_20": mean(
                    [r["retrieval"][mode]["recall_at_20"] or 0.0 for r in ans]
                ),
                "exact_gold_coverage_at_5": mean(
                    [1.0 if p["required_found"] == p["required_total"] else 0.0
                     for p in per]
                ),
            }
        metrics[f"{split_name}_metrics"] = block

    # rejection on test split (floor frozen from dev)
    rej_rows = []
    for r in subset(lambda x: x["split"] == "test"):
        rej_rows.append(
            {
                "id": r["id"],
                "category": r["category"],
                "answerable": r["answerable"],
                "predicted_reject": r["rejection"]["reject"],
                "signal": r["rejection"]["signal"],
                "top_score": r["rejection"]["top_score"],
                "marker_evidence": r["rejection"]["evidence"],
                "correct": r["rejection"]["reject"] == (not r["answerable"]),
            }
        )
    metrics["unanswerable_rejection"] = {
        "split": "test",
        "floor_used": floor,
        "primary_policy": (
            "reject if a refusal-marker chunk appears in top-3 OR top-1 score < floor"
        ),
        "overall": confusion(rej_rows),
        "by_signal": {
            s: {
                "n": sum(1 for r in rej_rows if r["signal"] == s),
                "unanswerable": sum(
                    1 for r in rej_rows if r["signal"] == s and not r["answerable"]
                ),
                "answerable_wrongly_rejected": sum(
                    1 for r in rej_rows
                    if r["signal"] == s and r["answerable"]
                ),
            }
            for s in ("refusal_marker", "score_floor", "none")
        },
        "by_category": {},
        "by_id": rej_rows,
    }

    # --- policy sensitivity sweep (all variants declared here, primary above) --
    test_rows = subset(lambda x: x["split"] == "test")
    policy_specs = [
        ("P1 primary: markers(top-3) OR floor(dev)", True, 3, True),
        ("P2 markers only, top-3", True, 3, False),
        ("P3 markers only, top-1", True, 1, False),
        ("P4 markers(top-1) OR floor(dev)", True, 1, True),
        ("P5 floor(dev) only", False, 3, True),
        ("P6 markers(top-3) OR floor=0 (never reject on score)", True, 3, "zero"),
    ]
    sweep = {}
    for name, use_markers, depth, use_floor in policy_specs:
        rows = []
        for r in test_rows:
            fl = None if use_floor is False else (0.0 if use_floor == "zero" else floor)
            dec = should_reject(
                index,
                r["retrieval"]["hybrid"]["top5"],
                score_floor=fl,
                marker_depth=depth,
                use_markers=use_markers,
                use_floor=bool(use_floor),
            )
            rows.append(
                {
                    "answerable": r["answerable"],
                    "predicted_reject": dec["reject"],
                }
            )
        sweep[name] = confusion(rows)
    metrics["unanswerable_rejection"]["policy_sensitivity"] = sweep

    # which markers cause the false positives (actionable evidence)
    fp_markers: Dict[str, dict] = {}
    for r in rej_rows:
        if r["answerable"] and r["signal"] == "refusal_marker":
            for ev in r["marker_evidence"]:
                key = ev["marker"]
                d = fp_markers.setdefault(
                    key, {"marker": key, "false_positives": 0, "questions": [],
                          "chunks": set()}
                )
                d["false_positives"] += 1
                d["questions"].append(r["id"])
                d["chunks"].add(ev["chunk_id"])
    metrics["unanswerable_rejection"]["false_positive_markers"] = [
        {
            "marker": v["marker"],
            "false_positives": v["false_positives"],
            "questions": v["questions"],
            "chunks": sorted(v["chunks"]),
        }
        for v in sorted(fp_markers.values(), key=lambda x: -x["false_positives"])
    ]
    for cat in sorted({r["category"] for r in rej_rows}):
        sub = [r for r in rej_rows if r["category"] == cat]
        metrics["unanswerable_rejection"]["by_category"][cat] = confusion(sub)

    # refusal retrieval quality: were the documented refusal chunks even found?
    unans = subset(lambda r: r["split"] == "test" and not r["answerable"])
    metrics["unanswerable_rejection"]["refusal_chunk_recall_at_5"] = {
        mode: {
            "mean": mean(
                [r["retrieval"][mode]["metrics_at_5"]["recall_at_k"] or 0.0
                 for r in unans]
            ),
            "hit_rate_at_5": mean(
                [float(r["retrieval"][mode]["metrics_at_5"]["hit_at_k"])
                 for r in unans]
            ),
            "n": len(unans),
        }
        for mode in modes
    }

    # coverage diagnostics
    missing_gold = [
        {"id": r["id"], "missing": r["gold"]["missing"]}
        for r in results_rows
        if r["gold"]["missing"]
    ]
    zero_required = [r["id"] for r in results_rows if not r["gold"]["required"]]
    metrics["coverage_diagnostics"] = {
        "questions_with_missing_gold_chunks": missing_gold,
        "questions_with_no_required_gold": zero_required,
        "note": (
            "A non-empty `missing` list means the benchmark asked for an object the "
            "knowledge base has no retrieval chunk for - a knowledge base gap, not a "
            "retriever failure."
        ),
    }

    # per-category retrieval quality (test, answerable) - drives failure analysis
    by_cat: Dict[str, dict] = {}
    test_enriched = [r for r in results_rows
                     if r["split"] == "test" and r["answerable"]]
    cats = sorted({r["category"] for r in test_enriched})
    for cat in cats:
        rows = [r for r in test_enriched if r["category"] == cat]
        entry = {"n": len(rows)}
        for mode in modes:
            per = [r["retrieval"][mode]["metrics_at_5"] for r in rows]
            entry[mode] = {
                "recall_at_5": mean([p["recall_at_k"] or 0.0 for p in per]),
                "precision_at_5": mean([p["precision_at_k"] for p in per]),
                "mrr": mean([p["reciprocal_rank"] for p in per]),
                "hit_rate_at_5": mean([float(p["hit_at_k"]) for p in per]),
                "zero_required_chunks_in_top5": sum(
                    1 for p in per if p["hit_at_k"] == 0),
            }
        by_cat[cat] = entry
    metrics["test_metrics_by_category"] = by_cat

    # worst-performing questions (hybrid) - raw data for failure_analysis.md
    worst = []
    for r in test_enriched:
        m = r["retrieval"]["hybrid"]["metrics_at_5"]
        if m["hit_at_k"] == 0 or (m["recall_at_k"] or 0) == 0:
            worst.append(
                {
                    "id": r["id"],
                    "question": r["question"],
                    "category": r["category"],
                    "gold_required": m["required_total"],
                    "required_found": m["required_found"],
                    "top5": m["retrieved"],
                }
            )
    worst.sort(key=lambda w: (w["required_found"], w["id"]))
    metrics["worst_questions_hybrid"] = worst

    # near-misses: a required chunk ranked 6..20 (would have been found with a
    # larger window) - quantifies ranking vs. recall failures
    near_miss = []
    for r in test_enriched:
        m = r["retrieval"]["hybrid"]["metrics_at_5"]
        if m["hit_at_k"] == 0:
            near_miss.append({"id": r["id"], "question": r["question"],
                              "recall_at_10": r["retrieval"]["hybrid"]["recall_at_10"],
                              "recall_at_20": r["retrieval"]["hybrid"]["recall_at_20"]})
    metrics["recovered_by_larger_window_hybrid"] = {
        "questions_with_zero_required_in_top5": len(near_miss),
        "of_those_recovered_at_10": sum(1 for x in near_miss
                                        if (x["recall_at_10"] or 0) > 0),
        "of_those_recovered_at_20": sum(1 for x in near_miss
                                        if (x["recall_at_20"] or 0) > 0),
        "questions": near_miss,
    }

    OUT_RESULTS.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "generated_by": "scripts/evaluate.py",
                "chunk_source": "chatbot/database-knowledge-base/retrieval_chunks.jsonl",
                "score_floor": floor,
                "rows": results_rows,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    OUT_METRICS.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # --- console summary ---------------------------------------------------
    t = metrics["test_metrics"]
    print(f"questions: total={len(questions)} dev={len(dev)} test={len(test)}")
    print(f"calibrated score floor (dev only): {floor}")
    for mode in modes:
        m = t[mode]
        print(f"\n[{mode}] test, answerable n={m['questions_answerable']}")
        print(f"   Recall@5                 {m['recall_at_5']['mean']}")
        print(f"   Recall@5 (strict gold)   {m['recall_at_5_strict_object_gold']['mean']}")
        print(f"   max achievable Recall@5  {m['max_achievable_recall_at_5']['mean']}")
        print(f"   normalized Recall@5      {m['normalized_recall_at_5']['mean']}")
        print(f"   Precision@5              {m['precision_at_5']['mean']}")
        print(f"   Precision@5 (required)   {m['precision_at_5_required_only']['mean']}")
        print(f"   MRR@5                    {m['mean_reciprocal_rank']['mean']}")
        print(f"   Hit Rate@5               {m['hit_rate_at_5']}")
        print(f"   intent hit@1 / @5        {m['intent_hit_at_1']} / {m['intent_hit_at_5']}")
        print(f"   Recall@10                {m['recall_at_10']}")
        print(f"   Recall@20                {m['recall_at_20']}")
        print(f"   mean |required gold|     {m['mean_required_gold_size']}")
    cm = metrics["unanswerable_rejection"]["overall"]
    print("\n[rejection] test")
    for k, v in cm.items():
        print(f"   {k:36s} {v}")
    if missing_gold:
        print(f"\nquestions with missing gold chunks: {len(missing_gold)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
