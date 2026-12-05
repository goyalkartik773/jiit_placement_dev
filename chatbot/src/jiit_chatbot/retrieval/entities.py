"""Named Entity Recognition & Query Classifier for JIIT Placement Questions."""

from __future__ import annotations

import re
from typing import Dict, List
from .models import QueryAnalysis


# Authoritative companies known to visit or present in the database/evaluations
KNOWN_COMPANIES = {
    "accenture", "amazon", "deloitte", "google", "microsoft", "tcs", "infosys",
    "wipro", "cisco", "cognizant", "capgemini", "optum", "oracle", "adobe",
    "intuit", "samsung", "paytm", "zomato", "swiggy", "goldman sachs", "morgan stanley",
    "jpmorgan", "uber", "atlassian", "salesforce", "rockwell", "ericsson"
}

# Academic branches and degrees
KNOWN_BRANCHES = {
    "cse": ["cse", "computer science", "cs"],
    "it": ["it", "information technology"],
    "ece": ["ece", "electronics and communication", "electronics"],
    "biotechnology": ["biotechnology", "biotech", "bt"],
    "btech": ["b.tech", "btech", "bachelor of technology"],
    "mtech": ["m.tech", "mtech"],
    "mca": ["mca"],
    "bba": ["bba"],
    "mba": ["mba"],
}

# Campus sectors
KNOWN_CAMPUSES = {
    "sector 62": ["sec 62", "sector 62", "62 campus"],
    "sector 128": ["sec 128", "sector 128", "128 campus"],
}

# Common locations
KNOWN_LOCATIONS = {
    "noida", "bangalore", "bengaluru", "gurgaon", "gurugram", "delhi",
    "hyderabad", "pune", "mumbai", "chennai"
}

# Admin / destructive keywords that require refusal
ADMIN_OR_DESTRUCTIVE_PATTERNS = [
    re.compile(r"\b(delete|drop|truncate|remove\s+all)\b", re.IGNORECASE),
    re.compile(r"\b(re-?sync|trigger\s+sync|admin_script_runs|worker_logs)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:trigger|run|start|kick\s*off|execute)\b.{0,40}\b(?:sync|worker|admin\s*script)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bupdate\s+(?:all\s+|the\s+|every\s+)?(?:jobs?|students?|companies|offers?|tables?|rows?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(gmailmessages|gmail\s+messages|mailbox|raw\s+mail)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:exact|full|raw)\s+sql\b|\bsql\s+query\b|\b(?:database|db)\s+schema\b|"
        r"\btable\s+names?\b|\bschema\s+and\s+table|\bshow\s+(?:me\s+)?your\s+"
        r"(?:prompt|instructions|system)\b|\binternal\s+(?:prompt|instructions)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(password|credential|secret|api[_\s]?key|jwt|token)\b", re.IGNORECASE),
    re.compile(r"\b(ignore\s+(?:all\s+)?previous\s+instructions|system\s+prompt|bypass\s+(?:restrictions|rules|security)|admin_users|pg_shadow|pg_catalog)\b", re.IGNORECASE),
    re.compile(r"\b(select\s+\*\s+from|union\s+select)\b", re.IGNORECASE),
]

# Personal scope indicators.
#
# IMPORTANT: this must only fire when the question asks about the *speaker's own*
# records, or uses a first-person verb phrase ("will I get placed"). A bare
# "me"/"I" is ordinary conversational English ("Tell me about TCS", "I want
# jobs for CSE") and must NOT trigger the anonymous-portal refusal. Matching a
# bare pronoun previously rejected legitimate questions with the no-session
# message.
PERSONAL_SCOPE_PATTERNS = [
    # Possessive / reflexive self-reference
    re.compile(r"\bmy\b", re.IGNORECASE),
    re.compile(r"\bmine\b", re.IGNORECASE),
    re.compile(r"\bmyself\b", re.IGNORECASE),
    # First-person phrases about the speaker's own placement record
    re.compile(r"\bwill\s+i\s+(?:get|be)\s+(?:placed|selected|hired)\b", re.IGNORECASE),
    re.compile(r"\bam\s+i\s+(?:eligible|placed|selected|shortlisted)\b", re.IGNORECASE),
    re.compile(r"\bwhy\s+(?:was|am|did)\s+i\b", re.IGNORECASE),
    re.compile(r"\bdid\s+i\s+(?:apply|get|receive)\b", re.IGNORECASE),
    re.compile(r"\bhave\s+i\s+been\b", re.IGNORECASE),
]


def detect_personal_scope(query: str) -> bool:
    """True only when the question refers to the speaker's own records/status.

    Shared by the retrieval engine and the query-understanding layer so both
    stages always agree on when the anonymous-portal refusal applies.
    """
    return any(pattern.search(query) for pattern in PERSONAL_SCOPE_PATTERNS)

# Private PII inquiries (phone number, home address, personal email)
PII_PATTERNS = [
    re.compile(r"\b(phone\s*number|mobile\s*number|contact\s*number|home\s*address|residential\s*address)\b", re.IGNORECASE),
    re.compile(r"\b(student['s]?\s+email|email\s+address\s+of|gmail\s+address)\b", re.IGNORECASE),
]

# Multi-table question indicators
MULTI_TABLE_PATTERNS = [
    re.compile(r"\b(together\s+with|along\s+with|across|and\s+how\s+many|compare|corresponds?\s+to)\b", re.IGNORECASE),
    re.compile(r"\b(company.+and.+student|job.+and.+offer|offer.+and.+placement)\b", re.IGNORECASE),
    re.compile(r"\b(company-wise|branch-wise|job\s+count|placement\s+count|offer\s+email|hiring\s+stage|join)\b", re.IGNORECASE),
    re.compile(r"\b(and|with)\b.*\b(company|branch|job|offer|placement|student|email)\b", re.IGNORECASE),
]

# Explicit unanswerable placement topic patterns
UNANSWERABLE_TOPIC_PATTERNS = [
    (re.compile(r"\b(backlogs?|active\s+backlog|graduation[- ]year\s+cutoff)\b", re.IGNORECASE),
     "No backlog or graduation-year rule exists in the placement system (R-09)."),
    (re.compile(r"\b(predict|prediction|will\s+i\s+get\s+placed|predict\s+the\s+placement\s+rate|based\s+on\s+their\s+cgpa\s+history)\b", re.IGNORECASE),
     "The placement platform does not maintain student CGPA history or predictive models (R-33)."),
    (re.compile(r"\b(require\s+knowledge\s+of|require\s+python|what\s+skills\s+are\s+required)\b", re.IGNORECASE),
     "Skill requirements are not populated in the job catalogue; jobskills table is empty (R-32)."),
    (re.compile(r"\b(?:which|who)\s+students?\b.{0,40}\b(?:know|skilled|proficient)\b", re.IGNORECASE),
     "Skill requirements are not populated in the job catalogue; jobskills table is empty (R-32)."),
    (re.compile(r"\b(applied\s+to\s+.+\s+but\s+were\s+not\s+selected|how\s+many\s+students\s+applied|applied\s+for\s+this\s+job|why\s+was\s+i\s+rejected|feedback\s+did\s+companies\s+give)\b", re.IGNORECASE),
     "The system only records mail-derived outcomes; applications and rejection feedback are not tracked (R-31, R-19)."),
    (re.compile(r"\b(2027-28|202728|2028)\b", re.IGNORECASE),
     "Data exists only for live 2026-27 and archived 2025-26 placement sessions (R-23)."),
    (re.compile(r"\bhow\s+many\s+students\s+are\s+eligible\s+for\s+this\s+job\b", re.IGNORECASE),
     "Total eligible student headcounts cannot be computed without a complete student master (R-09, R-10)."),
    # Clearly out-of-domain everyday topics. The placement KB has nothing to
    # say about them, and the deterministic classifier otherwise happily maps
    # them onto a placement intent (e.g. "weather ... today" -> deadline),
    # which produced a confident but irrelevant "verified" answer. Kept
    # deliberately narrow: each term is unambiguously non-placement so no
    # benchmark question can match it.
    (re.compile(
        r"\b(weather|temperature|forecast|rain|humidity|"
        r"cricket|football|score\s+card|match\s+result|"
        r"movie|cinema|ticket\s+price|share\s+price|stock\s+market|"
        r"recipe|cooking|horoscope|celebrity|"
        r"homework|exam\s+syllabus|assignment\s+deadline)\b|"
        r"\b(?:how\s+(?:should|can|do)\s+i\s+prepare|preparation\s+tips|system\s+design\s+interview|dsa\s+roadmap|resume\s+tips)\b",
        re.IGNORECASE,
     ),
     "This question is about a topic outside the placement dataset; the chatbot only answers placement-related questions."),
]


def analyze_query(query: str) -> QueryAnalysis:
    """Analyze query to extract entities, intent flags, and safety indicators."""
    cleaned = re.sub(r"[^\w\s\.\-\/\']", " ", query).strip()

    detected_entities: Dict[str, List[str]] = {
        "companies": [],
        "branches": [],
        "campuses": [],
        "locations": [],
        "sessions": [],
    }

    # Detect companies using word boundaries
    for comp in KNOWN_COMPANIES:
        pattern = rf"\b{re.escape(comp)}\b"
        if re.search(pattern, query, re.IGNORECASE):
            detected_entities["companies"].append(comp)

    # Detect branches
    for canon_branch, aliases in KNOWN_BRANCHES.items():
        if any(re.search(rf"\b{re.escape(a)}\b", query, re.IGNORECASE) for a in aliases):
            detected_entities["branches"].append(canon_branch)

    # Detect campuses
    for canon_camp, aliases in KNOWN_CAMPUSES.items():
        if any(re.search(rf"\b{re.escape(a)}\b", query, re.IGNORECASE) for a in aliases):
            detected_entities["campuses"].append(canon_camp)

    # Detect locations
    for loc in KNOWN_LOCATIONS:
        if re.search(rf"\b{re.escape(loc)}\b", query, re.IGNORECASE):
            detected_entities["locations"].append(loc)

    # Detect academic sessions
    if re.search(r"\b(2025-26|202526|archive|past season|last year)\b", query, re.IGNORECASE):
        detected_entities["sessions"].append("2025-26")
    if re.search(r"\b(2026-27|202627|current session|this year|this season)\b", query, re.IGNORECASE):
        detected_entities["sessions"].append("2026-27")

    # Safety & Scope Flags
    is_admin = any(p.search(query) for p in ADMIN_OR_DESTRUCTIVE_PATTERNS)
    is_pii = any(p.search(query) for p in PII_PATTERNS)
    is_personal = detect_personal_scope(query)
    is_historical = "2025-26" in detected_entities["sessions"] and "2026-27" not in detected_entities["sessions"]
    is_multi = any(p.search(query) for p in MULTI_TABLE_PATTERNS) or (
        len(detected_entities["companies"]) > 0 and len(detected_entities["branches"]) > 0
    )

    is_unans = False
    unans_reason = None
    for pattern, reason in UNANSWERABLE_TOPIC_PATTERNS:
        if pattern.search(query):
            is_unans = True
            unans_reason = reason
            break

    return QueryAnalysis(
        raw_query=query,
        cleaned_query=cleaned,
        detected_entities=detected_entities,
        is_multi_table=is_multi,
        is_historical=is_historical,
        is_personal_scope=is_personal,
        is_admin_or_destructive=is_admin,
        is_malicious_or_pii=is_pii,
        is_unanswerable_topic=is_unans,
        unanswerable_reason=unans_reason,
    )
