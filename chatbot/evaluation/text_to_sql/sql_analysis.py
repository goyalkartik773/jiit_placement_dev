"""Read-only SQL structure extraction for evaluation metrics.

``sqlglot`` only *parses* text into a tree here — nothing in this module
executes SQL, opens a connection or rewrites a statement. The extracted
structure (tables, columns, join edges, aggregates, WHERE columns) is what
the metrics compare against the benchmark's hand-authored expectations, so
accuracy comes from parsed structure, never from string matching.

Identifier handling follows PostgreSQL folding: unquoted identifiers are
compared case-insensitively (documented KB names are lower case).
"""

from __future__ import annotations

from itertools import combinations
from typing import Any, Dict, Optional, Set

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

DIALECT = "postgres"

#: Aggregate functions the metric layer recognises (lower-case class names).
AGGREGATE_CLASSES = {
    "count": "count",
    "sum": "sum",
    "avg": "avg",
    "min": "min",
    "max": "max",
    "median": "median",
    "arrayagg": "arrayagg",
    "stddev": "stddev",
    "variance": "variance",
}
_ANONYMOUS_AGGREGATES = {"median", "percentile_cont", "percentile_disc", "corr", "stddev", "variance"}


def _table_key(table: exp.Table) -> Optional[str]:
    """``schema.table`` for a real table, ``None`` for CTE/derived/unqualified."""
    if not table.db:
        return None
    return f"{table.db}.{table.name}".lower()


def _empty_result() -> Dict[str, Any]:
    return {
        "parse_ok": False,
        "parse_error": None,
        "statement_type": None,
        "tables": [],
        "columns": [],
        "unattributed_columns": [],
        "join_edges": [],
        "implicit_join": False,
        "aggregates": [],
        "count_distinct": False,
        "has_where": False,
        "where_columns": [],
        "has_group_by": False,
        "group_columns": [],
        "has_order_by": False,
        "order_columns": [],
    }


def analyze(sql: Optional[str]) -> Dict[str, Any]:
    """Parse *sql* and return its structure. Never raises, never executes."""
    out = _empty_result()
    if not isinstance(sql, str) or not sql.strip():
        out["parse_error"] = "empty SQL"
        return out

    try:
        statements = [node for node in sqlglot.parse(sql, read=DIALECT) if node is not None]
    except ParseError as exc:
        first = str(exc).strip().splitlines()[0][:200] if str(exc).strip() else "syntax error"
        out["parse_error"] = first
        return out

    if not statements:
        out["parse_error"] = "empty statement"
        return out
    if len(statements) > 1:
        out["parse_error"] = f"{len(statements)} statements"
        return out

    root = statements[0]
    out["parse_ok"] = True
    out["statement_type"] = type(root).__name__

    # -- table inventory + alias map ---------------------------------------
    alias_map: Dict[str, str] = {}
    real_tables: Set[str] = set()
    for table in root.find_all(exp.Table):
        key = _table_key(table)
        if key is None:
            continue
        real_tables.add(key)
        alias_map[(table.alias or table.name).lower()] = key
        alias_map[table.name.lower()] = key

    def attribute(column: exp.Column) -> Optional[str]:
        qualifier = (column.table or "").lower()
        db = (column.db or "").lower()
        if db and qualifier:
            return f"{db}.{qualifier}".lower()
        if qualifier:
            return alias_map.get(qualifier)
        if len(real_tables) == 1:
            return next(iter(real_tables))
        return None

    # -- projections and every referenced column ---------------------------
    columns: Set[str] = set()
    unattributed: Set[str] = set()
    for column in root.find_all(exp.Column):
        name = (column.name or "").lower()
        if not name or name == "*":
            continue
        key = attribute(column)
        if key:
            columns.add(f"{key}.{name}")
        else:
            unattributed.add(name)

    # -- aggregates ---------------------------------------------------------
    aggregates: Set[str] = set()
    count_distinct = False
    for node in root.find_all(exp.Func):
        class_name = type(node).__name__
        lowered = class_name.lower()
        if lowered in AGGREGATE_CLASSES:
            aggregates.add(AGGREGATE_CLASSES[lowered])
            if class_name == "Count" and node.args.get("distinct"):
                count_distinct = True
        elif class_name == "Anonymous" and (node.name or "").lower() in _ANONYMOUS_AGGREGATES:
            aggregates.add((node.name or "").lower())

    # -- join edges ---------------------------------------------------------
    edges: Set[tuple] = set()
    implicit_join = False
    for join in root.find_all(exp.Join):
        on = join.args.get("on")
        if on is None:
            implicit_join = True
            continue
        sides: Set[str] = set()
        for column in on.find_all(exp.Column):
            key = attribute(column)
            if key:
                sides.add(key)
        if len(sides) >= 2:
            for left, right in combinations(sorted(sides), 2):
                edges.add((left, right))
        elif len(sides) == 1:
            # predicate mentions only one side (e.g. ON t.a = t.a)
            edges.add((next(iter(sides)), "?"))

    # -- WHERE / GROUP BY / ORDER BY column names --------------------------
    where_names: Set[str] = set()
    for where in root.find_all(exp.Where):
        for column in where.find_all(exp.Column):
            name = (column.name or "").lower()
            if name and name != "*":
                where_names.add(name)

    def clause_names(exp_cls: type) -> Set[str]:
        names: Set[str] = set()
        for clause in root.find_all(exp_cls):
            for column in clause.find_all(exp.Column):
                name = (column.name or "").lower()
                if name and name != "*":
                    names.add(name)
        return names

    out.update(
        {
            "tables": sorted(real_tables),
            "columns": sorted(columns),
            "unattributed_columns": sorted(unattributed),
            "join_edges": [list(edge) for edge in sorted(edges)],
            "implicit_join": implicit_join,
            "aggregates": sorted(aggregates),
            "count_distinct": count_distinct,
            "has_where": bool(list(root.find_all(exp.Where))),
            "where_columns": sorted(where_names),
            "has_group_by": bool(list(root.find_all(exp.Group))),
            "group_columns": sorted(clause_names(exp.Group)),
            "has_order_by": bool(list(root.find_all(exp.Order))),
            "order_columns": sorted(clause_names(exp.Order)),
        }
    )
    return out
