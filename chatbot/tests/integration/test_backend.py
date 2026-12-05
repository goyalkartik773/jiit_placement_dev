"""Tests for the chatbot backend HTTP contract (no real DB/LLM)."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock


# bootstrap for direct execution; pytest gets this from pyproject.toml
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))


def test_healthz():
    from fastapi.testclient import TestClient

    from jiit_chatbot.api.app import app

    with TestClient(app) as c:
        r = c.get("/healthz")
        assert r.status_code == 200
        assert "execution_enabled" in r.json()


def test_capabilities_envelope():
    from fastapi.testclient import TestClient

    from jiit_chatbot.api.app import app

    with TestClient(app) as c:
        r = c.get("/api/chat/capabilities")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        assert "Data" in body
        assert "Categories" in body["Data"]


def test_chat_empty_message_rejected():
    from fastapi.testclient import TestClient

    from jiit_chatbot.api.app import app

    with TestClient(app) as c:
        r = c.post("/api/chat", json={"Message": ""})
        assert r.status_code == 400


def test_chat_contract_with_mocked_backend(monkeypatch):
    from fastapi.testclient import TestClient

    import jiit_chatbot.api.app as appmod
    from jiit_chatbot.core.contracts import ChatAnswer

    fake_answer = ChatAnswer(
        Kind="Verified",
        Intent="job_facts",
        Text="There are 5 active jobs.",
        Sources=[],
        Session="2026-27",
        Schema="public",
        AnswerSource="sql",
        SqlMetadata={"generated": True, "validated": True, "executed": False,
                     "tables_used": ["public.jobs"], "columns_used": [], "execution_time_ms": None},
    )
    mock_backend = MagicMock()
    mock_backend.handle_chat.return_value = fake_answer
    mock_backend.capabilities.return_value = {"Categories": [], "DataSources": [], "Limitations": [],
                                             "Policy": [], "LlmProvider": "x", "GeneratedAt": "now"}
    monkeypatch.setattr(appmod, "backend", mock_backend)

    with TestClient(appmod.app) as c:
        r = c.post("/api/chat", json={"Message": "How many active jobs?"})
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        assert body["Data"]["Kind"] == "Verified"
        assert body["Data"]["Text"] == "There are 5 active jobs."
        assert body["Data"]["SqlMetadata"]["validated"] is True
        assert "X-Request-ID" in r.headers
        mock_backend.handle_chat.assert_called_once()
