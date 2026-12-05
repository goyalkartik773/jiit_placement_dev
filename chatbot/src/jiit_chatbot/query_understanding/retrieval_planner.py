"""Retrieval-plan builder grounded in the database knowledge base.

The plan is metadata for the hybrid retriever, never SQL. Every table,
function, rule and join path is read from the KB catalogs:

* ``query_knowledge/intent_to_tables.json`` — intent -> tables/functions/rules/joins
* ``tables/table_catalog.json`` — table domains, columns, FK/IR ids, join paths
* ``relationships/relationship_catalog.json`` — FK/IR endpoints and JP paths
* ``business_knowledge/business_rules.md`` — rule applicability
* ``functions/function_catalog.json`` — function names and declared tables

If the session is unresolved the planner withholds schema-specific tables
instead of guessing ``public``.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from . import kb_grounding as kbg
from .models import (
    EntityType,
    ExtractedEntity,
    IntentCategory,
    RetrievalPlan,
    SessionContext,
    SubQuery,
)

_FUNCTION_IN_TEXT = re.compile(r"\bfn_[a-z0-9_]+\b", re.IGNORECASE)


def _dedupe(seq: Iterable[str]) -> List[str]:
    seen: Set[str] = set()
    out: List[str] = []
    for item in seq:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


class RetrievalPlanner:
    """Builds a KB-grounded retrieval plan for a structured query."""

    def build_plan(
        self,
        query: str,
        primary_intent: IntentCategory,
        canonical_intent_id: Optional[str],
        entities: List[ExtractedEntity],
        session_context: SessionContext,
        intent_candidates: Optional[Sequence[Tuple[str, float]]] = None,
        sub_queries: Optional[List[SubQuery]] = None,
    ) -> RetrievalPlan:
        notes: List[str] = []

        # 1. Canonical intent grounding.
        if canonical_intent_id and not kbg.is_valid_intent_id(canonical_intent_id):
            notes.append(f"ignored unknown intent id: {canonical_intent_id}")
            canonical_intent_id = None

        tables: List[str] = kbg.intent_tables(canonical_intent_id)
        functions: List[str] = kbg.intent_functions(canonical_intent_id)
        rules: List[str] = kbg.intent_rules(canonical_intent_id)
        join_paths: List[str] = kbg.intent_join_paths(canonical_intent_id)
        columns: List[str] = list(
            kbg.intent_to_tables().get(canonical_intent_id or "", {}).get("columns", []) or []
        )

        # 2. Session routing. Tables must belong to one schema family unless
        #    this is an explicit comparison.
        if session_context.target_schema == "unsupported":
            notes.append("requested session has no documented dataset; schema-specific objects withheld")
            tables, functions, join_paths, columns = [], [], [], []
            rules = _dedupe(rules)

        elif session_context.target_schema == "unresolved":
            notes.append("session unresolved; schema-specific tables withheld until the frontend supplies a session")
            tables, functions, join_paths, columns = [], [], [], []

        elif session_context.target_schema == "hist":
            if canonical_intent_id == "INT-024" and re.search(
                r"\b(compan(?:y|ies)|offers?)\b", query, re.IGNORECASE
            ):
                for extra in ("hist.companies", "hist.offers"):
                    if extra not in tables:
                        tables.append(extra)
            tables = self._to_archive(tables, notes)
            functions = self._archive_functions(functions, tables, notes)

        elif session_context.target_schema == "public":
            if "public.jobs" in tables and (
                any(e.type == EntityType.BRANCH for e in entities)
                or re.search(
                    r"\b(b\.?\s*tech|m\.?\s*tech|cse|ece|it|biotech|branch|course|degree)\b",
                    query,
                    re.IGNORECASE,
                )
            ):
                if "public.jobeligibilitycourses" not in tables:
                    tables.append("public.jobeligibilitycourses")
            # When eligibility tables are grounded and query mentions a company,
            # add public.jobs so the LLM can join to filter by company name.
            if any(t in ("public.jobeligibilities", "public.jobeligibilitycourses") for t in tables):
                if any(e.type == EntityType.COMPANY for e in entities) or re.search(
                    r"\b(?:amazon|google|microsoft|infosys|wipro|tcs|accenture|cognizant|capgemini|"
                    r"deloitte|ibm|oracle|salesforce|adobe|qualcomm|samsung|intel|nvidia|sony|"
                    r"[A-Z][a-z]{2,}\s+(?:Technologies|Solutions|Systems|Software|Labs|India))\b",
                    query,
                ):
                    if "public.jobs" not in tables:
                        tables.append("public.jobs")
            if "public.job_placed_students" in tables and "public.student_branch_campus" not in tables:
                tables.append("public.student_branch_campus")
            tables = self._to_live(tables, notes)

        elif session_context.target_schema == "multi":
            tables = self._for_comparison(tables, intent_candidates, notes)
            if "JP-12" not in join_paths and "JP-12" in kbg.join_path_catalog():
                join_paths.append("JP-12")
            for rule in ("R-23", "R-24"):
                if rule in kbg.valid_rules() and rule not in rules:
                    rules.append(rule)

        # 3. Relationships and join paths actually covered by the table set.
        join_paths = _dedupe(
            list(join_paths)
            + kbg.join_paths_for_tables(tables)
        )
        relationships = _dedupe(
            list(join_paths)
            + kbg.relationships_for_tables(tables)
        )

        # 4. Functions documented for these tables, plus functions named in a
        #    join predicate (e.g. fn_norm_company_v1 for JP-04).
        for function in kbg.functions_for_tables(tables):
            declared = set(kbg.function_catalog().get(function, {}).get("tables") or [])
            if declared and declared.issubset(set(tables)):
                functions.append(function)
        for jp_id in join_paths:
            record = kbg.join_path_catalog().get(jp_id, {})
            for function in _FUNCTION_IN_TEXT.findall(str(record.get("on", ""))):
                if function in kbg.valid_functions():
                    functions.append(function)

        # 5. Columns / filters. Rules come from the intent entry and from rules
        #    that explicitly name the intent; table-wide rule expansion is
        #    deliberately avoided so a plan stays specific.

        functions = _dedupe(functions)
        rules = _dedupe(rules)
        columns = self._qualify_columns(columns, tables)

        knowledge_areas = kbg.domains_for_tables(tables) or ([] if not tables else ["general"])

        filters = self._build_filters(entities, session_context)

        passes = 1
        if session_context.is_comparison or session_context.target_schema == "multi":
            passes = 2
        if sub_queries and len(sub_queries) > passes:
            passes = len(sub_queries)

        plan = RetrievalPlan(
            knowledge_areas=knowledge_areas or ["general"],
            expected_tables=_dedupe(tables),
            expected_relationships=relationships,
            expected_functions=functions,
            expected_rules=rules,
            expected_columns=columns,
            retrieval_passes=passes,
            query_expansion_useful=not any(
                entity.type == EntityType.STUDENT_ROLL for entity in entities
            ),
            filters=filters,
            notes=notes,
        )

        # 6. Self-check: never emit a plan naming objects the KB does not know.
        ok, problems = kbg.plan_is_grounded(plan.to_dict())
        if not ok:
            plan.notes.extend(f"plan validation: {problem}" for problem in problems)
            plan.expected_tables = [t for t in plan.expected_tables if t in kbg.valid_tables()]
            plan.expected_functions = [f for f in plan.expected_functions if f in kbg.valid_functions()]
            plan.expected_rules = [r for r in plan.expected_rules if r in kbg.valid_rules()]
            plan.expected_relationships = [
                r
                for r in plan.expected_relationships
                if r in kbg.join_path_catalog() or r in kbg.relationship_catalog()
            ]
            plan.knowledge_areas = kbg.domains_for_tables(plan.expected_tables) or ["general"]

        return plan

    # -- schema routing ---------------------------------------------------
    def _to_archive(self, tables: List[str], notes: List[str]) -> List[str]:
        out: List[str] = []
        for table in tables:
            if table.startswith("hist."):
                out.append(table)
                continue
            mapped = kbg.archive_equivalent(table)
            if mapped:
                out.append(mapped)
            else:
                notes.append(f"no documented archive counterpart for {table}")
        return _dedupe(out)

    def _to_live(self, tables: List[str], notes: List[str]) -> List[str]:
        out: List[str] = []
        for table in tables:
            if table.startswith("public."):
                out.append(table)
                continue
            mapped = kbg.public_equivalent(table)
            if mapped:
                out.append(mapped)
            else:
                notes.append(f"no documented live counterpart for {table}")
        return _dedupe(out)

    def _archive_functions(
        self, functions: List[str], tables: List[str], notes: List[str]
    ) -> List[str]:
        archive_functions = [
            name
            for name, record in kbg.function_catalog().items()
            if name.startswith("fn_hist_") or name.startswith("fn_api_hist_")
        ]
        out = [f for f in functions if f in archive_functions]
        for function in archive_functions:
            declared = set(kbg.function_catalog().get(function, {}).get("tables") or [])
            if declared and declared.issubset(set(tables)) and function not in out:
                out.append(function)
        missing = [f for f in functions if f not in archive_functions]
        if missing:
            notes.append(
                "live function(s) not used for archive: " + ", ".join(sorted(set(missing)))
            )
        return _dedupe(out)

    def _for_comparison(
        self,
        tables: List[str],
        intent_candidates: Optional[Sequence[Tuple[str, float]]],
        notes: List[str],
    ) -> List[str]:
        out = list(tables)
        # Add the table families of the best non-comparison intent, in both
        # schemas, because a comparison usually asks about one metric across two
        # sessions (e.g. average package or placed count).
        if intent_candidates:
            for intent_id, _score in intent_candidates:
                if intent_id == "INT-030":
                    continue
                for table in kbg.intent_tables(intent_id):
                    if table not in out:
                        out.append(table)
                    counterpart = (
                        kbg.archive_equivalent(table)
                        if table.startswith("public.")
                        else kbg.public_equivalent(table)
                    )
                    if counterpart and counterpart not in out:
                        out.append(counterpart)
                break
        if not any(t.startswith("hist.") for t in out):
            notes.append("comparison plan has no archive table; add one explicitly")
        if not any(t.startswith("public.") for t in out):
            notes.append("comparison plan has no live table; add one explicitly")
        return _dedupe(out)

    # -- columns / filters ------------------------------------------------
    def _qualify_columns(self, columns: List[str], tables: List[str]) -> List[str]:
        catalog = kbg.table_catalog()
        out: List[str] = []
        for column in columns:
            if column.count(".") >= 2:
                out.append(column)
                continue
            matched = False
            for table in tables:
                table_columns = set(catalog.get(table, {}).get("columns") or [])
                if column in table_columns:
                    out.append(f"{table}.{column}")
                    matched = True
            if not matched:
                out.append(column)
        return _dedupe(out)

    def _build_filters(
        self, entities: List[ExtractedEntity], session_context: SessionContext
    ) -> Dict[str, Any]:
        filters: Dict[str, Any] = {"schema": session_context.target_schema}
        branches = [
            e.normalized_value for e in entities if e.type == EntityType.BRANCH
        ]
        companies = [
            e.normalized_value for e in entities if e.type == EntityType.COMPANY
        ]
        if branches:
            filters["branch"] = branches[0]
            if len(branches) > 1:
                filters["branches"] = _dedupe(branches)
        if companies:
            filters["company"] = companies[0]
            if len(companies) > 1:
                filters["companies"] = _dedupe(companies)
        for entity in entities:
            if entity.type == EntityType.CGPA:
                filters["cgpa"] = entity.normalized_value
            elif entity.type == EntityType.PERCENTAGE:
                filters["percentage"] = entity.normalized_value
            elif entity.type == EntityType.STUDENT_ROLL:
                filters["student_roll"] = entity.normalized_value
            elif entity.type == EntityType.PACKAGE_AMOUNT:
                filters["package"] = entity.normalized_value
            elif entity.type == EntityType.DEADLINE:
                filters["deadline"] = entity.normalized_value
            elif entity.type == EntityType.JOB_STATUS:
                filters["job_status"] = entity.normalized_value
            elif entity.type == EntityType.PLACEMENT_STATUS:
                filters["placement_status"] = entity.normalized_value
        if session_context.requested_sessions:
            filters["sessions"] = list(session_context.requested_sessions)
        if session_context.is_comparison:
            filters["comparison"] = True
        return filters
