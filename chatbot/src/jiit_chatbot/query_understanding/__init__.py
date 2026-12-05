"""Query Understanding and Intent Routing for the JIIT Placement Chatbot.

Converts natural-language student questions into a validated
:class:`StructuredQueryContext` grounded in the placement database knowledge
base. The pipeline never generates or executes SQL; retrieval is delegated to
the existing :mod:`jiit_chatbot.retrieval`.

Main entry point::

    from jiit_chatbot.query_understanding import QueryRouter

    router = QueryRouter()
    context = router.process_query(
        "Which companies are hiring?",
        frontend_session="2026-27",
    )
"""

from .ambiguity_detector import AmbiguityDetector
from .decomposer import QueryDecomposer
from .entity_extractor import EntityExtractor, normalize_company_name
from .intent_classifier import IntentClassifier
from .llm_classifier import LLMClassifier
from .models import (
    AmbiguityInfo,
    EntityType,
    ExtractedEntity,
    IntentCategory,
    RetrievalPlan,
    SessionContext,
    StructuredQueryContext,
    SubQuery,
    validate_structured_output,
)
from .normalizer import normalize_query
from .retrieval_planner import RetrievalPlanner
from .router import QueryRouter
from .session_resolver import SessionResolver

__all__ = [
    "AmbiguityDetector",
    "AmbiguityInfo",
    "EntityExtractor",
    "EntityType",
    "ExtractedEntity",
    "IntentCategory",
    "IntentClassifier",
    "LLMClassifier",
    "QueryDecomposer",
    "QueryRouter",
    "RetrievalPlan",
    "RetrievalPlanner",
    "SessionContext",
    "SessionResolver",
    "StructuredQueryContext",
    "SubQuery",
    "normalize_company_name",
    "normalize_query",
    "validate_structured_output",
]
