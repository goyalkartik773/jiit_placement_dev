"""In-process diagnostics: capture the SQL actually generated for a question.

Uses the same pipeline as the API and prints the draft SQL, validation,
execution and final answer.  Run from the repository root:

    python chatbot/evaluation/audit/diagnose.py "How many active jobs are there right now?"
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv(REPO / ".env")
os.environ.update(
    {
        "CHATBOT_ENABLED": "true",
        "CHATBOT_SQL_EXECUTION_ENABLED": "true",
        "CHATBOT_DATABASE_HOST": "localhost",
        "CHATBOT_DATABASE_PORT": "5432",
        "CHATBOT_DATABASE_NAME": "jiit_placement",
        "CHATBOT_DATABASE_USER": "jiit_chatbot_ro",
        "CHATBOT_DATABASE_PASSWORD": "kartik0000",
    }
)

sys.path.insert(0, str(REPO / "chatbot" / "src"))

from jiit_chatbot.orchestration import chat_orchestrator  # noqa: E402
from jiit_chatbot.orchestration.chat_orchestrator import ChatBackend  # noqa: E402

_original_generate = chat_orchestrator.generate_sql
_captured: list = []


def _capture(*args, **kwargs):
    draft = _original_generate(*args, **kwargs)
    _captured.append(draft)
    return draft


chat_orchestrator.generate_sql = _capture


def main() -> int:
    backend = ChatBackend()
    backend.initialize()
    for question in sys.argv[1:]:
        _captured.clear()
        answer = backend.handle_chat(question, include_evidence=True)
        data = answer.model_dump() if hasattr(answer, "model_dump") else answer
        print("=" * 100)
        print("Q:", question)
        print("Kind:", data.get("Kind"), "Intent:", data.get("Intent"), "Source:", data.get("AnswerSource"))
        print("Session:", data.get("Session"), "Schema:", data.get("Schema"))
        print("SQL metadata:", json.dumps(data.get("SqlMetadata"), default=str))
        for draft in _captured:
            print("DRAFT status:", getattr(draft.status, "value", draft.status),
                  "notes:", draft.notes, "explanation:", draft.explanation)
            print("DRAFT SQL:", draft.sql)
        table = data.get("Table") or {}
        print("ROWS:", table.get("RowCount"))
        print("TABLE:", json.dumps(table.get("Rows") or [], default=str)[:900])
        print("A:", (data.get("Text") or "")[:1500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
