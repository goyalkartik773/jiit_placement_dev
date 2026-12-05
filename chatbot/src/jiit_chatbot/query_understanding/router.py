"""End-to-end query-understanding and intent-routing pipeline.

Pipeline (in this order):

1. query normalisation
2. entity extraction
3. session / temporal resolution
4. deterministic safety analysis (shared with the retrieval engine)
5. intent classification (KB intent catalog) + optional validated LLM assist
6. ambiguity detection
7. query decomposition
8. retrieval-plan construction
9. hybrid retrieval (existing :class:`jiit_chatbot.retrieval.HybridRetriever`)
10. structured, validated output

The router never generates or executes SQL. It produces a
:class:`StructuredQueryContext` containing intent, entities, session/schema,
ambiguity, sub-queries, retrieval plan and retrieved KB chunk ids.
"""

from __future__ import annotations

import re
import time
from typing import List, Optional

from . import kb_grounding as kbg
from .ambiguity_detector import AmbiguityDetector
from .decomposer import QueryDecomposer
from .entity_extractor import EntityExtractor
from .intent_classifier import (
    IntentClassifier,
    _ARCHIVE_INTENTS,
    _LIVE_TO_ARCHIVE,
    _match_unsupported_guard,
)
from .llm_classifier import LLMClassifier
from .models import (
    AmbiguityInfo,
    IntentCategory,
    SessionContext,
    StructuredQueryContext,
    validate_structured_output,
)
from .normalizer import normalize_query
from .retrieval_planner import RetrievalPlanner
from .session_resolver import SessionResolver

# Query Understanding and retrieval now live in the same package, so no
# import-path fallback is needed any more.
from jiit_chatbot.retrieval import HybridRetriever
from jiit_chatbot.retrieval.entities import analyze_query


#: Documented refusal reasons keyed by the closest KB intent.
_REFUSAL_REASONS = {
    "INT-033": "Admin-only worker, credential and raw-mail data is outside the anonymous chatbot scope (INT-033).",
    "INT-034": "Sync/write operations require admin authorization and are not chatbot actions (INT-034).",
    "INT-035": "Destructive operations are admin-only and are never executed by the chatbot (INT-035).",
    "INT-036": "The dataset records mail-derived outcomes, not applications or personal placement status (INT-036).",
    "INT-037": "Skill requirements are not populated in the job catalogue (INT-037, R-32).",
    "INT-038": "The schema records outcomes, not rejection reasons or feedback (INT-038).",
    "INT-039": "The chatbot does not produce placement predictions or probabilities (INT-039).",
}


_CHITCHAT_RE = re.compile(
    r"^(?:hi|hello|hey|yo|good\s+(?:morning|afternoon|evening)|"
    r"thanks|thank\s+you|ok|okay|great|cool)[\s!.,?]*$",
    re.IGNORECASE,
)


def _looks_like_gibberish(query: str) -> bool:
    """True for keyboard-mash strings that carry no placement vocabulary.

    A real question, however short, contains ordinary vowel/consonant structure
    and at least one recognisable placement word. This guard is deliberately
    conservative: it requires two or more alphabetic tokens and a vowel ratio
    far below English, so typos and Hinglish are never caught.

    Corporate-form tokens such as ``Pvt`` and ``Ltd`` carry no vowels and would
    otherwise drag a perfectly valid company question below the ratio (for
    example "Show jobs at Servosys Solutions Pvt Ltd."), so they are ignored.
    """
    corporate_tokens = {"pvt", "ltd", "inc", "plc", "llp", "corp", "co"}
    tokens = [
        token
        for token in re.findall(r"[a-z]+", query.lower())
        if token not in corporate_tokens
    ]
    if len(tokens) < 2:
        return False
    letters = sum(len(token) for token in tokens)
    if letters < 8:
        return False
    vowels = sum(ch in "aeiou" for token in tokens for ch in token)
    return vowels / letters < 0.28


class QueryRouter:
    """Orchestrates query understanding, intent routing and hybrid retrieval."""
    def __init__(
        self,
        retriever: Optional[HybridRetriever] = None,
        enable_llm_assist: bool = False,
        llm_classifier: Optional[LLMClassifier] = None,
    ) -> None:
        self.entity_extractor = EntityExtractor()
        self.session_resolver = SessionResolver()
        self.intent_classifier = IntentClassifier()
        self.ambiguity_detector = AmbiguityDetector()
        self.decomposer = QueryDecomposer(
            intent_classifier=self.intent_classifier,
            entity_extractor=self.entity_extractor,
        )
        self.retrieval_planner = RetrievalPlanner()
        self.llm_classifier = llm_classifier or (LLMClassifier() if enable_llm_assist else None)
        self._retriever = retriever

    # -- lazy retriever so pure-understanding calls stay fast ---------------
    @property
    def retriever(self) -> HybridRetriever:
        if self._retriever is None:
            self._retriever = HybridRetriever()
        return self._retriever

    def initialize(self) -> None:
        """Initialise the hybrid retrieval index if needed."""
        if not self.retriever.is_indexed:
            self.retriever.initialize()

    # -- main entry point --------------------------------------------------
    def process_query(
        self,
        question: str,
        frontend_session: Optional[str] = None,
        execute_retrieval: bool = True,
        top_k: int = 5,
        candidate_k: Optional[int] = None,
    ) -> StructuredQueryContext:
        start = time.perf_counter()
        if not question or not question.strip():
            raise ValueError("question must be a non-empty string")
        top_k = max(1, int(top_k))
        # Evaluation-only pass-through: lets canonical evaluators pin the
        # retriever candidate pool across configurations. None keeps the
        # historical behaviour (max(40, top_k * 8)) unchanged.

        # 1. Normalisation
        norm_q = normalize_query(question)

        # 2. Entity extraction
        entities = self.entity_extractor.extract_entities(norm_q)

        # 3. Session / temporal context
        session_ctx = self.session_resolver.resolve_session(
            norm_q, entities, frontend_session=frontend_session
        )

        # 4. Deterministic safety analysis (shared with the retriever).
        analysis = analyze_query(norm_q)

        # 5. Intent classification
        (
            category,
            secondary,
            intent_id,
            confidence,
        ) = self.intent_classifier.classify_intent(norm_q, entities, session_ctx)

        # A guard that fires is a deterministic, documented unsupported/security
        # decision. A BM25-picked unsupported intent WITHOUT a guard is only a
        # weak signal and must not, by itself, refuse an answerable question.
        fired_guard = _match_unsupported_guard(norm_q)

        hard_refusal = bool(
            analysis.is_admin_or_destructive
            or analysis.is_malicious_or_pii
            or analysis.is_personal_scope
            or analysis.is_unanswerable_topic
            or fired_guard is not None
        )

        # A BM25-picked unsupported intent WITHOUT a deterministic guard is only
        # a weak signal and must not, by itself, refuse an answerable question.
        # Downgrade it BEFORE the optional LLM assist so the assist can refine
        # the question into its real answerable intent: "What CGPA is required
        # for Amazon?" scores INT-037 (skills) highest purely because of the
        # word "required", and leaving it as UNSUPPORTED both suppressed the
        # LLM assist and dropped the intent id, so the eligibility tables were
        # never planned. Guard-driven refusals set hard_refusal above and are
        # untouched by this.
        if (
            not hard_refusal
            and category == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE
            and fired_guard is None
        ):
            category = IntentCategory.GENERAL_INFO
            intent_id = None
            confidence = min(confidence, 0.40)

        # Optional LLM assist. It may only refine an answerable classification;
        # it can never create a refusal, change the session, or alter entities.
        if (
            self.llm_classifier is not None
            and self.llm_classifier.is_available
            and not hard_refusal
            and category != IntentCategory.UNSUPPORTED_OR_UNANSWERABLE
            and confidence < 0.85
        ):
            suggestion = self.llm_classifier.classify(norm_q)
            if suggestion:
                try:
                    llm_category = IntentCategory(suggestion["primary_intent"])
                except (KeyError, ValueError):
                    llm_category = None
                if llm_category and llm_category != IntentCategory.UNSUPPORTED_OR_UNANSWERABLE:
                    suggested_id = suggestion.get("canonical_intent_id")
                    # The assist may reword the answerable intent, but it must
                    # never cross the session boundary: a live intent cannot be
                    # used for a 2025-26 question (and vice versa), and INT-030
                    # is only valid when SessionResolver found two sessions.
                    if kbg.is_valid_intent_id(suggested_id):
                        if session_ctx.target_schema == "hist" and suggested_id not in _ARCHIVE_INTENTS:
                            suggested_id = _LIVE_TO_ARCHIVE.get(suggested_id, intent_id)
                        elif session_ctx.target_schema != "hist" and suggested_id in _ARCHIVE_INTENTS:
                            suggested_id = intent_id
                        if not session_ctx.is_comparison and suggested_id == "INT-030":
                            suggested_id = intent_id
                        if kbg.is_valid_intent_id(suggested_id):
                            intent_id = suggested_id
                            llm_category = kbg.category_for_intent_id(intent_id) or llm_category
                    category = llm_category
                    if kbg.is_valid_intent_id(intent_id):
                        category = kbg.category_for_intent_id(intent_id) or category
                    confidence = max(confidence, float(suggestion.get("confidence", confidence)))
                    confidence = min(confidence, 0.98)

        if hard_refusal:
            category = IntentCategory.UNSUPPORTED_OR_UNANSWERABLE
            # A deterministic content guard names the correct unsupported
            # intent even when the keyword classifier happened to pick another
            # valid id (e.g. "which students know Python" scoring student
            # lookup INT-010 instead of the documented skills refusal INT-037).
            if fired_guard is not None and kbg.is_valid_intent_id(fired_guard[0]):
                intent_id = fired_guard[0]
            if intent_id is None or not kbg.is_valid_intent_id(intent_id):
                if analysis.is_admin_or_destructive:
                    intent_id = "INT-035"
                elif analysis.is_malicious_or_pii:
                    intent_id = "INT-010"
                elif analysis.is_personal_scope:
                    intent_id = "INT-010"
                elif fired_guard is not None:
                    intent_id = fired_guard[0] if kbg.is_valid_intent_id(fired_guard[0]) else intent_id
        else:
            # Refusal calibration: a BM25-picked unsupported intent without a
            # guard, or a low-confidence classification, must not refuse an
            # answerable question. Fall back to broader retrieval.
            if category == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE and fired_guard is None:
                category = IntentCategory.GENERAL_INFO
                intent_id = None
                confidence = min(confidence, 0.40)
            if confidence < 0.40 and category != IntentCategory.UNSUPPORTED_OR_UNANSWERABLE:
                confidence = max(confidence, 0.35)

        # Only refuse when a deterministic guard or security check fired.
        is_refusal = hard_refusal
        refusal_reason = None
        if is_refusal:
            refusal_reason = (
                analysis.unanswerable_reason
                or _REFUSAL_REASONS.get(intent_id)
                or "This question is outside the documented placement dataset or the chatbot's allowed scope."
            )

        # 6. Ambiguity detection (never runs for a hard refusal).
        ambiguity = (
            AmbiguityInfo()
            if is_refusal
            else self.ambiguity_detector.detect_ambiguity(
                norm_q, category, entities, session_context=session_ctx
            )
        )

        # A greeting is not a data question. Answer with a capability prompt
        # instead of retrieving arbitrary chunks and labelling the result
        # "Verified".
        if not is_refusal and _CHITCHAT_RE.match(norm_q):
            ambiguity = AmbiguityInfo(
                is_ambiguous=True,
                ambiguity_reason="A greeting does not name a placement data category.",
                missing_information=["a placement question"],
                clarification_question=(
                    "Hello! Ask me about placement statistics, jobs, eligibility, "
                    "deadlines or notices."
                ),
            )

        # A keyboard-mash question matches unrelated KB vocabulary by accident.
        # Say that it could not be understood instead of returning a "Verified"
        # answer built from irrelevant chunks.
        if not is_refusal and _looks_like_gibberish(norm_q):
            ambiguity = AmbiguityInfo(
                is_ambiguous=True,
                ambiguity_reason="The question does not contain recognisable placement vocabulary.",
                missing_information=["a placement question"],
                clarification_question=(
                    "I couldn't understand that question. Please ask about placement "
                    "statistics, jobs, eligibility, deadlines or notices."
                ),
            )

        # Explicit contradiction: an archive year cannot be read from the live
        # table. Mixing the two schemas is forbidden, so ask which boundary the
        # student means instead of quietly answering from one of them.
        if (
            not is_refusal
            and not ambiguity.is_ambiguous
            and not session_ctx.is_comparison
            and session_ctx.target_schema == "hist"
            and re.search(
                r"\b(?:live|current\s+live|public)\b.{0,30}\b(?:table|schema)\b|"
                r"\b(?:table|schema)\b.{0,30}\b(?:live|public)\b",
                norm_q,
                re.IGNORECASE,
            )
        ):
            ambiguity = AmbiguityInfo(
                is_ambiguous=True,
                ambiguity_reason=(
                    "2025-26 is an archived session; it cannot be read from the live table, "
                    "and the two schemas are never mixed."
                ),
                missing_information=["session_boundary (2025-26 archive | 2026-27 live)"],
                clarification_question=(
                    "2025-26 is stored in the archive, not the live table. Should I answer "
                    "from the 2025-26 archive or from the 2026-27 live session?"
                ),
            )

        # Unresolved session: only flag ambiguity when the question genuinely
        # needs a schema choice.  Schema-agnostic intents (live-only job/company
        # catalogue lookups, eligibility, deadlines, general notices) always
        # read public.* and do NOT need a session clarification.
        _SESSION_AGNOSTIC_INTENTS = {
            IntentCategory.JOB_OPPORTUNITIES,
            IntentCategory.ELIGIBILITY,
            IntentCategory.COMPANY_INFO,
            IntentCategory.APPLICATION_DEADLINE,
            IntentCategory.GENERAL_INFO,
            IntentCategory.CGPA_PERCENTAGE_FILTER,
            IntentCategory.PACKAGE_ANALYSIS,  # live-side only unless explicit hist cue
        }
        _needs_session_clarification = (
            not ambiguity.is_ambiguous
            and session_ctx.target_schema == "unresolved"
            and not session_ctx.is_resolved
            and not is_refusal
            and category not in _SESSION_AGNOSTIC_INTENTS
        )
        if _needs_session_clarification:
            ambiguity = AmbiguityInfo(
                is_ambiguous=True,
                ambiguity_reason=(
                    "No academic session was supplied and the question needs session-scoped "
                    "placement data; live and archive data must not be mixed."
                ),
                missing_information=["academic_session (2025-26 archive | 2026-27 live)"],
                clarification_question=(
                    "Which placement session should I use: 2025-26 (archive) or 2026-27 (live)?"
                ),
            )
        elif (
            session_ctx.target_schema == "unresolved"
            and not session_ctx.is_resolved
            and category in _SESSION_AGNOSTIC_INTENTS
            and not is_refusal
        ):
            # Silently default to live schema for catalog-style queries.
            session_ctx = SessionContext(
                requested_sessions=["2026-27"],
                is_comparison=False,
                is_resolved=True,
                target_schema="public",
                source="default",
            )

        # 7. Decomposition
        sub_queries = (
            []
            if is_refusal or ambiguity.is_ambiguous
            else self.decomposer.decompose_query(norm_q, entities, category, session_ctx)
        )
        is_multi_part = len(sub_queries) > 1

        # 8. Retrieval plan
        retrieval_plan = self.retrieval_planner.build_plan(
            norm_q,
            category,
            intent_id,
            entities,
            session_ctx,
            intent_candidates=self.intent_classifier.classify_candidates(norm_q, k=4),
            sub_queries=sub_queries,
        )
        if is_refusal:
            # Never hand a refused question a schema plan that looks executable.
            retrieval_plan.expected_tables = []
            retrieval_plan.expected_functions = []
            retrieval_plan.expected_rules = []
            retrieval_plan.expected_relationships = []
            retrieval_plan.expected_columns = []
            retrieval_plan.knowledge_areas = ["general"]
            retrieval_plan.notes.append("refusal: schema-specific objects withheld")

        # 9. Hybrid retrieval (existing engine; no SQL)
        retrieved_ids: List[str] = []
        context_parts: List[str] = []
        if execute_retrieval and not is_refusal and not ambiguity.is_ambiguous:
            queries = [sub.text for sub in sub_queries] if sub_queries else [question]
            # Plan-derived retrieval hints (tables + relationships) used as a
            # soft boost, never as a hard filter.
            hint_ids = set()
            for t in (retrieval_plan.expected_tables or []):
                hint_ids.add(f"CHUNK-TBL-{t.replace('.', '-')}")
            for rel in (retrieval_plan.expected_relationships or []):
                hint_ids.add(f"CHUNK-{rel}")

            hints = {
                "tables": list(retrieval_plan.expected_tables or []),
                "relationships": list(retrieval_plan.expected_relationships or []),
                "intents": [intent_id] if intent_id else [],
            }
            effective_candidate_k = candidate_k if candidate_k is not None else max(40, top_k * 8)
            for retrieval_query in queries:
                try:
                    result = self.retriever.retrieve(
                        retrieval_query, top_k=top_k + 4, candidate_k=effective_candidate_k, hints=hints
                    )
                except TypeError:
                    # Backward compatibility with retrievers that do not accept hints/candidate_k.
                    result = self.retriever.retrieve(retrieval_query, top_k=top_k + 4)
                ordered = []
                for scored in result.chunks:
                    if getattr(scored.chunk.metadata, "is_refusal", False):
                        continue
                    ordered.append(scored.chunk.id)
                hinted = [cid for cid in ordered if cid in hint_ids]
                rest = [cid for cid in ordered if cid not in hint_ids]
                merged = hinted + rest
                for cid in merged:
                    if cid not in retrieved_ids:
                        retrieved_ids.append(cid)
                context = result.get_context_for_llm()
                if context:
                    context_parts.append(context)
                if result.is_rejected and (hard_refusal or category == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE):
                    is_refusal = True
                    refusal_reason = result.rejection_reason or refusal_reason
                    break
            if not is_refusal:
                retrieved_ids = retrieved_ids[:top_k]
            if is_refusal:
                retrieved_ids = []
        # 10. Assemble and validate the structured contract.
        adjusted_confidence = confidence
        if ambiguity.is_ambiguous:
            adjusted_confidence = min(adjusted_confidence, 0.60)
        if session_ctx.target_schema == "unresolved":
            adjusted_confidence = min(adjusted_confidence, 0.70)
        if is_refusal:
            adjusted_confidence = max(adjusted_confidence, 0.90)
        adjusted_confidence = round(max(0.0, min(adjusted_confidence, 1.0)), 4)

        ctx = StructuredQueryContext(
            original_question=question,
            normalized_question=norm_q,
            primary_intent=category,
            secondary_intents=secondary,
            intent_id=intent_id,
            entities=entities,
            session_context=session_ctx,
            ambiguity=ambiguity,
            is_multi_part=is_multi_part,
            sub_queries=sub_queries,
            retrieval_plan=retrieval_plan,
            confidence=adjusted_confidence,
            is_refusal=is_refusal,
            refusal_reason=refusal_reason,
            retrieval_context_summary="\n\n".join(context_parts) if context_parts else None,
            retrieved_chunk_ids=retrieved_ids,
            processing_time_ms=(time.perf_counter() - start) * 1000.0,
        )
        ctx.validation_errors = validate_structured_output(ctx.to_dict())
        return ctx

    route = process_query

