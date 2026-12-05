"""Deterministic SQL for the high-risk, well-documented question patterns.

The LLM draft is useful for open-ended phrasing, but a handful of intents have
an exact business definition in the knowledge base (R-01 openness, R-04 package
units, R-07 deadlines, eligibility levels, placement counts).  Those questions
used to change answer between runs, or silently lose a predicate, when the
provider was slow, quota-limited or malformed.

This module maps such a question to one read-only SELECT using only the tables
and columns already present in the grounded :class:`SchemaContext`.  It never
executes anything and never invents schema: the caller still runs the normal
``validate_sql`` gate, and only a statement that passes may be executed.
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .models import SchemaContext

_WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fourteen": 14,
    "thirty": 30,
}

_OPEN_CUES = re.compile(
    r"\b(hiring|open|opening|openings|accepting|vacanc(?:y|ies)|"
    r"right\s+now|currently|available)\b",
    re.IGNORECASE,
)
_ACTIVE_CUE = re.compile(r"\bactive\b", re.IGNORECASE)
_COUNT_CUE = re.compile(
    r"\b(how\s+many|count|number\s+of|kitn[aei]|kitne)\b", re.IGNORECASE
)
_COMPANY_CUE = re.compile(r"\bcompanies|company\b", re.IGNORECASE)
_ROSTER_CUE = re.compile(
    r"\b(roster|students?\s+(?:were\s+)?placed|who\s+was\s+placed|"
    r"placed\s+students|list\s+students)\b",
    re.IGNORECASE,
)
_PACKAGE_CUE = re.compile(r"\b(package|salary|ctc|pay)\b", re.IGNORECASE)
_HIGHEST_CUE = re.compile(r"\b(highest|maximum|max)\b", re.IGNORECASE)
_AVERAGE_CUE = re.compile(r"\b(average|avg|mean)\b", re.IGNORECASE)
_MEDIAN_CUE = re.compile(r"\bmedian\b", re.IGNORECASE)
_DEADLINE_CUE = re.compile(r"\b(deadlines?|due|last\s+date|closes?|closing)\b", re.IGNORECASE)
_WINDOW_RE = re.compile(
    r"\b(?:next|within|in|last)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten|fourteen|thirty)\s+days?\b",
    re.IGNORECASE,
)
_THIS_WEEK_RE = re.compile(r"\bthis\s+week\b|\bnext\s+week\b", re.IGNORECASE)
_THIS_MONTH_RE = re.compile(r"\bthis\s+month\b|\bnext\s+month\b", re.IGNORECASE)
_LOCATION_RE = re.compile(
    r"\b(noida|bangalore|bengaluru|gurgaon|gurugram|delhi|hyderabad|pune|"
    r"mumbai|chennai)\b",
    re.IGNORECASE,
)
_CGPA_CUE = re.compile(r"\b(cgpa|eligible|eligibility|cutoff|criteria)\b", re.IGNORECASE)
_PLACED_CUE = re.compile(r"\b(placed|placements?|selected|select|offers?)\b", re.IGNORECASE)
_UNIQUE_CUE = re.compile(r"\b(unique|distinct|total)\b", re.IGNORECASE)
_NOTICE_CUE = re.compile(r"\b(notices?|announcements?)\b", re.IGNORECASE)
_FRESHNESS_CUE = re.compile(r"\b(fresh|last\s+updated|updated|latest\s+data)\b", re.IGNORECASE)
_STUDENT_ROLL_RE = re.compile(r"\b([0-9]{8,12})\b")

#: Branch phrases mapped to the canonical names used by the branch-statistics
#: function.  Order matters: the multi-word/specialised branches must be
#: tested before the short acronyms so "EE-VLSI" never collapses to "ECE" and
#: "Intg. MTech" never collapses to "IT".  ``IT`` is matched case-sensitively
#: so the ordinary English word "it" is not mistaken for the branch.
_BRANCH_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bEE[\s-]?VLSI\b", re.IGNORECASE), "EE-VLSI"),
    (re.compile(r"\bEC[\s-]?ACT\b", re.IGNORECASE), "EC-ACT"),
    (
        re.compile(
            r"\b(?:INTG\.?|INTEGRATED)\s*M\.?\s*TECH\b", re.IGNORECASE
        ),
        "Intg. MTech",
    ),
    (re.compile(r"\bJUIT\b", re.IGNORECASE), "JUIT"),
    (
        re.compile(r"\b(?:BT|BIOTECH|BIO\s*TECH|BIOTECHNOLOGY)\b", re.IGNORECASE),
        "BT",
    ),
    (
        re.compile(
            r"\bCSE\b|(?i:\bCOMPUTER\s+SCIENCE(?:\s+AND\s+ENGINEERING)?\b)"
        ),
        "CSE",
    ),
    (
        re.compile(
            r"\bECE\b|(?i:\bELECTRONICS\s+AND\s+COMMUNICATION"
            r"(?:\s+ENGINEERING)?\b)"
        ),
        "ECE",
    ),
    (
        re.compile(r"\bIT\b|(?i:\bINFORMATION\s+(?:TECHNOLOGY|SCIENCE)\b)"),
        "IT",
    ),
]


def _question_branch(question: str) -> Optional[str]:
    """Return the canonical branch named in *question*, if any."""
    for pattern, canonical in _BRANCH_PATTERNS:
        if pattern.search(question or ""):
            return canonical
    return None


_CORPORATE_FORM_RE = re.compile(
    r"\b(?:pvt|private|limited|ltd|inc|incorporated|corp|corporation|plc|llp)\b\.?",
    re.IGNORECASE,
)


def _company_like_term(raw: str) -> str:
    """Turn a display company name into a robust ``ILIKE`` substring term.

    Strips a trailing sentence full stop and corporate forms such as
    ``Pvt. Ltd.`` while keeping meaningful punctuation (dots, ``&``,
    parentheses) that appears in the stored company names.  Removing the
    legal suffix lets ``Servosys Solutions Pvt Ltd.`` still match both
    ``servosys solutions`` and ``Servosys Solutions Pvt. Ltd.``.
    """
    term = re.sub(r"['\u2019]s\b", "", raw or "").strip()
    term = term.rstrip(".,;:!?").strip()
    term = _CORPORATE_FORM_RE.sub(" ", term)
    term = re.sub(r"\s+", " ", term).strip()
    return term.rstrip(".,;:!?").strip()


def _companies(question: str) -> List[str]:
    """Return every company named in *question* using the shared extractor."""
    found: List[str] = []
    try:
        from jiit_chatbot.query_understanding.entity_extractor import EntityExtractor
        from jiit_chatbot.query_understanding.models import EntityType

        for entity in EntityExtractor().extract_entities(question):
            if entity.type != EntityType.COMPANY:
                continue
            if getattr(entity, "source", "") == "explicit" and entity.normalized_value:
                # Alias match: use the canonical key (e.g. "Amazon India" ->
                # "amazon") so variants resolve to the same stored name.
                value = str(entity.normalized_value).strip()
            else:
                value = _company_like_term(str(entity.value or ""))
            value = value.rstrip(".,;:!?").strip()
            if value and value not in found:
                found.append(value)
    except Exception:  # noqa: BLE001 - fallback is optional, never fatal
        pass
    return found


def _company(question: str) -> Optional[str]:
    companies = _companies(question)
    return companies[0] if companies else None


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _window_days(question: str) -> Optional[int]:
    match = _WINDOW_RE.search(question)
    if match:
        token = match.group(1).lower()
        if token.isdigit():
            return int(token)
        return _WORD_NUMBERS.get(token)
    if _THIS_WEEK_RE.search(question):
        return 7
    if _THIS_MONTH_RE.search(question):
        return 30
    return None


def _package_threshold(question: str) -> Optional[tuple]:
    """Return ``(operator, rupees)`` for a lakh/LPA threshold, if present."""
    match = re.search(
        r"\b(above|over|more\s+than|greater\s+than|at\s+least|minimum|"
        r"below|under|less\s+than|at\s+most|up\s+to)\s*"
        r"(\d+(?:\.\d+)?)\s*(?:lpa|lakhs?|lacs?)\b",
        question,
        re.IGNORECASE,
    )
    if not match:
        match = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:lpa|lakhs?|lacs?)\b", question, re.IGNORECASE)
        if not match:
            return None
        return (">", float(match.group(1)) * 100_000.0)
    phrase = match.group(1).lower()
    number = float(match.group(2)) * 100_000.0
    if phrase in {"above", "over", "more than", "greater than"}:
        return (">", number)
    if phrase in {"below", "under", "less than"}:
        return ("<", number)
    if phrase in {"at most", "up to"}:
        return ("<=", number)
    return (">=", number)


def _jobs_table(schema: str) -> str:
    return f"{schema}.jobs"


# Live branch-wise stats (INT-012).  The canonical source is the documented
# ``public.fn_api_select_branch_stats_v1()``, but the SQL validator refuses
# functions in FROM ("table_function_not_allowed"), so this statement repeats
# the same documented roll -> branch/batch rule and head-count denominators
# using only ``public.job_placed_students``.  It returns the exact figures of
# the canonical function (CSE 40.20%, ECE 23.69%, ...); the numbers live in
# the database, not in the answer.  Tests pin the query shape and the audit
# compares the rendered answer with the function output.
_BRANCH_CLASSIFICATION_CTE = """
WITH rolls AS (
  SELECT DISTINCT btrim(student_roll_no) AS roll,
         regexp_replace(btrim(student_roll_no), '\\D', '', 'g') AS digits,
         student_roll_no ~ '[[:alpha:]]' AS has_alpha
  FROM public.job_placed_students
  WHERE student_roll_no IS NOT NULL AND btrim(student_roll_no) <> ''
), normalized AS (
  SELECT roll,
    CASE
      WHEN has_alpha THEN 'JUIT'
      WHEN digits LIKE '24%' THEN 'MTech'
      WHEN length(digits) = 9 OR digits = '' THEN 'JUIT'
      WHEN length(digits) >= 10 AND digits LIKE '99%' THEN substr(digits, 3)
      ELSE digits
    END AS core
  FROM rolls
), classified AS (
  SELECT roll,
    CASE
      WHEN core >= '23101000' AND core < '23102000' THEN 'BT'
      WHEN core >= '23102000' AND core < '23103000' THEN 'ECE'
      WHEN core >= '23103000' AND core < '23104000' THEN 'CSE'
      WHEN core >= '23104000' AND core < '23105000' THEN 'IT'
      WHEN core >= '23118000' AND core < '23119000' THEN 'EE-VLSI'
      WHEN core >= '23119000' AND core < '23120000' THEN 'EC-ACT'
      WHEN core >= '22803000' AND core < '22804000' THEN 'Intg. MTech'
      WHEN core >= '22802000' AND core < '22803000' THEN 'Intg. MTech'
      WHEN core >= '22801000' AND core < '22802000' THEN 'Intg. MTech'
      WHEN core >= '22903000' AND core < '22904000' THEN 'Intg. MTech'
      ELSE 'Other'
    END AS branch,
    CASE
      WHEN core >= '23101000' AND core < '23102000' THEN 55
      WHEN core >= '23102000' AND core < '23103000' THEN 325
      WHEN core >= '23103000' AND core < '23104000' THEN 709
      WHEN core >= '23104000' AND core < '23105000' THEN 62
      WHEN core >= '23118000' AND core < '23119000' THEN 62
      WHEN core >= '23119000' AND core < '23120000' THEN 52
      WHEN core >= '22803000' AND core < '22804000' THEN 57
      WHEN core >= '22802000' AND core < '22803000' THEN 57
      WHEN core >= '22801000' AND core < '22802000' THEN 57
      WHEN core >= '22903000' AND core < '22904000' THEN 57
      ELSE 0
    END AS batch_strength
  FROM normalized
)
"""

_LIVE_BRANCH_STATS_SQL = _BRANCH_CLASSIFICATION_CTE + """
SELECT branch,
       max(batch_strength) AS batch_strength,
       count(DISTINCT roll) AS placed_students,
       round(count(DISTINCT roll) * 100.0 / max(batch_strength), 2)
         AS placement_percentage
FROM classified
WHERE branch <> 'Other'/*BRANCH_FILTER*/
GROUP BY branch
ORDER BY placed_students DESC
"""

# Branch-scoped package aggregates mirror ``fn_api_select_branch_stats_v1()``:
# one best disclosed CTC per placed student, grouped by the same roll->branch
# rule. The package figure comes from ``offers.ctc_total`` joined through
# ``job_placed_students.offer_email_id`` (documented as JP-14); without the
# offers table the statement is not built (the generic branch-statistics path
# must not answer it by mistake).  The join is a LEFT JOIN so students with no
# disclosed figure still count towards ``placed_students``.
def _branch_case(roll_sql: str) -> str:
    """SQL CASE mapping a roll expression to its documented branch."""
    digits = f"regexp_replace(btrim({roll_sql}), '\\D', '', 'g')"
    core = (
        "CASE "
        f"WHEN {roll_sql} ~ '[[:alpha:]]' THEN 'JUIT' "
        f"WHEN {digits} LIKE '24%' THEN 'MTech' "
        f"WHEN length({digits}) = 9 OR {digits} = '' THEN 'JUIT' "
        f"WHEN length({digits}) >= 10 AND {digits} LIKE '99%' "
        f"THEN substr({digits}, 3) "
        f"ELSE {digits} END"
    )
    return (
        "CASE "
        f"WHEN {core} >= '23101000' AND {core} < '23102000' THEN 'BT' "
        f"WHEN {core} >= '23102000' AND {core} < '23103000' THEN 'ECE' "
        f"WHEN {core} >= '23103000' AND {core} < '23104000' THEN 'CSE' "
        f"WHEN {core} >= '23104000' AND {core} < '23105000' THEN 'IT' "
        f"WHEN {core} >= '23118000' AND {core} < '23119000' THEN 'EE-VLSI' "
        f"WHEN {core} >= '23119000' AND {core} < '23120000' THEN 'EC-ACT' "
        f"WHEN {core} >= '22803000' AND {core} < '22804000' THEN 'Intg. MTech' "
        f"WHEN {core} >= '22802000' AND {core} < '22803000' THEN 'Intg. MTech' "
        f"WHEN {core} >= '22801000' AND {core} < '22802000' THEN 'Intg. MTech' "
        f"WHEN {core} >= '22903000' AND {core} < '22904000' THEN 'Intg. MTech' "
        "ELSE 'Other' END"
    )


_LIVE_BRANCH_PACKAGE_SQL = f"""
WITH per_student AS (
  SELECT {_branch_case("jps.student_roll_no")} AS branch,
         btrim(jps.student_roll_no) AS roll,
         max(o.ctc_total) AS ctc
  FROM public.job_placed_students jps
  LEFT JOIN public.offers o
    ON o.email_id = jps.offer_email_id AND o.ctc_total > 0
  WHERE jps.student_roll_no IS NOT NULL
    AND btrim(jps.student_roll_no) <> ''
  GROUP BY 1, 2
)
SELECT branch,
       count(*) AS placed_students,
       count(ctc) AS students_with_package,
       round(avg(ctc) / 100000.0, 2) AS average_package_lpa,
       round((percentile_cont(0.5) WITHIN GROUP (ORDER BY ctc::double precision))::numeric
             / 100000.0, 2) AS median_package_lpa,
       round(max(ctc)::numeric / 100000.0, 2) AS highest_package_lpa
FROM per_student
WHERE branch <> 'Other'/*BRANCH_FILTER*/
GROUP BY branch
ORDER BY highest_package_lpa DESC NULLS LAST
"""


def _live_branch_stats(question: str) -> str:
    """Render the INT-012 statement, optionally narrowed to one branch."""
    branch = _question_branch(question)
    filter_sql = f" AND branch = {_quote(branch)}" if branch else ""
    return _LIVE_BRANCH_STATS_SQL.replace("/*BRANCH_FILTER*/", filter_sql)


def _live_branch_package(question: str) -> str:
    """Render the branch-scoped package aggregate for INT-012."""
    branch = _question_branch(question)
    filter_sql = f" AND branch = {_quote(branch)}" if branch else ""
    return _LIVE_BRANCH_PACKAGE_SQL.replace("/*BRANCH_FILTER*/", filter_sql)


def _deterministic_public(question: str, ctx: SchemaContext, intent_id: Optional[str]) -> Optional[str]:
    tables = set(ctx.table_names)
    q = question

    # -- shortlist by company (INT-018) ------------------------------------
    # Shortlists are announced by mail, so a company roster of shortlisted
    # students must join through shortlist_events. The live placement table
    # does not contain shortlist outcomes (R-19).
    if intent_id == "INT-018" and {
        "public.shortlist_students",
        "public.shortlist_events",
        "public.companies",
    } <= tables:
        company = _company(q)
        if company:
            return (
                "SELECT s.name, s.roll_no, s.branch, e.stage, c.name AS company "
                "FROM public.shortlist_students s "
                "JOIN public.shortlist_events e ON s.shortlist_event_id = e.id "
                "JOIN public.companies c ON e.company_id = c.id "
                f"WHERE c.name ILIKE {_quote('%' + company + '%')} "
                "ORDER BY s.name"
            )

    # -- student event trail (INT-019) -------------------------------------
    if intent_id == "INT-019" and "public.student_placement_events" in tables:
        roll = _STUDENT_ROLL_RE.search(q)
        if roll:
            return (
                "SELECT e.roll_no AS student_roll, e.event_type, "
                "e.normalized_status, e.stage, e.event_date, "
                "c.name AS company "
                "FROM public.student_placement_events e "
                "LEFT JOIN public.companies c ON e.company_id = c.id "
                f"WHERE e.roll_no = {_quote(roll.group(1))} "
                "ORDER BY e.event_date DESC NULLS LAST"
            )

    # -- job documents (INT-020) -------------------------------------------
    if intent_id == "INT-020" and {
        "public.jobdocuments",
        "public.jobs",
    } <= tables:
        company = _company(q)
        if company:
            return (
                "SELECT d.documentname, d.status, d.filesize, j.company, "
                "d.documentpath "
                "FROM public.jobdocuments d JOIN public.jobs j "
                "ON d.sysjobuuid = j.id "
                f"WHERE j.company ILIKE {_quote('%' + company + '%')} "
                "ORDER BY d.posteddatetime DESC NULLS LAST"
            )
        return (
            "SELECT d.documentname, d.status, d.filesize, j.company, "
            "d.documentpath FROM public.jobdocuments d JOIN public.jobs j "
            "ON d.sysjobuuid = j.id ORDER BY d.posteddatetime DESC NULLS LAST LIMIT 20"
        )

    # -- hiring-funnel round counts (INT-017) ------------------------------
    if intent_id == "INT-017" and {
        "public.funnel_counts",
        "public.companies",
    } <= tables:
        return (
            "SELECT c.name AS company, f.round_name, f.round_order, "
            "max(f.count) AS students "
            "FROM public.funnel_counts f JOIN public.companies c "
            "ON f.company_id = c.id "
            "GROUP BY c.name, f.round_name, f.round_order "
            "ORDER BY c.name, f.round_order"
        )

    # -- eligibility (jobs + jobeligibilities) -----------------------------
    if "public.jobeligibilities" in tables and _CGPA_CUE.search(q):
        companies = _companies(q)
        if companies:
            company_filter = " OR ".join(
                f"j.company ILIKE {_quote('%' + company + '%')}" for company in companies
            )
            if "public.jobs" in tables:
                return (
                    "SELECT j.company, j.jobprofile, e.level, e.criteria "
                    "FROM public.jobs j JOIN public.jobeligibilities e "
                    "ON j.id = e.sysjobuuid "
                    f"WHERE ({company_filter}) ORDER BY j.company, j.jobprofile, e.level"
                )
            return (
                "SELECT e.level, e.criteria FROM public.jobeligibilities e "
                f"WHERE e.sysjobuuid IN (SELECT j.id FROM public.jobs j WHERE {company_filter}) "
                "ORDER BY e.level"
            )
        if "public.jobs" in tables:
            return (
                "SELECT j.company, j.jobprofile, e.level, e.criteria "
                "FROM public.jobs j JOIN public.jobeligibilities e "
                "ON j.id = e.sysjobuuid ORDER BY j.company, e.level"
            )

    # -- notices -----------------------------------------------------------
    if "public.notices" in tables and _NOTICE_CUE.search(q):
        return (
            "SELECT title, content, createdat FROM public.notices "
            "WHERE status = 'Active' ORDER BY createdat DESC LIMIT 10"
        )

    # -- data freshness ----------------------------------------------------
    if "public.job_placed_students" in tables and _FRESHNESS_CUE.search(q):
        return (
            "SELECT MAX(placed_at) AS last_placement_update "
            "FROM public.job_placed_students"
        )

    # -- live branch-wise stats (INT-012) ----------------------------------
    if intent_id == "INT-012" and "public.job_placed_students" in tables:
        wants_package = bool(
            _PACKAGE_CUE.search(q)
            and (
                _HIGHEST_CUE.search(q)
                or _AVERAGE_CUE.search(q)
                or _MEDIAN_CUE.search(q)
            )
        )
        if wants_package:
            # The package figures live in offers. Without that table, return
            # None so the generative path can try instead of answering the
            # package question with a placement percentage.
            if "public.offers" not in tables:
                return None
            return _live_branch_package(q)
        return _live_branch_stats(q)

    if "public.jobs" in tables:
        jobs = "public.jobs"
        open_condition = "status = 'Active' AND deadline >= now()"

        # -- package thresholds and aggregates ---------------------------
        if _PACKAGE_CUE.search(q) or intent_id == "INT-003":
            # A company named in the question scopes the package figure.  The
            # aggregate paths below used to ignore it and answered a
            # company-specific question with the whole-season maximum/average.
            company = _company(q)
            company_clause = (
                f" AND company ILIKE {_quote('%' + company + '%')}"
                if company
                else ""
            )
            package_where = "WHERE 1=1" + company_clause
            threshold = _package_threshold(q)
            if threshold:
                operator, rupees = threshold
                select_cols = (
                    "company, jobprofile, package / 100000.0 AS package_lpa"
                )
                if _COUNT_CUE.search(q):
                    return (
                        f"SELECT count(*) AS matching_jobs FROM {jobs} "
                        f"WHERE package {operator} {rupees:g}{company_clause}"
                    )
                return (
                    f"SELECT {select_cols} FROM {jobs} "
                    f"WHERE package {operator} {rupees:g}{company_clause} "
                    "ORDER BY package DESC NULLS LAST"
                )
            if _HIGHEST_CUE.search(q):
                return (
                    "SELECT max(package) / 100000.0 AS highest_package_lpa "
                    f"FROM {jobs} {package_where}"
                )
            if _AVERAGE_CUE.search(q):
                return (
                    "SELECT avg(package) / 100000.0 AS average_package_lpa "
                    f"FROM {jobs} {package_where}"
                )
            if _MEDIAN_CUE.search(q):
                return (
                    "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY package) "
                    f"/ 100000.0 AS median_package_lpa FROM {jobs} {package_where}"
                )

        # -- deadline windows ---------------------------------------------
        days = _window_days(q)
        if days is not None and _DEADLINE_CUE.search(q):
            if _COUNT_CUE.search(q):
                return (
                    f"SELECT count(*) AS jobs_closing FROM {jobs} "
                    f"WHERE deadline >= now() AND deadline <= now() + interval '{days} days'"
                )
            return (
                "SELECT company, jobprofile, deadline, location, "
                "package / 100000.0 AS package_lpa "
                f"FROM {jobs} WHERE deadline >= now() "
                f"AND deadline <= now() + interval '{days} days' "
                "ORDER BY deadline"
            )

        # -- location ------------------------------------------------------
        location_match = _LOCATION_RE.search(q)
        if location_match and not _company(q):
            location = location_match.group(1)
            if _COUNT_CUE.search(q):
                return (
                    f"SELECT count(*) AS matching_jobs FROM {jobs} "
                    f"WHERE location ILIKE {_quote('%' + location + '%')}"
                )
            return (
                "SELECT company, jobprofile, location, deadline, "
                "package / 100000.0 AS package_lpa "
                f"FROM {jobs} WHERE location ILIKE {_quote('%' + location + '%')} "
                "ORDER BY company"
            )

        # -- company + role/deadline detail -------------------------------
        company = _company(q)
        if company and not _ROSTER_CUE.search(q) and not _PLACED_CUE.search(q):
            role_match = re.search(r"\b(sde|non\s*sde|intern(?:ship)?|analyst|engineer)\b", q, re.IGNORECASE)
            clauses = [f"company ILIKE {_quote('%' + company + '%')}"]
            if role_match:
                clauses.append(f"jobprofile ILIKE {_quote('%' + role_match.group(0) + '%')}")
            return (
                "SELECT company, jobprofile, deadline, location, "
                "package / 100000.0 AS package_lpa, packageinfo "
                f"FROM {jobs} WHERE {' AND '.join(clauses)} "
                "ORDER BY deadline NULLS LAST"
            )

        # -- open / hiring / active ---------------------------------------
        if _OPEN_CUES.search(q):
            if _COUNT_CUE.search(q):
                return f"SELECT count(*) AS open_jobs FROM {jobs} WHERE {open_condition}"
            if _COMPANY_CUE.search(q):
                return (
                    f"SELECT DISTINCT company FROM {jobs} WHERE {open_condition} "
                    "ORDER BY company"
                )
            return (
                "SELECT company, jobprofile, deadline, location, "
                "package / 100000.0 AS package_lpa "
                f"FROM {jobs} WHERE {open_condition} "
                "ORDER BY deadline NULLS LAST"
            )
        if _ACTIVE_CUE.search(q) and _COUNT_CUE.search(q):
            return f"SELECT count(*) AS active_jobs FROM {jobs} WHERE status = 'Active'"

    # -- placements / rosters ---------------------------------------------
    if "public.job_placed_students" in tables:
        students = "public.job_placed_students"
        company = _company(q)
        roll = _STUDENT_ROLL_RE.search(q)
        if roll and not _COMPANY_CUE.search(q):
            return (
                "SELECT student_name, student_roll_no, company_name, placed_at "
                f"FROM {students} WHERE student_roll_no = {_quote(roll.group(1))}"
            )
        if _ROSTER_CUE.search(q) and company and not _COUNT_CUE.search(q):
            return (
                "SELECT student_name, student_roll_no, company_name, placed_at "
                f"FROM {students} WHERE company_name ILIKE {_quote('%' + company + '%')} "
                "ORDER BY student_name"
            )
        if _UNIQUE_CUE.search(q) and _PLACED_CUE.search(q):
            return (
                "SELECT count(DISTINCT student_roll_no) AS unique_students "
                f"FROM {students}"
            )
        if company and _PLACED_CUE.search(q):
            if _COUNT_CUE.search(q):
                return (
                    "SELECT count(*) AS placements, "
                    "count(DISTINCT student_roll_no) AS unique_students "
                    f"FROM {students} WHERE company_name ILIKE {_quote('%' + company + '%')}"
                )
            return (
                "SELECT student_name, student_roll_no, company_name, placed_at "
                f"FROM {students} WHERE company_name ILIKE {_quote('%' + company + '%')} "
                "ORDER BY student_name"
            )

    return None


def _deterministic_hist(question: str, ctx: SchemaContext, intent_id: Optional[str]) -> Optional[str]:
    tables = set(ctx.table_names)
    q = question

    # -- companies hired without a posting (INT-029) -----------------------
    # The archive company rollup lists 137 companies whose name has no
    # hist.jobs posting in the same season; this mirrors the documented
    # fn_hist_hired_no_posting_v1 definition (exact company-name match).
    if intent_id == "INT-029" and {
        "hist.companies",
        "hist.jobs",
    } <= tables:
        return (
            "SELECT c.name, c.students_count, c.avg_package "
            "FROM hist.companies c LEFT JOIN hist.jobs j "
            "ON j.company = c.name AND j.season_id = c.season_id "
            "WHERE c.season_id = '202526' AND j.company IS NULL "
            "ORDER BY c.students_count DESC NULLS LAST, c.name"
        )

    # "How many companies visited/came?" counts the distinct companies that
    # actually placed a student (167 for 2025-26), which is the archive's
    # documented companies_total. hist.companies is the raw registry (165) and
    # undercounts the business definition used by the season summary.
    if (
        "hist.placed_students" in tables
        and _COMPANY_CUE.search(q)
        and _COUNT_CUE.search(q)
        and not _PLACED_CUE.search(q)
        and not re.search(r"\b(which|top|most|highest|list)\b", q, re.IGNORECASE)
    ):
        return (
            "SELECT count(DISTINCT company) AS total_companies "
            "FROM hist.placed_students"
        )
    if (
        "hist.stats_summary" in tables
        and _COMPANY_CUE.search(q)
        and _COUNT_CUE.search(q)
        and not _PLACED_CUE.search(q)
        and not re.search(r"\b(which|top|most|highest|list)\b", q, re.IGNORECASE)
    ):
        return (
            "SELECT companies_total, companies_with_data FROM hist.stats_summary "
            "WHERE season_id = '202526'"
        )

    if "hist.placed_students" in tables:
        roll = _STUDENT_ROLL_RE.search(q)
        if roll:
            return (
                "SELECT student_name, enrollment_number, company, role, package_lpa "
                "FROM hist.placed_students "
                f"WHERE enrollment_number = {_quote(roll.group(1))}"
            )
        if re.search(r"\bcompan(?:y|ies)\b.*\b(?:most|top|highest)\b|\b(?:most|top|highest)\b.*\bcompan", q, re.IGNORECASE):
            return (
                "SELECT company, count(*) AS placed_count FROM hist.placed_students "
                "GROUP BY company ORDER BY placed_count DESC LIMIT 10"
            )
        company = _company(q)
        if company and re.search(r"\b(most|top|highest)\b", q, re.IGNORECASE):
            return (
                "SELECT company, count(*) AS placed_count FROM hist.placed_students "
                f"WHERE company ILIKE {_quote('%' + company + '%')} GROUP BY company"
            )

    if "hist.stats_branches" in tables and _question_branch(q):
        branch = _question_branch(q)
        return (
            "SELECT branch, placed, strength, pct, avg_package, highest, median "
            "FROM hist.stats_branches "
            f"WHERE season_id = '202526' AND branch ILIKE {_quote('%' + branch + '%')} "
            "ORDER BY branch"
        )
    if "hist.stats_branches" in tables and re.search(r"\bbranch", q, re.IGNORECASE):
        return (
            "SELECT branch, placed, strength, pct, avg_package, highest, median "
            "FROM hist.stats_branches WHERE season_id = '202526' ORDER BY branch"
        )

    if "hist.jobs" in tables and re.search(r"\b(jobs?|postings?)\b", q, re.IGNORECASE):
        return (
            "SELECT company, job_profile, location, deadline, "
            "package_rupees / 100000.0 AS package_lpa "
            "FROM hist.jobs ORDER BY deadline NULLS LAST"
        )

    if "hist.stats_summary" in tables and (
        _COUNT_CUE.search(q) or _PLACED_CUE.search(q) or intent_id in {"INT-024", "INT-030"}
    ):
        return (
            "SELECT placed, batch_total, pct, avg_package, median_package, "
            "highest_package, total_offers, unique_students, companies_total, "
            "companies_with_data FROM hist.stats_summary WHERE season_id = '202526'"
        )

    return None


def build_deterministic_sql(
    question: str,
    context: SchemaContext,
    intent_id: Optional[str] = None,
) -> Optional[str]:
    """Return a documented SELECT for a recognised high-risk pattern.

    ``None`` means the pattern is not deterministic; the normal LLM draft path
    remains responsible.  The statement is not trusted: the caller must run
    :func:`jiit_chatbot.text_to_sql.sql_validator.validate_sql` before using it.
    """
    if not question or context is None or context.schema not in {"public", "hist"}:
        return None
    try:
        if context.schema == "public":
            return _deterministic_public(question, context, intent_id)
        return _deterministic_hist(question, context, intent_id)
    except Exception:  # noqa: BLE001 - a fallback must never break the pipeline
        return None


__all__: List[str] = ["build_deterministic_sql"]
