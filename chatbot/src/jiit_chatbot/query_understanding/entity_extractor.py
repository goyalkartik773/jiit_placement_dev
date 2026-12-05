"""Entity Extraction for JIIT Placement questions.

Extracts typed, normalised entities grounded in the placement schema:

- ``SESSION``    — 2025-26 (archive ``hist``) and 2026-27 (live ``public``)
- ``BRANCH``     — CSE / IT / ECE / BT / MCA / B.Tech / M.Tech / MBA / BBA
- ``COMPANY``    — display name resolved to a canonical key
- ``PACKAGE_AMOUNT`` — LPA amounts with an explicit comparison operator, or an aggregate
- ``CGPA`` / ``PERCENTAGE`` — separated per business rule R-08
- ``STUDENT_ROLL``, ``JOB_STATUS``, ``DEADLINE``, ``PLACEMENT_STATUS``,
  ``CAMPUS``, ``LOCATION``, ``JOB_PROFILE``

Design notes
------------
* Nothing here invents a value. An entity is only emitted when the question (or
  an explicit frontend session, handled by :mod:`session_resolver`) contains it.
* ``normalize_company_name`` mirrors the *documented* behaviour of
  ``public.fn_norm_company_v1`` (lower-case, strip punctuation, strip legal
  suffixes, collapse whitespace). The full suffix list is not published — the
  audit only gives examples (``pvt``, ``ltd``, ``inc``, ``technologies``, …) — so
  the corporate-form list below is marked INFERRED and deliberately conservative:
  it never strips industry words such as ``services`` or ``consultancy``.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Tuple

from .models import EntityType, ExtractedEntity
from .normalizer import normalize_dashes

# ---------------------------------------------------------------------------
# Company normalisation
# ---------------------------------------------------------------------------

#: Legal / corporate forms stripped before comparison.
#:
#: ``pvt``, ``ltd`` and ``inc`` are documented examples of what
#: ``fn_norm_company_v1`` removes; ``limited``, ``corp``, ``corporation``,
#: ``plc`` and ``llp`` are INFERRED corporate forms. Industry words
#: (``services``, ``solutions``, ``consultancy``) are intentionally *not*
#: stripped — ``Tata Consultancy Services`` must not collapse to ``tata``.
CORPORATE_SUFFIX_PATTERNS = [
    r"\b(?:pvt|private)\s+(?:ltd|limited)\b",
    r"\bpvt\b",
    r"\bltd\b",
    r"\blimited\b",
    r"\binc\b",
    r"\bincorporated\b",
    r"\bcorp\b",
    r"\bcorporation\b",
    r"\bplc\b",
    r"\bllp\b",
]

#: Documented industry suffix. ``fn_norm_company_v1`` strips ``technologies``
#: (see its catalog purpose); no other industry word is documented, so none
#: else is removed.
DOCUMENTED_INDUSTRY_SUFFIXES = [r"\btechnologies\b"]

#: Display variant -> canonical key.
#:
#: These are *operational* aliases for names that appear in the knowledge base
#: intent examples (``INT-021`` asks "Are Amazon and Amazon India the same?")
#: and in the placement vocabulary. They are not a claim about every company in
#: ``public.companies`` (153 rows whose names are not enumerated in the docs).
COMPANY_ALIASES: Dict[str, str] = {
    "tcs": "tata consultancy services",
    "tata consultancy services": "tata consultancy services",
    "amazon india": "amazon",
    "amazon": "amazon",
    "amazon web services": "amazon",
    "aws": "amazon",
    "deloitte": "deloitte",
    "accenture": "accenture",
    "google": "google",
    "microsoft": "microsoft",
    "msft": "microsoft",
    "infosys": "infosys",
    "wipro": "wipro",
    "cisco": "cisco",
    "cognizant": "cognizant",
    "capgemini": "capgemini",
    "optum": "optum",
    "oracle": "oracle",
    "adobe": "adobe",
    "intuit": "intuit",
    "samsung": "samsung",
    "paytm": "paytm",
    "zomato": "zomato",
    "swiggy": "swiggy",
    "goldman sachs": "goldman sachs",
    "morgan stanley": "morgan stanley",
    "jpmorgan": "jpmorgan",
    "jp morgan": "jpmorgan",
    "uber": "uber",
    "atlassian": "atlassian",
    "salesforce": "salesforce",
    "rockwell": "rockwell",
    "rockwell automation": "rockwell",
    "ericsson": "ericsson",
}

#: Words that must never be treated as a company name by the generic fallback.
_NOT_COMPANY = {
    "a", "an", "the", "this", "that", "these", "those", "which", "what", "who",
    "how", "when", "where", "why", "show", "list", "tell", "give", "find", "get",
    "all", "any", "each", "every", "my", "our", "their", "its", "his", "her",
    "job", "jobs", "opening", "openings", "company", "companies", "placement",
    "placements", "student", "students", "branch", "branches", "data",
    "statistics", "stats", "session", "sessions", "year", "years", "package",
    "packages", "ctc", "lpa", "cgpa", "gpa", "percentage", "percent", "cutoff",
    "criteria", "eligibility", "interview", "round", "rounds", "offer", "offers",
    "notice", "notices", "detail", "details", "profile", "overview",
    "current", "previous", "last", "next", "past", "live", "archive",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "cse", "it", "ece", "bt", "mca", "mba", "bba", "cs", "b.tech", "m.tech",
    "noida", "bangalore", "bengaluru", "gurgaon", "gurugram", "delhi",
    "hyderabad", "pune", "mumbai", "chennai",
}

# ---------------------------------------------------------------------------
# Branch / campus / location vocabularies
# ---------------------------------------------------------------------------

#: Long forms are matched case-insensitively.
BRANCH_LONG_FORMS: Dict[str, List[str]] = {
    "CSE": ["computer science", "computer science and engineering", "computer engineering"],
    "IT": ["information technology", "information science"],
    "ECE": ["electronics and communication", "electronics and communication engineering"],
    "BT": ["biotechnology", "bio technology"],
    "MCA": ["master of computer applications"],
    "MBA": ["master of business administration"],
    "BBA": ["bachelor of business administration"],
    "B.Tech": ["bachelor of technology"],
    "M.Tech": ["master of technology"],
}

#: Acronyms are matched case-sensitively (upper-case only) so that the English
#: words "it" and "cs" inside ordinary sentences never become a branch.
BRANCH_ACRONYMS: Dict[str, str] = {
    "CSE": "CSE",
    "ECE": "ECE",
    "BT": "BT",
    "MCA": "MCA",
    "MBA": "MBA",
    "BBA": "BBA",
    "CS": "CSE",
    "IT": "IT",
}

CAMPUS_ALIASES: Dict[str, List[str]] = {
    "Sector 62": ["sec 62", "sector 62", "62 campus", "sec-62", "sector-62"],
    "Sector 128": ["sec 128", "sector 128", "128 campus", "sec-128", "sector-128"],
}

LOCATION_ALIASES: Dict[str, List[str]] = {
    "Noida": ["noida"],
    "Bangalore": ["bangalore", "bengaluru"],
    "Gurgaon": ["gurgaon", "gurugram"],
    "Delhi": ["delhi", "delhi ncr", "ncr"],
    "Hyderabad": ["hyderabad"],
    "Pune": ["pune"],
    "Mumbai": ["mumbai"],
    "Chennai": ["chennai"],
}

# ---------------------------------------------------------------------------
# Session detection
# ---------------------------------------------------------------------------

HISTORICAL_SESSION_PATTERN = re.compile(
    r"\b(2025[-/]26|202526|last\s+year|last\s+session|previous\s+session|"
    r"previous\s+season|past\s+season|archive|historical)\b",
    re.IGNORECASE,
)
LIVE_SESSION_PATTERN = re.compile(
    r"\b(2026[-/]27|202627|this\s+year|this\s+session|this\s+season|"
    r"current\s+session|current\s+season|current\s+placement\s+session|live)\b",
    re.IGNORECASE,
)
FUTURE_SESSION_PATTERN = re.compile(
    r"\b(2027[-/]28|202728|2027\s+batch|2028\s+batch)\b",
    re.IGNORECASE,
)

#: Canonical session label -> (schema, is_known)
SESSION_SCHEMAS = {
    "2025-26": "hist",
    "2026-27": "public",
    "2027-28": "unsupported",
}


def normalize_company_name(raw_name: str) -> str:
    """Normalise a company display name the way ``fn_norm_company_v1`` does.

    Lower-cases, removes possessives/punctuation, strips the documented and
    inferred corporate-form suffixes, collapses whitespace, then resolves an
    alias to its canonical key. Industry words are preserved.
    """
    if not raw_name:
        return ""

    clean = normalize_dashes(raw_name).lower().strip()
    clean = re.sub(r"['\u2019]s\b", "", clean)  # Amazon's -> amazon
    clean = re.sub(r"\s+", " ", clean).strip()

    if clean in COMPANY_ALIASES:
        return COMPANY_ALIASES[clean]

    # Strip corporate forms (repeat: "pvt ltd" then "ltd" may both appear).
    for pattern in CORPORATE_SUFFIX_PATTERNS + DOCUMENTED_INDUSTRY_SUFFIXES:
        clean = re.sub(pattern, " ", clean, flags=re.IGNORECASE)
    clean = re.sub(r"[^\w\s]", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()

    if clean in COMPANY_ALIASES:
        return COMPANY_ALIASES[clean]

    return clean


def _dedupe(entities: Iterable[ExtractedEntity]) -> List[ExtractedEntity]:
    seen: set = set()
    out: List[ExtractedEntity] = []
    for ent in entities:
        key = (ent.type, repr(ent.normalized_value))
        if key in seen:
            continue
        seen.add(key)
        out.append(ent)
    return out


class EntityExtractor:
    """Extracts placement-domain entities from student questions."""

    def extract_entities(self, query: str) -> List[ExtractedEntity]:
        if not query:
            return []

        text = normalize_dashes(query)
        entities: List[ExtractedEntity] = []

        entities.extend(self._extract_sessions(text))
        entities.extend(self._extract_companies(text))
        entities.extend(self._extract_branches(text))
        entities.extend(self._extract_roll(text))
        entities.extend(self._extract_academic_thresholds(text))
        entities.extend(self._extract_packages(text))
        entities.extend(self._extract_campuses_and_locations(text))
        entities.extend(self._extract_deadlines_and_status(text))

        return _dedupe(entities)

    # -- sessions ---------------------------------------------------------
    def _extract_sessions(self, text: str) -> List[ExtractedEntity]:
        out: List[ExtractedEntity] = []
        if HISTORICAL_SESSION_PATTERN.search(text):
            out.append(ExtractedEntity(
                type=EntityType.SESSION,
                value="2025-26",
                normalized_value="2025-26",
                confidence=1.0,
                source="explicit",
            ))
        if LIVE_SESSION_PATTERN.search(text):
            out.append(ExtractedEntity(
                type=EntityType.SESSION,
                value="2026-27",
                normalized_value="2026-27",
                confidence=1.0,
                source="explicit",
            ))
        if FUTURE_SESSION_PATTERN.search(text):
            out.append(ExtractedEntity(
                type=EntityType.SESSION,
                value="2027-28",
                normalized_value="2027-28",
                confidence=1.0,
                source="explicit",
            ))
        return out

    # -- companies --------------------------------------------------------
    def _extract_companies(self, text: str) -> List[ExtractedEntity]:
        out: List[ExtractedEntity] = []
        found_spans: List[Tuple[int, int]] = []

        # 1. Known display variants, longest first so "Amazon India" wins over "Amazon".
        for alias in sorted(COMPANY_ALIASES, key=len, reverse=True):
            pattern = rf"(?<![A-Za-z0-9]){re.escape(alias)}(?![A-Za-z0-9])"
            for m in re.finditer(pattern, text, re.IGNORECASE):
                found_spans.append((m.start(), m.end()))
                out.append(ExtractedEntity(
                    type=EntityType.COMPANY,
                    value=m.group(0),
                    normalized_value=COMPANY_ALIASES[alias],
                    confidence=1.0,
                    source="explicit",
                    raw_span=m.group(0),
                ))

        # 2. Generic fallback: "<preposition> <Capitalised span>" (e.g. "about
        #    Wipro", "at Goldman Sachs"). Marked inferred at lower confidence.
        generic = re.compile(
            r"\b(?:at|for|about|from|with|by)\s+"
            r"([A-Z][A-Za-z0-9&.\-]*(?:\s+[A-Z][A-Za-z0-9&.\-]*){0,3})"
        )
        for m in generic.finditer(text):
            span = m.group(1).strip()
            # Drop a possessive and any sentence punctuation that the
            # capitalised-span regex may have swallowed (e.g. the full stop in
            # "Show jobs at Servosys Solutions."), which would otherwise become
            # a literal in ``ILIKE '%Servosys Solutions.%'`` and match nothing.
            span_clean = re.sub(r"['\u2019]s\b", "", span).strip()
            span_clean = span_clean.rstrip(".,;:!?").strip()
            words = span_clean.split()
            if not words:
                continue
            if words[0].lower() in _NOT_COMPANY:
                continue
            if all(w.lower() in _NOT_COMPANY for w in words):
                continue
            start = m.start(1)
            if any(start < e and m.end(1) > s for s, e in found_spans):
                continue  # already covered by a known alias
            canonical = normalize_company_name(span_clean)
            if not canonical or canonical in _NOT_COMPANY:
                continue
            out.append(ExtractedEntity(
                type=EntityType.COMPANY,
                value=span_clean,
                normalized_value=canonical,
                confidence=0.65,
                source="inferred",
                raw_span=span_clean,
            ))
        return out

    # -- branches ---------------------------------------------------------
    def _extract_branches(self, text: str) -> List[ExtractedEntity]:
        out: List[ExtractedEntity] = []
        lower = text.lower()

        for canon, forms in BRANCH_LONG_FORMS.items():
            for form in forms:
                if form in lower:
                    out.append(ExtractedEntity(
                        type=EntityType.BRANCH,
                        value=form,
                        normalized_value=canon,
                        confidence=1.0,
                        source="explicit",
                        raw_span=form,
                    ))
                    break

        # Upper-case acronyms only ("CSE", "IT", "ECE", ...).
        for acronym, canon in BRANCH_ACRONYMS.items():
            if re.search(rf"(?<![A-Za-z]){re.escape(acronym)}(?![A-Za-z])", text):
                out.append(ExtractedEntity(
                    type=EntityType.BRANCH,
                    value=acronym,
                    normalized_value=canon,
                    confidence=1.0,
                    source="explicit",
                    raw_span=acronym,
                ))

        # Lower-case "it"/"cs" only when the question explicitly says branch.
        for low, canon in (("it", "IT"), ("cs", "CSE")):
            if re.search(
                rf"\b{low}\s+(?:branch|department|dept|stream)\b|"
                rf"\b(?:branch|department|dept|stream)\s+{low}\b",
                text,
                re.IGNORECASE,
            ):
                out.append(ExtractedEntity(
                    type=EntityType.BRANCH,
                    value=low,
                    normalized_value=canon,
                    confidence=0.8,
                    source="explicit",
                    raw_span=low,
                ))
        return out

    # -- student roll -----------------------------------------------------
    def _extract_roll(self, text: str) -> List[ExtractedEntity]:
        m = re.search(r"\b(?:roll(?:\s*no\.?)?[\s:#-]*)?([0-9]{10})\b", text, re.IGNORECASE)
        if not m:
            return []
        roll = m.group(1)
        return [ExtractedEntity(
            type=EntityType.STUDENT_ROLL,
            value=roll,
            normalized_value=roll,
            confidence=1.0,
            source="explicit",
            raw_span=m.group(0),
        )]

    # -- CGPA vs percentage (rule R-08) -----------------------------------
    def _extract_academic_thresholds(self, text: str) -> List[ExtractedEntity]:
        # Explicit percentage always wins: "60 percent", "75%".
        pct = re.search(r"\b(\d{1,3}(?:\.\d+)?)\s*(?:%|percent(?:age)?)\b", text, re.IGNORECASE)
        if pct:
            return [ExtractedEntity(
                type=EntityType.PERCENTAGE,
                value=pct.group(0),
                normalized_value=float(pct.group(1)),
                confidence=1.0,
                source="explicit",
                raw_span=pct.group(0),
            )]

        # "7 CGPA", "CGPA is 7.5", "GPA of 8", "10 CGPA".
        cgpa = re.search(
            r"\b(?:cgpa|gpa)\b\s*(?:is|of|at|:|>=|>|=)?\s*(\d{1,2}(?:\.\d+)?)\b"
            r"|\b(\d{1,2}(?:\.\d+)?)\s*(?:cgpa|gpa)\b",
            text,
            re.IGNORECASE,
        )
        if cgpa:
            raw = cgpa.group(1) or cgpa.group(2)
            value = float(raw)
            # Rule R-08: a value above 10 cannot be a CGPA on a 10-point
            # scale, so it is a percentage even when the word "CGPA" is used.
            entity_type = EntityType.CGPA if value <= 10.0 else EntityType.PERCENTAGE
            return [ExtractedEntity(
                type=entity_type,
                value=cgpa.group(0),
                normalized_value=value,
                confidence=1.0,
                source="explicit",
                raw_span=cgpa.group(0),
            )]

        # Bare number attached to an academic threshold word.
        cutoff = re.search(
            r"\b(?:criteria|cutoff|cut-off|minimum|min|at\s+least|above)\s+"
            r"(\d{1,3}(?:\.\d+)?)(?!\s*(?:lpa|lakh|crore|%|percent))(?!\s*(?:days?|weeks?|months?))\b",
            text,
            re.IGNORECASE,
        )
        if cutoff:
            value = float(cutoff.group(1))
            if value > 10.0:
                return [ExtractedEntity(
                    type=EntityType.PERCENTAGE,
                    value=cutoff.group(0),
                    normalized_value=value,
                    confidence=0.9,
                    source="inferred",
                    raw_span=cutoff.group(0),
                )]
            if 0 < value <= 10.0:
                return [ExtractedEntity(
                    type=EntityType.CGPA,
                    value=cutoff.group(0),
                    normalized_value=value,
                    confidence=0.9,
                    source="inferred",
                    raw_span=cutoff.group(0),
                )]
        return []

    # -- packages ---------------------------------------------------------
    def _extract_packages(self, text: str) -> List[ExtractedEntity]:
        out: List[ExtractedEntity] = []

        pkg = re.search(
            r"\b(above|over|more\s+than|greater\s+than|at\s+least|>=|>|"
            r"below|under|less\s+than|<|between)?\s*"
            r"(\d+(?:\.\d+)?)\s*(?:lpa|lakhs?|lac|crore)\b",
            text,
            re.IGNORECASE,
        )
        if pkg:
            op_raw = (pkg.group(1) or "").lower()
            if any(t in op_raw for t in ("above", "over", "more", "greater", "at least", ">")):
                op = ">="
            elif any(t in op_raw for t in ("below", "under", "less", "<")):
                op = "<="
            else:
                op = "="
            out.append(ExtractedEntity(
                type=EntityType.PACKAGE_AMOUNT,
                value=pkg.group(0).strip(),
                normalized_value={"amount": float(pkg.group(2)), "unit": "LPA", "operator": op},
                confidence=1.0,
                source="explicit",
                raw_span=pkg.group(0),
            ))
            return out

        agg = re.search(
            r"\b(highest|maximum|max|average|mean|median|best|lowest|minimum|min)\s+package\b",
            text,
            re.IGNORECASE,
        )
        if agg:
            word = agg.group(1).lower()
            if word in ("highest", "maximum", "max", "best"):
                norm = "MAX"
            elif word in ("lowest", "minimum", "min"):
                norm = "MIN"
            elif word in ("average", "mean"):
                norm = "AVG"
            else:
                norm = "MEDIAN"
            out.append(ExtractedEntity(
                type=EntityType.PACKAGE_AMOUNT,
                value=agg.group(0),
                normalized_value={"aggregate": norm, "unit": "LPA"},
                confidence=0.95,
                source="inferred",
                raw_span=agg.group(0),
            ))
        return out

    # -- campus / location ------------------------------------------------
    def _extract_campuses_and_locations(self, text: str) -> List[ExtractedEntity]:
        out: List[ExtractedEntity] = []
        for canon, aliases in CAMPUS_ALIASES.items():
            for alias in aliases:
                if re.search(rf"\b{re.escape(alias)}\b", text, re.IGNORECASE):
                    out.append(ExtractedEntity(
                        type=EntityType.CAMPUS,
                        value=alias,
                        normalized_value=canon,
                        confidence=1.0,
                        source="explicit",
                        raw_span=alias,
                    ))
                    break
        for canon, aliases in LOCATION_ALIASES.items():
            for alias in aliases:
                if re.search(rf"\b{re.escape(alias)}\b", text, re.IGNORECASE):
                    out.append(ExtractedEntity(
                        type=EntityType.LOCATION,
                        value=alias,
                        normalized_value=canon,
                        confidence=1.0,
                        source="explicit",
                        raw_span=alias,
                    ))
                    break
        return out

    # -- deadlines / status ----------------------------------------------
    def _extract_deadlines_and_status(self, text: str) -> List[ExtractedEntity]:
        out: List[ExtractedEntity] = []

        window = re.search(
            r"\b(?:next|coming|in\s+the\s+next)\s+(\d{1,2}|seven|three|two|one)\s+days?\b"
            r"|\b(next\s+week|this\s+week|tomorrow|today)\b",
            text,
            re.IGNORECASE,
        )
        if window:
            raw = window.group(0)
            word_to_int = {"one": 1, "two": 2, "three": 3, "seven": 7}
            token = (window.group(1) or "").lower()
            days = word_to_int.get(token, None)
            if days is None and token.isdigit():
                days = int(token)
            if "week" in raw.lower():
                days = 7
            elif "tomorrow" in raw.lower():
                days = 1
            elif "today" in raw.lower():
                days = 0
            out.append(ExtractedEntity(
                type=EntityType.DEADLINE,
                value=raw,
                normalized_value={"days": days, "direction": "future"},
                confidence=1.0,
                source="explicit",
                raw_span=raw,
            ))
        elif re.search(r"\b(passed\s+their\s+deadline|expired|past\s+deadline|closed)\b", text, re.IGNORECASE):
            out.append(ExtractedEntity(
                type=EntityType.DEADLINE,
                value="expired deadline",
                normalized_value={"direction": "past"},
                confidence=1.0,
                source="explicit",
            ))
        elif re.search(r"\b(deadline|last\s+date|apply\s+by|closing\s+date)\b", text, re.IGNORECASE):
            out.append(ExtractedEntity(
                type=EntityType.DEADLINE,
                value="deadline mentioned",
                normalized_value={"direction": "unspecified"},
                confidence=0.8,
                source="explicit",
            ))

        if re.search(
            r"\b(open\s+jobs?|active\s+jobs?|currently\s+hiring|open\s+positions?|vacanc(?:y|ies))\b",
            text,
            re.IGNORECASE,
        ):
            out.append(ExtractedEntity(
                type=EntityType.JOB_STATUS,
                value="Active",
                normalized_value="Active",
                confidence=0.95,
                source="inferred",
            ))

        if re.search(r"\b(placed|selected|hired|recruited)\b", text, re.IGNORECASE):
            out.append(ExtractedEntity(
                type=EntityType.PLACEMENT_STATUS,
                value="Placed",
                normalized_value="Placed",
                confidence=0.9,
                source="inferred",
            ))
        if re.search(r"\b(short-?list(?:ed|ing)?)\b", text, re.IGNORECASE):
            out.append(ExtractedEntity(
                type=EntityType.PLACEMENT_STATUS,
                value="Shortlisted",
                normalized_value="Shortlisted",
                confidence=0.9,
                source="inferred",
            ))
        return out
