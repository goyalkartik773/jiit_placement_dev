"""Evaluation harness for the Query Understanding and Intent Routing module.

Usage:
    python evaluate_query_understanding.py --split dev
    python evaluate_query_understanding.py --split test
    python evaluate_query_understanding.py --split all

Reads the existing retrieval benchmark (never modifies it) plus the hand-labelled
gold files in this directory. Writes a JSON report and a Markdown summary.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
CHATBOT = REPO_ROOT / "chatbot"
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from jiit_chatbot.query_understanding.router import QueryRouter
from jiit_chatbot.query_understanding.models import IntentCategory

BENCHMARK = CHATBOT / "evaluation" / "retrieval" / "benchmark_questions.json"
ENTITY_GOLD = Path(__file__).resolve().parent / "entity_gold.json"
DECOMP_GOLD = Path(__file__).resolve().parent / "decomposition_gold.json"


def _expected_schema(expected_tables):
    schemas = {t.split(".")[0] for t in (expected_tables or [])}
    if schemas == {"hist"}:
        return "hist"
    if schemas == {"public"}:
        return "public"
    if "hist" in schemas and "public" in schemas:
        return "multi"
    return None


def _norm_value(v):
    if isinstance(v, dict):
        return json.dumps(v, sort_keys=True)
    return v


def _entity_key(e):
    return (e["type"], _norm_value(e["normalized_value"]))


def evaluate(split):
    bench = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    questions = [q for q in bench["questions"] if split == "all" or q["split"] == split]
    dev_extra = Path(__file__).resolve().parent / "dev_questions.json"
    if split in ("dev", "all") and dev_extra.exists():
        extra = json.loads(dev_extra.read_text(encoding="utf-8"))
        extra_qs = extra.get("questions", extra if isinstance(extra, list) else [])
        if split == "dev":
            questions = [q for q in bench["questions"] if q["split"] == "dev"] + extra_qs
        else:
            questions = questions + extra_qs

    entity_gold = {}
    if ENTITY_GOLD.exists():
        for row in json.loads(ENTITY_GOLD.read_text(encoding="utf-8")):
            entity_gold[row["id"]] = row["entities"]

    router = QueryRouter()
    router.initialize()

    intent_correct = 0
    session_correct = 0
    session_total = 0
    amb_correct = 0
    invalid = 0
    latencies = []
    plan_coverages = []
    plan_coverage_total = 0

    # entity metrics (micro)
    tp = fp = fn = 0

    details = []
    for q in questions:
        ctx = router.process_query(q["question"], frontend_session="2026-27", execute_retrieval=False, top_k=5)
        latencies.append(ctx.processing_time_ms)

        exp_intents = q.get("expected_intents", [])
        if exp_intents:
            intent_ok = ctx.intent_id in exp_intents
        else:
            intent_ok = ctx.primary_intent == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE
        intent_correct += int(intent_ok)

        amb_ok = ctx.is_ambiguous == bool(q.get("requires_clarification", False))
        amb_correct += int(amb_ok)

        exp_schema = _expected_schema(q.get("expected_tables", []))
        if exp_schema is not None:
            session_total += 1
            session_correct += int(ctx.session_context.target_schema == exp_schema)

        # retrieval plan coverage
        expected_tables = q.get("expected_tables", [])
        if expected_tables:
            plan_tables = set(ctx.retrieval_plan.expected_tables)
            covered = len(set(expected_tables) & plan_tables)
            plan_coverages.append(covered / len(expected_tables))
            plan_coverage_total += 1

        if ctx.validation_errors:
            invalid += 1

        # entity metrics
        if q["id"] in entity_gold:
            gold_set = {_entity_key(e) for e in entity_gold[q["id"]]}
            pred_set = {_entity_key(e.to_dict()) for e in ctx.entities}
            tp += len(gold_set & pred_set)
            fp += len(pred_set - gold_set)
            fn += len(gold_set - pred_set)

        details.append(
            {
                "id": q["id"],
                "question": q["question"],
                "split": q["split"],
                "predicted_intent": ctx.intent_id,
                "expected_intents": exp_intents,
                "intent_ok": intent_ok,
                "predicted_schema": ctx.session_context.target_schema,
                "expected_schema": exp_schema,
                "is_ambiguous": ctx.is_ambiguous,
                "requires_clarification": q.get("requires_clarification", False),
                "ambiguity_ok": amb_ok,
                "validation_errors": ctx.validation_errors,
                "processing_time_ms": round(ctx.processing_time_ms, 2),
            }
        )

    n = len(questions)
    entity_precision = tp / (tp + fp) if (tp + fp) else 1.0
    entity_recall = tp / (tp + fn) if (tp + fn) else 1.0
    entity_f1 = (
        2 * entity_precision * entity_recall / (entity_precision + entity_recall)
        if (entity_precision + entity_recall)
        else 0.0
    )

    # decomposition evaluation
    decomp_results = []
    if DECOMP_GOLD.exists():
        decomp_gold = json.loads(DECOMP_GOLD.read_text(encoding="utf-8"))
        for row in decomp_gold:
            ctx = router.process_query(row["question"], frontend_session="2026-27", execute_retrieval=False)
            subs = ctx.sub_queries
            count_ok = len(subs) == row["expected_subquery_count"]
            intents = [s.primary_intent.value for s in subs]
            intents_ok = intents == row["expected_intents"]
            decomp_results.append(
                {
                    "id": row["id"],
                    "question": row["question"],
                    "expected_count": row["expected_subquery_count"],
                    "predicted_count": len(subs),
                    "count_ok": count_ok,
                    "expected_intents": row["expected_intents"],
                    "predicted_intents": intents,
                    "intents_ok": intents_ok,
                }
            )

    decomp_count_acc = (
        sum(r["count_ok"] for r in decomp_results) / len(decomp_results) if decomp_results else 0.0
    )
    decomp_intent_acc = (
        sum(r["intents_ok"] for r in decomp_results) / len(decomp_results) if decomp_results else 0.0
    )

    latencies_sorted = sorted(latencies)
    def pct(p):
        if not latencies_sorted:
            return 0.0
        idx = max(0, min(len(latencies_sorted) - 1, int(round(p / 100.0 * (len(latencies_sorted) - 1)))))
        return latencies_sorted[idx]

    report = {
        "split": split,
        "n_questions": n,
        "intent_accuracy": round(intent_correct / n, 4) if n else 0.0,
        "session_accuracy": round(session_correct / session_total, 4) if session_total else 0.0,
        "session_total": session_total,
        "ambiguity_accuracy": round(amb_correct / n, 4) if n else 0.0,
        "entity_precision": round(entity_precision, 4),
        "entity_recall": round(entity_recall, 4),
        "entity_f1": round(entity_f1, 4),
        "entity_gold_questions": len(entity_gold),
        "retrieval_plan_coverage": round(sum(plan_coverages) / len(plan_coverages), 4) if plan_coverages else 0.0,
        "retrieval_plan_coverage_questions": plan_coverage_total,
        "invalid_output_rate": round(invalid / n, 4) if n else 0.0,
        "latency_ms": {
            "avg": round(statistics.fmean(latencies), 2) if latencies else 0.0,
            "p50": round(pct(50), 2),
            "p95": round(pct(95), 2),
            "max": round(max(latencies), 2) if latencies else 0.0,
        },
        "decomposition": {
            "n": len(decomp_results),
            "count_accuracy": round(decomp_count_acc, 4),
            "intent_accuracy": round(decomp_intent_acc, 4),
            "details": decomp_results,
        },
        "details": details,
    }
    return report


def write_markdown(report, out_path):
    lines = []
    lines.append(f"# Query Understanding Evaluation â€” {report['split']} split")
    lines.append("")
    lines.append(f"- Questions: {report['n_questions']}")
    lines.append(f"- Intent accuracy: {report['intent_accuracy']}")
    lines.append(f"- Session accuracy: {report['session_accuracy']} (n={report['session_total']})")
    lines.append(f"- Ambiguity accuracy: {report['ambiguity_accuracy']}")
    lines.append(f"- Entity P/R/F1: {report['entity_precision']} / {report['entity_recall']} / {report['entity_f1']} (gold n={report['entity_gold_questions']})")
    lines.append(f"- Retrieval-plan coverage: {report['retrieval_plan_coverage']} (n={report['retrieval_plan_coverage_questions']})")
    lines.append(f"- Invalid output rate: {report['invalid_output_rate']}")
    lines.append(f"- Latency ms avg/p50/p95: {report['latency_ms']['avg']} / {report['latency_ms']['p50']} / {report['latency_ms']['p95']}")
    lines.append(f"- Decomposition count/intent accuracy: {report['decomposition']['count_accuracy']} / {report['decomposition']['intent_accuracy']} (n={report['decomposition']['n']})")
    lines.append("")
    lines.append("## Notes")
    lines.append("- Retrieval verdict remains NOT READY; this evaluation measures query understanding only.")
    lines.append("- LLM assist disabled (deterministic mode).")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    report = evaluate(args.split)

    out_dir = Path(__file__).resolve().parent
    out_json = Path(args.out) if args.out else out_dir / f"eval_report_{args.split}.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    out_md = out_dir / f"eval_report_{args.split}.md"
    write_markdown(report, out_md)

    print(json.dumps({k: v for k, v in report.items() if k not in ("details", "decomposition") or k == "decomposition" and not isinstance(v, dict)}, indent=2, ensure_ascii=False))
    print(f"\nWrote {out_json} and {out_md}")


if __name__ == "__main__":
    main()
