"""Schema grounding for the Text-to-SQL prototype.

Builds a :class:`~text_to_sql.models.SchemaContext` from the *already
computed* :class:`~query_understanding.models.StructuredQueryContext`:

* the session/schema comes from :class:`~query_understanding.session_resolver.SessionResolver`
  (via the router) and is never re-interpreted here;
* tables are the ones the retrieval planner grounded for the intent, filtered
  by the ChatbotDataAccess allow-list (see :mod:`text_to_sql.access_boundary`);
* intermediate tables of documented join paths are added when two endpoints
  of the path are already in the set, so a generated join does not need to
  invent a hop;
* every column, relationship, join path, rule and function carries its KB
  provenance, and verified/missing facts are distinguished instead of guessed.

If something is missing (unknown column dictionary, unresolved session, a
table withheld by the boundary) the context says so through ``missing`` /
``unverified`` / ``is_complete`` rather than filling the gap.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from jiit_chatbot.query_understanding import kb_grounding as kbg
from jiit_chatbot.query_understanding.models import StructuredQueryContext

from . import access_boundary
from .models import (
    GroundedColumn,
    GroundedFunction,
    GroundedJoinPath,
    GroundedRelationship,
    GroundedRule,
    GroundedTable,
    SchemaContext,
)

_JOIN_FUNCTION_RE = re.compile(r"\bfn_[a-z0-9_]+\b", re.IGNORECASE)

_SESSION_FOR_SCHEMA: Dict[str, str] = {"public": "2026-27", "hist": "2025-26"}


def _table_of_column(qualified_column: str) -> str:
    return qualified_column.rsplit(".", 1)[0] if "." in qualified_column else qualified_column


def _foreign_key_columns() -> Set[Tuple[str, str]]:
    """(table, column) pairs that participate in a verified FK."""
    pairs: Set[Tuple[str, str]] = set()
    for record in kbg.relationship_catalog().values():
        if record.get("_section") != "verified_foreign_keys":
            continue
        child = record.get("child")
        parent = record.get("parent")
        for column in record.get("child_cols") or []:
            pairs.add((child, column))
        for column in record.get("parent_cols") or []:
            pairs.add((parent, column))
    return pairs


def _add_join_path_intermediates(
    base_tables: Sequence[str], authorized: Dict[str, List[str]]
) -> Tuple[List[str], List[Tuple[str, str]]]:
    """Add intermediate tables of documented join paths.

    A path contributes only when every table on it is inside the read
    boundary, and only the hop between the outermost already-grounded
    endpoints is filled in. This keeps the expansion bounded and documented.
    """
    tables: List[str] = list(dict.fromkeys(base_tables))
    in_set = set(tables)
    added: List[Tuple[str, str]] = []
    for join_path_id, record in kbg.join_path_catalog().items():
        path = [p for p in (record.get("path") or []) if isinstance(p, str)]
        if len(path) < 3 or not all(p in authorized for p in path):
            continue
        matched = [index for index, table in enumerate(path) if table in in_set]
        if len(matched) < 2:
            continue
        # Expand to the full contiguous block around the matched endpoints so
        # that documented sub-paths (e.g. seasons <-> stats_summary) are
        # completed instead of leaving a dangling intermediate. Only tables
        # already inside the read boundary are ever added.
        current = set(matched)
        changed = True
        while changed:
            changed = False
            for index in list(current):
                for neighbour in (index - 1, index + 1):
                    if 0 <= neighbour < len(path) and neighbour not in current:
                        current.add(neighbour)
                        changed = True
        for index in sorted(current):
            if path[index] not in in_set:
                in_set.add(path[index])
                tables.append(path[index])
                added.append((path[index], join_path_id))
    return tables, added


def _ground_table(
    table: str,
    provenance: List[str],
    primary_keys: Dict[str, List[str]],
    foreign_key_columns: Set[Tuple[str, str]],
    missing: List[str],
    unverified: List[str],
) -> GroundedTable:
    catalog_record = kbg.table_catalog().get(table, {})
    column_records = kbg.column_dictionary().get(table) or {}

    columns: List[GroundedColumn] = []
    for name, record in column_records.items():
        pii = record.get("pii")
        verification = str(record.get("verification_status", "")).upper()
        column_provenance = ["columns/column_dictionary.json"]
        if record.get("column_id"):
            column_provenance.append(f"column:{record['column_id']}")
        if verification:
            column_provenance.append(f"verification:{verification}")
        columns.append(
            GroundedColumn(
                table=table,
                name=name,
                data_type=record.get("data_type"),
                nullable=record.get("nullable") if isinstance(record.get("nullable"), bool) else None,
                business_name=record.get("business_name"),
                pii=pii,
                is_primary_key=name in primary_keys.get(table, []),
                is_foreign_key=(table, name) in foreign_key_columns,
                sensitivity=access_boundary.classify_column(table, name, pii),
                verified=verification == "VERIFIED",
                provenance=column_provenance,
            )
        )

    if not column_records:
        message = f"no documented columns for {table} (column dictionary has no record)"
        missing.append(message)
        unverified.append(message)

    table_provenance = ["tables/table_catalog.json"]
    if columns:
        table_provenance.append("columns/column_dictionary.json")
    table_provenance.extend(provenance)

    return GroundedTable(
        name=table,
        columns=columns,
        primary_keys=list(primary_keys.get(table, [])),
        purpose=catalog_record.get("purpose", ""),
        verified=str(catalog_record.get("verification_status", "")).upper() == "VERIFIED",
        provenance=table_provenance,
    )


def _ground_relationships(tables: Sequence[str]) -> List[GroundedRelationship]:
    relationships: List[GroundedRelationship] = []
    for relationship_id in kbg.relationships_for_tables(tables):
        record = kbg.relationship_catalog().get(relationship_id, {})
        provenance = ["relationships/relationship_catalog.json"]
        if record.get("_section"):
            provenance.append(f"section:{record['_section']}")
        if record.get("source"):
            provenance.append(f"source:{record['source']}")

        if record.get("_section") == "verified_foreign_keys":
            child = record.get("child", "")
            parent = record.get("parent", "")
            child_columns = list(record.get("child_cols") or [])
            parent_columns = list(record.get("parent_cols") or [])
            predicate = " AND ".join(
                f"{child}.{left} = {parent}.{right}"
                for left, right in zip(child_columns, parent_columns)
            )
            relationships.append(
                GroundedRelationship(
                    id=relationship_id,
                    left=child,
                    right=parent,
                    left_columns=child_columns,
                    right_columns=parent_columns,
                    direction="child->parent",
                    predicate=predicate,
                    verified=True,
                    provenance=provenance,
                )
            )
        else:
            left_column = record.get("left", "")
            right_column = record.get("right", "")
            relationships.append(
                GroundedRelationship(
                    id=relationship_id,
                    left=_table_of_column(left_column),
                    right=_table_of_column(right_column),
                    left_columns=[left_column.rsplit(".", 1)[-1]] if left_column else [],
                    right_columns=[right_column.rsplit(".", 1)[-1]] if right_column else [],
                    direction="logical",
                    predicate=record.get("via", ""),
                    caveat=record.get("caveat", ""),
                    verified=False,
                    provenance=provenance + ([f"confidence:{record['confidence']}"] if record.get("confidence") else []),
                )
            )
    return relationships


def _ground_join_paths(tables: Sequence[str]) -> List[GroundedJoinPath]:
    join_paths: List[GroundedJoinPath] = []
    for join_path_id in kbg.join_paths_for_tables(tables):
        record = kbg.join_path_catalog().get(join_path_id, {})
        join_paths.append(
            GroundedJoinPath(
                id=join_path_id,
                path=list(record.get("path") or []),
                on=record.get("on", ""),
                join_type=record.get("join_type") or record.get("type", ""),
                caveat=record.get("caveat", ""),
                provenance=["relationships/relationship_catalog.json#join_paths"],
            )
        )
    return join_paths


def _ground_rules(rule_ids: Iterable[str]) -> List[GroundedRule]:
    records = kbg.business_rules()
    texts = kbg.business_rule_texts()
    rules: List[GroundedRule] = []
    for rule_id in dict.fromkeys(rule_ids):
        record = records.get(rule_id)
        if not record:
            continue
        rules.append(
            GroundedRule(
                id=rule_id,
                title=record.get("title", ""),
                text=texts.get(rule_id, ""),
                applies_to=list(record.get("applies_to") or []),
                provenance=["business_knowledge/business_rules.md"],
            )
        )
    return rules


def _ground_functions(
    function_names: Iterable[str], join_paths: Sequence[GroundedJoinPath]
) -> List[GroundedFunction]:
    names: List[str] = [name for name in function_names if name]
    for join_path in join_paths:
        names.extend(_JOIN_FUNCTION_RE.findall(join_path.on or ""))

    callable_functions = access_boundary.documented_join_functions()
    functions: List[GroundedFunction] = []
    for name in dict.fromkeys(item.lower() for item in names):
        record = kbg.function_catalog().get(name)
        if not record:
            continue
        provenance = ["functions/function_catalog.json"]
        if record.get("id"):
            provenance.append(f"function:{record['id']}")
        functions.append(
            GroundedFunction(
                name=name,
                purpose=record.get("purpose", ""),
                returns=record.get("returns", ""),
                tables=list(record.get("tables") or []),
                safety=str(record.get("safety", "")),
                callable=name in callable_functions,
                provenance=provenance,
            )
        )
    return functions


def build_schema_context(
    query_ctx: StructuredQueryContext,
    retrieved_chunk_ids: Optional[Sequence[str]] = None,
    schema_override: Optional[str] = None,
) -> SchemaContext:
    """Build the grounded, session-scoped schema context for *query_ctx*.

    ``schema_override`` is used only by the documented two-query comparison
    path: a comparison has no single schema, so each side is grounded in its
    own session boundary and validated separately. It never widens the
    allow-list or merges schemas.
    """
    session_context = query_ctx.session_context
    schema = schema_override or session_context.target_schema
    session = (
        (_SESSION_FOR_SCHEMA.get(schema, "") if schema_override else None)
        or (session_context.requested_sessions[0] if session_context.requested_sessions else "")
        or _SESSION_FOR_SCHEMA.get(schema, "")
    )

    if schema not in ("public", "hist"):
        return SchemaContext(
            session=session,
            schema="",
            is_complete=False,
            missing=["a single resolved session (2026-27 live | 2025-26 archive)"],
            notes=[f"session did not resolve to one schema: {schema!r}"],
        )

    authorized = access_boundary.allowed_tables(schema)
    plan = query_ctx.retrieval_plan
    notes: List[str] = list(plan.notes or [])

    base: List[str] = []
    withheld: List[str] = []
    for table in dict.fromkeys(plan.expected_tables or []):
        if table in authorized:
            base.append(table)
        else:
            withheld.append(table)

    if withheld:
        notes.append(
            "tables withheld by the ChatbotDataAccess boundary: " + ", ".join(sorted(withheld))
        )

    tables, intermediates = _add_join_path_intermediates(base, authorized)
    for table, join_path_id in intermediates:
        notes.append(f"added join-path intermediate {table} from {join_path_id}")

    if not tables:
        return SchemaContext(
            session=session,
            schema=schema,
            is_complete=False,
            missing=["authorized, intent-grounded tables for this question"],
            notes=notes,
        )

    missing: List[str] = []
    unverified: List[str] = []
    primary_keys = kbg.primary_keys()
    foreign_key_columns = _foreign_key_columns()

    grounded_tables = [
        _ground_table(
            table,
            authorized.get(table, []),
            primary_keys,
            foreign_key_columns,
            missing,
            unverified,
        )
        for table in tables
    ]

    relationships = _ground_relationships(tables)
    join_paths = _ground_join_paths(tables)
    rules = _ground_rules(plan.expected_rules or [])
    functions = _ground_functions(plan.expected_functions or [], join_paths)

    if retrieved_chunk_ids:
        notes.append(
            "retrieval evidence: " + ", ".join(str(cid) for cid in retrieved_chunk_ids[:8])
        )

    context = SchemaContext(
        session=session,
        schema=schema,
        tables=grounded_tables,
        relationships=relationships,
        join_paths=join_paths,
        rules=rules,
        functions=functions,
        missing=missing,
        unverified=unverified,
        notes=notes,
    )
    context.is_complete = not (missing or unverified)
    return context
