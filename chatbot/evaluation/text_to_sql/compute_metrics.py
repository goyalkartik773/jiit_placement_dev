"""Compute evaluation metrics, failure categories and reports from a run's JSONL.

No SQL is executed. Inputs are the machine-readable per-question records produced
by ``run_evaluation.py``; outputs are aggregate metrics + failure analysis in
JSON and Markdown form.

Usage:
    python compute_metrics.py --results results/baseline_results.jsonl --tag baseline
    python compute_metrics.py --results results/improved_results.jsonl --tag improved
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

EVAL_DIR = Path(__file__).resolve().parent


def load_records(path: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        records.append(json.loads(line))
    return records


def percentile(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    idx = (p / 100.0) * (len(ordered) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return float(ordered[lo])
    frac = idx - lo
    return float(ordered[lo] * (1 - frac) + ordered[hi] * frac)


def _safe_div(num: float, den: float) -> float:
    return (num / den) if den else 0.0


def classify(record: Dict[str, Any]) -> str:
    """Assign one failure category. 'ok' means no detected defect."""
    behavior = record.get("expected_behavior")
    status = record.get("actual_status")

    if behavior == "clarification_required":
        return "ok" if status == "clarification_required" else "ambiguous_mishandled"
    if behavior == "unsupported":
        return "ok" if status == "unsupported" else "refusal_mishandled"

    # answerable below
    notes = record.get("draft_notes") or []
    failure_markers = {
        "provider_unavailable",
        "provider_error",
        "empty_response",
        "invalid_json",
        "invalid_status",
        "missing_sql",
        "sql_too_long",
    }
    if any(any(marker in str(note) for marker in failure_markers) for note in notes):
        return "llm_provider_failure"
    if record.get("draft_sql") is None and status == "failed":
        return "llm_provider_failure"

    if record.get("resolved_session") != record.get("expected_session"):
        return "wrong_session"
    if status == "clarification_required":
        return "false_clarification"
    if status == "unsupported":
        return "false_refusal"

    intent_mismatch = (
        record.get("expected_intent") is not None
        and record.get("intent_id") != record.get("expected_intent")
    )

    draft_sql = record.get("draft_sql")
    expected_tables = set(record.get("expected_tables") or [])
    actual_tables = set(record.get("actual_tables") or [])
    expected_cols = list(record.get("expected_columns") or [])
    actual_cols = set(record.get("actual_columns") or [])
    draft_analysis = record.get("draft_analysis") or {}

    if draft_sql:
        if expected_tables and not expected_tables.issubset(actual_tables):
            return "missing_tables"
        if expected_tables and (actual_tables - expected_tables):
            return "unexpected_tables"

        # join topology + predicate checks
        expected_set = expected_tables if expected_tables else set(actual_tables)
        required_pairs: List[Tuple[str, str]] = []
        for edge in record.get("expected_join_edges") or []:
            if len(edge) == 2 and edge[0] in expected_set and edge[1] in expected_set:
                required_pairs.append((edge[0], edge[1]))
        # de-duplicate
        required_pairs = list(dict.fromkeys(required_pairs))

        graph: Dict[str, Set[str]] = {t: set() for t in (actual_tables | expected_tables)}
        for edge in draft_analysis.get("join_edges") or []:
            if len(edge) == 2 and edge[0] not in ("?",) and edge[1] not in ("?",):
                graph.setdefault(edge[0], set()).add(edge[1])
                graph.setdefault(edge[1], set()).add(edge[0])

        missing_join = False
        for a, b in required_pairs:
            if a not in graph or b not in graph:
                missing_join = True
                continue
            seen: Set[str] = set()
            stack = [a]
            reached = False
            while stack:
                node = stack.pop()
                if node == b:
                    reached = True
                    break
                if node in seen:
                    continue
                seen.add(node)
                for nxt in graph.get(node, ()):
                    if nxt not in seen:
                        stack.append(nxt)
            if not reached:
                missing_join = True

        join_errors = [
            e for e in (record.get("validation_errors") or [])
            if (e.split(":", 1)[0] if ":" in e else e) in {
                "undocumented_join",
                "join_predicate_missing_side",
                "implicit_join",
                "derived_table_join",
            }
        ]

        actual_edges = [
            (e[0], e[1]) for e in (draft_analysis.get("join_edges") or [])
            if len(e) == 2 and e[0] not in ("?",) and e[1] not in ("?",)
        ]
        closure_pairs: Set[Tuple[str, str]] = set()
        for a, b in required_pairs:
            closure_pairs.add((a, b))
            closure_pairs.add((b, a))
        # transitive closure among expected tables (single JP chain)
        for a in expected_set:
            for b in expected_set:
                if a != b:
                    closure_pairs.add((a, b))
        join_grounding_gap = (
            bool(join_errors)
            and bool(actual_edges)
            and all((e[0], e[1]) in closure_pairs for e in actual_edges)
            and not missing_join
        )

        if required_pairs and missing_join:
            return "incorrect_relationships"
        if join_errors:
            if join_grounding_gap:
                return "join_grounding_gap"
            return "incorrect_join_predicates"
        if actual_edges and not required_pairs:
            # an edge exists where none was expected and it is not documented
            acceptable = closure_pairs
            if any((e[0], e[1]) not in acceptable for e in actual_edges):
                return "incorrect_join_predicates"

        expected_agg = record.get("expected_aggregate")
        if expected_agg:
            aggs = draft_analysis.get("aggregates") or []
            count_distinct = bool(draft_analysis.get("count_distinct"))
            agg_ok = True
            if expected_agg == "count":
                agg_ok = "count" in aggs
            elif expected_agg == "count_distinct":
                agg_ok = "count" in aggs and count_distinct
            elif expected_agg == "avg":
                agg_ok = "avg" in aggs
            elif expected_agg == "max":
                agg_ok = "max" in aggs
            elif expected_agg == "min":
                agg_ok = "min" in aggs
            elif expected_agg == "sum":
                agg_ok = "sum" in aggs
            elif expected_agg == "median":
                agg_ok = "median" in aggs
            if not agg_ok:
                return "incorrect_aggregation"

        hints = [str(h).lower() for h in (record.get("expected_filter_hints") or [])]
        where_cols = [str(c).lower() for c in (draft_analysis.get("where_columns") or [])]
        if hints and any(h not in where_cols for h in hints):
            return "incorrect_filters"

        if expected_cols and not set(expected_cols).issubset(actual_cols):
            return "missing_columns"
        if expected_cols and (actual_cols - set(expected_cols)):
            return "unexpected_columns"

        expected_rules = record.get("expected_rules") or []
        grounded = set(record.get("grounded_rules") or [])
        if expected_rules and not all(r in grounded for r in expected_rules):
            return "missing_business_rules"

        if record.get("validation_called") and (record.get("validation_errors") or []):
            return "validator_false_rejection"

    if intent_mismatch:
        return "wrong_intent"
    return "ok"


def _latency_block(values: List[float]) -> Dict[str, float]:
    return {
        "avg": round(sum(values) / len(values), 2) if values else 0.0,
        "p50": round(percentile(values, 50), 2),
        "p95": round(percentile(values, 95), 2),
        "min": round(min(values), 2) if values else 0.0,
        "max": round(max(values), 2) if values else 0.0,
        "n": len(values),
    }


def compute(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    answerable = [r for r in records if r.get("expected_behavior") == "answerable"]
    clarification = [r for r in records if r.get("expected_behavior") == "clarification_required"]
    unsupported = [r for r in records if r.get("expected_behavior") == "unsupported"]

    # generation success (draft produced SQL) over answerable
    gen_success = [r for r in answerable if r.get("draft_status") == "generated"]
    gen_success_rate = _safe_div(len(gen_success), len(answerable))

    # validation pass rate
    validated = [r for r in records if r.get("validation_called")]
    validation_passed = [r for r in validated if not (r.get("validation_errors") or [])]
    validation_pass_rate = _safe_div(len(validation_passed), len(validated))

    # table accuracy over answerable with a draft SQL and expected tables
    table_candidates = [
        r for r in answerable
        if r.get("draft_sql") and (r.get("expected_tables") or [])
    ]
    table_exact = 0
    table_recall_num = 0
    table_recall_den = 0
    table_prec_num = 0
    table_prec_den = 0
    for r in table_candidates:
        exp_set = set(r.get("expected_tables") or [])
        act_set = set(r.get("actual_tables") or [])
        if act_set == exp_set:
            table_exact += 1
        inter = exp_set & act_set
        table_recall_num += len(inter)
        table_recall_den += len(exp_set)
        table_prec_num += len(inter)
        table_prec_den += len(act_set) if act_set else 1
    table_exact_rate = _safe_div(table_exact, len(table_candidates))
    table_recall = _safe_div(table_recall_num, table_recall_den)
    table_precision = _safe_div(table_prec_num, table_prec_den)

    # column accuracy
    col_candidates = [
        r for r in answerable
        if r.get("draft_sql") and (r.get("expected_columns") or [])
    ]
    col_exact = 0
    col_recall_num = 0
    col_recall_den = 0
    col_prec_num = 0
    col_prec_den = 0
    for r in col_candidates:
        exp_set = set(r.get("expected_columns") or [])
        act_set = set(r.get("actual_columns") or [])
        if exp_set.issubset(act_set) and len(act_set - exp_set) == 0:
            col_exact += 1
        inter = exp_set & act_set
        col_recall_num += len(inter)
        col_recall_den += len(exp_set)
        col_prec_num += len(inter)
        col_prec_den += len(act_set) if act_set else 1
    col_exact_rate = _safe_div(col_exact, len(col_candidates))
    col_recall = _safe_div(col_recall_num, col_recall_den)
    col_precision = _safe_div(col_prec_num, col_prec_den)

    # join-path correctness
    join_candidates = [
        r for r in answerable
        if r.get("draft_sql") and (r.get("expected_join_paths") or [])
    ]
    join_ok = 0
    join_predicate_errors = 0
    for r in join_candidates:
        expected_set = set(r.get("expected_tables") or [])
        required_pairs: List[Tuple[str, str]] = []
        for edge in r.get("expected_join_edges") or []:
            if len(edge) == 2 and edge[0] in expected_set and edge[1] in expected_set:
                required_pairs.append((edge[0], edge[1]))
        required_pairs = list(dict.fromkeys(required_pairs))
        draft_analysis = r.get("draft_analysis") or {}
        graph: Dict[str, Set[str]] = {}
        for edge in draft_analysis.get("join_edges") or []:
            if len(edge) == 2 and edge[0] not in ("?",) and edge[1] not in ("?",):
                graph.setdefault(edge[0], set()).add(edge[1])
                graph.setdefault(edge[1], set()).add(edge[0])
        all_connected = True
        for a, b in required_pairs:
            if a not in graph or b not in graph:
                all_connected = False
                break
            seen: Set[str] = set()
            stack = [a]
            reached = False
            while stack:
                node = stack.pop()
                if node == b:
                    reached = True
                    break
                if node in seen:
                    continue
                seen.add(node)
                for nxt in graph.get(node, ()):
                    if nxt not in seen:
                        stack.append(nxt)
            if not reached:
                all_connected = False
                break
        if all_connected and required_pairs:
            join_ok += 1
        if any(
            (e.split(":", 1)[0] if ":" in e else e)
            in {"undocumented_join", "join_predicate_missing_side", "implicit_join", "derived_table_join"}
            for e in (r.get("validation_errors") or [])
        ):
            join_predicate_errors += 1
    join_path_rate = _safe_div(join_ok, len(join_candidates))

    # session resolution accuracy
    session_candidates = [r for r in records if r.get("expected_session") is not None]
    session_ok = [
        r for r in session_candidates
        if r.get("resolved_session") == r.get("expected_session")
        and r.get("resolved_schema") == r.get("expected_schema")
    ]
    session_acc = _safe_div(len(session_ok), len(session_candidates))

    # cross-session rejection accuracy
    cross_candidates = [r for r in records if r.get("cross_session_block")]
    cross_blocked = [
        r for r in cross_candidates
        if r.get("actual_sql") is None
    ]
    cross_exact = [
        r for r in cross_candidates
        if r.get("actual_status") == ("unsupported" if r.get("expected_behavior") == "unsupported" else "clarification_required")
    ]
    cross_acc = _safe_div(len(cross_blocked), len(cross_candidates))
    cross_exact_acc = _safe_div(len(cross_exact), len(cross_candidates))

    # clarification accuracy
    clar_acc = _safe_div(
        sum(1 for r in clarification if r.get("actual_status") == "clarification_required"),
        len(clarification),
    )
    false_clarification = _safe_div(
        sum(1 for r in answerable if r.get("actual_status") == "clarification_required"),
        len(answerable),
    )

    # unsupported rejection accuracy
    unsup_acc = _safe_div(
        sum(1 for r in unsupported if r.get("actual_status") == "unsupported"),
        len(unsupported),
    )
    false_refusal = _safe_div(
        sum(1 for r in answerable if r.get("actual_status") == "unsupported"),
        len(answerable),
    )

    # business-rule grounding coverage
    br_candidates = [r for r in answerable if (r.get("expected_rules") or [])]
    br_full = [
        r for r in br_candidates
        if (r.get("expected_rules") or []) and all(
            rule in (r.get("grounded_rules") or []) for rule in (r.get("expected_rules") or [])
        )
    ]
    br_coverage = _safe_div(len(br_full), len(br_candidates))
    br_avg = _safe_div(
        sum((r.get("business_rule_coverage") or 0.0) for r in br_candidates),
        len(br_candidates),
    )

    # grounding: schema tables recall
    grounding_recall_num = 0
    grounding_recall_den = 0
    for r in answerable:
        exp = set(r.get("expected_tables") or [])
        grounded = set(r.get("grounded_tables") or [])
        grounding_recall_num += len(exp & grounded)
        grounding_recall_den += len(exp)
    grounding_table_recall = _safe_div(grounding_recall_num, grounding_recall_den)

    # intent id agreement (diagnostic)
    intent_candidates = [r for r in answerable if r.get("expected_intent")]
    intent_agree = [r for r in intent_candidates if r.get("intent_id") == r.get("expected_intent")]
    intent_agreement = _safe_div(len(intent_agree), len(intent_candidates))

    # failure categories
    categories = Counter()
    category_by_id: Dict[str, str] = {}
    for r in records:
        cat = classify(r)
        category_by_id[r["id"]] = cat
        categories[cat] += 1

    # latency
    total_latencies = [float((r.get("latency_ms") or {}).get("total", 0.0)) for r in records]
    router_latencies = [float((r.get("latency_ms") or {}).get("router", 0.0)) for r in records]
    gen_latencies: List[float] = []
    for r in records:
        gen_latencies.extend(float(x) for x in (r.get("provider", {}) or {}).get("latencies_ms", []) or [])

    provider_failures = sum(1 for r in answerable if category_by_id.get(r["id"]) == "llm_provider_failure")

    metrics = {
        "total_questions": len(records),
        "by_behavior": {
            "answerable": len(answerable),
            "clarification_required": len(clarification),
            "unsupported": len(unsupported),
        },
        "by_category": dict(sorted(Counter(r.get("category") for r in records).items())),
        "generation_success_rate": round(gen_success_rate, 4),
        "generation_success_n": len(gen_success),
        "generation_success_den": len(answerable),
        "validation_pass_rate": round(validation_pass_rate, 4),
        "validation_pass_n": len(validation_passed),
        "validation_pass_den": len(validated),
        "correct_table_rate": round(table_exact_rate, 4),
        "correct_table_n": table_exact,
        "correct_table_den": len(table_candidates),
        "table_recall": round(table_recall, 4),
        "table_precision": round(table_precision, 4),
        "correct_column_rate": round(col_exact_rate, 4),
        "correct_column_n": col_exact,
        "correct_column_den": len(col_candidates),
        "column_recall": round(col_recall, 4),
        "column_precision": round(col_precision, 4),
        "join_path_correctness": round(join_path_rate, 4),
        "join_path_n": join_ok,
        "join_path_den": len(join_candidates),
        "join_predicate_error_rate": round(_safe_div(join_predicate_errors, len(join_candidates)), 4),
        "session_resolution_accuracy": round(session_acc, 4),
        "session_resolution_n": len(session_ok),
        "session_resolution_den": len(session_candidates),
        "cross_session_rejection_accuracy": round(cross_acc, 4),
        "cross_session_rejection_n": len(cross_blocked),
        "cross_session_rejection_den": len(cross_candidates),
        "cross_session_exact_behavior_accuracy": round(cross_exact_acc, 4),
        "clarification_accuracy": round(clar_acc, 4),
        "clarification_n": sum(1 for r in clarification if r.get("actual_status") == "clarification_required"),
        "clarification_den": len(clarification),
        "unsupported_rejection_accuracy": round(unsup_acc, 4),
        "unsupported_rejection_n": sum(1 for r in unsupported if r.get("actual_status") == "unsupported"),
        "unsupported_rejection_den": len(unsupported),
        "false_clarification_rate": round(false_clarification, 4),
        "false_refusal_rate": round(false_refusal, 4),
        "business_rule_grounding_coverage": round(br_coverage, 4),
        "business_rule_grounding_n": len(br_full),
        "business_rule_grounding_den": len(br_candidates),
        "business_rule_coverage_avg": round(br_avg, 4),
        "schema_table_grounding_recall": round(grounding_table_recall, 4),
        "intent_id_agreement_rate": round(intent_agreement, 4),
        "intent_id_agreement_n": len(intent_agree),
        "intent_id_agreement_den": len(intent_candidates),
        "provider_failure_rate": round(_safe_div(provider_failures, len(answerable)), 4),
        "provider_failure_n": provider_failures,
        "latency_ms": {
            "total": _latency_block(total_latencies),
            "router": _latency_block(router_latencies),
            "llm_generation": _latency_block(gen_latencies),
        },
        "failure_categories": dict(sorted(categories.items())),
        "category_by_id": category_by_id,
    }
    return metrics


def write_markdown(metrics: Dict[str, Any], path: Path, title: str) -> None:
    lines: List[str] = []
    lines.append(f"# {title}")
    lines.append("")
    lines.append("No SQL was executed; metrics come from parsed SQL structure and")
    lines.append("manually reviewed semantic requirements.")
    lines.append("")
    lines.append("## Headline metrics")
    lines.append("")
    lines.append("| Metric | Value | n / den |")
    lines.append("|---|---|---|")
    rows = [
        ("Generation success rate", "generation_success_rate", "generation_success_n", "generation_success_den"),
        ("Validation pass rate", "validation_pass_rate", "validation_pass_n", "validation_pass_den"),
        ("Correct table rate (exact)", "correct_table_rate", "correct_table_n", "correct_table_den"),
        ("Table recall (micro)", "table_recall", None, None),
        ("Table precision (micro)", "table_precision", None, None),
        ("Correct column rate (exact)", "correct_column_rate", "correct_column_n", "correct_column_den"),
        ("Column recall (micro)", "column_recall", None, None),
        ("Column precision (micro)", "column_precision", None, None),
        ("Join-path correctness", "join_path_correctness", "join_path_n", "join_path_den"),
        ("Session resolution accuracy", "session_resolution_accuracy", "session_resolution_n", "session_resolution_den"),
        ("Cross-session rejection accuracy", "cross_session_rejection_accuracy", "cross_session_rejection_n", "cross_session_rejection_den"),
        ("Clarification accuracy", "clarification_accuracy", "clarification_n", "clarification_den"),
        ("Unsupported rejection accuracy", "unsupported_rejection_accuracy", "unsupported_rejection_n", "unsupported_rejection_den"),
        ("Business-rule grounding coverage", "business_rule_grounding_coverage", "business_rule_grounding_n", "business_rule_grounding_den"),
        ("Business-rule coverage (avg)", "business_rule_coverage_avg", None, None),
        ("Schema table grounding recall", "schema_table_grounding_recall", None, None),
        ("Intent id agreement (diagnostic)", "intent_id_agreement_rate", "intent_id_agreement_n", "intent_id_agreement_den"),
        ("Provider failure rate", "provider_failure_rate", "provider_failure_n", None),
        ("False clarification rate", "false_clarification_rate", None, None),
        ("False refusal rate", "false_refusal_rate", None, None),
    ]
    for label, key, nkey, dkey in rows:
        val = metrics.get(key)
        if nkey and dkey:
            frac = f"{metrics.get(nkey)} / {metrics.get(dkey)}"
        elif nkey:
            frac = str(metrics.get(nkey))
        else:
            frac = "-"
        lines.append(f"| {label} | {val} | {frac} |")
    lines.append("")
    lines.append("## Latency (ms)")
    lines.append("")
    for name in ("total", "router", "llm_generation"):
        block = metrics["latency_ms"][name]
        lines.append(
            f"- **{name}**: avg={block['avg']} p50={block['p50']} p95={block['p95']} "
            f"min={block['min']} max={block['max']} n={block['n']}"
        )
    lines.append("")
    lines.append("## Failure categories")
    lines.append("")
    lines.append("| Category | Count |")
    lines.append("|---|---|")
    for cat, count in sorted(metrics["failure_categories"].items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {cat} | {count} |")
    lines.append("")
    lines.append("## Counts")
    lines.append("")
    lines.append(f"- total questions: {metrics['total_questions']}")
    lines.append(f"- by behavior: {json.dumps(metrics['by_behavior'])}")
    lines.append(f"- by category: {json.dumps(metrics['by_category'])}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_failure_report(records: List[Dict[str, Any]], metrics: Dict[str, Any], path: Path, title: str) -> None:
    lines: List[str] = []
    lines.append(f"# {title}")
    lines.append("")
    lines.append("Failure categories are assigned by deterministic rules over the")
    lines.append("captured pipeline output (no per-example hardcoding).")
    lines.append("")
    # group by category
    by_cat: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in records:
        by_cat[metrics["category_by_id"].get(r["id"], "unknown")].append(r)

    for cat in sorted(by_cat, key=lambda c: (-len(by_cat[c]), c)):
        recs = by_cat[cat]
        lines.append(f"## {cat} ({len(recs)})")
        lines.append("")
        for r in recs[:40]:
            errs = r.get("validation_errors") or []
            err_text = "; ".join(errs[:3]) if errs else "-"
            lines.append(
                f"- `{r['id']}` ({r.get('category')}) status={r.get('actual_status')} "
                f"session={r.get('resolved_session')}/{r.get('resolved_schema')} "
                f"errs={err_text}"
            )
            lines.append(f"  - Q: {r.get('question')}")
        if len(recs) > 40:
            lines.append(f"  - ... and {len(recs) - 40} more")
        lines.append("")

    # recurring patterns: top validation error prefixes
    err_counter: Counter = Counter()
    for r in records:
        for e in r.get("validation_errors") or []:
            prefix = e.split(":", 1)[0] if ":" in e else e
            err_counter[prefix] += 1
    lines.append("## Recurring validation error prefixes")
    lines.append("")
    for prefix, count in err_counter.most_common():
        lines.append(f"- `{prefix}`: {count}")
    lines.append("")

    # recurring draft notes
    note_counter: Counter = Counter()
    for r in records:
        for n in r.get("draft_notes") or []:
            note_counter[n] += 1
    lines.append("## Recurring draft notes")
    lines.append("")
    for note, count in note_counter.most_common():
        lines.append(f"- `{note}`: {count}")
    lines.append("")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--tag", default=None)
    args = parser.parse_args()

    results_path = Path(args.results)
    out_dir = Path(args.out_dir) if args.out_dir else results_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = args.tag or results_path.stem.replace("_results", "")

    records = load_records(results_path)
    metrics = compute(records)
    (out_dir / f"{tag}_metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    write_markdown(metrics, out_dir / f"{tag}_metrics.md", f"Text-to-SQL Evaluation Metrics ({tag})")
    write_failure_report(
        records, metrics, out_dir / f"{tag}_failures.md", f"Text-to-SQL Failure Analysis ({tag})"
    )
    # Also write a per-question category sidecar for diffing baseline vs improved.
    sidecar = {r["id"]: metrics["category_by_id"].get(r["id"]) for r in records}
    (out_dir / f"{tag}_categories.json").write_text(
        json.dumps(sidecar, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"wrote {out_dir / (tag + '_metrics.json')}")
    print(f"wrote {out_dir / (tag + '_metrics.md')}")
    print(f"wrote {out_dir / (tag + '_failures.md')}")
    print(json.dumps({k: metrics[k] for k in (
        "generation_success_rate", "validation_pass_rate", "correct_table_rate",
        "correct_column_rate", "join_path_correctness", "session_resolution_accuracy",
        "cross_session_rejection_accuracy", "clarification_accuracy",
        "unsupported_rejection_accuracy", "business_rule_grounding_coverage",
    )}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
