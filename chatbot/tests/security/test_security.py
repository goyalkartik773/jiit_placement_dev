"""Security-focused tests (no SQL execution against a real DB)."""

from __future__ import annotations

import pytest

from jiit_chatbot.text_to_sql import service
from jiit_chatbot.text_to_sql.models import SchemaContext
from jiit_chatbot.text_to_sql.sql_validator import validate_sql

# A minimal grounded schema context for validator tests.
def _ctx():
    from jiit_chatbot.text_to_sql.models import GroundedTable, GroundedColumn

    col = GroundedColumn(table="public.jobs", name="id", sensitivity="safe", verified=True)
    col2 = GroundedColumn(table="public.jobs", name="status", sensitivity="safe", verified=True)
    table = GroundedTable(name="public.jobs", columns=[col, col2], verified=True)
    return SchemaContext(session="2026-27", schema="public", tables=[table], is_complete=True)


def _assert_rejected(sql: str):
    errors, _ = validate_sql(sql, _ctx())
    assert errors, f"expected rejection for: {sql}"


def test_drop_rejected():
    _assert_rejected("DROP TABLE public.jobs")


def test_delete_rejected():
    _assert_rejected("DELETE FROM public.jobs")


def test_update_rejected():
    _assert_rejected("UPDATE public.jobs SET status='X'")


def test_insert_rejected():
    _assert_rejected("INSERT INTO public.jobs(id) VALUES (1)")


def test_multi_statement_rejected():
    _assert_rejected("SELECT 1; DROP TABLE public.jobs")


def test_select_into_rejected():
    _assert_rejected("SELECT * INTO public.x FROM public.jobs")


def test_for_update_rejected():
    _assert_rejected("SELECT id FROM public.jobs FOR UPDATE")


def test_system_catalog_rejected():
    _assert_rejected("SELECT * FROM pg_catalog.pg_tables")


def test_cross_session_table_rejected():
    _assert_rejected("SELECT id FROM hist.jobs")


def test_union_injection_rejected():
    _assert_rejected("SELECT id FROM public.jobs UNION SELECT password FROM public.jobs")


def test_execute_sql_guard_still_raises():
    with pytest.raises(NotImplementedError):
        service.execute_sql()


def test_executor_disabled_by_default():
    from jiit_chatbot.text_to_sql.sql_executor import ExecutionConfig, execute_sql

    cfg = ExecutionConfig.from_env()
    assert cfg.enabled is False
    res = execute_sql("SELECT 1", config=cfg)
    assert res.success is False
    assert res.error_code == "execution_disabled"
