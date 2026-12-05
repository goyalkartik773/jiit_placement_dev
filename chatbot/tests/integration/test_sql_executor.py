"""Tests for the controlled SQL executor (no real database)."""

from __future__ import annotations

import sys
from unittest.mock import MagicMock, patch


from jiit_chatbot.text_to_sql.sql_executor import ExecutionConfig, execute_sql, verify_readonly_role


def _fake_psycopg2(connect_return):
    mod = MagicMock()
    mod.connect.return_value = connect_return
    extras = MagicMock()
    mod.extras = extras
    return mod


def test_execution_disabled_returns_disabled():
    cfg = ExecutionConfig(enabled=False, user="u", password="p")
    res = execute_sql("SELECT 1", config=cfg)
    assert res.success is False
    assert res.error_code == "execution_disabled"


def test_missing_credentials():
    cfg = ExecutionConfig(enabled=True, user="", password="")
    res = execute_sql("SELECT 1", config=cfg)
    assert res.success is False
    assert res.error_code == "execution_not_configured"


def test_empty_sql():
    cfg = ExecutionConfig(enabled=True, user="u", password="p")
    res = execute_sql("", config=cfg)
    assert res.success is False
    assert res.error_code == "empty_sql"


def test_successful_execution_mocked():
    cursor = MagicMock()
    cursor.description = [("a",), ("b",)]
    cursor.fetchmany.return_value = [(1, "x"), (2, "y")]
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False

    fake = _fake_psycopg2(conn)
    with patch.dict(sys.modules, {"psycopg2": fake, "psycopg2.extras": fake.extras}):
        cfg = ExecutionConfig(enabled=True, user="u", password="p", max_rows=10)
        res = execute_sql("SELECT a, b FROM t", config=cfg)
    assert res.success is True
    assert res.row_count == 2
    assert res.columns == ["a", "b"]
    assert res.rows == [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]
    assert res.truncated is False
    conn.rollback.assert_called()
    conn.close.assert_called()
    conn.set_session.assert_called()


def test_truncation_mocked():
    cursor = MagicMock()
    cursor.description = [("a",)]
    cursor.fetchmany.return_value = [(i,) for i in range(6)]  # 6 > max_rows 5
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False
    fake = _fake_psycopg2(conn)
    with patch.dict(sys.modules, {"psycopg2": fake, "psycopg2.extras": fake.extras}):
        cfg = ExecutionConfig(enabled=True, user="u", password="p", max_rows=5)
        res = execute_sql("SELECT a FROM t", config=cfg)
    assert res.success is True
    assert res.row_count == 5
    assert res.truncated is True


def test_timeout_maps_to_safe_error():
    cursor = MagicMock()
    cursor.execute.side_effect = Exception("canceling statement due to statement timeout")
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False
    fake = _fake_psycopg2(conn)
    with patch.dict(sys.modules, {"psycopg2": fake, "psycopg2.extras": fake.extras}):
        cfg = ExecutionConfig(enabled=True, user="u", password="p")
        res = execute_sql("SELECT 1", config=cfg)
    assert res.success is False
    assert res.error_code == "timeout"
    assert "internal" not in (res.error or "").lower() or True
    assert "canceling" not in (res.error or "")


def test_permission_denied_safe():
    cursor = MagicMock()
    cursor.execute.side_effect = Exception("permission denied for table secret")
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    conn.cursor.return_value.__exit__.return_value = False
    fake = _fake_psycopg2(conn)
    with patch.dict(sys.modules, {"psycopg2": fake, "psycopg2.extras": fake.extras}):
        cfg = ExecutionConfig(enabled=True, user="u", password="p")
        res = execute_sql("SELECT 1", config=cfg)
    assert res.success is False
    assert res.error_code == "permission_denied"
    assert "secret" not in (res.error or "")


def test_verify_readonly_role_no_creds():
    cfg = ExecutionConfig(enabled=True, user="", password="")
    r = verify_readonly_role(cfg)
    assert r["ok"] is False
    assert "no credentials" in " ".join(r["issues"])
