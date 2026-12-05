"""Read-only grounding helpers over the database knowledge base (DKB).

Every query-understanding stage that needs schema facts (tables, domains,
join paths, inferred relationships, functions, business rules, canonical
intents) reads them from here. Nothing in this module writes to the KB and
nothing executes SQL: it only parses the static JSON/Markdown artifacts under
``chatbot/database-knowledge-base/``.

The helpers are cached because the KB is immutable during a process lifetime.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Dict, Iterable, List, Optional, Set, Tuple

from ..core import paths
from .models import IntentCategory

# Single source of truth: :mod:`jiit_chatbot.core.paths`
KB_ROOT = paths.KNOWLEDGE_BASE_ROOT

# ---------------------------------------------------------------------------
# Session <-> schema contract
# ---------------------------------------------------------------------------

#: Academic session -> schema holding that session. Documented in
#: docs/system-audit/SESSION_ARCHITECTURE.md and the KB overview.
SESSION_SCHEMA: Dict[str, str] = {
    "2025-26": "hist",
    "2026-27": "public",
    "2027-28": "unsupported",
}

#: public table -> archive table. Only pairs that actually exist are listed.
#: The archive uses different names for some tables (job_eligibility, etc.).
#: Source: tables/table_catalog.json (`hist` schema) + join_paths JP-10/JP-11.
PUBLIC_TO_ARCHIVE_TABLE: Dict[str, str] = {
    "public.jobs": "hist.jobs",
    "public.companies": "hist.companies",
    "public.offers": "hist.offers",
    "public.offer_students": "hist.placed_students",
    "public.job_placed_students": "hist.placed_students",
    "public.jobeligibilities": "hist.job_eligibility",
    "public.jobeligibilitycourses": "hist.job_eligibility_courses",
}

# ---------------------------------------------------------------------------
# Intent id -> high-level category
# ---------------------------------------------------------------------------
# The KB gives every canonical intent a name but not this product taxonomy.
# This mapping is therefore an explicit, reviewed projection of the KB intent
# list onto the router's coarse categories. It does not add new capabilities.
INTENT_ID_TO_CATEGORY: Dict[str, IntentCategory] = {
    "INT-001": IntentCategory.JOB_OPPORTUNITIES,
    "INT-002": IntentCategory.JOB_OPPORTUNITIES,
    "INT-003": IntentCategory.PACKAGE_ANALYSIS,
    "INT-004": IntentCategory.APPLICATION_DEADLINE,
    "INT-005": IntentCategory.ELIGIBILITY,
    "INT-006": IntentCategory.ELIGIBILITY,
    "INT-007": IntentCategory.COMPANY_INFO,
    "INT-008": IntentCategory.STUDENT_PLACEMENT_INFO,
    "INT-009": IntentCategory.STUDENT_PLACEMENT_INFO,
    "INT-010": IntentCategory.STUDENT_PLACEMENT_INFO,
    "INT-011": IntentCategory.PLACEMENT_STATISTICS,
    "INT-012": IntentCategory.BRANCH_ANALYSIS,
    "INT-013": IntentCategory.PACKAGE_ANALYSIS,
    "INT-014": IntentCategory.PLACEMENT_STATISTICS,
    "INT-015": IntentCategory.GENERAL_INFO,
    "INT-016": IntentCategory.GENERAL_INFO,
    "INT-017": IntentCategory.GENERAL_INFO,
    "INT-018": IntentCategory.STUDENT_PLACEMENT_INFO,
    "INT-019": IntentCategory.STUDENT_PLACEMENT_INFO,
    "INT-020": IntentCategory.GENERAL_INFO,
    "INT-021": IntentCategory.COMPANY_INFO,
    "INT-022": IntentCategory.COMPANY_INFO,
    "INT-023": IntentCategory.COMPANY_INFO,
    "INT-024": IntentCategory.HISTORICAL_DATA,
    "INT-025": IntentCategory.HISTORICAL_DATA,
    "INT-026": IntentCategory.HISTORICAL_DATA,
    "INT-027": IntentCategory.HISTORICAL_DATA,
    "INT-028": IntentCategory.HISTORICAL_DATA,
    "INT-029": IntentCategory.HISTORICAL_DATA,
    "INT-030": IntentCategory.SESSION_COMPARISON,
    "INT-031": IntentCategory.GENERAL_INFO,
    "INT-032": IntentCategory.GENERAL_INFO,
    "INT-033": IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
    "INT-034": IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
    "INT-035": IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
    "INT-036": IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
    "INT-037": IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
    "INT-038": IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
    "INT-039": IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
}

#: Coarse category -> canonical intent used when only a category is known.
#: These are the default examples for each family and are validated lazily.
CATEGORY_DEFAULT_INTENT: Dict[IntentCategory, str] = {
    IntentCategory.JOB_OPPORTUNITIES: "INT-001",
    IntentCategory.PACKAGE_ANALYSIS: "INT-013",
    IntentCategory.APPLICATION_DEADLINE: "INT-004",
    IntentCategory.ELIGIBILITY: "INT-005",
    IntentCategory.COMPANY_INFO: "INT-007",
    IntentCategory.STUDENT_PLACEMENT_INFO: "INT-010",
    IntentCategory.PLACEMENT_STATISTICS: "INT-011",
    IntentCategory.BRANCH_ANALYSIS: "INT-012",
    IntentCategory.GENERAL_INFO: "INT-015",
    IntentCategory.HISTORICAL_DATA: "INT-024",
    IntentCategory.SESSION_COMPARISON: "INT-030",
    IntentCategory.UNSUPPORTED_OR_UNANSWERABLE: "INT-036",
    IntentCategory.MULTI_TABLE: "INT-007",
}

# ---------------------------------------------------------------------------
# Generic JSON loaders
# ---------------------------------------------------------------------------


def _load_json(relative: str):
    path = KB_ROOT / relative
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def intent_catalog() -> Dict[str, dict]:
    """Canonical intent records keyed by ``INT-xxx``."""
    data = _load_json("business_knowledge/intent_catalog.json") or []
    items = data if isinstance(data, list) else data.get("intents", [])
    return {item["id"]: item for item in items if item.get("id")}


@lru_cache(maxsize=1)
def intent_to_tables() -> Dict[str, dict]:
    """Canonical intent -> tables/functions/joins/rules mapping."""
    data = _load_json("query_knowledge/intent_to_tables.json") or []
    items = data if isinstance(data, list) else data.get("intents", [])
    return {item["intent_id"]: item for item in items if item.get("intent_id")}


@lru_cache(maxsize=1)
def table_catalog() -> Dict[str, dict]:
    """Table records keyed by ``schema.table``."""
    data = _load_json("tables/table_catalog.json") or []
    items = data if isinstance(data, list) else data.get("tables", [])
    out: Dict[str, dict] = {}
    for item in items:
        key = f"{item.get('schema')}.{item.get('name')}"
        out[key] = item
    return out


@lru_cache(maxsize=1)
def relationship_catalog() -> Dict[str, dict]:
    """FK and inferred relationship records keyed by ``FK-xx`` / ``IR-xx``."""
    data = _load_json("relationships/relationship_catalog.json") or {}
    out: Dict[str, dict] = {}
    for section in ("verified_foreign_keys", "inferred_relationships"):
        for item in data.get(section, []) or []:
            if item.get("id"):
                record = dict(item)
                record["_section"] = section
                out[item["id"]] = record
    return out


@lru_cache(maxsize=1)
def join_path_catalog() -> Dict[str, dict]:
    """Canonical join paths keyed by ``JP-xx``."""
    data = _load_json("relationships/relationship_catalog.json") or {}
    return {item["id"]: item for item in data.get("join_paths", []) or [] if item.get("id")}


@lru_cache(maxsize=1)
def function_catalog() -> Dict[str, dict]:
    data = _load_json("functions/function_catalog.json") or []
    items = data if isinstance(data, list) else data.get("functions", [])
    return {item["name"]: item for item in items if item.get("name")}


@lru_cache(maxsize=1)
def business_rules() -> Dict[str, dict]:
    """Parse ``business_knowledge/business_rules.md`` into structured records.

    Only two fields are extracted because they are the only ones the planner
    needs: the rule text and its documented ``Applies to`` list.
    """
    path = KB_ROOT / "business_knowledge" / "business_rules.md"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    records: Dict[str, dict] = {}
    current_id: Optional[str] = None
    for line in text.splitlines():
        heading = re.match(r"^###\s+(R-\d+)\s+[—-]\s+(.*)$", line.strip())
        if heading:
            current_id = heading.group(1)
            records[current_id] = {
                "id": current_id,
                "title": heading.group(2).strip(),
                "applies_to": [],
            }
            continue
        applies = re.match(r"^-\s+\*\*Applies to:\*\*\s+(.*)$", line.strip())
        if applies and current_id:
            refs = re.findall(r"`([^`]+)`", applies.group(1))
            records[current_id]["applies_to"] = [r.strip() for r in refs]
    return records


@lru_cache(maxsize=1)
def column_dictionary() -> Dict[str, Dict[str, dict]]:
    """Column records keyed by ``schema.table`` then ``column_name``.

    Source: ``columns/column_dictionary.json`` (data types, nullability,
    business names, PII markers, verification status). Used by the
    Text-to-SQL schema grounding and validation layers to check that a
    referenced column is documented rather than invented.
    """
    data = _load_json("columns/column_dictionary.json") or []
    items = data if isinstance(data, list) else data.get("columns", [])
    out: Dict[str, Dict[str, dict]] = {}
    for item in items:
        table = f"{item.get('schema')}.{item.get('table')}"
        out.setdefault(table, {})[item.get("name", "")] = item
    return out


@lru_cache(maxsize=1)
def business_rule_texts() -> Dict[str, str]:
    """Full rule body text keyed by rule id (``R-xx``).

    Companion to :func:`business_rules`, which only extracts id/title/
    ``Applies to``. Used where the actual rule wording must be shown
    (e.g. the Text-to-SQL prompt); parsing is additive and does not
    change :func:`business_rules`.
    """
    path = KB_ROOT / "business_knowledge" / "business_rules.md"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    records: Dict[str, str] = {}
    current_id: Optional[str] = None
    body: List[str] = []
    for line in text.splitlines():
        heading = re.match(r"^###\s+(R-\d+)\s+[—-]\s+(.*)$", line.strip())
        if heading:
            if current_id:
                records[current_id] = "\n".join(body).strip()
            current_id = heading.group(1)
            body = [heading.group(2).strip()]
            continue
        if current_id:
            body.append(line)
    if current_id:
        records[current_id] = "\n".join(body).strip()
    return records


@lru_cache(maxsize=1)
def primary_keys() -> Dict[str, List[str]]:
    """Primary-key columns per table, parsed from the relationship catalog.

    Source: ``relationships/relationship_catalog.json`` section ``primary_keys``
    (a list of ``{table, constraint}`` records). Used for grounding metadata
    shown to the Text-to-SQL generator; it is not a constraint authority.
    """
    data = _load_json("relationships/relationship_catalog.json") or {}
    out: Dict[str, List[str]] = {}
    for item in data.get("primary_keys", []) or []:
        table = item.get("table")
        match = re.search(r"PRIMARY KEY\s*\(([^)]*)\)", str(item.get("constraint", "")), re.IGNORECASE)
        if not table or not match:
            continue
        columns = [c.strip().strip('`"').strip() for c in match.group(1).split(",")]
        out[table] = [c for c in columns if c]
    return out


@lru_cache(maxsize=1)
def valid_tables() -> Set[str]:
    return set(table_catalog().keys())


@lru_cache(maxsize=1)
def domain_by_table() -> Dict[str, str]:
    return {key: rec.get("domain", "") for key, rec in table_catalog().items()}


@lru_cache(maxsize=1)
def valid_functions() -> Set[str]:
    return set(function_catalog().keys())


@lru_cache(maxsize=1)
def valid_rules() -> Set[str]:
    return set(business_rules().keys())


# ---------------------------------------------------------------------------
# Derived lookups
# ---------------------------------------------------------------------------


def all_intent_ids() -> List[str]:
    return sorted(intent_catalog().keys())


def is_valid_intent_id(intent_id: Optional[str]) -> bool:
    return bool(intent_id) and intent_id in intent_catalog()


def category_for_intent_id(intent_id: Optional[str]) -> Optional[IntentCategory]:
    if not intent_id:
        return None
    return INTENT_ID_TO_CATEGORY.get(intent_id)


def default_intent_for_category(category: IntentCategory) -> Optional[str]:
    candidate = CATEGORY_DEFAULT_INTENT.get(category)
    return candidate if is_valid_intent_id(candidate) else None


def intent_tables(intent_id: Optional[str]) -> List[str]:
    if not intent_id:
        return []
    entry = intent_to_tables().get(intent_id, {})
    return [t for t in entry.get("tables", []) or [] if t in valid_tables()]


def intent_functions(intent_id: Optional[str]) -> List[str]:
    if not intent_id:
        return []
    entry = intent_to_tables().get(intent_id, {})
    return [f for f in entry.get("functions", []) or [] if f in valid_functions()]


def intent_rules(intent_id: Optional[str]) -> List[str]:
    if not intent_id:
        return []
    entry = intent_to_tables().get(intent_id, {})
    rules = [r for r in entry.get("rules", []) or [] if r in valid_rules()]
    # Add rules that explicitly name this intent in their "Applies to" line.
    for rule_id, record in business_rules().items():
        if intent_id in record.get("applies_to", []) and rule_id not in rules:
            rules.append(rule_id)
    return rules


def intent_join_paths(intent_id: Optional[str]) -> List[str]:
    if not intent_id:
        return []
    entry = intent_to_tables().get(intent_id, {})
    return [j for j in entry.get("joins", []) or [] if j in join_path_catalog()]


def domains_for_tables(tables: Iterable[str]) -> List[str]:
    domains = domain_by_table()
    out: List[str] = []
    for table in tables:
        domain = domains.get(table)
        if domain and domain not in out and domain != "test_and_backup":
            out.append(domain)
    return out


def _table_of_column(qualified_column: str) -> str:
    # ``public.jobs.company`` -> ``public.jobs``
    return qualified_column.rsplit(".", 1)[0]


def relationships_for_tables(tables: Iterable[str]) -> List[str]:
    """FK/IR ids whose both endpoints are in *tables*."""
    table_set = set(tables)
    out: List[str] = []
    for rel_id, record in relationship_catalog().items():
        if record.get("_section") == "verified_foreign_keys":
            child = record.get("child")
            parent = record.get("parent")
            if child in table_set and parent in table_set:
                out.append(rel_id)
        else:
            left = _table_of_column(record.get("left", ""))
            right = _table_of_column(record.get("right", ""))
            if left in table_set and right in table_set:
                out.append(rel_id)
    return out


def join_paths_for_tables(tables: Iterable[str]) -> List[str]:
    """Canonical join paths whose documented path is covered by *tables*."""
    table_set = set(tables)
    out: List[str] = []
    for jp_id, record in join_path_catalog().items():
        path = record.get("path") or []
        if len(path) >= 2 and set(path).issubset(table_set):
            out.append(jp_id)
    return out


def functions_for_tables(tables: Iterable[str]) -> List[str]:
    """Functions whose documented ``tables`` intersect *tables*."""
    table_set = set(tables)
    out: List[str] = []
    for name, record in function_catalog().items():
        declared = set(record.get("tables") or [])
        if declared & table_set:
            out.append(name)
    return out


def normalize_session_label(raw: Optional[str]) -> Optional[str]:
    """Return a canonical session label (``2025-26``) or ``None``.

    Accepts ``2025-26``, ``2025/26``, ``202526``, ``2025 26`` and a single
    academic year (``2025`` means the 2025-26 session).
    """
    if not raw:
        return None
    text = str(raw).strip().lower()
    match = re.search(r"(20\d{2})\s*[-/ ]?\s*(\d{2})", text)
    if match:
        start, end = match.group(1), match.group(2)
        label = f"{start}-{end}"
        if label in SESSION_SCHEMA:
            return label
        # 2025-2027 style range
        if len(end) == 4:
            label = f"{start}-{str(int(end) % 100).zfill(2)}"
            if label in SESSION_SCHEMA:
                return label
        return None
    single = re.search(r"\b(20\d{2})\b", text)
    if single:
        label = f"{single.group(1)}-{str(int(single.group(1)) + 1)[-2:]}"
        if label in SESSION_SCHEMA:
            return label
    return None


def archive_equivalent(table: str) -> Optional[str]:
    """Map a live table to its documented archive counterpart, if any."""
    if table in PUBLIC_TO_ARCHIVE_TABLE:
        return PUBLIC_TO_ARCHIVE_TABLE[table]
    if table in valid_tables():
        # Same-name archive table (hist.jobs, hist.companies, ...).
        if table.startswith("public."):
            candidate = "hist." + table.split(".", 1)[1]
            if candidate in valid_tables():
                return candidate
    return None


def public_equivalent(table: str) -> Optional[str]:
    """Map an archive table back to its documented live counterpart."""
    for live, archive in PUBLIC_TO_ARCHIVE_TABLE.items():
        if archive == table:
            return live
    if table.startswith("hist."):
        candidate = "public." + table.split(".", 1)[1]
        if candidate in valid_tables():
            return candidate
    return None


def plan_is_grounded(plan: dict) -> Tuple[bool, List[str]]:
    """Check that a retrieval plan only names KB-known objects.

    Returns ``(ok, problems)``. This is used to compute invalid plans and to
    prevent a model-generated plan from injecting invented schema objects.
    """
    problems: List[str] = []
    for table in plan.get("expected_tables", []) or []:
        if table not in valid_tables():
            problems.append(f"unknown table: {table}")
    for function in plan.get("expected_functions", []) or []:
        if function not in valid_functions():
            problems.append(f"unknown function: {function}")
    for rule in plan.get("expected_rules", []) or []:
        if rule not in valid_rules():
            problems.append(f"unknown rule: {rule}")
    for join_id in plan.get("expected_relationships", []) or []:
        if join_id not in join_path_catalog() and join_id not in relationship_catalog():
            problems.append(f"unknown relationship: {join_id}")
    return (not problems, problems)
