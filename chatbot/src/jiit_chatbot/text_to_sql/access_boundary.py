"""ChatbotDataAccess read boundary and column-sensitivity policy.

The C# access layer (``backend/Services/Chatbot/ChatbotDataAccess.cs``) is not
present in this working tree, so the Text-to-SQL prototype derives the read
boundary from its documented sources instead of inventing a new one:

* KB chunk ``CHUNK-SEC-read-boundary`` — the nine guaranteed read sources and
  the strict-refusal list (admin, gmail, raw mail extraction, write/DDL);
* ``docs/system-audit/CHATBOT_KNOWLEDGE_MAP.md`` section 7 — the nine
  guaranteed ``fn_api_select_*`` read functions (functions are *documented*,
  not called by this prototype; see :data:`GUARANTEED_READ_FUNCTIONS`);
* business rules ``R-28`` (admin boundary) and ``R-30`` (destructive
  operations need approval);
* ``query_knowledge/intent_to_tables.json`` — the tables the documented,
  non-refusal intents actually need (this is what makes eligibility, roster
  and archive questions expressible without widening the boundary).

The result is **default deny**:

* a table is readable only if it is one of the guaranteed sources or is named
  by a documented non-refusal intent, and
* a table is never readable if it belongs to a prohibited family or is a
  test/backup artefact.

Column sensitivity is data-driven from ``columns/column_dictionary.json``
(the free-form ``pii`` marker) plus a small, explicit list of credential and
identity name patterns. Identity/credential rules are independent of the KB
marker (defence in depth); content rules only fire on tables the KB already
marks as personal.

Nothing here touches a database: every helper reads static KB artefacts.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, List, Optional, Set, Tuple

from jiit_chatbot.query_understanding import kb_grounding as kbg
from jiit_chatbot.query_understanding.models import IntentCategory

from .models import (
    SENSITIVITY_AGGREGATE_ONLY,
    SENSITIVITY_FORBIDDEN,
    SENSITIVITY_RESTRICTED,
    SENSITIVITY_SAFE,
)

# ---------------------------------------------------------------------------
# Guaranteed read sources (KB chunk CHUNK-SEC-read-boundary)
# ---------------------------------------------------------------------------

#: Tables explicitly guaranteed to the anonymous chatbot. Source item numbers
#: refer to the numbered list inside ``CHUNK-SEC-read-boundary``.
GUARANTEED_READ_SOURCES: Dict[str, str] = {
    "public.jobs": "CHUNK-SEC-read-boundary: guaranteed source 1 (active job listings)",
    "public.companies": "CHUNK-SEC-read-boundary: guaranteed source 2 (recruiter registry)",
    "public.offers": "CHUNK-SEC-read-boundary: guaranteed source 3 (CTC/stipend/role summaries)",
    "public.job_placed_students": "CHUNK-SEC-read-boundary: guaranteed source 4 (placement rosters)",
    "public.notices": "CHUNK-SEC-read-boundary: guaranteed source 5 (placement cell announcements)",
    "public.opportunities": "CHUNK-SEC-read-boundary: guaranteed source 6 (campus drives)",
    "public.student_branch_campus": "CHUNK-SEC-read-boundary: guaranteed source 7 (aggregate branch statistics)",
    "hist.companies": "CHUNK-SEC-read-boundary: guaranteed source 8 (archive)",
    "hist.seasons": "CHUNK-SEC-read-boundary: guaranteed source 8 (archive)",
}

#: The nine guaranteed read functions (knowledge map section 7). They are
#: listed so provenance can be shown, but this prototype never generates
#: function calls into ``FROM`` (parameter grounding is a later step).
GUARANTEED_READ_FUNCTIONS: Tuple[str, ...] = (
    "fn_api_select_jobs_v1",
    "fn_api_select_jobdetail_v1",
    "fn_api_select_company_placements_v1",
    "fn_api_select_branch_stats_v1",
    "fn_api_select_placed_students_v1",
    "fn_api_select_student_search_v1",
    "fn_api_select_notices_v1",
    "fn_api_select_email_notices_v1",
    "fn_api_select_email_notice_detail_v1",
)

#: Prohibited reads named directly by the KB boundary and rule R-28.
_PROHIBITED_EXACT: Set[str] = {
    "public.emailextractions",  # raw mail extraction
    "public.studentplacements",  # R-28 admin boundary
}

#: Prohibited families: ``admin_*`` and ``gmail*`` (case-insensitive prefix).
_PROHIBITED_PREFIXES: Dict[str, Tuple[str, ...]] = {
    "public": ("admin_", "gmail"),
}

#: Test/backup/infrastructure artefacts that must never be read.
_PROHIBITED_SUBSTRINGS: Tuple[str, ...] = (
    "_backup",
    "_bak",
    "_rockwell_",
    "__efmigrationshistory",
    "alembic_version",
    "import_log",
)

#: Schemas that only hold test data.
_PROHIBITED_SCHEMAS: Set[str] = {"app_test"}

#: System catalog schemas — never part of the chatbot data boundary.
SYSTEM_SCHEMAS: Set[str] = {"pg_catalog", "information_schema", "pg_toast"}


def is_prohibited(table: str) -> bool:
    """True when *table* belongs to a prohibited family or artefact class."""
    if not table:
        return True
    schema, _, name = table.partition(".")
    lowered_schema = schema.lower()
    lowered_name = name.lower()
    if lowered_schema in _PROHIBITED_SCHEMAS or lowered_schema.startswith("pg_"):
        return True
    if table.lower() in _PROHIBITED_EXACT:
        return True
    for prefix in _PROHIBITED_PREFIXES.get(lowered_schema, ()):
        if lowered_name.startswith(prefix):
            return True
    for marker in _PROHIBITED_SUBSTRINGS:
        if marker in lowered_name:
            return True
    return False


def is_system_schema(table: str) -> bool:
    """True when *table* lives in a PostgreSQL system catalog schema."""
    schema = table.partition(".")[0].lower()
    return schema in SYSTEM_SCHEMAS or schema.startswith("pg_")


def classify_table(table: str) -> str:
    """Classify *table* against the KB: ``unknown`` / ``prohibited`` / ``allowed``.

    ``allowed`` only means "inside the documented read boundary"; a caller must
    still check the resolved session schema before authorizing the table.
    """
    if not table:
        return "unknown"
    if is_prohibited(table):
        return "prohibited"
    if table not in kbg.valid_tables():
        return "unknown"
    return "allowed"


# ---------------------------------------------------------------------------
# Allow-list derivation
# ---------------------------------------------------------------------------


@lru_cache(maxsize=4)
def allowed_tables(schema: str) -> Dict[str, List[str]]:
    """Readable tables for *schema*, mapped to their provenance labels.

    Union of the guaranteed sources and the tables of documented non-refusal
    intents, minus every prohibited family. Both inputs are KB artefacts, so
    the allow-list moves with the knowledge base rather than with code.
    """
    result: Dict[str, List[str]] = {}

    for table, label in GUARANTEED_READ_SOURCES.items():
        if table.startswith(schema + "."):
            result.setdefault(table, []).append(label)

    for intent_id, entry in kbg.intent_to_tables().items():
        category = kbg.INTENT_ID_TO_CATEGORY.get(intent_id)
        if category is None or category == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE:
            # Refusal intents must never widen the read boundary.
            continue
        for table in entry.get("tables") or []:
            if not isinstance(table, str) or not table.startswith(schema + "."):
                continue
            if table not in kbg.valid_tables():
                continue
            result.setdefault(table, []).append(f"intent:{intent_id}")

    return {
        table: labels
        for table, labels in result.items()
        if not is_prohibited(table)
    }


def authorized_table(table: str, schema: str) -> bool:
    """True when *table* is readable in *schema* under the documented boundary."""
    return table in allowed_tables(schema)


# ---------------------------------------------------------------------------
# Column sensitivity policy
# ---------------------------------------------------------------------------

#: Credential material: forbidden in every position, whatever the KB says.
_CREDENTIAL_PATTERNS: Tuple[str, ...] = (
    "password",
    "passwd",
    "passphrase",
    "secret",
    "token",
    "api_key",
    "apikey",
    "access_key",
    "private_key",
    "credential",
    "jwt",
    "bearer",
    "auth_key",
    "auth_token",
)

#: Mail/notice content: forbidden when the KB marks the column personal.
#: (Short patterns match a whole ``_``-separated token; longer ones match as
#: substrings — see :func:`_matches`.)
_CONTENT_PATTERNS: Tuple[str, ...] = (
    "sender",
    "recipient",
    "subject",
    "snippet",
    "payload",
    "message",
    "content",
    "body",
    "cc",
    "bcc",
    "raw",
    "html",
    "mime",
)

#: Identity fields: usable only inside COUNT/SUM/AVG aggregates.
_IDENTITY_PATTERNS: Tuple[str, ...] = (
    "roll",
    "enrollment",
    "admission",
    "student_name",
    "studentname",
    "student_id",
    "studentid",
    "first_name",
    "last_name",
    "middle_name",
    "full_name",
    "applicant_name",
    "candidate_name",
    "owner_name",
    "contact_name",
    "display_name",
    "user_name",
    "username",
    "guardian",
    "father",
    "mother",
    "parent",
    "dob",
    "birth",
    "phone",
    "mobile",
    "telephone",
    "whatsapp",
    "address",
    "pincode",
    "zipcode",
    "email",
    "ssn",
    "pan",
    "aadhaar",
    "passport",
)

#: Company registries legitimately expose a company ``name``; everywhere else
#: a bare ``name`` column is a person's name and is identity-restricted.
_COMPANY_NAME_TABLES: Set[str] = {"public.companies", "hist.companies"}


def _matches(lowered_name: str, patterns: Tuple[str, ...]) -> bool:
    """Match *patterns* against a column name.

    Patterns of four characters or fewer must match a whole ``_``-separated
    token (so ``pan`` does not match ``company``); longer patterns match as
    substrings (so ``email`` matches ``offer_email_id``).
    """
    tokens = {token for token in lowered_name.split("_") if token}
    for pattern in patterns:
        if len(pattern) <= 4:
            if pattern in tokens:
                return True
        elif pattern in lowered_name:
            return True
    return False


def _pii_level(pii: Optional[str]) -> str:
    """Normalise the KB ``pii`` free text to ``high`` / ``medium`` / ``low`` / ``none``."""
    if not pii:
        return "none"
    lowered = str(pii).lower()
    if "high" in lowered:
        return "high"
    if "medium" in lowered:
        return "medium"
    if "low" in lowered:
        return "low"
    return "none"


def _is_identity(table: str, lowered_name: str) -> bool:
    if lowered_name == "name":
        return table not in _COMPANY_NAME_TABLES
    return _matches(lowered_name, _IDENTITY_PATTERNS)


def classify_column(table: str, name: str, pii: Optional[str]) -> str:
    """Return the sensitivity class of ``table.name``.

    Order matters: credentials are always forbidden, mail content is forbidden
    on personal tables, identity fields are aggregate-only, and the remaining
    high-PII columns are restricted to aggregate-shaped statements.
    """
    lowered = (name or "").lower()
    level = _pii_level(pii)

    if _matches(lowered, _CREDENTIAL_PATTERNS):
        return SENSITIVITY_FORBIDDEN
    if level in ("high", "medium") and _matches(lowered, _CONTENT_PATTERNS):
        return SENSITIVITY_FORBIDDEN
    if _is_identity(table, lowered):
        return SENSITIVITY_AGGREGATE_ONLY
    if level == "high":
        return SENSITIVITY_RESTRICTED
    return SENSITIVITY_SAFE


# ---------------------------------------------------------------------------
# Documented join-predicate functions
# ---------------------------------------------------------------------------

_JOIN_FUNCTION_RE = re.compile(r"\bfn_[a-z0-9_]+\b", re.IGNORECASE)

#: Catalog safety markers that mean "no writes, no side effects".
_SAFE_FUNCTION_SAFETIES: Set[str] = {"PURE", "READ_ONLY", "IMMUTABLE", "STABLE"}


@lru_cache(maxsize=1)
def documented_join_functions() -> Dict[str, str]:
    """Functions named inside documented join predicates (name -> join path).

    These are the only database functions the validator lets into generated
    SQL, because their semantics (argument and return meaning) are documented
    by the join path itself — e.g. ``fn_norm_company_v1`` in ``JP-04``.
    A function also has to be non-admin and side-effect free in the catalog.
    """
    out: Dict[str, str] = {}
    for join_path_id, record in kbg.join_path_catalog().items():
        for name in _JOIN_FUNCTION_RE.findall(str(record.get("on", "") or "")):
            catalog_record = kbg.function_catalog().get(name.lower())
            if not catalog_record:
                continue
            if catalog_record.get("admin_only"):
                continue
            safety = str(catalog_record.get("safety", "")).upper()
            writes = str(catalog_record.get("writes", "")).lower()
            if safety in _SAFE_FUNCTION_SAFETIES and "none" in writes:
                out[name.lower()] = join_path_id
    return out
