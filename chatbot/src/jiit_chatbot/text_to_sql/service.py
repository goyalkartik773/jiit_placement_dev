"""Text-to-SQL orchestration: grounded preview only, never execution.

Pipeline (all deterministic except the LLM draft):

1. ``QueryRouter.process_query`` — the existing query-understanding pipeline
   supplies the intent, the resolver-owned session/schema, ambiguity and the
   retrieval plan. Refusals and clarification needs are handled *before* any
   LLM call.
2. ``schema_grounding.build_schema_context`` — turns the plan into a
   session-scoped, provenance-labelled schema context.
3. ``sql_generator.generate_sql`` — asks the existing LLM provider for a
   structured draft; its session/schema claims are ignored.
4. ``sql_validator.validate_sql`` — sqlglot-based read-only validation.
5. ``SqlPreviewResult`` — the only object returned. ``sql`` is filled **only**
   after validation passes, and ``executed`` is always ``False``.

There is deliberately no database connection, no cursor and no execution
method in this package. :func:`execute_sql` exists only as an explicit,
always-failing guard so a future caller cannot silently turn a preview into
an execution.
"""

from __future__ import annotations

import logging
from typing import List, Optional

from jiit_chatbot.query_understanding.llm_classifier import LLMClassifier
from jiit_chatbot.query_understanding.models import IntentCategory
from jiit_chatbot.query_understanding.router import QueryRouter

from .models import (
    SchemaContext,
    SqlGenerationStatus,
    SqlPreviewResult,
)
from .schema_grounding import build_schema_context
from .sql_generator import TextCompletionProvider, generate_sql
from .sql_validator import validate_sql

logger = logging.getLogger(__name__)

#: Explicit marker of the prototype's scope. No code path may flip it.
EXECUTION_DISABLED = True

_SESSION_FOR_SCHEMA = {"public": "2026-27", "hist": "2025-26"}

_DEFAULT_SESSION_QUESTION = "Which placement session should I use: 2025-26 (archive) or 2026-27 (live)?"


def execute_sql(*_args: object, **_kwargs: object) -> None:
    """Always-failing guard: this prototype never executes generated SQL."""
    raise NotImplementedError("The Text-to-SQL prototype produces previews only; execution is out of scope")


class TextToSqlService:
    """Generate validated SQL previews using the existing chatbot pipeline."""

    def __init__(
        self,
        router: Optional[QueryRouter] = None,
        llm: Optional[TextCompletionProvider] = None,
        enable_llm: bool = True,
    ) -> None:
        self.router = router or QueryRouter()
        self.llm: Optional[TextCompletionProvider] = llm
        if self.llm is None and enable_llm:
            # Reuse the router's provider/config when it has one; otherwise
            # construct the same configured provider (offline when no key).
            self.llm = getattr(self.router, "llm_classifier", None) or LLMClassifier()

    # -- result helpers -----------------------------------------------------
    @staticmethod
    def _result(
        status: SqlGenerationStatus,
        *,
        session: Optional[str] = None,
        schema: Optional[str] = None,
        sql: Optional[str] = None,
        tables_used: Optional[List[str]] = None,
        columns_used: Optional[List[str]] = None,
        assumptions: Optional[List[str]] = None,
        missing_context: Optional[List[str]] = None,
        requires_clarification: bool = False,
        clarification_question: Optional[str] = None,
        explanation: str = "",
        validation_errors: Optional[List[str]] = None,
        grounding_notes: Optional[List[str]] = None,
    ) -> SqlPreviewResult:
        return SqlPreviewResult(
            status=status,
            sql=sql,
            tables_used=list(tables_used or []),
            columns_used=list(columns_used or []),
            session=session,
            schema=schema,
            assumptions=list(assumptions or []),
            missing_context=list(missing_context or []),
            requires_clarification=requires_clarification,
            clarification_question=clarification_question,
            explanation=explanation,
            validation_errors=list(validation_errors or []),
            grounding_notes=list(grounding_notes or []),
            executed=False,  # never executed, regardless of status
        )

    # -- main entry point ---------------------------------------------------
    def generate_preview(
        self,
        question: str,
        frontend_session: Optional[str] = None,
        *,
        execute_retrieval: bool = False,
        top_k: int = 5,
        candidate_k: Optional[int] = None,
    ) -> SqlPreviewResult:
        """Return a validated SQL preview for *question*, never executed SQL.

        ``frontend_session`` remains authoritative: it is passed straight to
        the existing SessionResolver via the router. The LLM never chooses a
        session/schema and cannot override the resolver's decision.
        """
        if not isinstance(question, str) or not question.strip():
            return self._result(
                SqlGenerationStatus.FAILED,
                explanation="A non-empty question is required.",
            )

        try:
            query_ctx = self.router.process_query(
                question,
                frontend_session=frontend_session,
                execute_retrieval=execute_retrieval,
                top_k=top_k,
                candidate_k=candidate_k,
            )
        except Exception as exc:  # a pipeline bug must produce a result, not a crash
            logger.debug("Query understanding failed (%s)", type(exc).__name__)
            return self._result(
                SqlGenerationStatus.FAILED,
                explanation="The question could not be understood; no SQL was written.",
            )

        session_ctx = query_ctx.session_context
        schema = session_ctx.target_schema
        session = (
            session_ctx.requested_sessions[0]
            if session_ctx.requested_sessions
            else _SESSION_FOR_SCHEMA.get(schema, "")
        ) or None
        notes: List[str] = []

        # -- gates that must happen before generation -----------------------
        if query_ctx.is_refusal:
            notes.append("refusal decided by deterministic routing; LLM was not called")
            return self._result(
                SqlGenerationStatus.UNSUPPORTED,
                session=session,
                schema=schema if schema not in ("multi", "unresolved") else None,
                explanation=query_ctx.refusal_reason
                or "This question is outside the chatbot's documented read scope.",
                grounding_notes=notes,
            )

        if query_ctx.needs_clarification or query_ctx.ambiguity.is_ambiguous:
            ambiguity = query_ctx.ambiguity
            question_to_ask = ambiguity.clarification_question or _DEFAULT_SESSION_QUESTION
            return self._result(
                SqlGenerationStatus.CLARIFICATION_REQUIRED,
                session=session,
                schema=schema if schema in ("public", "hist") else None,
                requires_clarification=True,
                clarification_question=question_to_ask,
                missing_context=list(ambiguity.missing_information or []),
                explanation=ambiguity.ambiguity_reason
                or "The question needs clarification before a single-session query can be written.",
                grounding_notes=notes + ["session/schema not resolved; generation blocked"],
            )

        if query_ctx.is_multi_part:
            return self._result(
                SqlGenerationStatus.UNSUPPORTED,
                session=session,
                schema=schema if schema in ("public", "hist") else None,
                explanation="This question has multiple independent parts; one SELECT cannot answer it safely.",
                grounding_notes=notes + ["multi-part question; generation blocked"],
            )

        if schema in ("unsupported", "multi"):
            return self._result(
                SqlGenerationStatus.UNSUPPORTED,
                session=session,
                explanation=(
                    "This question needs more than one session schema; live and archive data must not be mixed."
                    if schema == "multi"
                    else "The requested academic session is unsupported."
                ),
                grounding_notes=notes + [f"session schema {schema!r}; generation blocked"],
            )

        if schema in ("unresolved", "") or not session_ctx.is_resolved or schema not in ("public", "hist"):
            return self._result(
                SqlGenerationStatus.CLARIFICATION_REQUIRED,
                session=session,
                requires_clarification=True,
                clarification_question=_DEFAULT_SESSION_QUESTION,
                missing_context=["academic_session (2025-26 archive | 2026-27 live)"],
                explanation="Session did not resolve to a single schema; generation is blocked.",
                grounding_notes=notes + [f"unresolved schema {schema!r}; generation blocked"],
            )

        if query_ctx.primary_intent == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE:
            return self._result(
                SqlGenerationStatus.UNSUPPORTED,
                session=session,
                schema=schema,
                explanation="This question is outside the documented placement dataset.",
                grounding_notes=notes + ["unsupported intent; LLM was not called"],
            )

        # -- grounded schema context ----------------------------------------
        schema_ctx: SchemaContext = build_schema_context(
            query_ctx, retrieved_chunk_ids=query_ctx.retrieved_chunk_ids
        )
        notes.extend(schema_ctx.notes)
        if schema_ctx.missing:
            notes.extend(f"missing: {item}" for item in schema_ctx.missing)
        if schema_ctx.unverified:
            notes.extend(f"unverified: {item}" for item in schema_ctx.unverified)

        if not schema_ctx.tables:
            return self._result(
                SqlGenerationStatus.UNSUPPORTED,
                session=schema_ctx.session,
                schema=schema,
                explanation="No authorized, intent-grounded tables are available for this question.",
                grounding_notes=notes,
            )

        # -- generation (untrusted draft) -----------------------------------
        draft = generate_sql(
            question,
            schema_ctx,
            self.llm,
            retrieval_summary=query_ctx.retrieval_context_summary,
        )
        notes.extend(draft.notes)

        if draft.status != SqlGenerationStatus.GENERATED:
            return self._result(
                draft.status,
                session=schema_ctx.session,
                schema=schema,
                assumptions=draft.assumptions,
                missing_context=draft.missing_context,
                requires_clarification=draft.requires_clarification,
                clarification_question=draft.clarification_question,
                explanation=draft.explanation,
                grounding_notes=notes,
            )

        # -- validation: the SQL never escapes unless this passes -----------
        errors, usage = validate_sql(draft.sql or "", schema_ctx)
        if errors:
            logger.debug("Generated SQL withheld: %s", "; ".join(errors[:3]))
            return self._result(
                SqlGenerationStatus.FAILED,
                session=schema_ctx.session,
                schema=schema,
                assumptions=draft.assumptions,
                explanation="The generated SQL did not pass the read-only schema validation and was withheld.",
                validation_errors=errors,
                grounding_notes=notes,
            )

        return self._result(
            SqlGenerationStatus.GENERATED,
            session=schema_ctx.session,
            schema=schema,
            sql=draft.sql,  # only place a draft may become a preview
            tables_used=usage.tables,
            columns_used=usage.columns,
            assumptions=draft.assumptions,
            explanation=draft.explanation or "Validated read-only SQL preview.",
            grounding_notes=notes,
        )
