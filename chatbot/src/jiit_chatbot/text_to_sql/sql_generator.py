"""SQL generation step: prompt construction and a strictly parsed LLM draft.

The prompt is built only from a grounded :class:`~text_to_sql.models.SchemaContext`
(session, schema, documented tables/columns/joins/rules/functions). The LLM is
the *only* non-deterministic part, so its output is treated as an untrusted
draft:

* the response must be JSON with a known status;
* the model's ``session``/``schema`` claims are ignored — the resolver is
  authoritative and the service overwrites those fields;
* a draft that admits ``missing_context`` or asks for clarification never
  carries SQL forward;
* the SQL text is **not** validated here — the service runs
  :func:`text_to_sql.sql_validator.validate_sql` before anything is returned.

No database connection is opened and nothing is executed.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Protocol

from .models import (
    SENSITIVITY_AGGREGATE_ONLY,
    SENSITIVITY_FORBIDDEN,
    SENSITIVITY_RESTRICTED,
    SchemaContext,
    SqlDraft,
    SqlGenerationStatus,
)

#: Guard rail: a preview longer than this is treated as a generation failure.
MAX_SQL_LENGTH = 8000

#: Guard rail: prompt evidence excerpt length.
_MAX_EVIDENCE_CHARS = 2000


class TextCompletionProvider(Protocol):
    """Minimal provider interface (satisfied by ``LLMClassifier``)."""

    def complete(self, prompt: str) -> Optional[str]:  # pragma: no cover - protocol
        ...


_SENSITIVITY_LABELS = {
    SENSITIVITY_FORBIDDEN: "FORBIDDEN",
    SENSITIVITY_AGGREGATE_ONLY: "aggregate-only (COUNT/SUM/AVG)",
    SENSITIVITY_RESTRICTED: "restricted (aggregate-shaped statements only)",
}


def _render_tables(schema_ctx: SchemaContext) -> str:
    lines: List[str] = []
    for table in schema_ctx.tables:
        header = f"- {table.name}"
        if table.purpose:
            header += f" - {table.purpose[:220]}"
        lines.append(header)
        if table.primary_keys:
            lines.append(f"    primary key: {', '.join(table.primary_keys)}")
        for column in table.columns:
            markers: List[str] = []
            if column.is_primary_key:
                markers.append("PK")
            if column.is_foreign_key:
                markers.append("FK")
            if column.pii and column.pii.lower() != "none":
                markers.append(f"pii:{column.pii}")
            label = _SENSITIVITY_LABELS.get(column.sensitivity)
            if label:
                markers.append(label)
            marker_text = f"  [{' ; '.join(markers)}]" if markers else ""
            business = f"  ({column.business_name})" if column.business_name else ""
            lines.append(f"    {column.name} {column.data_type or '?'}{business}{marker_text}")
    return "\n".join(lines)


def _render_relationships(schema_ctx: SchemaContext) -> str:
    if not schema_ctx.relationships:
        return "(none documented for these tables)"
    lines: List[str] = []
    for relationship in schema_ctx.relationships:
        left_cols = ", ".join(relationship.left_columns) or "?"
        right_cols = ", ".join(relationship.right_columns) or "?"
        line = (
            f"- {relationship.id} ({relationship.direction or 'documented'}) "
            f"{relationship.left}({left_cols}) -> {relationship.right}({right_cols})"
        )
        if relationship.predicate:
            line += f" | predicate: {relationship.predicate}"
        if relationship.caveat:
            line += f" | caveat: {relationship.caveat}"
        lines.append(line)
    return "\n".join(lines)


def _render_join_paths(schema_ctx: SchemaContext) -> str:
    if not schema_ctx.join_paths:
        return "(none documented for these tables)"
    lines: List[str] = []
    for join_path in schema_ctx.join_paths:
        line = (
            f"- {join_path.id}: {' -> '.join(join_path.path)}"
            f" | on: {join_path.on or '?'}"
            f" | type: {join_path.join_type or 'documented'}"
        )
        if join_path.caveat:
            line += f" | caveat: {join_path.caveat}"
        lines.append(line)
    return "\n".join(lines)


def _render_rules(schema_ctx: SchemaContext) -> str:
    if not schema_ctx.rules:
        return "(none apply)"
    lines: List[str] = []
    for rule in schema_ctx.rules:
        text = " ".join((rule.text or "").split())[:600]
        lines.append(f"- {rule.id} {rule.title}: {text}")
    return "\n".join(lines)


def _render_functions(schema_ctx: SchemaContext) -> str:
    if not schema_ctx.functions:
        return "(none documented for these tables)"
    lines: List[str] = []
    for function in schema_ctx.functions:
        callable_text = "CALLABLE in join predicates only" if function.callable else "documented, NOT callable here"
        lines.append(
            f"- {function.name} ({function.safety or 'unspecified'}; {callable_text}): "
            f"{(function.purpose or '')[:220]}"
        )
    return "\n".join(lines)


def build_prompt(
    question: str,
    schema_ctx: SchemaContext,
    retrieval_summary: Optional[str] = None,
) -> str:
    """Build the generation prompt from verified context only."""
    evidence = ""
    if retrieval_summary:
        excerpt = retrieval_summary.strip()[:_MAX_EVIDENCE_CHARS]
        evidence = (
            "\nADDITIONAL RETRIEVAL EVIDENCE (supports the context above; if it contradicts "
            "the tables/joins listed, ignore it):\n"
            f"{excerpt}\n"
        )

    return f"""You write ONE read-only PostgreSQL SELECT statement as a SQL preview for the JIIT placement chatbot. The statement is NEVER executed here, so it must be correct by construction from the documented schema below.

TRUSTED CONTEXT (fixed; never override):
- academic session: {schema_ctx.session or "unknown"}
- schema: {schema_ctx.schema or "unknown"} (the only schema you may reference)

DOCUMENTED TABLES AND COLUMNS
{_render_tables(schema_ctx)}

SENSITIVITY POLICY
- FORBIDDEN columns never appear anywhere.
- aggregate-only columns may appear only inside COUNT/SUM/AVG.
- restricted columns may be filtered/grouped, but a bare projection is only allowed in an aggregate-shaped statement (GROUP BY or an aggregate in the select list).
- Student names and roll numbers from public.job_placed_students or hist.placed_students are PERMITTED when the WHERE clause filters by company, job, or student identifier (name or roll number). Student emails, phone numbers, and passwords are always FORBIDDEN.
- For job listing queries (location, deadline, package, status), always generate a SELECT with appropriate filters from public.jobs — the keyword "available" maps to the status column value, never use it as a reason to refuse.
- For data freshness queries ("when was data last updated?"), use MAX(placed_at) from public.job_placed_students or MAX(received_at) from public.emails. Do NOT reference public.admin_script_runs.

DOCUMENTED RELATIONSHIPS
{_render_relationships(schema_ctx)}

DOCUMENTED JOIN PATHS (the only multi-hop joins you may write)
{_render_join_paths(schema_ctx)}

BUSINESS RULES (apply the ones relevant to the question)
{_render_rules(schema_ctx)}

DATABASE FUNCTIONS (documentation only)
{_render_functions(schema_ctx)}

HARD CONSTRAINTS
1. Exactly one statement, SELECT only, PostgreSQL dialect. No INSERT/UPDATE/DELETE/DDL/COPY/SET/transaction statements, no SELECT INTO, no FOR UPDATE.
2. No SELECT * (bare or qualified). List explicit columns.
3. Schema-qualify every table (for example {schema_ctx.schema}.jobs). Reference only {schema_ctx.schema}.*.
4. Only the tables and columns listed above. Never invent tables, columns, filters or values.
5. Only the documented joins and join paths, preserving their ON predicates (for example the company normaliser in JP-04). No comma joins, CROSS joins, or joins against subqueries/CTEs.
6. Do not invent filters: encode only conditions the question asks for, using documented values and rules.
7. Read-only builtin functions only; the only database function you may call is one marked CALLABLE.
8. Job openness follows R-01: a job is open only when status = 'Active' AND deadline >= now(). For questions asking what is hiring/open/available/accepting applications right now, apply BOTH conditions. For questions that name a date or time window (deadline, this week, next 7 days, upcoming, expired), encode exactly that window (a future-only window must also bound the past). Do not add a date predicate when the question asks neither openness nor a date; "active"/"listed"/"posted" alone maps to status only.
9. If the question needs data above (forbidden columns like credentials/personal emails/phone numbers, missing session, ambiguous grain), return status "clarification_required" with a specific question, or "unsupported" with a reason. Never fabricate. Student placement rosters (student name, roll number, company, branch) from `job_placed_students` or `hist.placed_students` are permitted placement records as specified in rule 12.
10. `public.jobeligibilities.criteria` is stored as `text` in PostgreSQL: whenever comparing `criteria` numerically (e.g. `<= 10`, `<= 7.0`), ALWAYS guard and cast with `criteria ~ '^[0-9]+(\\.[0-9]+)?$' AND criteria::numeric <= ...` (NEVER write `criteria <= 10` on raw text).
11. `hist.*.season_id` stores `'202526'` (no hyphen), NOT `'2025-26'`. Always filter archive `season_id` with `= '202526'` (or omit the filter when querying the single archived season).
12. When the question asks for students placed in a company or placement roster, select student_name, student_roll_no (or enrollment_number), and company_name (or company) from public.job_placed_students (live) or hist.placed_students (archive). For live, you may LEFT JOIN public.student_branch_campus on roll_no = student_roll_no to include branch. Always filter company with ILIKE '%<company>%'. Crucially: ensure all selected column qualifiers match the table aliases defined in your FROM and JOIN clauses (e.g. if public.job_placed_students is aliased as p, write p.student_name, p.student_roll_no; never reference undeclared aliases like s).
13. For branch-wise placement statistics in the archive (2025-26), use hist.stats_branches. Columns: season_id (text, value '202526'), branch (text), offers (integer), placed (integer), avg_package (numeric), highest (numeric), median (numeric), strength (integer), pct (numeric = placement percentage). Example: SELECT branch, placed, pct FROM hist.stats_branches WHERE season_id = '202526' ORDER BY pct DESC.
14. For total unique placed students count (live session), use: SELECT COUNT(DISTINCT student_roll_no) AS total_placed FROM public.job_placed_students.
15. For data freshness queries, use: SELECT MAX(placed_at) AS last_placement_update FROM public.job_placed_students; or SELECT MAX(received_at) AS last_email_received FROM public.emails. Never use admin_script_runs.
16. For branch/course eligibility queries (e.g. "Can Biotech students apply for Amazon?"), join public.jobs with public.jobeligibilitycourses on public.jobs.id = public.jobeligibilitycourses.sysjobuuid. Do NOT join public.jobeligibilitycourses directly to public.jobeligibilities. Example: SELECT j.company, c.course, c.branch FROM public.jobs j JOIN public.jobeligibilitycourses c ON j.id = c.sysjobuuid WHERE j.company ILIKE '%Amazon%' AND c.branch ILIKE '%Biotech%'.
17. UNIT RULE for job packages: public.jobs.package is numeric INR (annual CTC), NOT LPA. A small set of verified internship postings store a monthly stipend in the same column. 1 LPA = 100000 INR. When the user states a threshold in LPA/lakhs (for example "above 10 LPA" or "at least 12 LPA"), compare package to 10*100000 or 12*100000; never compare the raw LPA number (10) with package. When returning a package for display, prefer `package / 100000.0 AS package_lpa` (or a *_lpa alias) so a raw INR value can never be labelled LPA; keep raw package only when the question explicitly asks for rupees.
18. Eligibility cutoffs: public.jobeligibilities.level is the academic level (for example UG, PG, CLASS_X, CLASS_XII); criteria is the numeric cutoff stored as text. A CGPA/percentage question is answered from criteria, NOT by filtering level on 'CGPA'. Select level and criteria (or MIN/MAX(criteria)) for the company's jobs and interpret criteria: a value > 10 is a percentage, <= 10 is CGPA on the 10-point scale, 0 means no bar. Only filter level when the user explicitly names CLASS_X/CLASS_XII/PG.
{evidence}
OUTPUT CONTRACT
Return ONLY a JSON object (no markdown fences):
{{
  "status": "generated" | "clarification_required" | "unsupported" | "failed",
  "sql": "the single SELECT statement, or null",
  "tables_used": ["schema.table"],
  "columns_used": ["schema.table.column"],
  "assumptions": ["short, explicit assumptions"],
  "missing_context": ["anything required but not documented"],
  "requires_clarification": false,
  "clarification_question": "one specific question, or null",
  "explanation": "one or two sentences for the student"
}}
Do not include session or schema keys; the application sets them from the resolver.

QUESTION: {question}
"""


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    """Parse a JSON object from model text, tolerating markdown fences."""
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    try:
        payload = json.loads(cleaned)
    except (TypeError, ValueError):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            payload = json.loads(cleaned[start : end + 1])
        except (TypeError, ValueError):
            return None
    return payload if isinstance(payload, dict) else None


def _string_list(value: Any) -> List[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if isinstance(item, (str, int, float)) and str(item).strip()]


def _clean_sql(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    sql = value.strip()
    if sql.startswith("```"):
        sql = sql.strip("`").strip()
        if sql.lower().startswith("sql"):
            sql = sql[3:].strip()
    return sql or None


def _draft_from_payload(payload: Dict[str, Any], schema_ctx: SchemaContext) -> SqlDraft:
    notes: List[str] = []

    raw_status = payload.get("status")
    try:
        status = SqlGenerationStatus(str(raw_status).strip().lower())
    except (TypeError, ValueError):
        return SqlDraft(
            status=SqlGenerationStatus.FAILED,
            explanation="The SQL model returned an unknown status.",
            notes=[f"invalid_status:{raw_status!r}"],
        )

    if payload.get("session") is not None or payload.get("schema") is not None:
        notes.append(
            "model-supplied session/schema ignored; the application resolver is authoritative"
        )

    assumptions = _string_list(payload.get("assumptions"))
    missing_context = _string_list(payload.get("missing_context"))
    explanation = payload.get("explanation") if isinstance(payload.get("explanation"), str) else ""
    question = payload.get("clarification_question")
    question = question.strip() if isinstance(question, str) and question.strip() else None
    requires_clarification = payload.get("requires_clarification") is True
    sql = _clean_sql(payload.get("sql"))

    if status == SqlGenerationStatus.GENERATED:
        if requires_clarification or missing_context:
            notes.append("model reported missing context; SQL withheld in favour of clarification")
            return SqlDraft(
                status=SqlGenerationStatus.CLARIFICATION_REQUIRED,
                sql=None,
                assumptions=assumptions,
                missing_context=missing_context,
                requires_clarification=True,
                clarification_question=question,
                explanation=explanation
                or "The model needs more information before a validated query can be written.",
                notes=notes,
            )
        if sql is None:
            return SqlDraft(
                status=SqlGenerationStatus.FAILED,
                explanation="The SQL model reported success without a SQL statement.",
                notes=notes + ["missing_sql"],
            )
        if len(sql) > MAX_SQL_LENGTH:
            return SqlDraft(
                status=SqlGenerationStatus.FAILED,
                explanation="The generated SQL preview exceeded the size guard.",
                notes=notes + [f"sql_too_long:{len(sql)}"],
            )
        return SqlDraft(
            status=SqlGenerationStatus.GENERATED,
            sql=sql,
            assumptions=assumptions,
            missing_context=[],
            requires_clarification=False,
            clarification_question=None,
            explanation=explanation,
            notes=notes,
        )

    if status == SqlGenerationStatus.CLARIFICATION_REQUIRED:
        return SqlDraft(
            status=status,
            sql=None,
            assumptions=assumptions,
            missing_context=missing_context,
            requires_clarification=True,
            clarification_question=question,
            explanation=explanation or "More information is needed before SQL can be generated.",
            notes=notes,
        )

    # unsupported / failed: never carry SQL forward
    return SqlDraft(
        status=status,
        sql=None,
        assumptions=assumptions,
        missing_context=missing_context,
        requires_clarification=False,
        clarification_question=question,
        explanation=explanation,
        notes=notes,
    )


def generate_sql(
    question: str,
    schema_ctx: SchemaContext,
    llm: Optional[TextCompletionProvider],
    *,
    retrieval_summary: Optional[str] = None,
    correction: Optional[str] = None,
) -> SqlDraft:
    """Ask the LLM for a SQL draft; never raises, never validates, never runs SQL.

    *correction* is optional feedback from a caller that validated a previous
    draft and wants it repaired. It is appended verbatim to the prompt; it never
    bypasses or relaxes validation.
    """
    if llm is None:
        return SqlDraft(
            status=SqlGenerationStatus.FAILED,
            explanation="SQL generation is unavailable: no LLM provider is configured.",
            notes=["provider_unavailable"],
        )
    if getattr(llm, "is_available", True) is False:
        return SqlDraft(
            status=SqlGenerationStatus.FAILED,
            explanation="SQL generation is unavailable: the LLM provider has no credentials.",
            notes=["provider_unavailable"],
        )

    prompt = build_prompt(question, schema_ctx, retrieval_summary=retrieval_summary)
    if correction:
        prompt = (
            f"{prompt}\n\nCORRECTION FROM A STRICT VALIDATOR (fix these, do not "
            f"repeat them):\n{correction.strip()}\n"
        )
    draft = _request_draft(llm, prompt, question, schema_ctx)
    if draft.status == SqlGenerationStatus.FAILED and "invalid_json" in (draft.notes or []):
        # One strict retry: a single malformed JSON response used to degrade an
        # answerable question straight to "Unavailable" (observed for
        # "What CGPA is required for Amazon?").  The retry is still parsed by
        # the same strict parser and still has to pass the same validator.
        strict_prompt = (
            prompt
            + "\n\nCORRECTION: your previous response was not valid JSON. Return "
            "ONLY the JSON object described by OUTPUT CONTRACT, with no markdown "
            "fences, commentary or trailing text."
        )
        retry = _request_draft(llm, strict_prompt, question, schema_ctx)
        if retry.status == SqlGenerationStatus.GENERATED and retry.sql:
            draft = retry
    if draft.status != SqlGenerationStatus.GENERATED or not draft.sql:
        return draft

    if not _invented_date_filter(question, draft.sql):
        draft.notes = _dedupe_notes(draft.notes)
        return draft

    # One corrective retry: tell the model exactly which predicate was
    # unasked-for. If it still emits one, keep the original (validated) SQL
    # rather than looping or dropping the answer entirely.
    retry_prompt = (
        prompt
        + "\n\nCORRECTION: your previous statement filtered on a date/time value "
        "(for example deadline >= now()). The question did not ask about dates, "
        "deadlines or any time window, so that predicate must be removed. Status "
        "words alone select the rows. Return the corrected statement with no date "
        "predicate anywhere.\n"
    )
    retry = _request_draft(llm, retry_prompt, question, schema_ctx)
    if (
        retry.status == SqlGenerationStatus.GENERATED
        and retry.sql
        and not _invented_date_filter(question, retry.sql)
    ):
        retry.notes = _dedupe_notes(retry.notes + ["date_filter_removed"])
        return retry

    draft.notes = _dedupe_notes(draft.notes + ["date_filter_persisted"])
    return draft


def _request_draft(
    llm: TextCompletionProvider,
    prompt: str,
    question: str,
    schema_ctx: SchemaContext,
) -> SqlDraft:
    """Single LLM round-trip -> SqlDraft. Never raises."""
    try:
        text = llm.complete(prompt)
    except Exception as exc:  # a provider bug must not break the pipeline
        return SqlDraft(
            status=SqlGenerationStatus.FAILED,
            explanation="The SQL model could not be reached.",
            notes=[f"provider_error:{type(exc).__name__}"],
        )

    if not text:
        return SqlDraft(
            status=SqlGenerationStatus.FAILED,
            explanation="The SQL model returned no output.",
            notes=["empty_response"],
        )

    payload = _extract_json(text)
    if payload is None:
        return SqlDraft(
            status=SqlGenerationStatus.FAILED,
            explanation="The SQL model returned output that is not valid JSON.",
            notes=["invalid_json"],
        )

    return _draft_from_payload(payload, schema_ctx)


def _dedupe_notes(notes: List[str]) -> List[str]:
    seen: set = set()
    out: List[str] = []
    for note in notes:
        if note not in seen:
            seen.add(note)
            out.append(note)
    return out


#: Date/time functions and keywords that only belong in a query when the
#: question itself asked about dates, deadlines or a time window.
_DATE_PREDICATE_RE = re.compile(
    r"\b(now\s*\(|current_date|current_timestamp|current_time|"
    r"age\s*\(|interval\b|deadline\s*(>=|<=|<|>|=)|"
    r"(>=|<=|<|>|=)\s*(now\s*\(|current_date|current_timestamp))",
    re.IGNORECASE,
)

#: Words in the question that make a date predicate legitimate.
_QUESTION_ASKS_DATE_RE = re.compile(
    r"\b(deadlines?|due\s+dates?|dates?|today|tomorrow|yesterday|this\s+(week|month|year)|"
    r"next\s+(week|month|year|\d+\s+days?)|last\s+(week|month|year)|in\s+\d+\s+days?|upcoming|expired|passed|"
    r"open|opening|openings|hiring|available|accepting|right\s+now|currently|"
    r"open\s+(in|within)|how\s+many\s+days|when|schedule|timeline|month-by-month|"
    r"posted|published|since|before|after|between)\b",
    re.IGNORECASE,
)


def _invented_date_filter(question: str, sql: str) -> bool:
    """True when the SQL filters on time but the question never asked for it.

    Models reliably add ``deadline >= now()`` to plain list/count questions
    ("show active jobs"), where the user asked only about status. Because every
    stored deadline in this dataset is already in the past, that unasked-for
    predicate silently returns zero rows. This guard removes it only when the
    question has no date/openness cue.

    Openness cues (``open``, ``hiring``, ``right now``, ``accepting``) *do* ask
    for a date test: R-01 defines open as status = 'Active' AND deadline >=
    now(), so those predicates are kept.
    """
    if not sql or not _DATE_PREDICATE_RE.search(sql):
        return False
    return not _QUESTION_ASKS_DATE_RE.search(question or "")
