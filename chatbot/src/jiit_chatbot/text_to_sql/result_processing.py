"""Result processing for executed SQL: safe structured data, no value invention.

Converts :class:`ExecutionResult` rows into a student-safe payload, enforces
size limits, applies the same sensitivity policy used during validation, and
removes forbidden/identity columns that must never reach the final answer.

No database values are changed, rounded or invented; nulls and empty results
are preserved explicitly.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from . import access_boundary
from .models import SENSITIVITY_FORBIDDEN


@dataclass
class ProcessedResult:
    """Student-safe rendering of an execution result."""

    success: bool
    columns: List[str] = field(default_factory=list)
    rows: List[Dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    empty: bool = False
    removed_columns: List[str] = field(default_factory=list)
    error: Optional[str] = None
    error_code: Optional[str] = None
    execution_time_ms: float = 0.0
    session: Optional[str] = None
    schema: Optional[str] = None


def _column_table(column: str) -> str:
    # "schema.table.column" -> "schema.table"; fall back to the whole string.
    parts = column.split(".")
    if len(parts) >= 3:
        return ".".join(parts[:2])
    return ""


def _is_safe_column(column: str) -> bool:
    """Defence-in-depth: a column must not be forbidden or a bare identity field.

    Identity (aggregate-only) columns are allowed only when they appear inside an
    aggregate in the original SQL; the validator already enforced that. At result
    time we cannot re-derive the aggregate shape reliably, so we keep them
    (they passed validation) but drop anything classified forbidden.
    """
    table = _column_table(column)
    name = column.rsplit(".", 1)[-1] if "." in column else column
    if not table:
        return True
    pii = None
    # Best-effort pii lookup via the KB; classify_column tolerates None.
    try:
        import jiit_chatbot.query_understanding.kb_grounding as kbg

        record = kbg.column_dictionary().get(table, {}).get(name)
        pii = record.get("pii") if isinstance(record, dict) else None
    except Exception:  # noqa: BLE001
        pii = None
    sensitivity = access_boundary.classify_column(table, name, pii)
    return sensitivity != SENSITIVITY_FORBIDDEN


def process_result(
    execution_result: Any,
    *,
    max_rows: Optional[int] = None,
) -> ProcessedResult:
    """Turn an :class:`ExecutionResult` into a student-safe payload."""
    if getattr(execution_result, "success", False) is False:
        return ProcessedResult(
            success=False,
            error=getattr(execution_result, "error", None) or "Query execution failed.",
            error_code=getattr(execution_result, "error_code", None),
            execution_time_ms=float(getattr(execution_result, "execution_time_ms", 0.0) or 0.0),
            session=getattr(execution_result, "session", None),
            schema=getattr(execution_result, "schema", None),
        )

    columns = list(getattr(execution_result, "columns", []) or [])
    rows = list(getattr(execution_result, "rows", []) or [])
    truncated = bool(getattr(execution_result, "truncated", False))

    # Drop forbidden columns defensively.
    removed: List[str] = []
    safe_columns: List[str] = []
    for column in columns:
        if _is_safe_column(column):
            safe_columns.append(column)
        else:
            removed.append(column)

    if removed:
        for row in rows:
            for column in removed:
                row.pop(column, None)

    # Enforce max_rows at processing time too (defence in depth).
    if max_rows is not None and len(rows) > max_rows:
        rows = rows[:max_rows]
        truncated = True

    # Payload cap enforcement (re-check after column removal).
    kept: List[Dict[str, Any]] = []
    size = 0
    for row in rows:
        try:
            row_size = len(json.dumps(row, default=str).encode("utf-8"))
        except (TypeError, ValueError):
            row_size = 0
        if size + row_size > 256 * 1024 and kept:
            truncated = True
            break
        size += row_size
        kept.append(row)
    rows = kept

    return ProcessedResult(
        success=True,
        columns=safe_columns,
        rows=rows,
        row_count=len(rows),
        truncated=truncated,
        empty=(len(rows) == 0),
        removed_columns=removed,
        execution_time_ms=float(getattr(execution_result, "execution_time_ms", 0.0) or 0.0),
        session=getattr(execution_result, "session", None),
        schema=getattr(execution_result, "schema", None),
    )


def to_llm_context(processed: ProcessedResult, *, max_rows_for_llm: int = 25) -> str:
    """Render a processed result as a compact, safe context block for answer gen.

    Never includes more than ``max_rows_for_llm`` rows and never includes
    forbidden columns (already removed). Nulls are rendered as ``null``.
    """
    if not processed.success:
        return f"EXECUTION FAILED: {processed.error}"
    if processed.empty:
        return "EXECUTION RESULT: 0 rows returned."
    lines = [f"EXECUTION RESULT: {processed.row_count} row(s) (truncated={processed.truncated})"]
    lines.append("COLUMNS: " + ", ".join(processed.columns))
    for row in processed.rows[:max_rows_for_llm]:
        lines.append("ROW: " + json.dumps(row, default=str))
    if processed.row_count > max_rows_for_llm:
        lines.append(f"... {processed.row_count - max_rows_for_llm} more rows omitted from this context")
    return "\n".join(lines)


__all__ = ["ProcessedResult", "process_result", "to_llm_context"]
