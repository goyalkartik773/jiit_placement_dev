"""Central backend orchestrator for the JIIT placement chatbot.

Coordinates Query Understanding, retrieval, schema grounding, SQL generation,
validation, controlled execution, result processing, answer generation and final
response assembly. Reuses existing modules; no business logic is duplicated.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from jiit_chatbot.query_understanding.models import IntentCategory
from jiit_chatbot.query_understanding.router import QueryRouter

from jiit_chatbot.text_to_sql import TextToSqlService
from jiit_chatbot.text_to_sql.deterministic_sql import build_deterministic_sql
from jiit_chatbot.text_to_sql.models import SqlDraft, SqlGenerationStatus
from jiit_chatbot.text_to_sql.result_processing import process_result
from jiit_chatbot.text_to_sql.schema_grounding import build_schema_context
from jiit_chatbot.text_to_sql.sql_executor import ExecutionConfig, ExecutionResult, execute_sql
from jiit_chatbot.text_to_sql.sql_generator import generate_sql
from jiit_chatbot.text_to_sql.sql_validator import validate_sql

from .answer_generation import generate_hybrid_answer, generate_rag_answer, generate_sql_answer
from ..core.config import BackendConfig
from ..core.contracts import ChatAnswer, ChatSource, ChatTable

logger = logging.getLogger(__name__)

#: Student-facing button labels for the machine tokens the ambiguity detector
#: puts in ``missing_information``. The token is a field spec (useful to
#: developers, meaningless to a student) and the frontend uses each entry as
#: BOTH the button label and the follow-up message, so every replacement must
#: also be a question the router can route back into the right path.
_CLARIFICATION_OPTIONS: Dict[str, List[str]] = {
    "data_category (jobs | companies | branch_stats | offers | notices)": [
        "Show open jobs",
        "Company-wise selections",
        "Branch placement percentages",
        "Recent notices",
    ],
    "ranking_metric (package | selections | placement_percentage | cutoff)": [
        "Rank by package",
        "Rank by number of selections",
        "Rank by placement percentage",
    ],
    "count_grain (unique_students | placement_mappings)": [
        "Count unique students placed",
        "Count total job placement mappings",
    ],
    "comparison_targets (e.g. 2025-26 vs 2026-27, CSE vs ECE, Amazon vs Infosys)": [
        "Compare 2025-26 with 2026-27",
        "Compare CSE with ECE",
        "Compare Amazon with Infosys",
    ],
    "student_branch": ["For CSE students"],
    "cgpa_or_percentage": ["With 7 CGPA"],
    "target_job_or_preference": ["For Amazon jobs"],
    "job_or_company_reference": ["For Amazon"],
    "academic_session (2025-26 archive | 2026-27 live)": [
        "Use the 2026-27 live session",
        "Use the 2025-26 archive",
    ],
}


#: Phrases a grounded RAG answer uses when the retrieved context genuinely does
#: not answer the question. Used only to downgrade the answer's ``Kind``; it
#: never rewrites or blocks the text.
_NEGATIVE_ANSWER_RE = re.compile(
    r"\b("
    r"does not contain|do not contain|doesn't contain|didn't contain|"
    r"no information about|not (?:any |any relevant )?information (?:about|in)|"
    r"cannot find|can't find|could not find|couldn't find|"
    r"not (?:mentioned|available|present|found) in (?:the )?(?:context|records|data)|"
    r"unable to (?:find|answer)|"
    r"context (?:does not|doesn't) (?:contain|mention|include)|"
    r"could not produce a safe validated query|"
    r"cannot fulfill this request|"
    r"do not have access to|"
    r"no matching records"
    r")\b",
    re.IGNORECASE,
)


def _rag_answer_is_negative(text: str) -> bool:
    """True when a RAG answer says the retrieved context had no answer.

    Deterministic string check rather than a model judgement, so the ``Kind``
    label can never claim ``Verified`` for an answer that just admitted it has
    nothing verified to say.
    """
    return bool(text) and bool(_NEGATIVE_ANSWER_RE.search(text))


#: The chatbot's answerable topics, in capability order: (intent, description,
#: example questions). Single source of truth for both ``capabilities()`` and
#: the "no answer in the knowledge base" path, so a user who asked an
#: unanswerable question is immediately shown what *is* answerable instead of a
#: dead end, and the widget's suggestion chips stay deduplicated.
CAPABILITY_CATEGORIES: List[tuple] = [
    (
        "job_facts",
        "Job listings, companies, packages, deadlines, locations.",
        ["Which companies are hiring?", "Show jobs above 10 LPA"],
    ),
    (
        "eligibility",
        "Eligibility criteria stored for jobs.",
        ["What CGPA is required for Amazon?", "Which jobs allow 7 CGPA"],
    ),
    (
        "placement_stats",
        "Branch-wise and company-wise placement statistics.",
        ["Branch-wise placement percentage in 2025-26"],
    ),
    (
        "historical_data",
        "Archived 2025-26 placement data.",
        ["How many offers in 2025-26?"],
    ),
    (
        "notices",
        "Placement notices and announcements.",
        ["Latest placement notices"],
    ),
]

CAPABILITY_EXAMPLES: List[str] = [
    question
    for _intent, _desc, examples in CAPABILITY_CATEGORIES
    for question in examples
]


def _friendly_clarifications(missing: List[str], question: str) -> List[str]:
    """Turn ambiguity field specs into readable, routable button options."""
    options: List[str] = []
    for token in missing or []:
        options.extend(_CLARIFICATION_OPTIONS.get(token, [token]))
    if not options:
        options = [question]
    seen: set = set()
    unique: List[str] = []
    for option in options:
        key = " ".join(option.lower().split())
        if key and key not in seen:
            seen.add(key)
            unique.append(option)
    return unique[:4]


def _session_str(ctx: Any) -> Optional[str]:
    sc = getattr(ctx, "session_context", None)
    if sc is None:
        return None
    if getattr(sc, "requested_sessions", None):
        return sc.requested_sessions[0]
    schema = getattr(sc, "target_schema", None)
    return {"public": "2026-27", "hist": "2025-26"}.get(schema)


def _schema_str(ctx: Any) -> Optional[str]:
    sc = getattr(ctx, "session_context", None)
    if sc is None:
        return None
    schema = getattr(sc, "target_schema", None)
    return schema if schema in ("public", "hist") else None


_NAME_STOPWORDS = {
    "compare", "show", "list", "give", "tell", "what", "which", "who", "when",
    "where", "why", "how", "the", "this", "that", "these", "those", "for",
    "and", "with", "from", "into", "about", "between", "current", "live",
    "active", "next", "last", "previous", "top", "highest", "average",
    "median", "placement", "placements", "job", "jobs", "student", "students",
    "company", "companies", "eligibility", "criteria", "roster", "records",
    "branch", "session", "season", "corp", "ltd", "inc", "limited", "please",
    "me", "my", "is", "are", "was", "were", "do", "does", "did", "get",
}


def _question_names(question: str) -> List[str]:
    """Capitalised names in a question, excluding ordinary sentence words."""
    names: List[str] = []
    for token in re.findall(r"\b[A-Z][A-Za-z&.'-]{2,}\b", question or ""):
        if token.lower() in _NAME_STOPWORDS:
            continue
        if token not in names:
            names.append(token)
    return names


def _missing_names_note(
    question: str, text: str, processed: Any = None
) -> str:
    """Name entities the question asked about that have no matching record.

    A comparison must say that one side has no rows instead of silently
    dropping it (e.g. Amazon vs Google when Google has no eligibility record).
    A non-null aggregate or a result set with no company/name column already
    proves the filter matched, so it must not be contradicted by a blanket
    "no matching records" note.
    """
    lowered = (text or "").lower()
    if processed is not None:
        columns = getattr(processed, "columns", []) or []
        rows = getattr(processed, "rows", []) or []
        row_count = getattr(processed, "row_count", len(rows))
        entity_columns = [
            column
            for column in columns
            if any(token in str(column).lower() for token in ("company", "name"))
        ]
        if not entity_columns:
            if row_count == 0:
                pass  # genuinely empty result: report the requested names
            elif row_count == 1 and rows and all(
                value is None for value in rows[0].values()
            ):
                pass  # NULL aggregate: the filter matched nothing
            else:
                return ""
    missing = [name for name in _question_names(question) if name.lower() not in lowered]
    if not missing:
        return ""
    return " No matching records were found for " + ", ".join(missing) + "."


def _render_deterministic_sql_answer(
    processed: Any,
    session: Optional[str],
    question: str,
    tables_used: List[str],
    columns_used: List[str],
) -> str:
    """Render a deterministic SQL result without a generative model.

    The list of rows is itself the verified answer. Asking a model to
    paraphrase it introduced avoidable contradictions (a 32-row roster was
    described as "20 students" because the prompt excerpt showed 20 rows), so
    documented high-risk queries are rendered directly from the result.
    """
    rows = getattr(processed, "rows", []) or []
    columns = getattr(processed, "columns", []) or []
    row_count = getattr(processed, "row_count", len(rows))
    label = session or "the selected session"
    if row_count == 0 or not rows:
        text = generate_sql_answer(
            question,
            session,
            None,
            processed,
            tables_used,
            columns_used,
            bool(getattr(processed, "truncated", False)),
        )
        return text + _missing_names_note(question, text, processed)
    if row_count == 1:
        parts = [
            f"{str(column).replace('_', ' ')}: {rows[0].get(column)}"
            for column in columns
            if column in rows[0]
        ]
        if parts:
            text = f"For {label}: " + "; ".join(parts) + "."
        else:
            text = f"The database returned 1 matching record for {label}."
        return text + _missing_names_note(question, text, processed)
    shown = rows[:10]
    lines = [
        ", ".join(
            f"{str(column).replace('_', ' ')}={row.get(column)}"
            for column in columns
            if column in row
        )
        for row in shown
    ]
    truncation = (
        f" (showing the first {len(shown)} of {row_count}; result truncated)"
        if getattr(processed, "truncated", False)
        else (f" (showing the first {len(shown)})" if row_count > len(shown) else "")
    )
    text = (
        f"The database returned {row_count} matching record(s) for {label}{truncation}. "
        + " | ".join(lines)
    )
    return text + _missing_names_note(question, text, processed)

def _sql_fact_prefix(processed: Any, session: Optional[str]) -> str:
    """A deterministic, verified fact line for a SQL-backed answer.

    The LLM phrasing step is allowed to be concise, but it must not drop the
    one number the user asked for (a row count or an aggregate). Prefixing the
    exact result keeps the response verifiable regardless of provider output.
    """
    if processed is None:
        return ""
    rows = getattr(processed, "rows", []) or []
    columns = getattr(processed, "columns", []) or []
    row_count = getattr(processed, "row_count", len(rows))
    label = session or "the selected session"
    if not columns:
        return ""
    if row_count == 0:
        return f"The database returned 0 matching records for {label}."
    if getattr(processed, "truncated", False):
        return (
            f"The database returned at least {row_count} matching record(s) for "
            f"{label} (result truncated)."
        )
    if row_count == 1 and rows:
        parts = [
            f"{str(column).replace('_', ' ')} = {rows[0].get(column)}"
            for column in columns
            if column in rows[0]
        ]
        if parts:
            return f"Verified result for {label}: " + "; ".join(parts) + "."
    return f"The database returned {row_count} matching record(s) for {label}."


def _contextualize_followup(message: str, history: Optional[List[Dict[str, Any]]]) -> str:
    """Resolve short clarification clicks and anaphoric follow-ups using recent turns."""
    if not history:
        return message
    recent_users = [
        str(t.get("text") or "").strip()
        for t in history
        if str(t.get("role") or "").lower() == "user" and str(t.get("text") or "").strip()
    ]
    if not recent_users:
        return message

    last_user = recent_users[-1]
    msg_lower = message.lower().strip()

    # 1. Clarification follow-up: e.g. "Use the 2026-27 live session" / "Count unique students placed"
    if re.match(
        r"^(?:use\s+the\s+202[56]-2[67]|count\s+(?:unique|total)|rank\s+by|"
        r"for\s+(?:cse|ece|it|amazon|infosys)|compare\s+2025-26|show\s+open\s+jobs|"
        r"company-wise|branch\s+placement|recent\s+notices)\b",
        msg_lower,
    ):
        # Collect up to 2 prior user turns if there was a multi-step clarification
        prior_parts = [u for u in recent_users[-2:] if u.lower() != msg_lower]
        if prior_parts:
            return f"{' '.join(prior_parts)} ({message})"

    # 2. Anaphoric / elliptical follow-up: "Show its package", "What about Amazon?", "Compare it with last year"
    has_anaphora = bool(re.search(r"\b(?:its|it|that\s+company|that\s+job|this\s+company|same)\b", msg_lower))
    is_short_what_about = bool(re.match(r"^(?:what|how)\s+about\s+", msg_lower))
    if has_anaphora or is_short_what_about:
        from jiit_chatbot.query_understanding.entity_extractor import EntityExtractor
        from jiit_chatbot.query_understanding.models import EntityType

        extractor = EntityExtractor()
        cur_entities = extractor.extract_entities(message)
        cur_companies = [e.value for e in cur_entities if e.type == EntityType.COMPANY]
        cur_branches = [e.value for e in cur_entities if e.type == EntityType.BRANCH]
        # Find most recent company in prior user turns
        prev_company = None
        for u in reversed(recent_users):
            ents = extractor.extract_entities(u)
            comps = [e.value for e in ents if e.type == EntityType.COMPANY]
            if comps:
                prev_company = comps[0]
                break
        if has_anaphora and prev_company and not cur_companies:
            rewritten = re.sub(r"\bits\b", f"{prev_company}'s", message, flags=re.IGNORECASE)
            rewritten = re.sub(r"\b(?:it|that\s+company|this\s+company)\b", prev_company, rewritten, flags=re.IGNORECASE)
            return rewritten
        if is_short_what_about and cur_companies:
            # Replace previous company in last_user with the new company
            prev_ents = extractor.extract_entities(last_user)
            prev_comps = [e.value for e in prev_ents if e.type == EntityType.COMPANY]
            if prev_comps:
                return re.sub(re.escape(prev_comps[0]), cur_companies[0], last_user, flags=re.IGNORECASE)
        if is_short_what_about and cur_branches:
            # "What about ECE?" after a branch-wise stats question: keep the
            # original question (and its explicit session) and narrow it.
            branch = cur_branches[0]
            prev_ents = extractor.extract_entities(last_user)
            prev_branches = [e.value for e in prev_ents if e.type == EntityType.BRANCH]
            if prev_branches:
                return re.sub(
                    re.escape(prev_branches[0]), branch, last_user, flags=re.IGNORECASE
                )
            return f"{last_user} for {branch}"

    return message


class ChatBackend:
    """Stateful orchestrator. Construct once per process."""

    def __init__(self, config: Optional[BackendConfig] = None) -> None:
        self.config = config or BackendConfig.from_env()
        self.router = QueryRouter(enable_llm_assist=True)
        self.text_to_sql = TextToSqlService(router=self.router, enable_llm=True)
        self._initialized = False

    def initialize(self) -> None:
        if self._initialized:
            return
        self.router.initialize()
        self._initialized = True

    # -- capability contract --------------------------------------------------
    def capabilities(self) -> Dict[str, Any]:
        import datetime

        from ..core.contracts import ChatCapabilities, ChatCapabilityCategory

        cats = [
            ChatCapabilityCategory(Intent=intent, Description=desc, Examples=list(examples))
            for intent, desc, examples in CAPABILITY_CATEGORIES
        ]
        provider_available = bool(getattr(self.text_to_sql.llm, "is_available", False))
        db_connected = False
        if self.config.execution_enabled and self.config.has_db_credentials:
            try:
                from jiit_chatbot.text_to_sql.sql_executor import verify_readonly_role

                db_connected = bool(verify_readonly_role().get("ok"))
            except Exception:  # noqa: BLE001
                db_connected = False
        caps = ChatCapabilities(
            Categories=cats,
            DataSources=[
                "PostgreSQL placement data (read-only, session-scoped)",
                "Knowledge base (business rules, relationships, schema docs)",
            ],
            Limitations=[
                "No student-level PII is exposed.",
                "Live (2026-27) and archive (2025-26) data are never mixed.",
                "Execution is disabled unless CHATBOT_SQL_EXECUTION_ENABLED=true and a verified read-only DB role is configured.",
            ],
            Policy=[
                "Read-only SELECT statements only.",
                "Session resolved by the application, never by the model.",
            ],
            LlmProvider=f"{self.text_to_sql.llm.provider if self.text_to_sql.llm else 'none'}/"
            f"{getattr(self.text_to_sql.llm, 'model_name', '') if self.text_to_sql.llm else ''}",
            GeneratedAt=datetime.datetime.utcnow().isoformat() + "Z",
            RagAvailable=True,
            TextToSqlAvailable=provider_available,
            SqlExecutionEnabled=bool(self.config.execution_enabled and self.config.has_db_credentials),
            DatabaseConnected=db_connected,
            ProviderAvailable=provider_available,
        )
        return caps.model_dump()

    # -- controlled execution helpers ---------------------------------------
    def _execution_config(self) -> ExecutionConfig:
        return ExecutionConfig(
            enabled=True,
            host=self.config.pg_host,
            port=self.config.pg_port,
            database=self.config.pg_database,
            user=self.config.pg_user,
            password=self.config.pg_password,
            statement_timeout_ms=self.config.statement_timeout_ms,
            max_rows=self.config.max_rows,
            max_payload_bytes=self.config.max_payload_bytes,
            connection_timeout_s=self.config.connection_timeout_s,
            max_concurrent_executions=self.config.max_concurrent_executions,
            require_readonly_role=self.config.require_readonly_role,
        )

    def _run_validated_sql(
        self,
        sql: str,
        schema_ctx: Any,
        schema: str,
        session: Optional[str],
    ) -> tuple[Optional[ExecutionResult], List[str]]:
        """Validate one statement against its own session context, then run it."""
        errors, _usage = validate_sql(sql, schema_ctx)
        if errors:
            return None, errors
        if not (self.config.execution_enabled and self.config.has_db_credentials):
            return None, ["SQL execution is disabled in this deployment"]
        if self.config.require_readonly_role:
            from jiit_chatbot.text_to_sql.sql_executor import verify_readonly_role

            role_check = verify_readonly_role()
            if not role_check.get("ok"):
                return None, ["configured database role failed read-only verification"]
        result = execute_sql(
            sql,
            config=self._execution_config(),
            schema=schema,
            session=session,
        )
        if not result.success:
            return None, [result.error or "query execution failed"]
        return result, []

    def _comparison_answer(
        self,
        ctx: Any,
        request_id: Optional[str],
    ) -> Optional[ChatAnswer]:
        """Answer a two-session comparison with two separate validated queries.

        The knowledge base explicitly forbids UNIONing public and hist. This
        path therefore runs one query inside each session boundary and combines
        only the rendered values, never rows or identifiers.
        """
        plan = getattr(ctx, "retrieval_plan", None)
        expected = set(getattr(plan, "expected_tables", []) or [])
        if not ({"hist.stats_summary"} & expected and {"public.job_placed_students"} & expected):
            return None

        hist_ctx = build_schema_context(ctx, schema_override="hist")
        live_ctx = build_schema_context(ctx, schema_override="public")
        hist_sql = (
            "SELECT placed, batch_total, pct, avg_package, highest_package, "
            "total_offers, companies_total FROM hist.stats_summary "
            "WHERE season_id = '202526'"
        )
        live_sql = (
            "SELECT count(*) AS placement_records, "
            "count(DISTINCT student_roll_no) AS unique_students "
            "FROM public.job_placed_students"
        )
        hist_result, hist_errors = self._run_validated_sql(
            hist_sql, hist_ctx, "hist", "2025-26"
        )
        live_result, live_errors = self._run_validated_sql(
            live_sql, live_ctx, "public", "2026-27"
        )
        if hist_result is None or live_result is None:
            reason = "; ".join((hist_errors + live_errors)[:3]) or "comparison query failed"
            return ChatAnswer(
                Kind="Unavailable",
                Intent=str(getattr(ctx, "intent_id", None) or "INT-030"),
                Text=(
                    "I could not read both sessions for a safe comparison: "
                    f"{reason}. The sessions are never merged in one query."
                ),
                Sources=[],
                Session=None,
                Schema=None,
                AnswerSource="none",
                SqlMetadata={
                    "generated": True,
                    "validated": False,
                    "executed": False,
                    "tables_used": [],
                    "columns_used": [],
                    "execution_time_ms": None,
                    "comparison": True,
                },
                RequestId=request_id,
                Diagnostics={
                    "stage": "comparison_sql",
                    "reason": "query_failed",
                    "errors": [str(e) for e in (hist_errors + live_errors)[:3]],
                },
            )

        hist = process_result(hist_result, max_rows=self.config.max_rows)
        live = process_result(live_result, max_rows=self.config.max_rows)
        if not hist.rows or not live.rows:
            return None
        h = hist.rows[0]
        live_row = live.rows[0]
        text = (
            f"2025-26 (archive): {int(h.get('placed') or 0)} students placed out of "
            f"{int(h.get('batch_total') or 0)} ({float(h.get('pct') or 0):.2f}%), "
            f"{int(h.get('total_offers') or 0)} offers from {int(h.get('companies_total') or 0)} companies. "
            f"2026-27 (live, in progress): {int(live_row.get('unique_students') or 0)} unique students placed "
            f"across {int(live_row.get('placement_records') or 0)} placement records."
        )
        elapsed = (hist.execution_time_ms or 0) + (live.execution_time_ms or 0)
        return ChatAnswer(
            Kind="Verified",
            Intent=str(getattr(ctx, "intent_id", None) or "INT-030"),
            Text=text,
            Sources=[],
            Session=None,
            Schema=None,
            AnswerSource="sql",
            SqlMetadata={
                "generated": True,
                "validated": True,
                "executed": True,
                "tables_used": ["hist.stats_summary", "public.job_placed_students"],
                "columns_used": [
                    "hist.stats_summary.placed",
                    "hist.stats_summary.batch_total",
                    "hist.stats_summary.pct",
                    "hist.stats_summary.total_offers",
                    "hist.stats_summary.companies_total",
                    "public.job_placed_students.student_roll_no",
                ],
                "execution_time_ms": elapsed,
                "comparison": True,
                "queries": [hist_sql, live_sql],
                "notes": ["two separate session-scoped queries; public/hist are never unioned"],
            },
            RequestId=request_id,
        )

    # -- main entry ----------------------------------------------------------
    def handle_chat(
        self,
        message: str,
        profile: Optional[Dict[str, Any]] = None,
        include_evidence: bool = False,
        request_id: Optional[str] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        frontend_session: Optional[str] = None,
    ) -> ChatAnswer:
        self.initialize()
        message = (message or "").strip()
        if not message:
            return ChatAnswer(
                Kind="Unsupported",
                Intent="none",
                Text="Please enter a question.",
                AnswerSource="none",
                RequestId=request_id,
            )
        if len(message) > self.config.max_message_length:
            return ChatAnswer(
                Kind="Unsupported",
                Intent="none",
                Text=f"Question is too long (max {self.config.max_message_length} characters).",
                AnswerSource="none",
                RequestId=request_id,
            )
        # A bare "?" or punctuation-only string is not a question; do not send
        # it through retrieval (which previously produced a "Verified" answer).
        if not re.search(r"[A-Za-z0-9]{2,}", message):
            return ChatAnswer(
                Kind="Ambiguous",
                Intent="INT-021",
                Text="Please ask a specific question about JIIT placements.",
                AnswerSource="none",
                Session=frontend_session,
                RequestId=request_id,
            )

        effective_message = _contextualize_followup(message, history)

        diagnostics: Dict[str, Any] = {}

        try:
            ctx = self.router.process_query(
                effective_message,
                frontend_session=frontend_session,
                execute_retrieval=True,
                top_k=self.config.retrieval_top_k,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("router failed: %s", type(exc).__name__)
            return ChatAnswer(
                Kind="Unsupported",
                Intent="none",
                Text="I could not understand that question. Please rephrase.",
                AnswerSource="none",
                RequestId=request_id,
                Diagnostics={
                    "stage": "query_router",
                    "reason": "router_exception",
                    "exception_type": type(exc).__name__,
                },
            )

        session = _session_str(ctx)
        schema = _schema_str(ctx)
        intent = getattr(ctx, "intent_id", None) or (ctx.primary_intent.value if getattr(ctx, "primary_intent", None) else "unknown")
        sources: List[ChatSource] = []

        # Refusal / security / unsupported
        if getattr(ctx, "is_refusal", False):
            return ChatAnswer(
                Kind="Unsupported",
                Intent=str(intent),
                Text=getattr(ctx, "refusal_reason", None) or "This question is outside the chatbot's read scope.",
                Sources=sources,
                Session=session,
                Schema=schema,
                AnswerSource="none",
                RequestId=request_id,
            )

        # Ambiguity / clarification
        amb = getattr(ctx, "ambiguity", None)
        if getattr(ctx, "needs_clarification", False) or (amb is not None and getattr(amb, "is_ambiguous", False)):
            q = (amb.clarification_question if amb else None) or "Could you clarify your question?"
            missing = list(getattr(amb, "missing_information", []) or []) if amb else []
            return ChatAnswer(
                Kind="Ambiguous",
                Intent=str(intent),
                Text=q,
                Clarifications=_friendly_clarifications(missing, q),
                Sources=sources,
                Session=session,
                Schema=schema,
                AnswerSource="none",
                RequestId=request_id,
            )

        if getattr(ctx, "is_multi_part", False):
            # Multiple clauses can still be answered by one scoped SELECT when
            # they are aggregates over the same session (for example "how many
            # companies visited and how many students were placed in 2025-26?").
            # Cross-schema questions are still blocked below by the session
            # boundary; nothing is ever UNIONed across public/hist.
            pass

        unsupported_out_of_scope = (
            ctx.primary_intent == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE
            or str(intent) in {"INT-036", "INT-037", "INT-038", "INT-039"}
        )
        if unsupported_out_of_scope:
            return ChatAnswer(
                Kind="Unsupported",
                Intent=str(intent),
                Text="This question is outside the documented placement dataset or the chatbot's allowed scope.",
                Sources=sources,
                Session=session,
                Schema=schema,
                AnswerSource="none",
                RequestId=request_id,
            )

        schema_value = schema
        if getattr(
            getattr(ctx, "session_context", None), "is_comparison", False
        ):
            comparison = self._comparison_answer(ctx, request_id)
            if comparison is not None:
                return comparison
        if schema_value in ("unsupported", "multi", "unresolved", None, ""):
            # Ask for session clarification
            return ChatAnswer(
                Kind="Ambiguous",
                Intent=str(intent),
                Text="Which placement session should I use: 2025-26 (archive) or 2026-27 (live)?",
                Clarifications=_friendly_clarifications(
                    ["academic_session (2025-26 archive | 2026-27 live)"],
                    "Which placement session should I use: 2025-26 (archive) or 2026-27 (live)?",
                ),
                Sources=sources,
                Session=session,
                Schema=None,
                AnswerSource="none",
                RequestId=request_id,
            )

        # ---- SQL path ------------------------------------------------------
        # Decide: if the retrieval plan has expected tables, attempt SQL.
        plan = getattr(ctx, "retrieval_plan", None)
        expected_tables = list(getattr(plan, "expected_tables", []) or [])
        sql_result_text = None
        sql_table: Optional[ChatTable] = None
        sql_processed: Any = None
        sql_metadata: Dict[str, Any] = {
            "generated": False,
            "validated": False,
            "executed": False,
            "tables_used": [],
            "columns_used": [],
            "execution_time_ms": None,
        }
        rag_context = getattr(ctx, "retrieval_context_summary", None) or ""

        # Build schema context
        try:
            schema_ctx = build_schema_context(ctx, retrieved_chunk_ids=ctx.retrieved_chunk_ids)
        except Exception as exc:  # noqa: BLE001
            logger.warning("schema grounding failed: %s", type(exc).__name__)
            diagnostics["schema_grounding"] = {
                "reason": "schema_grounding_exception",
                "exception_type": type(exc).__name__,
            }
            schema_ctx = None

        sql_path_attempted = (
            str(intent) != "INT-032"
            and bool(expected_tables)
            and schema_ctx is not None
            and bool(getattr(schema_ctx, "tables", []))
        )

        if sql_path_attempted:
            draft = None
            deterministic = build_deterministic_sql(
                effective_message, schema_ctx, str(intent)
            )
            if deterministic:
                deterministic_errors, _deterministic_usage = validate_sql(
                    deterministic, schema_ctx
                )
                if not deterministic_errors:
                    draft = SqlDraft(
                        status=SqlGenerationStatus.GENERATED,
                        sql=deterministic,
                        explanation="Validated read-only SQL for a documented question pattern.",
                        notes=["deterministic_sql"],
                    )
                    sql_metadata["deterministic"] = True
                else:
                    logger.debug(
                        "Deterministic SQL withheld: %s",
                        "; ".join(deterministic_errors[:3]),
                    )
                    diagnostics["deterministic_sql"] = {
                        "reason": "withheld",
                        "error_count": len(deterministic_errors),
                        "errors": [str(e) for e in deterministic_errors[:3]],
                    }
            if draft is None:
                draft = generate_sql(
                    effective_message,
                    schema_ctx,
                    self.text_to_sql.llm,
                    retrieval_summary=rag_context,
                )
            # One corrective retry when the first statement fails validation:
            # the feedback names the exact defect (e.g. a join predicate that
            # only references one side), so the model can repair it. Validation
            # itself is never relaxed -- the retry must still pass the same
            # validator, otherwise we fall through to the honest failure text.
            if draft.status == SqlGenerationStatus.GENERATED and draft.sql:
                first_errors, _first_usage = validate_sql(draft.sql, schema_ctx)
                if first_errors:
                    repair = generate_sql(
                        effective_message,
                        schema_ctx,
                        self.text_to_sql.llm,
                        retrieval_summary=rag_context,
                        correction=(
                            "Your previous statement failed validation with these errors: "
                            + "; ".join(str(e) for e in first_errors[:5])
                            + ". Fix exactly those problems, keep the same intent, and "
                            "return one statement that satisfies every documented join "
                            "path and column rule."
                        ),
                    )
                    if repair.status == SqlGenerationStatus.GENERATED and repair.sql:
                        retry_errors, _retry_usage = validate_sql(repair.sql, schema_ctx)
                        if not retry_errors:
                            draft = repair
                            draft.notes = list(draft.notes or []) + ["repaired_after_validation_error"]
            if draft.status == SqlGenerationStatus.GENERATED and draft.sql:
                sql_metadata["generated"] = True
                errors, usage = validate_sql(draft.sql, schema_ctx)
                if not errors:
                    sql_metadata["validated"] = True
                    sql_metadata["tables_used"] = list(usage.tables)
                    sql_metadata["columns_used"] = list(usage.columns)

                    # Controlled execution (only if enabled + configured).
                    exec_result: Optional[ExecutionResult] = None
                    execution_allowed = self.config.execution_enabled and self.config.has_db_credentials
                    if execution_allowed and self.config.require_readonly_role:
                        from jiit_chatbot.text_to_sql.sql_executor import verify_readonly_role

                        role_check = verify_readonly_role()
                        execution_allowed = bool(role_check.get("ok"))
                        if not execution_allowed:
                            sql_metadata["execution_blocked"] = role_check.get("issues", [])

                    if execution_allowed:
                        exec_config = ExecutionConfig(
                            enabled=True,
                            host=self.config.pg_host,
                            port=self.config.pg_port,
                            database=self.config.pg_database,
                            user=self.config.pg_user,
                            password=self.config.pg_password,
                            statement_timeout_ms=self.config.statement_timeout_ms,
                            max_rows=self.config.max_rows,
                            max_payload_bytes=self.config.max_payload_bytes,
                            connection_timeout_s=self.config.connection_timeout_s,
                            max_concurrent_executions=self.config.max_concurrent_executions,
                            require_readonly_role=self.config.require_readonly_role,
                        )
                        exec_result = execute_sql(
                            draft.sql,
                            config=exec_config,
                            schema=schema_value,
                            session=session,
                        )
                        if exec_result.success:
                            sql_metadata["executed"] = True
                            sql_metadata["execution_time_ms"] = exec_result.execution_time_ms
                            processed = process_result(exec_result, max_rows=self.config.max_rows)
                            sql_processed = processed
                            if processed.columns:
                                # Keep an empty result in the response too: a
                                # zero-row Table (RowCount=0) is a useful,
                                # verifiable "no matches" signal for the
                                # frontend and for evaluation. Previously the
                                # Table was omitted, making "0 results"
                                # indistinguishable from "SQL did not run".
                                sql_table = ChatTable(
                                    Columns=processed.columns,
                                    Rows=processed.rows,
                                    RowCount=processed.row_count,
                                    Truncated=processed.truncated,
                                )
                            if sql_metadata.get("deterministic"):
                                sql_result_text = _render_deterministic_sql_answer(
                                    processed,
                                    session,
                                    effective_message,
                                    sql_metadata["tables_used"],
                                    sql_metadata["columns_used"],
                                )
                            else:
                                sql_result_text = generate_sql_answer(
                                    effective_message,
                                    session,
                                    schema_value,
                                    processed,
                                    sql_metadata["tables_used"],
                                    sql_metadata["columns_used"],
                                    processed.truncated,
                                )
                            sql_metadata["execution_time_ms"] = processed.execution_time_ms

                    if sql_result_text is None:
                        # Execution disabled or failed: provide a preview-level answer.
                        if exec_result is not None and not exec_result.success:
                            diagnostics["sql_execution"] = {"reason": "execution_failed"}
                            sql_result_text = (
                                f"I generated and validated a query for the {session} session, "
                                f"but execution failed: {exec_result.error}"
                            )
                        elif sql_metadata.get("execution_blocked"):
                            diagnostics["sql_execution"] = {"reason": "readonly_check_failed"}
                            sql_result_text = (
                                f"I generated and validated a read-only SQL query for the {session} session, "
                                "but execution is disabled because the configured database role did not pass read-only verification."
                            )
                        elif not self.config.execution_enabled:
                            sql_result_text = (
                                f"I generated and validated a read-only SQL query for the {session} session, "
                                f"but execution is disabled in this deployment. "
                                f"Tables: {', '.join(sql_metadata['tables_used'])}."
                            )
                        else:
                            sql_result_text = (
                                f"I generated and validated a read-only SQL query for the {session} session. "
                                f"Tables: {', '.join(sql_metadata['tables_used'])}."
                            )
                else:
                    sql_metadata["validation_errors"] = errors
                    diagnostics["sql_validation"] = {
                        "reason": "validation_failed",
                        "error_count": len(errors),
                    }
                    sql_result_text = "I could not produce a safe validated query for this question."

            elif draft.status == SqlGenerationStatus.CLARIFICATION_REQUIRED:
                # The model needs one specific detail before it can write a
                # safe statement (e.g. which of several Amazon roles to read).
                # Surface that question instead of silently degrading to a
                # generic "no information" answer.
                sql_metadata["needs_clarification"] = True
                clarify = (
                    getattr(draft, "clarification_question", None)
                    or "Could you narrow the question down, for example by job role or company?"
                )
                return ChatAnswer(
                    Kind="Ambiguous",
                    Intent=str(intent),
                    Text=str(clarify),
                    Clarifications=[str(clarify)],
                    Sources=sources,
                    Session=session,
                    Schema=schema_value,
                    AnswerSource="none",
                    SqlMetadata=sql_metadata,
                    RequestId=request_id,
                )

        # Determine answer source + final text
        has_sql = sql_result_text is not None
        has_rag = bool(rag_context and rag_context.strip())

        if has_sql and has_rag:
            if sql_metadata.get("deterministic"):
                # A deterministic statement is already the verified answer.
                # Letting the phrasing model blend retrieved prose into it
                # produced contradictions (e.g. a 32-student roster described
                # as "20 students") even though the table was correct.
                final_text = sql_result_text
                answer_source = "sql"
            else:
                final_text = generate_hybrid_answer(effective_message, session, sql_result_text, rag_context)
                answer_source = "hybrid"
        elif has_sql:
            final_text = sql_result_text
            answer_source = "sql"
        elif has_rag:
            final_text = generate_rag_answer(effective_message, rag_context, session)
            answer_source = "rag"
        else:
            final_text = "I could not find verified placement information for this question."
            answer_source = "none"

        if (
            sql_processed is not None
            and answer_source in {"sql", "hybrid"}
            and not sql_metadata.get("deterministic")
        ):
            fact_prefix = _sql_fact_prefix(sql_processed, session)
            if fact_prefix:
                final_text = f"{fact_prefix} {final_text}" if final_text else fact_prefix

        # Guard against retrieval-metadata leakage from LLM/RAG formatting.
        if isinstance(final_text, str):
            leak_markers = [
                "CHUNK-", "Relevant Placement Database Context", "query_intent",
                "table_definition", "join_path", "**Domain**", "Related Objects",
                "Join Predicate", "Ordered path", "Path: public.", "Path: hist.", "→", "->",
                "Function public.", "Function hist.", "Signature:", "Business use: Roster"
            ]
            if any(m.lower() in final_text.lower() for m in leak_markers):
                cleaned_fallback = generate_rag_answer(message, rag_context, session)
                if any(m.lower() in cleaned_fallback.lower() for m in leak_markers):
                    final_text = f"I could not retrieve verified placement records for {session or 'the selected session'}. Please check back or consult the placement office."
                else:
                    final_text = cleaned_fallback

        # Kind classification
        if sql_path_attempted and sql_metadata.get("validated"):
            kind = "Verified" if (sql_metadata.get("executed") or not self.config.execution_enabled) else "Partial"
        elif sql_path_attempted and not sql_metadata.get("validated"):
            # Schema/data query failed to produce valid SQL: never claim Verified.
            kind = "Unavailable"
        elif has_rag:
            # A RAG answer that admits the retrieved context does not answer the
            # question must not be labelled Verified: "Verified" tells the user
            # the statement came from verified records, and this one did not.
            kind = "Unavailable" if _rag_answer_is_negative(final_text) else "Verified"
        else:
            kind = "Unavailable"

        # Sources from retrieved chunk ids (best-effort)
        for cid in (getattr(ctx, "retrieved_chunk_ids", []) or [])[:8]:
            sources.append(ChatSource(Type="kb", Label=str(cid)))

        answer = ChatAnswer(
            Kind=kind,
            Intent=str(intent),
            Text=final_text,
            Sources=sources,
            Notes=list(getattr(ctx, "validation_errors", []) or []),
            Session=session,
            Schema=schema_value,
            AnswerSource=answer_source,
            SqlMetadata=sql_metadata,
            Table=sql_table,
            # An unanswerable question should end with a way forward, not a dead
            # end: offer questions the knowledge base can actually answer.
            SuggestedPrompts=list(CAPABILITY_EXAMPLES) if kind == "Unavailable" else [],
            RequestId=request_id,
            Diagnostics=diagnostics or None,
        )
        if include_evidence:
            answer.Evidence = None
        return answer


__all__ = ["ChatBackend"]

