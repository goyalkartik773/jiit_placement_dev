"""Data contracts for the Text-to-SQL prototype.

Mirrors the conventions of :mod:`query_understanding.models`: dataclasses
with ``to_dict``/``to_json`` plus a module-level ``validate_*`` function that
returns a list of human-readable errors (empty == valid) and never raises.

Execution is explicitly out of scope: nothing in this package opens a
database connection or runs SQL. The preview contract below is the terminal
artifact of the prototype.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class SqlGenerationStatus(str, Enum):
    """Status of a SQL preview request."""

    GENERATED = "generated"
    CLARIFICATION_REQUIRED = "clarification_required"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Column sensitivity policy (derived by ``access_boundary.classify_column``)
# ---------------------------------------------------------------------------
#: Usable anywhere: no personal-data marker and no identity/credential name.
SENSITIVITY_SAFE = "safe"
#: Row-level PII (KB pii "high"): may appear in filters/group keys and inside
#: aggregates, but a bare projection only in an aggregate-shaped statement.
SENSITIVITY_RESTRICTED = "restricted"
#: Identity field (roll number, student name, e-mail, ...): may appear only as
#: the argument of a COUNT/SUM/AVG aggregate, never projected or filtered.
SENSITIVITY_AGGREGATE_ONLY = "aggregate_only"
#: Credentials and mail content: never referenced in any position.
SENSITIVITY_FORBIDDEN = "forbidden"

SENSITIVITY_LEVELS = (
    SENSITIVITY_SAFE,
    SENSITIVITY_RESTRICTED,
    SENSITIVITY_AGGREGATE_ONLY,
    SENSITIVITY_FORBIDDEN,
)


# ---------------------------------------------------------------------------
# Grounded schema context
# ---------------------------------------------------------------------------


@dataclass
class GroundedColumn:
    """A single column documented by the knowledge base."""

    table: str  # schema-qualified, e.g. "public.jobs"
    name: str
    data_type: Optional[str] = None
    nullable: Optional[bool] = None
    business_name: Optional[str] = None
    pii: Optional[str] = None
    is_primary_key: bool = False
    is_foreign_key: bool = False
    sensitivity: str = SENSITIVITY_SAFE
    verified: bool = True  # VERIFIED in the column dictionary
    provenance: List[str] = field(default_factory=list)

    @property
    def sensitive(self) -> bool:
        """True when the column carries any personal-data restriction."""
        return self.sensitivity != SENSITIVITY_SAFE

    def to_dict(self) -> Dict[str, Any]:
        return {
            "table": self.table,
            "name": self.name,
            "data_type": self.data_type,
            "nullable": self.nullable,
            "business_name": self.business_name,
            "pii": self.pii,
            "is_primary_key": self.is_primary_key,
            "is_foreign_key": self.is_foreign_key,
            "sensitivity": self.sensitivity,
            "sensitive": self.sensitive,
            "verified": self.verified,
            "provenance": list(self.provenance),
        }


@dataclass
class GroundedRelationship:
    """A documented FK/IR relationship with preserved direction."""

    id: str  # FK-xx / IR-xx
    left: str  # schema-qualified table (child for FKs)
    right: str  # schema-qualified table (parent for FKs)
    left_columns: List[str] = field(default_factory=list)
    right_columns: List[str] = field(default_factory=list)
    direction: str = ""  # "child->parent" for FKs, "logical" for IRs
    predicate: str = ""  # documented join predicate (IR ``via``, FK equality)
    caveat: str = ""
    verified: bool = True
    provenance: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "left": self.left,
            "right": self.right,
            "left_columns": list(self.left_columns),
            "right_columns": list(self.right_columns),
            "direction": self.direction,
            "predicate": self.predicate,
            "caveat": self.caveat,
            "verified": self.verified,
            "provenance": list(self.provenance),
        }


@dataclass
class GroundedJoinPath:
    """A documented join path including its intermediate tables."""

    id: str  # JP-xx
    path: List[str] = field(default_factory=list)  # ordered, schema-qualified
    on: str = ""  # documented predicate text
    join_type: str = ""  # "FK + logical" / "logical"
    caveat: str = ""
    provenance: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "path": list(self.path),
            "on": self.on,
            "join_type": self.join_type,
            "caveat": self.caveat,
            "provenance": list(self.provenance),
        }


@dataclass
class GroundedRule:
    """A business rule with retained provenance."""

    id: str  # R-xx
    title: str = ""
    text: str = ""
    applies_to: List[str] = field(default_factory=list)
    provenance: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "text": self.text,
            "applies_to": list(self.applies_to),
            "provenance": list(self.provenance),
        }


@dataclass
class GroundedFunction:
    """A database function with preserved catalog semantics."""

    name: str
    purpose: str = ""
    returns: str = ""
    tables: List[str] = field(default_factory=list)
    safety: str = ""
    callable: bool = False  # only documented join-predicate helpers are callable
    provenance: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "purpose": self.purpose,
            "returns": self.returns,
            "tables": list(self.tables),
            "safety": self.safety,
            "callable": self.callable,
            "provenance": list(self.provenance),
        }


@dataclass
class GroundedTable:
    """A table with its grounded columns and key metadata."""

    name: str  # schema-qualified
    columns: List[GroundedColumn] = field(default_factory=list)
    primary_keys: List[str] = field(default_factory=list)
    purpose: str = ""
    verified: bool = True
    provenance: List[str] = field(default_factory=list)

    @property
    def column_names(self) -> List[str]:
        return [c.name for c in self.columns]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "columns": [c.to_dict() for c in self.columns],
            "primary_keys": list(self.primary_keys),
            "purpose": self.purpose,
            "verified": self.verified,
            "provenance": list(self.provenance),
        }


@dataclass
class SchemaContext:
    """Verified schema context for one session-scoped query.

    ``is_complete`` is False whenever required information is missing;
    consumers must not guess past ``missing`` / ``unverified``.
    """

    session: str = ""  # "2026-27" / "2025-26"
    schema: str = ""  # "public" / "hist" — the ONLY schema SQL may reference
    tables: List[GroundedTable] = field(default_factory=list)
    relationships: List[GroundedRelationship] = field(default_factory=list)
    join_paths: List[GroundedJoinPath] = field(default_factory=list)
    rules: List[GroundedRule] = field(default_factory=list)
    functions: List[GroundedFunction] = field(default_factory=list)
    is_complete: bool = True
    missing: List[str] = field(default_factory=list)  # required-but-absent facts
    unverified: List[str] = field(default_factory=list)  # present-but-unconfirmed
    notes: List[str] = field(default_factory=list)

    # -- convenience lookups used by the validator ------------------------
    @property
    def table_names(self) -> List[str]:
        return [t.name for t in self.tables]

    def table_map(self) -> Dict[str, GroundedTable]:
        return {t.name: t for t in self.tables}

    def allowed_column_names(self, table: str) -> Dict[str, GroundedColumn]:
        """Documented, non-forbidden columns of *table* (name -> column)."""
        record = self.table_map().get(table)
        if not record:
            return {}
        return {
            c.name: c for c in record.columns if c.sensitivity != SENSITIVITY_FORBIDDEN
        }

    def sensitive_column_names(self, table: str) -> List[str]:
        record = self.table_map().get(table)
        if not record:
            return []
        return [c.name for c in record.columns if c.sensitive]

    def column_record(self, table: str, column: str, quoted: bool = False) -> Optional[GroundedColumn]:
        """Look a column up in *table* honouring PostgreSQL identifier folding.

        An unquoted identifier is folded to lower case by PostgreSQL, so the
        lookup is case-insensitive; a quoted identifier keeps its case and must
        match the documented name exactly (``"ID"`` is not the documented
        ``id`` column).
        """
        record = self.table_map().get(table)
        if not record:
            return None
        if quoted:
            for column_record in record.columns:
                if column_record.name == column:
                    return column_record
            return None
        lowered = (column or "").lower()
        for column_record in record.columns:
            if column_record.name.lower() == lowered:
                return column_record
        return None

    def relationship_pairs(self) -> Dict[frozenset, GroundedRelationship]:
        """Undirected endpoint pairs -> relationship (both directions valid)."""
        pairs: Dict[frozenset, GroundedRelationship] = {}
        for rel in self.relationships:
            pairs[frozenset({rel.left, rel.right})] = rel
        return pairs

    def join_path_pairs(self) -> Dict[frozenset, List[GroundedJoinPath]]:
        """Undirected adjacent-table pairs covered by a documented path."""
        pairs: Dict[frozenset, List[GroundedJoinPath]] = {}
        for jp in self.join_paths:
            for left, right in zip(jp.path, jp.path[1:]):
                pairs.setdefault(frozenset({left, right}), []).append(jp)
        return pairs

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session": self.session,
            "schema": self.schema,
            "tables": [t.to_dict() for t in self.tables],
            "relationships": [r.to_dict() for r in self.relationships],
            "join_paths": [j.to_dict() for j in self.join_paths],
            "rules": [r.to_dict() for r in self.rules],
            "functions": [f.to_dict() for f in self.functions],
            "is_complete": self.is_complete,
            "missing": list(self.missing),
            "unverified": list(self.unverified),
            "notes": list(self.notes),
        }

    def to_json(self, **kwargs: Any) -> str:
        kwargs.setdefault("ensure_ascii", False)
        return json.dumps(self.to_dict(), **kwargs)


# ---------------------------------------------------------------------------
# Generation / validation intermediates
# ---------------------------------------------------------------------------


@dataclass
class SqlDraft:
    """Unvalidated output of the generation step.

    ``sql`` is *never* returned to a caller unvalidated: the service only
    copies it into :class:`SqlPreviewResult` after the validator passes.
    """

    status: SqlGenerationStatus = SqlGenerationStatus.FAILED
    sql: Optional[str] = None
    assumptions: List[str] = field(default_factory=list)
    missing_context: List[str] = field(default_factory=list)
    requires_clarification: bool = False
    clarification_question: Optional[str] = None
    explanation: str = ""
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "sql": self.sql,
            "assumptions": list(self.assumptions),
            "missing_context": list(self.missing_context),
            "requires_clarification": self.requires_clarification,
            "clarification_question": self.clarification_question,
            "explanation": self.explanation,
            "notes": list(self.notes),
        }


@dataclass
class SqlUsage:
    """Tables and columns actually referenced by validated SQL."""

    tables: List[str] = field(default_factory=list)
    columns: List[str] = field(default_factory=list)  # "schema.table.column"

    def to_dict(self) -> Dict[str, Any]:
        return {"tables": list(self.tables), "columns": list(self.columns)}


# ---------------------------------------------------------------------------
# SQL preview result
# ---------------------------------------------------------------------------


@dataclass
class SqlPreviewResult:
    """Terminal response contract of the Text-to-SQL prototype.

    Follows the conceptual contract from the task, using this project's
    naming/serialization conventions (snake_case dataclass + ``to_dict``).
    """

    status: SqlGenerationStatus = SqlGenerationStatus.FAILED
    sql: Optional[str] = None
    tables_used: List[str] = field(default_factory=list)
    columns_used: List[str] = field(default_factory=list)
    session: Optional[str] = None  # resolved session, application-trusted
    schema: Optional[str] = None  # "public" / "hist", never LLM-chosen
    assumptions: List[str] = field(default_factory=list)
    missing_context: List[str] = field(default_factory=list)
    requires_clarification: bool = False
    clarification_question: Optional[str] = None
    explanation: str = ""
    validation_errors: List[str] = field(default_factory=list)
    grounding_notes: List[str] = field(default_factory=list)
    executed: bool = False  # ALWAYS False: execution is out of scope

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "sql": self.sql,
            "tables_used": list(self.tables_used),
            "columns_used": list(self.columns_used),
            "session": self.session,
            "schema": self.schema,
            "assumptions": list(self.assumptions),
            "missing_context": list(self.missing_context),
            "requires_clarification": self.requires_clarification,
            "clarification_question": self.clarification_question,
            "explanation": self.explanation,
            "validation_errors": list(self.validation_errors),
            "grounding_notes": list(self.grounding_notes),
            "executed": self.executed,
        }

    def to_json(self, **kwargs: Any) -> str:
        kwargs.setdefault("ensure_ascii", False)
        return json.dumps(self.to_dict(), **kwargs)


_VALID_STATUSES = {s.value for s in SqlGenerationStatus}


def validate_sql_preview(payload: Dict[str, Any]) -> List[str]:
    """Validate a serialized SQL preview; returns error strings ([] == ok).

    Never raises — malformed model/service output is reported, not crashed
    on, mirroring :func:`query_understanding.models.validate_structured_output`.
    """
    errors: List[str] = []
    if not isinstance(payload, dict):
        return ["output is not an object"]

    status = payload.get("status")
    if status not in _VALID_STATUSES:
        errors.append(f"invalid status: {status!r}")

    sql = payload.get("sql")
    if sql is not None and not isinstance(sql, str):
        errors.append("sql must be a string or null")

    if status == SqlGenerationStatus.GENERATED.value:
        if not isinstance(sql, str) or not sql.strip():
            errors.append("status 'generated' requires a non-empty sql string")
        if payload.get("executed") is not False:
            errors.append("executed must be false (execution is out of scope)")

    for key in ("tables_used", "columns_used", "assumptions", "missing_context",
                "validation_errors", "grounding_notes"):
        value = payload.get(key)
        if value is not None and not isinstance(value, list):
            errors.append(f"{key} must be a list")

    if not isinstance(payload.get("requires_clarification", False), bool):
        errors.append("requires_clarification must be a boolean")

    session = payload.get("session")
    if session is not None and session not in ("2026-27", "2025-26"):
        errors.append(f"session must be a known label or null: {session!r}")

    schema = payload.get("schema")
    if schema is not None and schema not in ("public", "hist"):
        errors.append(f"schema must be 'public', 'hist' or null: {schema!r}")

    if not isinstance(payload.get("executed", False), bool):
        errors.append("executed must be a boolean")

    return errors
