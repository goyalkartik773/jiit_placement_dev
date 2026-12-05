"""Structured data models for Query Understanding and Intent Routing."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class IntentCategory(str, Enum):
    ELIGIBILITY = "ELIGIBILITY"
    PLACEMENT_STATISTICS = "PLACEMENT_STATISTICS"
    COMPANY_INFO = "COMPANY_INFO"
    JOB_OPPORTUNITIES = "JOB_OPPORTUNITIES"
    STUDENT_PLACEMENT_INFO = "STUDENT_PLACEMENT_INFO"
    HISTORICAL_DATA = "HISTORICAL_DATA"
    SESSION_COMPARISON = "SESSION_COMPARISON"
    BRANCH_ANALYSIS = "BRANCH_ANALYSIS"
    CGPA_PERCENTAGE_FILTER = "CGPA_PERCENTAGE_FILTER"
    PACKAGE_ANALYSIS = "PACKAGE_ANALYSIS"
    APPLICATION_DEADLINE = "APPLICATION_DEADLINE"
    MULTI_TABLE = "MULTI_TABLE"
    GENERAL_INFO = "GENERAL_INFO"
    UNSUPPORTED_OR_UNANSWERABLE = "UNSUPPORTED_OR_UNANSWERABLE"
    AMBIGUOUS = "AMBIGUOUS"


class EntityType(str, Enum):
    SESSION = "SESSION"
    BRANCH = "BRANCH"
    COMPANY = "COMPANY"
    PACKAGE_AMOUNT = "PACKAGE_AMOUNT"
    CGPA = "CGPA"
    PERCENTAGE = "PERCENTAGE"
    ACADEMIC_YEAR = "ACADEMIC_YEAR"
    STUDENT_ROLL = "STUDENT_ROLL"
    JOB_STATUS = "JOB_STATUS"
    DEADLINE = "DEADLINE"
    PLACEMENT_STATUS = "PLACEMENT_STATUS"
    LOCATION = "LOCATION"
    CAMPUS = "CAMPUS"
    JOB_PROFILE = "JOB_PROFILE"


@dataclass
class ExtractedEntity:
    type: EntityType
    value: str
    normalized_value: Any
    confidence: float = 1.0
    source: str = "explicit"  # "explicit" or "inferred"
    raw_span: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value,
            "value": self.value,
            "normalized_value": self.normalized_value,
            "confidence": round(self.confidence, 4),
            "source": self.source,
            "raw_span": self.raw_span,
        }


@dataclass
class SessionContext:
    requested_sessions: List[str] = field(default_factory=list)
    is_comparison: bool = False
    is_resolved: bool = True
    target_schema: str = "public"  # "public", "hist", "multi", "unsupported", "unresolved"
    source: str = "explicit_query"  # "explicit_query", "frontend_context", "default"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "requested_sessions": self.requested_sessions,
            "is_comparison": self.is_comparison,
            "is_resolved": self.is_resolved,
            "target_schema": self.target_schema,
            "source": self.source,
        }


@dataclass
class AmbiguityInfo:
    is_ambiguous: bool = False
    ambiguity_reason: Optional[str] = None
    missing_information: List[str] = field(default_factory=list)
    clarification_question: Optional[str] = None

    @property
    def reason(self) -> Optional[str]:
        """Backwards-compatible alias for :attr:`ambiguity_reason`."""
        return self.ambiguity_reason

    @reason.setter
    def reason(self, value: Optional[str]) -> None:
        self.ambiguity_reason = value

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_ambiguous": self.is_ambiguous,
            "ambiguity_reason": self.ambiguity_reason,
            "missing_information": self.missing_information,
            "clarification_question": self.clarification_question,
        }


@dataclass
class SubQuery:
    id: str
    text: str
    primary_intent: IntentCategory
    entities: List[ExtractedEntity] = field(default_factory=list)
    required_knowledge_areas: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    intent_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "text": self.text,
            "primary_intent": self.primary_intent.value,
            "intent_id": self.intent_id,
            "entities": [e.to_dict() for e in self.entities],
            "required_knowledge_areas": self.required_knowledge_areas,
            "dependencies": self.dependencies,
        }


@dataclass
class RetrievalPlan:
    knowledge_areas: List[str] = field(default_factory=list)
    expected_tables: List[str] = field(default_factory=list)
    expected_relationships: List[str] = field(default_factory=list)
    expected_functions: List[str] = field(default_factory=list)
    expected_rules: List[str] = field(default_factory=list)
    expected_columns: List[str] = field(default_factory=list)
    retrieval_passes: int = 1
    query_expansion_useful: bool = True
    filters: Dict[str, Any] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "knowledge_areas": self.knowledge_areas,
            "expected_tables": self.expected_tables,
            "expected_relationships": self.expected_relationships,
            "expected_functions": self.expected_functions,
            "expected_rules": self.expected_rules,
            "expected_columns": self.expected_columns,
            "retrieval_passes": self.retrieval_passes,
            "query_expansion_useful": self.query_expansion_useful,
            "filters": self.filters,
            "notes": self.notes,
        }


@dataclass
class StructuredQueryContext:
    original_question: str
    normalized_question: str
    primary_intent: IntentCategory
    secondary_intents: List[IntentCategory] = field(default_factory=list)
    intent_id: Optional[str] = None  # Canonical KB intent ID (e.g. "INT-001")
    entities: List[ExtractedEntity] = field(default_factory=list)
    session_context: SessionContext = field(default_factory=SessionContext)
    ambiguity: AmbiguityInfo = field(default_factory=AmbiguityInfo)
    is_multi_part: bool = False
    sub_queries: List[SubQuery] = field(default_factory=list)
    retrieval_plan: RetrievalPlan = field(default_factory=RetrievalPlan)
    confidence: float = 1.0
    is_refusal: bool = False
    refusal_reason: Optional[str] = None
    retrieval_context_summary: Optional[str] = None
    retrieved_chunk_ids: List[str] = field(default_factory=list)
    processing_time_ms: float = 0.0
    validation_errors: List[str] = field(default_factory=list)

    @property
    def is_ambiguous(self) -> bool:
        return self.ambiguity.is_ambiguous

    @property
    def needs_clarification(self) -> bool:
        """True when a clarification question should be asked before retrieval."""
        return self.ambiguity.is_ambiguous and bool(self.ambiguity.clarification_question)

    @property
    def is_valid(self) -> bool:
        """True when this output passes :func:`validate_structured_output`."""
        return not validate_structured_output(self.to_dict())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "original_question": self.original_question,
            "normalized_question": self.normalized_question,
            "primary_intent": self.primary_intent.value,
            "secondary_intents": [i.value for i in self.secondary_intents],
            "intent_id": self.intent_id,
            "entities": [e.to_dict() for e in self.entities],
            "session_context": self.session_context.to_dict(),
            "ambiguity": self.ambiguity.to_dict(),
            "is_multi_part": self.is_multi_part,
            "sub_queries": [sq.to_dict() for sq in self.sub_queries],
            "retrieval_plan": self.retrieval_plan.to_dict(),
            "confidence": round(self.confidence, 4),
            "is_refusal": self.is_refusal,
            "refusal_reason": self.refusal_reason,
            "retrieved_chunk_ids": self.retrieved_chunk_ids,
            "processing_time_ms": round(self.processing_time_ms, 2),
            "validation_errors": self.validation_errors,
        }

    def to_json(self, **kwargs: Any) -> str:
        """Serialize to JSON. ``ensure_ascii`` defaults to False."""
        import json

        kwargs.setdefault("ensure_ascii", False)
        return json.dumps(self.to_dict(), **kwargs)


_VALID_INTENT_VALUES = {i.value for i in IntentCategory}
_VALID_ENTITY_TYPES = {e.value for e in EntityType}
_VALID_SCHEMAS = {"public", "hist", "multi", "unsupported", "unresolved"}


def validate_structured_output(payload: Dict[str, Any]) -> List[str]:
    """Validate a structured query context (dict form).

    Returns a list of human-readable error strings; an empty list means valid.
    Used by the router (``validation_errors``) and by the evaluation harness to
    compute the *invalid output rate*. It never raises, so malformed model
    output is reported instead of crashing the pipeline.
    """
    errors: List[str] = []

    if not isinstance(payload, dict):
        return ["output is not an object"]

    required_keys = (
        "original_question",
        "normalized_question",
        "primary_intent",
        "entities",
        "session_context",
        "ambiguity",
        "retrieval_plan",
        "confidence",
    )
    for key in required_keys:
        if key not in payload:
            errors.append(f"missing field: {key}")

    if "primary_intent" in payload and payload["primary_intent"] not in _VALID_INTENT_VALUES:
        errors.append(f"invalid primary_intent: {payload['primary_intent']!r}")

    for idx, sec in enumerate(payload.get("secondary_intents") or []):
        if sec not in _VALID_INTENT_VALUES:
            errors.append(f"invalid secondary_intents[{idx}]: {sec!r}")

    entities = payload.get("entities")
    if entities is not None and not isinstance(entities, list):
        errors.append("entities must be a list")
    elif isinstance(entities, list):
        for idx, ent in enumerate(entities):
            if not isinstance(ent, dict):
                errors.append(f"entities[{idx}] is not an object")
                continue
            if ent.get("type") not in _VALID_ENTITY_TYPES:
                errors.append(f"invalid entities[{idx}].type: {ent.get('type')!r}")
            if "value" not in ent:
                errors.append(f"entities[{idx}] missing value")
            conf = ent.get("confidence", 0.0)
            if not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
                errors.append(f"entities[{idx}].confidence out of range: {conf!r}")
            if ent.get("source") not in ("explicit", "inferred"):
                errors.append(f"entities[{idx}].source invalid: {ent.get('source')!r}")

    session = payload.get("session_context")
    if isinstance(session, dict):
        if session.get("target_schema") not in _VALID_SCHEMAS:
            errors.append(f"invalid session_context.target_schema: {session.get('target_schema')!r}")
        if not isinstance(session.get("requested_sessions", []), list):
            errors.append("session_context.requested_sessions must be a list")
        if session.get("is_comparison") and session.get("target_schema") not in ("multi", "unsupported"):
            errors.append("session comparison requires target_schema 'multi'")
    elif "session_context" in payload:
        errors.append("session_context must be an object")

    ambiguity = payload.get("ambiguity")
    if isinstance(ambiguity, dict):
        if not isinstance(ambiguity.get("is_ambiguous", False), bool):
            errors.append("ambiguity.is_ambiguous must be a boolean")
        if ambiguity.get("is_ambiguous") and not ambiguity.get("clarification_question"):
            errors.append("ambiguous output requires a clarification_question")
    elif "ambiguity" in payload:
        errors.append("ambiguity must be an object")

    plan = payload.get("retrieval_plan")
    if isinstance(plan, dict):
        for key in (
            "knowledge_areas",
            "expected_tables",
            "expected_relationships",
            "expected_functions",
            "expected_rules",
            "expected_columns",
            "notes",
        ):
            if not isinstance(plan.get(key, []), list):
                errors.append(f"retrieval_plan.{key} must be a list")
        passes = plan.get("retrieval_passes", 1)
        if not isinstance(passes, int) or passes < 1:
            errors.append(f"invalid retrieval_plan.retrieval_passes: {passes!r}")
    elif "retrieval_plan" in payload:
        errors.append("retrieval_plan must be an object")

    conf = payload.get("confidence")
    if not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
        errors.append(f"confidence out of range: {conf!r}")

    if payload.get("is_multi_part") and not payload.get("sub_queries"):
        errors.append("is_multi_part requires sub_queries")

    for idx, sq in enumerate(payload.get("sub_queries") or []):
        if not isinstance(sq, dict):
            errors.append(f"sub_queries[{idx}] is not an object")
            continue
        if sq.get("primary_intent") not in _VALID_INTENT_VALUES:
            errors.append(f"invalid sub_queries[{idx}].primary_intent: {sq.get('primary_intent')!r}")

    return errors
