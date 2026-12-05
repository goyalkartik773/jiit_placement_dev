"""PostgreSQL-aware validation of generated SQL (sqlglot, no execution).

The validator is the gate between an LLM draft and any SQL preview a caller
sees. It parses with sqlglot's PostgreSQL dialect and checks, in order:

1. the text parses and is exactly one statement;
2. the statement is read-only (SELECT / set operations), with no data-modifying
   CTE and no write/DDL/session nodes anywhere in the tree;
3. every table is schema-qualified, inside the ChatbotDataAccess boundary, and
   inside the one resolved session schema;
4. no ``SELECT *`` (bare or qualified), including inside CTEs and subqueries;
5. every function is a whitelisted read-only builtin, or a documented
   join-predicate helper (e.g. ``fn_norm_company_v1`` in ``JP-04``);
6. every join is a documented relationship / join-path adjacency, has an
   ``ON`` predicate that references both sides, and never joins a derived
   table or CTE;
7. every column is documented for its table, with quoted identifiers matched
   case-sensitively and unquoted ones folded like PostgreSQL;
8. the column-sensitivity policy holds (credentials/mail content forbidden,
   identity columns only inside COUNT/SUM/AVG, row-level PII only in
   aggregate-shaped statements).

Errors are returned as stable ``code: detail`` strings. There is no
auto-repair: a failed statement is reported, never rewritten, and never run.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Set, Tuple

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from . import access_boundary
from .models import (
    SENSITIVITY_AGGREGATE_ONLY,
    SENSITIVITY_FORBIDDEN,
    SENSITIVITY_RESTRICTED,
    SchemaContext,
    SqlUsage,
)

DIALECT = "postgres"

_SELECT_LIKE = (exp.Select, exp.Union, exp.Except, exp.Intersect)

#: Nodes that must never appear anywhere (including inside a CTE body).
_FORBIDDEN_NODE_NAMES: Set[str] = {
    "Insert",
    "Update",
    "Delete",
    "Merge",
    "Create",
    "Drop",
    "Alter",
    "AlterColumn",
    "AddConstraint",
    "DropConstraint",
    "Grant",
    "Revoke",
    "TruncateTable",
    "Truncate",
    "Execute",
    "Copy",
    "Transaction",
    "Commit",
    "Rollback",
    "Set",
    "Use",
    "Command",
    "Into",  # SELECT ... INTO creates a table
    "Lock",  # SELECT ... FOR UPDATE takes row locks
    "Analyze",
    "Vacuum",
    "LoadData",
}

#: Aggregate functions (used for the "aggregate-shaped statement" test).
_AGGREGATE_CLASSES: Set[str] = {
    "Count",
    "Sum",
    "Avg",
    "Min",
    "Max",
    "ArrayAgg",
    "GroupConcat",
    "Median",
    "Stddev",
    "StddevPop",
    "Variance",
    "VariancePop",
    "Corr",
    "RegrCount",
    "LogicalAnd",
    "LogicalOr",
}

#: Aggregates that only ever return a number, so an identity column may be
#: passed to them without exposing the individual value.
_AGGREGATE_ONLY_WRAPPERS: Set[str] = {"Count", "Sum", "Avg"}

#: Read-only builtins that sqlglot parses into typed expression classes.
_SAFE_FUNCTION_CLASSES: Set[str] = {
    "Abs",
    "ArrayAgg",
    "Avg",
    "Case",
    "Cast",
    "Ceil",
    "Coalesce",
    "Corr",
    "Count",
    "CumeDist",
    "CurrentDate",
    "CurrentTime",
    "CurrentTimestamp",
    "DateBin",
    "DenseRank",
    "Extract",
    "FirstValue",
    "Floor",
    "Greatest",
    "GroupConcat",
    "If",
    "Initcap",
    "Lag",
    "LastValue",
    "Lead",
    "Least",
    "Left",
    "Length",
    "LogicalAnd",
    "LogicalOr",
    "Lower",
    "Max",
    "Median",
    "Min",
    "NthValue",
    "Ntile",
    "Nullif",
    "PercentRank",
    "PercentileCont",
    "Pow",
    "Rank",
    "RegrCount",
    "RegexpILike",
    "RegexpLike",
    "RegexpReplace",
    "Replace",
    "Right",
    "Round",
    "RowNumber",
    "SplitPart",
    "Stddev",
    "StddevPop",
    "StrPosition",
    "StrToDate",
    "StrToTime",
    "Substring",
    "Sum",
    "TimeToStr",
    "TimestampTrunc",
    "Trim",
    "Upper",
    "Variance",
    "VariancePop",
    "WidthBucket",
}

#: Read-only builtins that sqlglot leaves as ``Anonymous`` (lower-cased here).
_SAFE_ANONYMOUS_FUNCTIONS: Set[str] = {
    "abs",
    "age",
    "array_agg",
    "avg",
    "btrim",
    "cast",
    "ceil",
    "char_length",
    "coalesce",
    "concat",
    "concat_ws",
    "corr",
    "count",
    "cume_dist",
    "current_date",
    "current_time",
    "current_timestamp",
    "date_bin",
    "date_part",
    "date_trunc",
    "dense_rank",
    "exp",
    "extract",
    "first_value",
    "floor",
    "greatest",
    "initcap",
    "lag",
    "last_value",
    "lead",
    "least",
    "left",
    "length",
    "ln",
    "localtime",
    "localtimestamp",
    "log",
    "lower",
    "ltrim",
    "max",
    "min",
    "mod",
    "now",
    "nth_value",
    "ntile",
    "nullif",
    "percent_rank",
    "position",
    "power",
    "rank",
    "regexp_replace",
    "replace",
    "right",
    "round",
    "row_number",
    "rtrim",
    "sign",
    "split_part",
    "sqrt",
    "stddev",
    "stddev_pop",
    "strpos",
    "string_agg",
    "substr",
    "substring",
    "sum",
    "to_char",
    "to_date",
    "to_timestamp",
    "trim",
    "trunc",
    "upper",
    "var_pop",
    "variance",
    "width_bucket",
}

#: Explicitly named side-effecting / export / file-system / session functions.
_DANGEROUS_FUNCTIONS: Set[str] = {
    "nextval",
    "setval",
    "currval",
    "lo_import",
    "lo_export",
    "lo_unlink",
    "lo_create",
    "dblink",
    "dblink_exec",
    "pg_read_file",
    "pg_read_binary_file",
    "pg_ls_dir",
    "pg_sleep",
    "pg_sleep_for",
    "pg_sleep_until",
    "pg_terminate_backend",
    "pg_cancel_backend",
    "pg_reload_conf",
    "pg_rotate_logfile",
    "pg_export_snapshot",
    "pg_promote",
    "current_setting",
    "set_config",
    "query_to_xml",
    "query_to_xmlschema",
    "cursor_to_xml",
    "table_to_xml",
    "schema_to_xml",
    "database_to_xml",
}

#: Schema-qualified column references (``public.jobs.id``) carry the schema in
#: ``Column.db``; helper maps the qualifier to a scope key.
ScopeEntry = Tuple[str, object]  # ("table", table_key) | ("derived", outputs|None)


# ---------------------------------------------------------------------------
# Small AST helpers
# ---------------------------------------------------------------------------


def _dedupe(items: Sequence[str]) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _unwrap_root(node: exp.Expression) -> exp.Expression:
    """Strip parentheses/subquery wrappers around the statement root."""
    guard = 0
    while isinstance(node, exp.Subquery) and guard < 16:
        node = node.this
        guard += 1
    return node


def _identifier_quoted(identifier: object) -> bool:
    return bool(getattr(identifier, "quoted", False))


def _table_key(table: exp.Table) -> str:
    """Lower-case unquoted identifiers, keep quoted ones (PostgreSQL folding)."""
    name = table.name or ""
    db = table.db or ""
    name_identifier = table.this
    db_identifier = table.args.get("db")
    name_key = name if _identifier_quoted(name_identifier) else name.lower()
    db_key = db if _identifier_quoted(db_identifier) else db.lower()
    return f"{db_key}.{name_key}" if db_key else name_key


def _table_name_key(table: exp.Table) -> str:
    name = table.name or ""
    return name if _identifier_quoted(table.this) else name.lower()


def _column_name(column: exp.Column) -> str:
    return column.name or ""


def _column_quoted(column: exp.Column) -> bool:
    return _identifier_quoted(column.this)


def _qualifier_quoted(column: exp.Column) -> bool:
    return _identifier_quoted(column.args.get("table"))


def _name_in(names: Set[str], name: str, quoted: bool) -> bool:
    if quoted:
        return name in names
    lowered = name.lower()
    return any(candidate.lower() == lowered for candidate in names)


def _output_names(node: exp.Expression) -> Optional[Set[str]]:
    """Output column names of a derived relation, or ``None`` if unknowable."""
    node = _unwrap_root(node)
    if isinstance(node, exp.Select):
        names: Set[str] = set()
        for item in node.expressions or []:
            if isinstance(item, exp.Alias):
                names.add(item.alias)
            elif isinstance(item, exp.Column):
                if isinstance(item.this, exp.Star):
                    return None
                names.add(item.name)
            elif isinstance(item, exp.Star):
                return None
            else:
                return None
        return names
    if isinstance(node, (exp.Union, exp.Except, exp.Intersect)):
        return _output_names(node.left)
    return None


def _derived_outputs(root: exp.Expression) -> Dict[str, Optional[Set[str]]]:
    """CTE/subquery alias -> output names (``None`` when not verifiable)."""
    out: Dict[str, Optional[Set[str]]] = {}
    for cte in root.find_all(exp.CTE):
        alias = (cte.alias or "").lower()
        if alias:
            out[alias] = _output_names(cte.this)
    for subquery in root.find_all(exp.Subquery):
        alias = (subquery.alias or "").lower()
        if alias:
            out[alias] = _output_names(subquery.this)
    return out


def _build_scope(
    select: exp.Select, derived: Dict[str, Optional[Set[str]]]
) -> Dict[str, ScopeEntry]:
    """alias/table-name -> relation, for one SELECT scope."""
    scope: Dict[str, ScopeEntry] = {}
    nodes: List[exp.Expression] = []
    from_ = select.args.get("from_") or select.args.get("from")
    if from_ is not None:
        if isinstance(from_.this, exp.Expression):
            nodes.append(from_.this)
        for extra in from_.args.get("expressions") or []:
            if isinstance(extra, exp.Expression):
                nodes.append(extra)
    for join in select.args.get("joins") or []:
        if isinstance(join.this, exp.Expression):
            nodes.append(join.this)

    for node in nodes:
        if isinstance(node, exp.Subquery):
            alias = (node.alias or "").lower()
            if alias:
                scope[alias] = ("derived", _output_names(node.this))
            continue
        if not isinstance(node, exp.Table):
            continue
        alias = (node.alias or "").lower()
        if node.db:
            scope[alias or _table_name_key(node)] = ("table", _table_key(node))
        else:
            name_key = _table_name_key(node)
            if name_key in derived:
                scope[alias or name_key] = ("derived", derived[name_key])
    return scope


def _own_columns(select: exp.Select) -> List[exp.Column]:
    """Columns belonging to this SELECT (nested scopes pruned)."""
    columns: List[exp.Column] = []

    def walk(node: exp.Expression) -> None:
        for value in node.args.values():
            values = value if isinstance(value, list) else [value]
            for item in values:
                if not isinstance(item, exp.Expression):
                    continue
                if isinstance(item, exp.Select) or isinstance(item, (exp.Union, exp.Except, exp.Intersect)):
                    continue
                if isinstance(item, exp.Column):
                    columns.append(item)
                walk(item)

    walk(select)
    return columns


def _is_aggregate_shaped(select: exp.Select) -> bool:
    if select.args.get("group"):
        return True
    for item in select.expressions or []:
        for func in item.find_all(exp.Func):
            if type(func).__name__ in _AGGREGATE_CLASSES:
                return True
    return False


def _nearest_function(column: exp.Column) -> Optional[exp.Expression]:
    node = column.parent
    guard = 0
    while node is not None and guard < 64:
        if isinstance(node, exp.Func):
            return node
        node = node.parent
        guard += 1
    return None


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------


def _check_forbidden_nodes(root: exp.Expression, errors: List[str]) -> None:
    found: List[str] = []
    for node in root.walk():
        name = type(node).__name__
        if name in _FORBIDDEN_NODE_NAMES and name not in found:
            found.append(name)
    for name in found:
        errors.append(f"forbidden_statement: {name} (read-only SELECT statements only)")


def _check_tables(
    root: exp.Expression,
    schema_ctx: SchemaContext,
    derived: Dict[str, Optional[Set[str]]],
    errors: List[str],
    usage: SqlUsage,
) -> None:
    for table in root.find_all(exp.Table):
        if isinstance(table.this, exp.Func):
            errors.append("table_function_not_allowed: functions in FROM are not generated by this prototype")
            continue

        if not table.db:
            if _table_name_key(table) in derived:
                continue  # CTE / derived reference
            errors.append(f"unqualified_table: {table.name or table.sql()!r} must be schema-qualified")
            continue

        key = _table_key(table)
        if access_boundary.is_system_schema(key):
            errors.append(f"system_catalog: {key} is outside the chatbot data boundary")
            continue

        if key in schema_ctx.table_names:
            usage.tables.append(key)
            continue

        classification = access_boundary.classify_table(key)
        if classification == "prohibited":
            errors.append(f"prohibited_table: {key} is in the strict-refusal part of the read boundary")
        elif classification == "unknown":
            errors.append(f"unknown_table: {key} is not documented in the knowledge base")
        elif key.partition(".")[0] != schema_ctx.schema:
            errors.append(
                f"cross_session_table: {key} belongs to another session "
                f"(session {schema_ctx.session or '?'} -> schema {schema_ctx.schema})"
            )
        else:
            errors.append(
                f"table_not_grounded: {key} is authorized but was not grounded for this question"
            )


def _check_select_star(root: exp.Expression, errors: List[str]) -> None:
    for select in root.find_all(exp.Select):
        for item in select.expressions or []:
            target = item.this if isinstance(item, exp.Alias) else item
            if isinstance(target, exp.Star) or (
                isinstance(target, exp.Column) and isinstance(target.this, exp.Star)
            ):
                errors.append("select_star: SELECT * is not allowed; list columns explicitly")
                break


def _check_functions(root: exp.Expression, schema_ctx: SchemaContext, errors: List[str]) -> None:
    documented = {
        function.name.lower() for function in schema_ctx.functions if function.callable
    }
    for function in root.find_all(exp.Func):
        class_name = type(function).__name__
        # sqlglot 30 models boolean connectors (AND/OR) as ``exp.Func``
        # subclasses. They are operators, not function calls, and must not be
        # subject to the read-only function allow-list (evaluation-discovered
        # defect: 8 baseline queries were wrongly rejected).
        if class_name in {"And", "Or"}:
            continue
        if class_name == "Anonymous":
            name = (function.name or "").lower()
            if name in _SAFE_ANONYMOUS_FUNCTIONS or name in documented:
                continue
            if name in _DANGEROUS_FUNCTIONS or name.startswith("pg_"):
                errors.append(f"dangerous_function: {name} is not permitted")
            elif name.startswith("fn_"):
                errors.append(
                    f"database_function_not_allowed: {name} (function-call generation is out of scope; "
                    "only documented join-predicate helpers may be called)"
                )
            else:
                errors.append(f"function_not_allowed: {name} is not in the read-only whitelist")
        elif class_name in _SAFE_FUNCTION_CLASSES or class_name.lower() in documented:
            continue
        else:
            errors.append(
                f"function_not_allowed: {class_name} is not in the read-only whitelist"
            )


def _documented_pairs(schema_ctx: SchemaContext) -> Set[frozenset]:
    pairs: Set[frozenset] = set()
    for relationship in schema_ctx.relationships:
        pairs.add(frozenset({relationship.left, relationship.right}))
    for join_path in schema_ctx.join_paths:
        for left, right in zip(join_path.path, join_path.path[1:]):
            pairs.add(frozenset({left, right}))
    return pairs


def _real_table_key(
    node: Optional[exp.Expression], derived: Dict[str, Optional[Set[str]]]
) -> Optional[str]:
    if isinstance(node, exp.Table):
        if not node.db:
            return None if _table_name_key(node) in derived else None
        return _table_key(node)
    return None


def _check_joins(
    root: exp.Expression,
    schema_ctx: SchemaContext,
    scopes: Dict[int, Dict[str, ScopeEntry]],
    derived: Dict[str, Optional[Set[str]]],
    errors: List[str],
) -> None:
    documented = _documented_pairs(schema_ctx)

    for select in root.find_all(exp.Select):
        joins = select.args.get("joins") or []
        if not joins:
            continue
        from_ = select.args.get("from_") or select.args.get("from")
        left_key = _real_table_key(getattr(from_, "this", None), derived)
        scope = scopes.get(id(select), {})

        for join in joins:
            on = join.args.get("on")
            kind = str(join.args.get("kind") or "").upper()
            right_key = _real_table_key(join.this, derived)

            if on is None or kind == "CROSS":
                errors.append(
                    "implicit_join: JOIN without a documented ON predicate "
                    "(comma/CROSS joins are refused)"
                )
                left_key = right_key or left_key
                continue
            if left_key is None or right_key is None:
                errors.append(
                    "derived_table_join: joins against a derived table or CTE are not documented"
                )
                left_key = right_key or left_key
                continue

            if frozenset({left_key, right_key}) not in documented:
                errors.append(
                    f"undocumented_join: {left_key} JOIN {right_key} is not a documented "
                    "relationship or join-path step"
                )
            else:
                referenced: Set[str] = set()
                for column in on.find_all(exp.Column):
                    resolved, _error = _resolve_column(column, scope, schema_ctx)
                    if resolved:
                        referenced.add(resolved)
                if not {left_key, right_key}.issubset(referenced):
                    errors.append(
                        f"join_predicate_missing_side: {left_key} JOIN {right_key} must "
                        "reference both sides in ON"
                    )
            left_key = right_key


def _resolve_column(
    column: exp.Column,
    scope: Dict[str, ScopeEntry],
    schema_ctx: SchemaContext,
    aliases: Optional[Set[str]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Resolve a column to ``(table_key, error)``; ``(None, None)`` = derived ok.

    ``aliases`` are output-column aliases of the enclosing SELECT, which
    PostgreSQL permits in ``GROUP BY``/``ORDER BY``; an alias match resolves
    to derived-output (None, None) so it is never treated as a base column.
    """
    name = _column_name(column)
    quoted = _column_quoted(column)
    qualifier = column.table or ""

    if qualifier:
        qualifier_key = qualifier if _qualifier_quoted(column) else qualifier.lower()
        entry = scope.get(qualifier_key)
        if entry is None:
            return None, f"unknown_alias: {qualifier}"
        kind, payload = entry
        if kind == "derived":
            outputs = payload  # type: ignore[assignment]
            if outputs is None:
                return None, f"cannot_verify_column: {qualifier}.{name} (derived columns unknown)"
            if _name_in(outputs, name, quoted):  # type: ignore[arg-type]
                return None, None
            return None, f"unknown_column: {qualifier}.{name}"
        return payload, None  # type: ignore[return-value]

    # Output alias of the enclosing SELECT (GROUP BY/ORDER BY may reference it).
    if aliases and _name_in(aliases, name, quoted):
        return None, None

    candidates: List[str] = []
    for kind, payload in scope.values():
        if kind != "table":
            continue
        table_key = payload  # type: ignore[assignment]
        if schema_ctx.column_record(table_key, name, quoted=quoted) and table_key not in candidates:
            candidates.append(table_key)

    if len(candidates) == 1:
        return candidates[0], None
    if len(candidates) > 1:
        return None, f"ambiguous_column: {name} exists in {', '.join(sorted(candidates))}"

    known_derived = [payload for kind, payload in scope.values() if kind == "derived" and payload is not None]
    if any(_name_in(payload, name, quoted) for payload in known_derived):  # type: ignore[arg-type]
        return None, None
    if any(kind == "derived" and payload is None for kind, payload in scope.values()):
        return None, f"cannot_verify_column: {name} (derived columns unknown)"
    return None, f"unknown_column: {name}"


def _in_join_equality(column: exp.Column) -> bool:
    """True when *column* appears in a column-to-column JOIN ON equality predicate."""
    eq_node: Optional[exp.EQ] = None
    cur = column.parent
    while cur is not None:
        if isinstance(cur, exp.EQ) and eq_node is None:
            eq_node = cur
        if isinstance(cur, exp.Join):
            return (
                eq_node is not None
                and isinstance(eq_node.left, exp.Column)
                and isinstance(eq_node.right, exp.Column)
            )
        if isinstance(cur, exp.Select):
            return False
        cur = cur.parent
    return False


def _has_company_filter(root: exp.Expression) -> bool:
    """True when the query scopes to a company, job, student identifier, or placement mapping.

    Accepts company-scoped filters (company, company_name, job_id, etc.) and also
    student-identity-scoped filters (student_name, student_roll_no, enrollment_number)
    which are equally valid for look-up queries like "Did Jane Doe get placed?".
    """
    _SCOPE_COLS = {
        "company", "company_name", "company_id", "job_id", "sysjobuuid",
        # student-identity scoping (look-up queries)
        "student_name", "student_roll_no", "roll_no", "enrollment_number",
    }
    for col in root.find_all(exp.Column):
        name = (col.name or "").lower()
        if name in _SCOPE_COLS:
            parent = col.parent
            while parent is not None:
                if isinstance(parent, (exp.Where, exp.Join, exp.Having)):
                    return True
                parent = parent.parent
    return False


def _check_columns(
    root: exp.Expression,
    schema_ctx: SchemaContext,
    scopes: Dict[int, Dict[str, ScopeEntry]],
    errors: List[str],
    usage: SqlUsage,
) -> None:
    has_company_scope = _has_company_filter(root)
    for select in root.find_all(exp.Select):
        scope = scopes.get(id(select), {})
        projection_ids: Set[int] = set()
        aliases: Set[str] = set()
        for item in select.expressions or []:
            if isinstance(item, exp.Column):
                projection_ids.add(id(item))
            if isinstance(item, exp.Alias):
                aliases.add(item.alias)
            for column in item.find_all(exp.Column):
                projection_ids.add(id(column))
        aggregate_shaped = _is_aggregate_shaped(select)

        for column in _own_columns(select):
            table_key, error = _resolve_column(column, scope, schema_ctx, aliases)
            if error:
                errors.append(error)
                continue
            if table_key is None:
                continue  # verified against a derived relation

            record = schema_ctx.column_record(table_key, _column_name(column), quoted=_column_quoted(column))
            if record is None:
                errors.append(f"unknown_column: {table_key}.{_column_name(column)}")
                continue

            if record.sensitivity == SENSITIVITY_FORBIDDEN:
                errors.append(
                    f"forbidden_column: {table_key}.{record.name} carries credentials or "
                    "mail content and is never selectable"
                )
                continue

            if record.sensitivity == SENSITIVITY_AGGREGATE_ONLY:
                wrapper = _nearest_function(column)
                inside_agg = wrapper is not None and type(wrapper).__name__ in _AGGREGATE_ONLY_WRAPPERS
                is_placement_roster = has_company_scope and table_key in (
                    "public.job_placed_students",
                    "public.student_branch_campus",
                    "hist.placed_students",
                    "public.shortlist_students",
                    "public.student_placement_events",
                ) and record.name.lower() in {
                    "student_name",
                    "student_roll_no",
                    "roll_no",
                    "enrollment_number",
                    "name",
                }
                if not inside_agg and not _in_join_equality(column) and not is_placement_roster:
                    errors.append(
                        f"pii_column_not_aggregated: {table_key}.{record.name} is an identity "
                        "field; it may only appear inside COUNT/SUM/AVG"
                    )
                    continue
            elif record.sensitivity == SENSITIVITY_RESTRICTED and id(column) in projection_ids:
                wrapper = _nearest_function(column)
                inside_aggregate = (
                    wrapper is not None and type(wrapper).__name__ in _AGGREGATE_CLASSES
                )
                is_placement_roster = has_company_scope and table_key in (
                    "public.job_placed_students",
                    "public.student_branch_campus",
                    "hist.placed_students",
                    "public.shortlist_students",
                    "public.student_placement_events",
                ) and record.name.lower() in {
                    "student_name",
                    "student_roll_no",
                    "roll_no",
                    "enrollment_number",
                    "company_name",
                    "company",
                    "branch",
                    "campus",
                    "role",
                    "package_lpa",
                    "placed_at",
                    "name",
                    "event_type",
                    "normalized_status",
                    "stage",
                    "event_date",
                }
                if not inside_aggregate and not aggregate_shaped and not is_placement_roster:
                    errors.append(
                        f"restricted_column_needs_aggregate: {table_key}.{record.name} is "
                        "row-level personal data and may only be projected in an "
                        "aggregate-shaped statement"
                    )
                    continue

            usage.columns.append(f"{table_key}.{record.name}")


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def validate_sql(sql: str, schema_ctx: SchemaContext) -> Tuple[List[str], SqlUsage]:
    """Validate *sql* against *schema_ctx*; return ``(errors, usage)``.

    ``errors == []`` means the statement passed every check; ``usage`` then
    lists the tables and columns actually referenced. Nothing is executed and
    nothing is rewritten.
    """
    usage = SqlUsage()

    if not isinstance(sql, str) or not sql.strip():
        return ["parse_error: empty SQL"], usage

    try:
        parsed = sqlglot.parse(sql, read=DIALECT)
    except ParseError as exc:
        detail = str(exc).strip().splitlines()[0][:240] if str(exc).strip() else "syntax error"
        return [f"parse_error: {detail}"], usage

    statements = [node for node in parsed if node is not None]
    if not statements:
        return ["parse_error: empty statement"], usage
    if len(statements) > 1:
        return [f"multi_statement: {len(statements)} statements (exactly one is allowed)"], usage

    root = _unwrap_root(statements[0])
    if not isinstance(root, _SELECT_LIKE):
        return [f"not_select_only: {type(root).__name__} (SELECT statements only)"], usage

    errors: List[str] = []
    _check_forbidden_nodes(root, errors)

    derived = _derived_outputs(root)
    scopes = {id(select): _build_scope(select, derived) for select in root.find_all(exp.Select)}

    _check_tables(root, schema_ctx, derived, errors, usage)
    _check_select_star(root, errors)
    _check_functions(root, schema_ctx, errors)
    _check_joins(root, schema_ctx, scopes, derived, errors)
    _check_columns(root, schema_ctx, scopes, errors, usage)

    usage.tables = sorted(set(usage.tables))
    usage.columns = sorted(set(usage.columns))
    return _dedupe(errors), usage
