"""Run the Text-to-SQL benchmark end to end.

No SQL is executed: the runner only drives the existing production pipeline
(QueryRouter -> schema grounding -> generate -> validate) and records the
results. SQL never reaches a database.

Usage:
    python run_evaluation.py --tag baseline
    python run_evaluation.py --tag improved --limit 20
    python run_evaluation.py --ids SQL-001,SQL-002 --model gemini-3.1-flash-lite
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

EVAL_DIR = Path(__file__).resolve().parent
CHATBOT = EVAL_DIR.parents[1]
REPO_ROOT = CHATBOT.parent
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from provider import EvaluationProvider, load_repo_env  # noqa: E402
from instrumentation import capture_pipeline  # noqa: E402
from sql_analysis import analyze as analyze_sql  # noqa: E402

from jiit_chatbot.query_understanding.router import QueryRouter  # noqa: E402
from jiit_chatbot.text_to_sql import TextToSqlService  # noqa: E402


def _provider_stats_delta(before: Dict[str, Any], after: Dict[str, Any], prov: EvaluationProvider) -> Dict[str, Any]:
    failures_before = dict(before["failures"])
    failures_after = dict(after["failures"])
    delta_failures: Dict[str, int] = {}
    for key in set(failures_before) | set(failures_after):
        diff = failures_after.get(key, 0) - failures_before.get(key, 0)
        if diff:
            delta_failures[key] = diff

    new_latencies = prov.stats["latencies_ms"][before["lat_n"]:]
    return {
        "cache_hit": after["cache_hits"] > before["cache_hits"],
        "attempts": after["attempts"] - before["attempts"],
        "failures": delta_failures,
        "latencies_ms": new_latencies,
    }


def _record_question(
    spec: Dict[str, Any],
    service: Any,
    provider: EvaluationProvider,
    use_retrieval: bool,
    top_k: int,
) -> Dict[str, Any]:
    question = spec["question"]
    frontend_session = spec.get("frontend_session")

    before = {
        "prompts": provider.stats["prompts"],
        "cache_hits": provider.stats["cache_hits"],
        "live_calls": provider.stats["live_calls"],
        "attempts": provider.stats["attempts"],
        "failures": dict(provider.stats["failures"]),
        "lat_n": len(provider.stats["latencies_ms"]),
    }

    started_total = time.perf_counter()
    with capture_pipeline(service) as cap:
        preview = service.generate_preview(
            question,
            frontend_session=frontend_session,
            execute_retrieval=use_retrieval,
            top_k=top_k,
        )
    total_ms = (time.perf_counter() - started_total) * 1000.0

    after = {
        "prompts": provider.stats["prompts"],
        "cache_hits": provider.stats["cache_hits"],
        "live_calls": provider.stats["live_calls"],
        "attempts": provider.stats["attempts"],
        "failures": dict(provider.stats["failures"]),
    }
    provider_delta = _provider_stats_delta(before, after, provider)

    # Resolved session/schema: prefer the preview (application-trusted), fall back
    # to the captured query context, then to the schema-for-session map.
    session = preview.session
    schema = preview.schema
    query_ctx = cap.query_ctx
    if query_ctx is not None:
        sc = query_ctx.session_context
        if not session:
            session = (sc.requested_sessions[0] if getattr(sc, "requested_sessions", None) else None) or {
                "public": "2026-27", "hist": "2025-26"
            }.get(sc.target_schema)
        if not schema:
            schema = sc.target_schema

    ctx = query_ctx
    retrieval_plan = getattr(ctx, "retrieval_plan", None) if ctx is not None else None

    # Schema context capture (grounded tables / rules / missing facts).
    schema_ctx = cap.schema_ctx
    grounded_tables = list(schema_ctx.table_names) if schema_ctx is not None else []
    grounded_rules = [r.id if hasattr(r, "id") else str(r) for r in getattr(schema_ctx, "rules", []) or []]
    schema_missing = list(getattr(schema_ctx, "missing", []) or []) if schema_ctx is not None else []
    schema_unverified = list(getattr(schema_ctx, "unverified", []) or []) if schema_ctx is not None else []
    schema_notes = list(getattr(schema_ctx, "notes", []) or []) if schema_ctx is not None else []

    # Draft capture (may be None when a gate blocked generation).
    draft = cap.draft
    draft_status = None
    draft_sql = None
    draft_notes: List[str] = []
    draft_assumptions: List[str] = []
    draft_missing: List[str] = []
    draft_requires_clarification = False
    draft_clarification_question = None
    draft_tables_model = []
    draft_columns_model = []
    if draft is not None:
        draft_status = draft.status.value if hasattr(draft.status, "value") else str(draft.status)
        draft_sql = draft.sql
        draft_notes = list(draft.notes or [])
        draft_assumptions = list(draft.assumptions or [])
        draft_missing = list(draft.missing_context or [])
        draft_requires_clarification = bool(draft.requires_clarification)
        draft_clarification_question = draft.clarification_question
        draft_tables_model = list(getattr(draft, "tables_used", []) or [])
        draft_columns_model = list(getattr(draft, "columns_used", []) or [])

    # Parsed structure of the draft SQL (read-only parse, no execution).
    draft_analysis = analyze_sql(draft_sql) if draft_sql else analyze_sql(None)

    # Use validator usage when available; otherwise fall back to parsed tables.
    actual_tables = list(cap.usage_tables) if cap.validation_called else list(draft_analysis["tables"])
    if not actual_tables and draft_sql:
        actual_tables = list(draft_analysis["tables"])
    actual_columns = list(cap.usage_columns) if cap.validation_called else list(draft_analysis["columns"])
    if not actual_columns and draft_sql:
        actual_columns = list(draft_analysis["columns"])

    # Business-rule grounding coverage (expected vs grounded).
    expected_rules = list(spec.get("expected_rules") or [])
    rules_grounded = [r for r in expected_rules if r in grounded_rules]
    rules_missing = [r for r in expected_rules if r not in grounded_rules]

    # Join edges expected from the benchmark's declared join paths.
    expected_join_paths = list(spec.get("expected_join_paths") or [])
    # Flatten declared paths into adjacent table pairs using the KB catalog.
    # (Loaded lazily to avoid import-time KB parsing cost.)
    expected_join_edges: List[List[str]] = []
    try:
        import jiit_chatbot.query_understanding.kb_grounding as kbg  # noqa: WPS433

        for jp_id in expected_join_paths:
            record = kbg.join_path_catalog().get(jp_id, {})
            path = list(record.get("path") or [])
            for left, right in zip(path, path[1:]):
                expected_join_edges.append([left, right])
    except Exception:  # pragma: no cover - defensive
        expected_join_edges = []

    record = {
        "id": spec["id"],
        "question": question,
        "category": spec["category"],
        "split": spec.get("split"),
        "expected_behavior": spec.get("expected_behavior"),
        "expected_intent": spec.get("expected_intent"),
        "expected_session": spec.get("session"),
        "expected_schema": spec.get("expected_schema"),
        "frontend_session": frontend_session,
        "expected_tables": list(spec.get("expected_tables") or []),
        "expected_columns": list(spec.get("expected_columns") or []),
        "expected_relationships": list(spec.get("expected_relationships") or []),
        "expected_join_paths": expected_join_paths,
        "expected_join_edges": expected_join_edges,
        "expected_rules": expected_rules,
        "expected_aggregate": spec.get("expected_aggregate"),
        "expected_filter_hints": list(spec.get("expected_filter_hints") or []),
        "cross_session_block": bool(spec.get("cross_session_block")),
        "reference_sql": spec.get("reference_sql"),
        "manual_verification_status": spec.get("manual_verification_status"),
        # actuals
        "actual_status": preview.status.value,
        "actual_sql": preview.sql,
        "draft_status": draft_status,
        "draft_sql": draft_sql,
        "draft_notes": draft_notes,
        "draft_assumptions": draft_assumptions,
        "draft_missing_context": draft_missing,
        "draft_requires_clarification": draft_requires_clarification,
        "draft_clarification_question": draft_clarification_question,
        "draft_tables_model": draft_tables_model,
        "draft_columns_model": draft_columns_model,
        "validation_called": cap.validation_called,
        "validation_passed": bool(cap.validation_called and not cap.validation_errors),
        "validation_errors": list(cap.validation_errors),
        "resolved_session": session,
        "resolved_schema": schema,
        "intent_id": getattr(ctx, "intent_id", None) if ctx is not None else None,
        "intent_category": ctx.primary_intent.value if ctx is not None and getattr(ctx, "primary_intent", None) is not None else None,
        "is_refusal": bool(getattr(ctx, "is_refusal", False)) if ctx is not None else False,
        "refusal_reason": getattr(ctx, "refusal_reason", None) if ctx is not None else None,
        "is_ambiguous": bool(getattr(ctx, "ambiguity", None) and ctx.ambiguity.is_ambiguous) if ctx is not None else False,
        "clarification_question": (
            getattr(ctx.ambiguity, "clarification_question", None) if ctx is not None and getattr(ctx, "ambiguity", None) else None
        ),
        "missing_information": (
            list(getattr(ctx.ambiguity, "missing_information", []) or [])
            if ctx is not None and getattr(ctx, "ambiguity", None)
            else []
        ),
        "is_multi_part": bool(getattr(ctx, "is_multi_part", False)) if ctx is not None else False,
        "plan_tables": list(getattr(retrieval_plan, "expected_tables", []) or []) if retrieval_plan is not None else [],
        "plan_rules": list(getattr(retrieval_plan, "expected_rules", []) or []) if retrieval_plan is not None else [],
        "plan_functions": list(getattr(retrieval_plan, "expected_functions", []) or []) if retrieval_plan is not None else [],
        "retrieved_chunks": list(getattr(ctx, "retrieved_chunk_ids", []) or []) if ctx is not None else [],
        "retrieval_context_summary": getattr(ctx, "retrieval_context_summary", None) if ctx is not None else None,
        "grounded_tables": grounded_tables,
        "grounded_rules": grounded_rules,
        "rules_grounded": rules_grounded,
        "rules_missing": rules_missing,
        "business_rule_coverage": (len(rules_grounded) / len(expected_rules)) if expected_rules else None,
        "schema_missing": schema_missing,
        "schema_unverified": schema_unverified,
        "schema_notes": schema_notes,
        "actual_tables": actual_tables,
        "actual_columns": actual_columns,
        "actual_tables_model": list(preview.tables_used or []),
        "actual_columns_model": list(preview.columns_used or []),
        "draft_analysis": draft_analysis,
        "preview_tables": list(preview.tables_used or []),
        "preview_columns": list(preview.columns_used or []),
        "preview_assumptions": list(preview.assumptions or []),
        "preview_missing_context": list(preview.missing_context or []),
        "preview_requires_clarification": bool(preview.requires_clarification),
        "preview_clarification_question": preview.clarification_question,
        "preview_explanation": preview.explanation,
        "preview_grounding_notes": list(preview.grounding_notes or []),
        "preview_validation_errors": list(preview.validation_errors or []),
        "executed": bool(preview.executed),
        "provider": provider_delta,
        "latency_ms": {
            "router": round(cap.router_ms, 2),
            "schema": round(cap.schema_ms, 2),
            "generation": round(cap.generation_ms, 2),
            "validation": round(cap.validation_ms, 2),
            "total": round(total_ms, 2),
        },
        "processing_time_ms_reported": getattr(ctx, "processing_time_ms", None) if ctx is not None else None,
    }
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Text-to-SQL benchmark (no SQL execution).")
    parser.add_argument("--benchmark", default=str(EVAL_DIR / "benchmark_sql_questions.json"))
    parser.add_argument("--out-dir", default=str(EVAL_DIR / "results"))
    parser.add_argument("--tag", default="baseline")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--ids", default=None, help="comma-separated question ids")
    parser.add_argument("--split", default=None, help="dev|test")
    parser.add_argument("--category", default=None)
    parser.add_argument("--model", default="gemini-3.1-flash-lite")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--no-retrieval", action="store_true")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--max-attempts", type=int, default=6)
    parser.add_argument("--keys", default=None, help="comma-separated env var names to use as credentials")
    parser.add_argument("--cache-name", default=None)
    args = parser.parse_args()

    load_repo_env(REPO_ROOT / ".env")

    if args.keys:
        selected_keys = []
        for name in (x.strip() for x in args.keys.split(",") if x.strip()):
            value = __import__("os").environ.get(name, "").strip()
            if value and value not in selected_keys:
                selected_keys.append(value)
        keys = selected_keys
    else:
        keys = None

    benchmark_path = Path(args.benchmark)
    data = json.loads(benchmark_path.read_text(encoding="utf-8"))
    specs = list(data["questions"])

    if args.ids:
        wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
        specs = [s for s in specs if s["id"] in wanted]
    if args.split:
        specs = [s for s in specs if s.get("split") == args.split]
    if args.category:
        specs = [s for s in specs if s.get("category") == args.category]
    if args.limit:
        specs = specs[: args.limit]

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_path = out_dir / (args.cache_name or f"llm_cache_{args.model}.json")

    from provider import EvaluationProvider

    provider = EvaluationProvider(
        model=args.model,
        keys=keys,
        cache_path=cache_path,
        enable_cache=not args.no_cache,
        max_attempts=args.max_attempts,
    )
    print(f"provider: {provider.provider} / {provider.model} | keys: {len(provider._keys)} | cache: {cache_path}")

    router = QueryRouter(enable_llm_assist=False)
    print("initializing retrieval index...")
    started = time.perf_counter()
    router.initialize()
    # Warm up the first query so index build does not pollute per-question latency.
    try:
        router.process_query("warmup", frontend_session="2026-27", execute_retrieval=True, top_k=2)
    except Exception as exc:  # pragma: no cover
        print("warmup failed:", type(exc).__name__, str(exc)[:120])
    print(f"retrieval ready in {time.perf_counter() - started:.1f}s")

    service = TextToSqlService(router=router, llm=provider)

    results: List[Dict[str, Any]] = []
    jsonl_path = out_dir / f"{args.tag}_results.jsonl"
    if jsonl_path.exists():
        jsonl_path.unlink()
    started_run = time.perf_counter()

    for index, spec in enumerate(specs, 1):
        print(f"[{index}/{len(specs)}] {spec['id']} :: {spec['question'][:70]}", flush=True)
        try:
            record = _record_question(
                spec,
                service,
                provider,
                use_retrieval=not args.no_retrieval,
                top_k=args.top_k,
            )
        except Exception as exc:  # a single failure must not kill the run
            print(f"   ERROR recording {spec['id']}: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
            record = {
                "id": spec["id"],
                "question": spec["question"],
                "category": spec.get("category"),
                "error": f"{type(exc).__name__}: {str(exc)[:200]}",
            }
        results.append(record)
        # Incremental write so a crash leaves partial results.
        with jsonl_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        status = record.get("actual_status", record.get("error", "?"))
        print(f"   -> {status} | {record.get('resolved_session')}/{record.get('resolved_schema')} | {record.get('latency_ms', {}).get('total', '?')}ms", flush=True)

    # Write a clean, non-append file at the end (in case of partial reruns).
    jsonl_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in results), encoding="utf-8"
    )

    run_meta = {
        "tag": args.tag,
        "model": args.model,
        "benchmark": str(benchmark_path),
        "questions": len(results),
        "retrieval_enabled": not args.no_retrieval,
        "top_k": args.top_k,
        "cache_path": str(cache_path),
        "cache_enabled": not args.no_cache,
        "elapsed_seconds": round(time.perf_counter() - started_run, 2),
        "provider": provider.summary(),
        "benchmark_counts": data.get("counts"),
    }
    (out_dir / f"{args.tag}_run_meta.json").write_text(
        json.dumps(run_meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nfinished {len(results)} questions in {run_meta['elapsed_seconds']}s")
    print(f"results: {jsonl_path}")
    print(f"provider: {json.dumps(provider.summary(), ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
