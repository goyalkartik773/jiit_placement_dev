"""Decomposition of compound placement questions.

Compound questions are split at real clause boundaries, not on every "and".
Each resulting :class:`SubQuery` keeps its own text, intent, entities and
knowledge areas, while session/company/branch constraints stated once in the
question are copied into every sub-query that needs them.

The decomposer is intentionally conservative: it only returns sub-queries when
two or more clauses carry distinct data-seeking intents (or distinct
companies/branches). A list of names, a single comparison, or an ordinary
sentence is never split.
"""

from __future__ import annotations

import re
from typing import List, Optional, Sequence

from . import kb_grounding as kbg
from .entity_extractor import EntityExtractor
from .intent_classifier import IntentClassifier
from .session_resolver import SessionResolver
from .models import (
    EntityType,
    ExtractedEntity,
    IntentCategory,
    SessionContext,
    SubQuery,
)

#: Clause boundaries. A comma/and only splits when the next word starts a new
#: data request, so "Amazon and Infosys" or "2025-26 and 2026-27" stay intact.
_CLAUSE_SPLIT = re.compile(
    r"(;|"
    r"\band\s+also\b|"
    r"\bas\s+well\s+as\b|"
    r"\bplus\b|"
    r"\bthen\b|"
    r",\s*|"
    r"\band\s+"
    r")(?=(?:their|its|the|a|an|what|which|who|when|where|how|show|list|"
    r"give|number|total|average|median|highest|top|compare|tell)\b)",
    re.IGNORECASE,
)

_ANAPHORA = re.compile(
    r"\b(?:their|its|this|that|these|those|them|the\s+same|respectively|same)\b",
    re.IGNORECASE,
)

_SHARED_ENTITY_TYPES = {
    EntityType.SESSION,
    EntityType.BRANCH,
    EntityType.COMPANY,
    EntityType.CGPA,
    EntityType.PERCENTAGE,
    EntityType.CAMPUS,
    EntityType.LOCATION,
}


_AGG_METRIC_LIST = re.compile(
    r"\b(?:highest|max(?:imum)?|lowest|min(?:imum)?|average|avg|mean|median|total|count)\b"
    r"(?:\s*,\s*|\s+and\s+|\s*,\s*and\s+)"
    r"(?:the\s+)?\b(?:highest|max(?:imum)?|lowest|min(?:imum)?|average|avg|mean|median|total|count)\b",
    re.IGNORECASE,
)


class QueryDecomposer:
    """Splits compound questions into coordinated sub-queries."""

    def __init__(
        self,
        intent_classifier: Optional[IntentClassifier] = None,
        entity_extractor: Optional[EntityExtractor] = None,
        session_resolver: Optional[SessionResolver] = None,
    ) -> None:
        self.intent_classifier = intent_classifier or IntentClassifier()
        self.entity_extractor = entity_extractor or EntityExtractor()
        self.session_resolver = session_resolver or SessionResolver()

    # -- clause handling --------------------------------------------------
    def _split_clauses(self, query: str) -> List[str]:
        parts = _CLAUSE_SPLIT.split(query)
        clauses: List[str] = []
        for part in parts:
            if part is None:
                continue
            text = part.strip(" ,;")
            if not text:
                continue
            # A connector-only fragment is not a clause.
            if text.lower() in {"and", "and also", "as well as", "plus", "then", ";"}:
                continue
            if len(text.split()) < 2:
                continue
            clauses.append(text)
        return clauses

    def _clause_entity_types(self, entities: Sequence[ExtractedEntity]) -> set:
        return {entity.type for entity in entities}

    def _knowledge_areas(self, intent_id: Optional[str]) -> List[str]:
        return kbg.domains_for_tables(kbg.intent_tables(intent_id))

    # -- public API -------------------------------------------------------
    def decompose_query(
        self,
        query: str,
        entities: List[ExtractedEntity],
        primary_intent: IntentCategory,
        session_context: Optional[SessionContext] = None,
    ) -> List[SubQuery]:
        if _AGG_METRIC_LIST.search(query) and not re.search(r";|\band\s+also\b|\?\s*\w", query, re.IGNORECASE):
            # Single-query multi-metric aggregation (e.g. "highest, average, and minimum package").
            return []

        clauses = self._split_clauses(query)
        if len(clauses) < 2:
            return []

        analysed: List[dict] = []
        for clause in clauses:
            clause_entities = self.entity_extractor.extract_entities(clause)
            clause_session = self.session_resolver.resolve_session(clause, clause_entities)
            category, _secondary, intent_id, confidence = self.intent_classifier.classify_intent(
                clause, clause_entities, clause_session
            )
            analysed.append(
                {
                    "text": clause,
                    "category": category,
                    "intent_id": intent_id,
                    "confidence": confidence,
                    "entities": clause_entities,
                }
            )

        # Require at least two clauses that actually ask for data (a known KB
        # intent or a data-bearing category), and either distinct intents or
        # distinct targets.
        data_clauses = [
            item
            for item in analysed
            if item["intent_id"] is not None
            or item["category"]
            in {
                IntentCategory.ELIGIBILITY,
                IntentCategory.PLACEMENT_STATISTICS,
                IntentCategory.COMPANY_INFO,
                IntentCategory.JOB_OPPORTUNITIES,
                IntentCategory.STUDENT_PLACEMENT_INFO,
                IntentCategory.PACKAGE_ANALYSIS,
                IntentCategory.BRANCH_ANALYSIS,
            }
        ]
        if len(data_clauses) < 2:
            return []

        intent_ids = {item["intent_id"] for item in data_clauses if item["intent_id"]}
        company_values = {
            entity.normalized_value
            for item in data_clauses
            for entity in item["entities"]
            if entity.type == EntityType.COMPANY
        }
        branch_values = {
            entity.normalized_value
            for item in data_clauses
            for entity in item["entities"]
            if entity.type == EntityType.BRANCH
        }
        if len(intent_ids) < 2 and len(company_values) < 2 and len(branch_values) < 2:
            return []

        # Build sub-queries in original order.
        shared_entities = [
            entity
            for entity in entities
            if entity.type in _SHARED_ENTITY_TYPES
        ]

        sub_queries: List[SubQuery] = []
        for idx, item in enumerate(data_clauses, start=1):
            clause_entities = list(item["entities"])
            clause_types = self._clause_entity_types(clause_entities)
            for shared in shared_entities:
                if shared.type in clause_types:
                    continue
                # A clause that names its own company/branch does not inherit
                # the other clause's target.
                if shared.type == EntityType.COMPANY and EntityType.COMPANY in clause_types:
                    continue
                if shared.type == EntityType.BRANCH and EntityType.BRANCH in clause_types:
                    continue
                # "the top recruiting companies" / "each branch" are global
                # targets, not constraints inherited from the first clause.
                if shared.type == EntityType.COMPANY and re.search(
                    r"\b(?:which|top|most|recruiting|hiring)\b.*\bcompan", item["text"], re.IGNORECASE
                ):
                    continue
                if shared.type == EntityType.BRANCH and re.search(
                    r"\b(?:each\s+branch|branch[-\s]wise|all\s+branches)\b",
                    item["text"],
                    re.IGNORECASE,
                ):
                    continue
                clause_entities.append(shared)

            # Dependencies encode which earlier sub-query supplies context the
            # current clause omits (an anaphor, or a missing company/branch).
            # They point at the clause that established the constraint, not at
            # the immediately preceding clause, so a three-part question does
            # not become an artificial chain.
            dependencies: List[str] = []
            clause_missing = (
                {EntityType.COMPANY, EntityType.BRANCH} - clause_types
            )
            if idx > 1 and (_ANAPHORA.search(item["text"]) or clause_missing):
                for prev_idx, prev in enumerate(data_clauses[: idx - 1], start=1):
                    prev_types = self._clause_entity_types(prev["entities"])
                    if prev_types & clause_missing:
                        dependencies.append(f"sub_{prev_idx}")
                if not dependencies:
                    dependencies.append(f"sub_{idx - 1}")

            sub_queries.append(
                SubQuery(
                    id=f"sub_{idx}",
                    text=item["text"],
                    primary_intent=item["category"],
                    intent_id=item["intent_id"],
                    entities=clause_entities,
                    required_knowledge_areas=self._knowledge_areas(item["intent_id"]),
                    dependencies=dependencies,
                )
            )

        return sub_queries
