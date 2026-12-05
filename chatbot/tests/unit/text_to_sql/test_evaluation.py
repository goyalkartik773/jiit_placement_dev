"""Tests for the Text-to-SQL evaluation framework (no SQL execution)."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

CHATBOT = Path(__file__).resolve().parents[3]
REPO_ROOT = CHATBOT.parent
EVAL_DIR = CHATBOT / "evaluation" / "text_to_sql"

sys.path.insert(0, str(CHATBOT / "src"))
sys.path.insert(0, str(EVAL_DIR))


def _load_benchmark():
    path = EVAL_DIR / "benchmark_sql_questions.json"
    assert path.exists(), "run build_benchmark.py first"
    return json.loads(path.read_text(encoding="utf-8"))


def test_benchmark_shape_and_counts():
    data = _load_benchmark()
    assert data["counts"]["total"] == 92
    assert data["validation"]["warning_count"] == 0
    # all required categories present
    cats = set(data["counts"]["by_category"])
    expected = {"basic_count", "aggregation", "filter_sort", "join",
                "eligibility_rules", "current_session", "historical_session",
                "ambiguous", "unsupported"}
    assert expected.issubset(cats)
    # behaviors
    assert data["counts"]["by_behavior"]["answerable"] == 70
    assert data["counts"]["by_behavior"]["clarification_required"] == 8
    assert data["counts"]["by_behavior"]["unsupported"] == 14


def test_benchmark_records_have_required_fields():
    data = _load_benchmark()
    required = {
        "id", "question", "category", "split", "session", "frontend_session",
        "expected_intent", "expected_behavior", "expected_schema",
        "expected_tables", "expected_columns", "expected_relationships",
        "expected_join_paths", "expected_rules", "reference_sql",
        "manual_verification_status", "notes", "source_refs",
        "expected_aggregate", "expected_filter_hints", "cross_session_block",
    }
    for rec in data["questions"]:
        assert required.issubset(rec.keys()), rec["id"]
        assert rec["manual_verification_status"] in {
            "pending_manual_verification", "verified_against_kb"
        }


def test_benchmark_builder_check_clean():
    script = EVAL_DIR / "build_benchmark.py"
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        capture_output=True, text=True, cwd=str(EVAL_DIR),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "warnings: 0" in result.stdout


def test_benchmark_builder_reproducible():
    script = EVAL_DIR / "build_benchmark.py"
    path = EVAL_DIR / "benchmark_sql_questions.json"
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    subprocess.run([sys.executable, str(script)], check=True, cwd=str(EVAL_DIR))
    after = hashlib.sha256(path.read_bytes()).hexdigest()
    assert before == after


def test_sql_analysis_basic():
    from sql_analysis import analyze

    sql = "SELECT company, COUNT(*) AS n FROM public.jobs WHERE status = 'Active' GROUP BY company ORDER BY n DESC"
    info = analyze(sql)
    assert info["parse_ok"] is True
    assert info["tables"] == ["public.jobs"]
    assert "public.jobs.company" in info["columns"]
    assert "status" in info["where_columns"]
    assert "company" in info["group_columns"]
    assert "count" in info["aggregates"]
    assert info["has_where"] and info["has_group_by"] and info["has_order_by"]


def test_sql_analysis_join_edges():
    from sql_analysis import analyze

    sql = (
        "SELECT j.company, COUNT(*) FROM public.jobs j "
        "JOIN public.companies c ON fn_norm_company_v1(j.company) = fn_norm_company_v1(c.name) "
        "WHERE j.status = 'Active' GROUP BY j.company"
    )
    info = analyze(sql)
    assert info["parse_ok"] is True
    assert set(info["tables"]) == {"public.jobs", "public.companies"}
    assert len(info["join_edges"]) == 1
    edge = info["join_edges"][0]
    assert set(edge) == {"public.jobs", "public.companies"}


def test_sql_analysis_invalid():
    from sql_analysis import analyze

    info = analyze("NOT SQL AT ALL !!!")
    assert info["parse_ok"] is False
    assert info["parse_error"]


def test_sql_analysis_empty():
    from sql_analysis import analyze

    info = analyze("")
    assert info["parse_ok"] is False


def test_compute_metrics_synthetic(tmp_path):
    import compute_metrics

    records = [
        {
            "id": "T-1", "question": "q", "category": "basic_count",
            "expected_behavior": "answerable", "expected_session": "2026-27",
            "expected_schema": "public", "expected_tables": ["public.jobs"],
            "expected_columns": ["public.jobs.status"], "expected_join_paths": [],
            "expected_join_edges": [], "expected_rules": ["R-01"],
            "expected_aggregate": "count", "expected_filter_hints": ["status"],
            "cross_session_block": False, "resolved_session": "2026-27",
            "resolved_schema": "public", "actual_status": "generated",
            "actual_sql": "SELECT COUNT(*) FROM public.jobs WHERE status='Active'",
            "draft_status": "generated", "draft_sql": "SELECT COUNT(*) FROM public.jobs WHERE status='Active'",
            "draft_notes": [], "validation_called": True, "validation_errors": [],
            "actual_tables": ["public.jobs"], "actual_columns": ["public.jobs.status"],
            "grounded_tables": ["public.jobs"], "grounded_rules": ["R-01"],
            "intent_id": "INT-001", "expected_intent": "INT-001",
            "draft_analysis": {
                "tables": ["public.jobs"], "columns": ["public.jobs.status"],
                "join_edges": [], "aggregates": ["count"], "count_distinct": False,
                "where_columns": ["status"], "group_columns": [], "order_columns": [],
            },
            "latency_ms": {"router": 10.0, "schema": 1.0, "generation": 2.0, "validation": 0.5, "total": 20.0},
            "provider": {"latencies_ms": [2.0]},
        },
    ]
    path = tmp_path / "synthetic_results.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    records = compute_metrics.load_records(path)
    metrics = compute_metrics.compute(records)
    assert metrics["generation_success_rate"] == 1.0
    assert metrics["validation_pass_rate"] == 1.0
    assert metrics["correct_table_rate"] == 1.0
    assert metrics["correct_column_rate"] == 1.0
    assert metrics["session_resolution_accuracy"] == 1.0
    assert metrics["business_rule_grounding_coverage"] == 1.0


def test_provider_cache_roundtrip(tmp_path):
    sys.path.insert(0, str(EVAL_DIR))
    from provider import EvaluationProvider

    cache = tmp_path / "cache.json"
    cache.write_text(json.dumps({"abc": {"text": "cached"}}), encoding="utf-8")
    p = EvaluationProvider(model="m", keys=[], cache_path=cache, enable_cache=True)
    # no keys -> unavailable; complete returns None without touching cache
    assert p.is_available is False
    assert p.complete("anything") is None


def test_instrumentation_capture_gated(tmp_path):
    sys.path.insert(0, str(CHATBOT / "src"))
    sys.path.insert(0, str(EVAL_DIR))
    from jiit_chatbot.query_understanding.router import QueryRouter
    from jiit_chatbot.text_to_sql import TextToSqlService

    router = QueryRouter(enable_llm_assist=False)
    service = TextToSqlService(router=router, llm=None, enable_llm=False)
    from instrumentation import capture_pipeline

    with capture_pipeline(service) as cap:
        preview = service.generate_preview("Show me the placement data.", frontend_session=None, execute_retrieval=False)
    assert preview.status.value in {"clarification_required", "unsupported", "failed"}
    assert cap.query_ctx is not None
    # gated path never calls generation
    assert cap.draft is None


def test_no_execution_guarantee():
    import jiit_chatbot.text_to_sql.service as svc

    with pytest.raises(NotImplementedError):
        svc.execute_sql()


def test_benchmark_sha256_unchanged():
    # retrieval benchmark must never be modified
    import hashlib

    path = REPO_ROOT / "chatbot" / "evaluation" / "retrieval" / "benchmark_questions.json"
    if not path.exists():
        pytest.skip("retrieval benchmark not present")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest == "09ee25bf61bb077aed89323aac80574ca9de60c9767533a534587f04a64f94e5"


def test_evaluation_package_imports():
    # smoke: all modules import cleanly
    import importlib

    for mod in ("build_benchmark", "provider", "sql_analysis", "instrumentation", "run_evaluation", "compute_metrics"):
        importlib.import_module(mod)
