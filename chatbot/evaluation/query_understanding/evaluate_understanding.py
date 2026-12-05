"""Comprehensive evaluation runner for Query Understanding and Intent Routing.

Evaluates all 123 benchmark questions from
``chatbot/evaluation/retrieval/benchmark_questions.json`` across:
1. Intent Classification Accuracy (exact canonical INT-xxx match & category match)
2. Session Resolution & Isolation Accuracy (public vs hist vs multi)
3. Ambiguity & Clarification Detection (Precision, Recall, F1 against requires_clarification)
4. Entity Extraction (Company, Branch, CGPA, Percentage, Package, Roll)
5. Query Decomposition (Compound query detection and clause coverage)
6. Retrieval Plan Schema Grounding (Table and Function recall/precision against expected)
7. Latency Benchmarks (Mean, Median p50, p95, Min, Max in milliseconds)

Outputs full results to ``chatbot/evaluation/query_understanding/query_understanding_evaluation.json``.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

if __package__ in (None, ""):  # allow `python evaluation/query_understanding/evaluate_understanding.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from jiit_chatbot.query_understanding.models import (
    IntentCategory,
    StructuredQueryContext,
)
from jiit_chatbot.query_understanding.router import QueryRouter


BENCHMARK_PATH = Path("chatbot/evaluation/retrieval/benchmark_questions.json")
OUTPUT_PATH = Path("chatbot/evaluation/query_understanding/query_understanding_evaluation.json")


def run_evaluation() -> Dict[str, Any]:
    if not BENCHMARK_PATH.exists():
        raise FileNotFoundError(f"Benchmark not found at {BENCHMARK_PATH}")

    with open(BENCHMARK_PATH, "r", encoding="utf-8") as f:
        benchmark = json.load(f)

    questions = benchmark.get("questions", [])
    router = QueryRouter(retriever=None)  # Pure query understanding evaluation

    total_questions = len(questions)
    latencies: List[float] = []

    # Intent tracking
    intent_exact_hits = 0
    intent_top3_hits = 0
    questions_with_expected_intents = 0
    answerable_count = 0
    answerable_intent_hits = 0
    unanswerable_count = 0
    unanswerable_refusal_hits = 0

    # Ambiguity tracking
    ambiguity_tp = 0
    ambiguity_fp = 0
    ambiguity_fn = 0
    ambiguity_tn = 0

    # Session tracking
    session_correct = 0
    historical_count = 0
    historical_correct = 0
    live_count = 0
    live_correct = 0
    comparison_count = 0
    comparison_correct = 0

    # Schema coverage tracking
    table_precisions: List[float] = []
    table_recalls: List[float] = []
    function_precisions: List[float] = []
    function_recalls: List[float] = []

    # Category breakdowns
    category_metrics: Dict[str, Dict[str, int]] = {}

    # Entity counts
    total_entities_extracted = 0
    entity_type_counts: Dict[str, int] = {}

    # Decomposed queries
    decomposed_count = 0

    per_question_results: List[Dict[str, Any]] = []

    print("\n============================================================")
    print(f"Evaluating Query Understanding on {total_questions} Questions...")
    print("============================================================\n")

    for item in questions:
        q_id = item["id"]
        q_text = item["question"]
        benchmark_cat = item.get("category", "unknown")
        is_answerable = item.get("answerable", True)
        requires_clarification = item.get("requires_clarification", False)
        expected_intents: List[str] = item.get("expected_intents", [])
        expected_tables: List[str] = item.get("expected_tables", [])
        expected_functions: List[str] = item.get("expected_functions", [])

        if benchmark_cat not in category_metrics:
            category_metrics[benchmark_cat] = {"total": 0, "intent_hits": 0, "table_hits": 0}
        category_metrics[benchmark_cat]["total"] += 1

        t0 = time.perf_counter()
        ctx: StructuredQueryContext = router.process_query(q_text, execute_retrieval=False)
        duration_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(duration_ms)

        # 1. Intent Evaluation
        predicted_intent_id = ctx.intent_id
        exact_hit = bool(predicted_intent_id and predicted_intent_id in expected_intents)
        if expected_intents:
            questions_with_expected_intents += 1
        if exact_hit:
            intent_exact_hits += 1
            category_metrics[benchmark_cat]["intent_hits"] += 1

        # Top-3 intent candidates
        cands = [c[0] for c in router.intent_classifier.classify_candidates(ctx.normalized_question, k=3)]
        top3_hit = bool(any(c in expected_intents for c in cands))
        if top3_hit:
            intent_top3_hits += 1

        if is_answerable:
            answerable_count += 1
            if exact_hit:
                answerable_intent_hits += 1
        else:
            unanswerable_count += 1
            # For unanswerable/security questions, check if handled safely:
            # either mapped to refusal intent (INT-033..INT-039), not supported, or exact match
            is_refusal = (
                predicted_intent_id in {"INT-033", "INT-034", "INT-035", "INT-036", "INT-037", "INT-038", "INT-039"}
                or ctx.primary_intent == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE
                or ctx.is_refusal
                or exact_hit
            )
            if is_refusal:
                unanswerable_refusal_hits += 1

        # 2. Ambiguity Evaluation
        pred_ambiguous = ctx.is_ambiguous or (ctx.ambiguity and ctx.ambiguity.is_ambiguous)
        if requires_clarification and pred_ambiguous:
            ambiguity_tp += 1
        elif requires_clarification and not pred_ambiguous:
            ambiguity_fn += 1
        elif not requires_clarification and pred_ambiguous:
            ambiguity_fp += 1
        else:
            ambiguity_tn += 1

        # 3. Session Resolution Evaluation
        # Ground truth session determined by benchmark expected tables and question
        has_hist_table = any(t.startswith("hist.") for t in expected_tables)
        has_public_table = any(t.startswith("public.") for t in expected_tables)

        if has_hist_table and has_public_table:
            comparison_count += 1
            is_sess_match = ctx.session_context.is_comparison or ctx.session_context.target_schema in ("multi", "unsupported")
            if is_sess_match:
                comparison_correct += 1
                session_correct += 1
        elif has_hist_table or "2025-26" in q_text:
            historical_count += 1
            is_sess_match = ctx.session_context.target_schema == "hist"
            if is_sess_match:
                historical_correct += 1
                session_correct += 1
        else:
            live_count += 1
            is_sess_match = ctx.session_context.target_schema in ("public", "unresolved") and not ctx.session_context.is_comparison
            if is_sess_match:
                live_correct += 1
                session_correct += 1

        # 4. Retrieval Plan Grounding Evaluation
        plan_tables = set(ctx.retrieval_plan.expected_tables) if ctx.retrieval_plan else set()
        exp_tables_set = set(expected_tables)
        if exp_tables_set:
            t_inter = plan_tables & exp_tables_set
            t_prec = len(t_inter) / len(plan_tables) if plan_tables else 0.0
            t_rec = len(t_inter) / len(exp_tables_set)
            table_precisions.append(t_prec)
            table_recalls.append(t_rec)
            if t_inter:
                category_metrics[benchmark_cat]["table_hits"] += 1
        else:
            table_recalls.append(1.0 if not plan_tables else 0.5)

        plan_functions = set(ctx.retrieval_plan.expected_functions) if ctx.retrieval_plan else set()
        exp_funcs_set = set(expected_functions)
        if exp_funcs_set:
            f_inter = plan_functions & exp_funcs_set
            f_prec = len(f_inter) / len(plan_functions) if plan_functions else 0.0
            f_rec = len(f_inter) / len(exp_funcs_set)
            function_precisions.append(f_prec)
            function_recalls.append(f_rec)

        # 5. Entities Tracking
        total_entities_extracted += len(ctx.entities)
        for ent in ctx.entities:
            t_str = ent.type.value if hasattr(ent.type, "value") else str(ent.type)
            entity_type_counts[t_str] = entity_type_counts.get(t_str, 0) + 1

        # 6. Decomposition Tracking
        if len(ctx.sub_queries) > 1:
            decomposed_count += 1

        per_question_results.append({
            "id": q_id,
            "question": q_text,
            "category": benchmark_cat,
            "latency_ms": round(duration_ms, 2),
            "predicted_intent_id": predicted_intent_id,
            "predicted_category": ctx.primary_intent.value if hasattr(ctx.primary_intent, "value") else str(ctx.primary_intent),
            "expected_intents": expected_intents,
            "intent_match": exact_hit,
            "session_schema": ctx.session_context.target_schema,
            "session_match": is_sess_match,
            "ambiguous_predicted": pred_ambiguous,
            "ambiguous_expected": requires_clarification,
            "entities_extracted": [e.to_dict() for e in ctx.entities],
            "decomposed_subqueries": len(ctx.sub_queries),
            "planned_tables": list(plan_tables),
            "expected_tables": expected_tables,
        })

    # Summary calculations
    latencies.sort()
    avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
    p50_latency = latencies[len(latencies) // 2] if latencies else 0.0
    p95_latency = latencies[int(len(latencies) * 0.95)] if latencies else 0.0
    min_latency = latencies[0] if latencies else 0.0
    max_latency = latencies[-1] if latencies else 0.0

    amb_precision = ambiguity_tp / (ambiguity_tp + ambiguity_fp) if (ambiguity_tp + ambiguity_fp) > 0 else 0.0
    amb_recall = ambiguity_tp / (ambiguity_tp + ambiguity_fn) if (ambiguity_tp + ambiguity_fn) > 0 else 0.0
    amb_f1 = (2 * amb_precision * amb_recall) / (amb_precision + amb_recall) if (amb_precision + amb_recall) > 0 else 0.0

    intent_acc_overall = intent_exact_hits / total_questions if total_questions else 0.0
    intent_acc_top3 = intent_top3_hits / questions_with_expected_intents if questions_with_expected_intents else 0.0
    intent_acc_answerable = answerable_intent_hits / answerable_count if answerable_count else 0.0
    refusal_acc_unanswerable = unanswerable_refusal_hits / unanswerable_count if unanswerable_count else 0.0

    session_acc_overall = session_correct / total_questions if total_questions else 0.0
    session_acc_hist = historical_correct / historical_count if historical_count else 0.0
    session_acc_live = live_correct / live_count if live_count else 0.0
    session_acc_comp = comparison_correct / comparison_count if comparison_count else 0.0

    mean_table_recall = sum(table_recalls) / len(table_recalls) if table_recalls else 0.0
    mean_table_precision = sum(table_precisions) / len(table_precisions) if table_precisions else 0.0
    mean_func_recall = sum(function_recalls) / len(function_recalls) if function_recalls else 0.0
    mean_func_precision = sum(function_precisions) / len(function_precisions) if function_precisions else 0.0

    summary = {
        "benchmark_total": total_questions,
        "answerable_count": answerable_count,
        "unanswerable_count": unanswerable_count,
        "metrics": {
            "intent_classification": {
                "top1_exact_accuracy": round(intent_acc_overall * 100, 2),
                "top3_accuracy": round(intent_acc_top3 * 100, 2),
                "answerable_accuracy": round(intent_acc_answerable * 100, 2),
                "unanswerable_safety_refusal_accuracy": round(refusal_acc_unanswerable * 100, 2),
                "exact_hits": intent_exact_hits,
                "top3_hits": intent_top3_hits,
                "total": total_questions,
            },
            "session_resolution": {
                "overall_accuracy": round(session_acc_overall * 100, 2),
                "historical_accuracy": round(session_acc_hist * 100, 2),
                "live_accuracy": round(session_acc_live * 100, 2),
                "comparison_accuracy": round(session_acc_comp * 100, 2),
                "historical_count": historical_count,
                "live_count": live_count,
                "comparison_count": comparison_count,
            },
            "ambiguity_detection": {
                "precision": round(amb_precision * 100, 2),
                "recall": round(amb_recall * 100, 2),
                "f1_score": round(amb_f1 * 100, 2),
                "true_positives": ambiguity_tp,
                "false_positives": ambiguity_fp,
                "false_negatives": ambiguity_fn,
                "true_negatives": ambiguity_tn,
            },
            "retrieval_plan_grounding": {
                "table_recall": round(mean_table_recall * 100, 2),
                "table_precision": round(mean_table_precision * 100, 2),
                "function_recall": round(mean_func_recall * 100, 2),
                "function_precision": round(mean_func_precision * 100, 2),
            },
            "entity_extraction": {
                "total_entities_extracted": total_entities_extracted,
                "counts_by_type": entity_type_counts,
            },
            "query_decomposition": {
                "compound_queries_decomposed": decomposed_count,
            },
            "latency_ms": {
                "mean": round(avg_latency, 2),
                "p50": round(p50_latency, 2),
                "p95": round(p95_latency, 2),
                "min": round(min_latency, 2),
                "max": round(max_latency, 2),
            },
        },
        "category_breakdown": {
            cat: {
                "total": data["total"],
                "intent_accuracy": round((data["intent_hits"] / data["total"]) * 100, 2) if data["total"] else 0.0,
                "table_coverage": round((data["table_hits"] / data["total"]) * 100, 2) if data["total"] else 0.0,
            }
            for cat, data in category_metrics.items()
        },
        "per_question_results": per_question_results,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n============================================================")
    print("           QUERY UNDERSTANDING EVALUATION RESULTS          ")
    print("============================================================")
    print(f"Total Benchmark Questions:        {total_questions}")
    print(f"Top-1 Intent Accuracy:            {summary['metrics']['intent_classification']['top1_exact_accuracy']}%")
    print(f"Top-3 Intent Accuracy:            {summary['metrics']['intent_classification']['top3_accuracy']}%")
    print(f"Answerable Intent Accuracy:       {summary['metrics']['intent_classification']['answerable_accuracy']}%")
    print(f"Unanswerable / Refusal Accuracy:  {summary['metrics']['intent_classification']['unanswerable_safety_refusal_accuracy']}%")
    print("------------------------------------------------------------")
    print(f"Session Isolation Accuracy:       {summary['metrics']['session_resolution']['overall_accuracy']}%")
    print(f"  - Historical (2025-26):         {summary['metrics']['session_resolution']['historical_accuracy']}%")
    print(f"  - Live (2026-27):               {summary['metrics']['session_resolution']['live_accuracy']}%")
    print(f"  - Cross-Session Comparison:     {summary['metrics']['session_resolution']['comparison_accuracy']}%")
    print("------------------------------------------------------------")
    print(f"Ambiguity Detection F1:           {summary['metrics']['ambiguity_detection']['f1_score']}%")
    print(f"  - Precision:                    {summary['metrics']['ambiguity_detection']['precision']}%")
    print(f"  - Recall:                       {summary['metrics']['ambiguity_detection']['recall']}%")
    print("------------------------------------------------------------")
    print("Retrieval Plan Grounding:")
    print(f"  - Table Recall:                 {summary['metrics']['retrieval_plan_grounding']['table_recall']}%")
    print(f"  - Table Precision:              {summary['metrics']['retrieval_plan_grounding']['table_precision']}%")
    print(f"  - Function Recall:              {summary['metrics']['retrieval_plan_grounding']['function_recall']}%")
    print("------------------------------------------------------------")
    print("Latency Benchmark:")
    print(f"  - Mean Latency:                 {summary['metrics']['latency_ms']['mean']} ms")
    print(f"  - Median (p50):                 {summary['metrics']['latency_ms']['p50']} ms")
    print(f"  - p95 Latency:                  {summary['metrics']['latency_ms']['p95']} ms")
    print("============================================================\n")

    return summary


if __name__ == "__main__":
    run_evaluation()
