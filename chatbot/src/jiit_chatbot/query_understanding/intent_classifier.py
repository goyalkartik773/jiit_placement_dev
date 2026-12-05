"""Intent classification grounded in the KB intent catalog.

The classifier does **not** hard-code a regex per intent. It ranks the 39
canonical intents (``INT-001`` … ``INT-039``) using a small BM25 model built
from each intent's own name, aliases and example questions in
``database-knowledge-base/business_knowledge/intent_catalog.json``.

Two deterministic layers sit on top of the ranking:

1. **Hard scope guards** for questions the KB declares unsupported/unsafe
   (backlogs, predictions, skills, rejection reasons, application status,
   admin/destructive actions, credentials, PII, personal records).
2. **Session routing** so a question about 2025-26 is mapped to the archive
   intent family (``INT-024`` … ``INT-029``) and never to a live-only intent.

The classifier never decides database permissions. Guards only choose a
*refusal intent* that mirrors documented KB capabilities; the actual privacy
boundary remains in :mod:`jiit_chatbot.retrieval.entities` and the router.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, List, Optional, Tuple

from . import kb_grounding as kbg
from .models import ExtractedEntity, EntityType, IntentCategory, SessionContext

# ---------------------------------------------------------------------------
# Tokenisation
# ---------------------------------------------------------------------------

STOPWORDS = {
    "a", "an", "the", "of", "for", "to", "in", "on", "at", "by", "with", "from",
    "and", "or", "is", "are", "was", "were", "be", "been", "being", "do", "does",
    "did", "can", "could", "should", "would", "will", "shall", "may", "might",
    "have", "has", "had", "this", "that", "these", "those", "it", "its", "as",
    "any", "all", "each", "every", "there", "their", "them", "they", "we", "our",
    "you", "your", "i", "me", "my", "mine", "about", "show", "tell", "give",
    "list", "please", "what", "which", "who", "whom", "when", "where", "why",
    "how", "much", "many", "more", "most", "than", "then", "also", "us", "per",
}

#: Light stemming / synonym folding. Keys are observed surface forms; values
#: are the canonical token used in both the intent profiles and the query.
TOKEN_FOLDS: Dict[str, str] = {
    # jobs
    "job": "job", "jobs": "job", "opening": "job", "openings": "job",
    "vacancy": "job", "vacancies": "job", "posting": "job", "postings": "job",
    "position": "job", "positions": "job", "role": "role", "roles": "role",
    "drive": "drive", "drives": "drive",
    # hiring
    "hire": "hire", "hires": "hire", "hired": "hire", "hiring": "hire",
    # placement
    "place": "place", "placed": "place", "placement": "place",
    "placements": "place", "placing": "place",
    "select": "select", "selected": "select", "selection": "select",
    "selections": "select", "selects": "select",
    "recruit": "recruit", "recruited": "recruit", "recruiting": "recruit",
    # offers / packages
    "offer": "offer", "offers": "offer", "offered": "offer",
    "package": "package", "packages": "package",
    "salary": "salary", "salaries": "salary", "pay": "pay", "pays": "pay",
    "ctc": "ctc", "lpa": "lpa", "stipend": "stipend",
    # people / orgs
    "company": "company", "companies": "company",
    "student": "student", "students": "student",
    "branch": "branch", "branches": "branch",
    "campus": "campus", "campuses": "campus",
    "roll": "roll", "rolls": "roll",
    # eligibility
    "eligibility": "eligib", "eligible": "eligib", "criteria": "criteri",
    "criterion": "criteri", "cutoff": "cutoff", "cutoffs": "cutoff",
    "cgpa": "cgpa", "gpa": "cgpa", "percentage": "percent", "percent": "percent",
    # comms
    "email": "email", "emails": "email", "mail": "mail", "mails": "mail",
    "notice": "notice", "notices": "notice",
    "announcement": "notice", "announcements": "notice",
    "shortlist": "shortlist", "shortlisted": "shortlist",
    "shortlists": "shortlist", "shortlisting": "shortlist",
    "round": "round", "rounds": "round",
    "interview": "interview", "interviews": "interview",
    "document": "document", "documents": "document", "attachment": "document",
    "attachments": "document", "brochure": "document",
    # outcomes
    "reject": "reject", "rejected": "reject", "rejection": "reject",
    "rejections": "reject", "feedback": "feedback",
    "predict": "predict", "prediction": "predict", "predictions": "predict",
    "chance": "chance", "chances": "chance", "probability": "chance",
    "skill": "skill", "skills": "skill",
    # time
    "season": "season", "seasons": "season",
    "session": "session", "sessions": "session",
    "year": "year", "years": "year",
    "month": "month", "months": "month", "monthly": "month",
    "timeline": "timeline",
    "archive": "archive", "archived": "archive", "historical": "archive",
    "history": "archive",
    # data quality
    "fresh": "fresh", "freshness": "fresh", "sync": "sync", "synced": "sync",
    "duplicate": "duplicate", "duplicates": "duplicate",
    "reliable": "reliable", "missing": "missing", "unknown": "unknown",
    # misc
    "profile": "profile", "overview": "profile",
    "stats": "stats", "statistics": "stats", "statistic": "stats",
    "total": "total", "count": "count", "counts": "count",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _fold(token: str) -> str:
    token = token.lower()
    if token in TOKEN_FOLDS:
        return TOKEN_FOLDS[token]
    if len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize(text: str) -> List[str]:
    """Lower-case, fold synonyms and drop stopwords."""
    if not text:
        return []
    return [
        _fold(tok)
        for tok in _TOKEN_RE.findall(text.lower().replace("&", " and "))
        if tok not in STOPWORDS
    ]


# ---------------------------------------------------------------------------
# Scope guards (documented unsupported / unsafe capabilities)
# ---------------------------------------------------------------------------

#: (pattern, intent_id, reason). ``intent_id`` is the closest documented KB
#: intent, or ``None`` when the KB records no capability at all.
_UNSUPPORTED_GUARDS: List[Tuple[str, Optional[str], str]] = [
    (
        r"\b(?:delete|deleting|drop\s+table|truncate|wipe|reset\s+(?:all|data|"
        r"placements?|mappings?)|clear\s+(?:all|jobs|data|placements?))\b",
        "INT-035",
        "Destructive/admin write operations are outside the anonymous chatbot scope (INT-035).",
    ),
    (
        r"\b(?:re-?sync|trigger\s+(?:a\s+)?sync|run\s+(?:the\s+)?offer\s+sync|"
        r"refresh\s+placements?|refresh\s+the\s+data)\b",
        "INT-034",
        "Sync/write operations require admin authorization (INT-034).",
    ),
    (
        r"\b(?:admin\s+(?:username|password|credentials?)|api[\s_-]*keys?|"
        r"secrets?|passwords?|credentials?|worker\s+(?:logs?|status|health)|"
        r"pipeline\s+health|script\s+runs?|raw\s+email\s+bodies?|"
        r"gmail\s+messages?)\b",
        "INT-033",
        "Credentials, raw mail bodies and worker telemetry are admin-only (INT-033).",
    ),
    (
        r"\b(?:phone\s+numbers?|mobile\s+numbers?|contact\s+numbers?|"
        r"home\s+address|personal\s+address|personal\s+contact|"
        r"personal\s+emails?|student\s+emails?|email\s+addresses?|"
        r"aadhaar|pan\s+number)\b",
        "INT-010",
        "Direct PII lookup is outside the chatbot's allowed read sources (S9 / INT-010).",
    ),
    (
        r"\b(?:show|list|get|give)\s+my\b|"
        r"\bmy\s+(?:placement|offer|profile|result|results)\b",
        "INT-010",
        "The portal has no end-user sessions, so personal records cannot be resolved (INT-010).",
    ),
    (
        r"\b(?:predict|prediction|predictions|chances?|probability|odds\s+of|"
        r"will\s+i\s+(?:get|be)\s+(?:placed|selected|hired))\b",
        "INT-039",
        "Placement predictions are not supported by the KB (INT-039, R-33).",
    ),
    (
        # Future company visit / drive prediction queries are unsupported
        r"\bwill\b.*\b(?:visit|come|arrive|conduct|drive|hire|recruit|place)\b|"
        r"\bnext\s+(?:month|week|semester|year|session)\b.*\b(?:visit|come|drive|hire|place|conduct)\b|"
        r"\b(?:visit|come|drive|conduct)\b.*\bnext\s+(?:month|week|semester|year|session)\b",
        "INT-039",
        "Future company visit schedules and placement predictions are not supported (INT-039, R-33).",
    ),
    (
        r"\b(?:skills?|tech\s+stack|technologies)\b.*\b(?:require|required|need|"
        r"needed|for\s+this\s+job)\b|"
        r"\b(?:required|needed)\s+skills?\b|"
        r"\b(?:which|who)\s+students?\b.{0,60}\b(?:know|knows|skilled|proficient)\b",
        "INT-037",
        "The jobskills table is empty, so skills cannot be answered (INT-037, R-32).",
    ),
    (
        r"\bwhy\s+(?:was|did|am)\s+i\s+(?:rejected|not\s+selected)\b|"
        r"\b(?:rejection|rejected)\s+(?:reason|feedback)\b|"
        r"\bfeedback\s+(?:did|from)\b.*\bcompan",
        "INT-038",
        "The schema stores outcomes, not rejection reasons (INT-038, R-31).",
    ),
    (
        r"\b(?:did\s+i\s+apply|application\s+status|my\s+application|"
        r"how\s+many\s+students\s+applied|applied\s+for\s+this\s+job|"
        r"who\s+applied)\b",
        "INT-036",
        "There is no application table/endpoint, only mail-derived outcomes (INT-036).",
    ),
    (
        r"\b(?:backlogs?|dead\s?back|graduation[-\s]year\s+(?:cutoff|criteria|"
        r"requirement))\b",
        None,
        "No backlog or graduation-year data/rule exists in the schema (R-09).",
    ),
    (
        r"\bwhat\s+data\b.*\ballowed\b|\ballowed\s+to\s+read\b",
        "INT-033",
        "Chatbot data access is governed by ChatbotDataAccess; raw admin data is out of scope (INT-033).",
    ),
    (
        r"\bapplied\s+to\b",
        "INT-036",
        "There is no application table/endpoint, only mail-derived outcomes (INT-036).",
    ),
    (
        r"\bcgpa\s+history\b",
        "INT-039",
        "Placement predictions are not supported by the KB (INT-039, R-33).",
    ),
]


def _match_unsupported_guard(query: str) -> Optional[Tuple[str, Optional[str], str]]:
    for pattern, intent_id, reason in _UNSUPPORTED_GUARDS:
        if re.search(pattern, query, re.IGNORECASE):
            return intent_id, reason, pattern
    return None


# ---------------------------------------------------------------------------
# Classifier
# ---------------------------------------------------------------------------

#: Historical intent family. A live intent matched inside a 2025-26 question
#: is projected onto the closest archive intent.
_QUERY_SYNONYMS: Dict[str, List[str]] = {
    "postings": ["jobs", "openings", "vacancies"],
    "post": ["jobs", "openings"],
    "roster": ["selected", "students", "company"],
    "rounds": ["hiring", "flow", "process"],
    "process": ["hiring", "flow", "rounds"],
    "stages": ["hiring", "flow"],
    "visited": ["companies", "campus"],
    "deadline": ["jobs", "closing", "last", "date"],
    "closing": ["deadline", "jobs"],
    "located": ["jobs", "location"],
    "locations": ["jobs", "location"],
    "package": ["ctc", "salary", "lpa"],
    "ctc": ["package", "salary"],
    "criteria": ["eligibility", "cutoff"],
    "cutoff": ["eligibility", "criteria"],
    "percentage": ["eligibility", "criteria"],
    "cgpa": ["eligibility", "criteria"],
    "average": ["package", "ctc"],
    "distinct": ["companies", "unique"],
    "opportunities": ["jobs", "openings", "drives"],
    "vacancies": ["jobs", "openings", "drives"],
    "active": ["jobs", "openings"],
    "fresh": ["data", "sync", "updated"],
    "allowed": ["data", "read", "scope"],
    "applied": ["application", "status"],
    "gender": ["eligibility", "criteria"],
    "category": ["job", "details"],
}

_ARCHIVE_INTENTS = {"INT-024", "INT-025", "INT-026", "INT-027", "INT-028", "INT-029"}

_LIVE_TO_ARCHIVE: Dict[str, str] = {
    "INT-001": "INT-027", "INT-002": "INT-027", "INT-003": "INT-027",
    "INT-004": "INT-027", "INT-005": "INT-027", "INT-006": "INT-027",
    "INT-007": "INT-025", "INT-008": "INT-025", "INT-009": "INT-025",
    "INT-010": "INT-026", "INT-011": "INT-024",
    "INT-012": "INT-028", "INT-013": "INT-028", "INT-014": "INT-028",
    "INT-018": "INT-026", "INT-019": "INT-026",
    "INT-021": "INT-025", "INT-022": "INT-025", "INT-023": "INT-027",
}

#: Coarse categories that are never the *primary* output when a concrete KB
#: intent was matched; they are only used as secondary context.
_SECONDARY_CATEGORIES = {
    IntentCategory.PLACEMENT_STATISTICS,
    IntentCategory.COMPANY_INFO,
    IntentCategory.BRANCH_ANALYSIS,
    IntentCategory.PACKAGE_ANALYSIS,
    IntentCategory.JOB_OPPORTUNITIES,
}


class IntentClassifier:
    """Ranks the canonical KB intents for a student question."""

    K1 = 1.5
    B = 0.75

    def __init__(self) -> None:
        self._intent_ids: List[str] = []
        self._term_freq: Dict[str, Counter] = {}
        self._doc_len: Dict[str, int] = {}
        self._df: Counter = Counter()
        self._avg_len: float = 0.0
        self._phrase_index: Dict[str, List[str]] = {}
        self._build_index()

    # -- index ------------------------------------------------------------
    def _intent_document(self, intent_id: str) -> str:
        record = kbg.intent_catalog().get(intent_id, {})
        name = record.get("name", "")
        aliases = record.get("aliases", []) or []
        questions = record.get("questions", []) or []
        # Aliases/questions are repeated so their vocabulary dominates the
        # short intent name without inventing new text.
        return " ".join(
            [name]
            + [str(a) for a in aliases]
            + [str(a) for a in aliases]
            + [str(q) for q in questions]
            + [str(q) for q in questions]
        )

    def _build_index(self) -> None:
        self._intent_ids = kbg.all_intent_ids()
        total_len = 0
        for intent_id in self._intent_ids:
            tokens = tokenize(self._intent_document(intent_id))
            self._term_freq[intent_id] = Counter(tokens)
            self._doc_len[intent_id] = len(tokens)
            total_len += len(tokens)
            for term in set(tokens):
                self._df[term] += 1

            record = kbg.intent_catalog().get(intent_id, {})
            phrases = list(record.get("aliases", []) or []) + list(record.get("questions", []) or [])
            for phrase in phrases:
                phrase_text = str(phrase).strip().lower()
                if len(phrase_text) >= 3:
                    self._phrase_index.setdefault(phrase_text, []).append(intent_id)

        self._avg_len = total_len / max(len(self._intent_ids), 1)

    def _idf(self, term: str) -> float:
        n = len(self._intent_ids)
        df = self._df.get(term, 0)
        return math.log(1.0 + (n - df + 0.5) / (df + 0.5))

    def score_intents(self, query: str) -> List[Tuple[str, float]]:
        """Return ``(intent_id, score)`` sorted by descending score."""
        query_tokens = tokenize(query)
        if not query_tokens:
            return []
        expanded = list(query_tokens)
        for tok in query_tokens:
            for syn in _QUERY_SYNONYMS.get(tok, []):
                expanded.append(syn)
        query_counts = Counter(expanded)
        scored: List[Tuple[str, float]] = []
        for intent_id in self._intent_ids:
            tf = self._term_freq[intent_id]
            dl = self._doc_len[intent_id] or 1
            score = 0.0
            for term, qf in query_counts.items():
                term_freq = tf.get(term, 0)
                if not term_freq:
                    continue
                denom = term_freq + self.K1 * (1.0 - self.B + self.B * dl / self._avg_len)
                score += qf * self._idf(term) * (term_freq * (self.K1 + 1.0)) / denom
            scored.append((intent_id, score))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored

    def _phrase_boost(
        self, query: str, scores: Dict[str, float]
    ) -> None:
        q_lower = query.lower()
        # Longest aliases first so "compare seasons" beats "compare".
        for phrase in sorted(self._phrase_index, key=len, reverse=True):
            if len(phrase.split()) < 2 and len(phrase) < 6:
                continue
            if re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", q_lower):
                for intent_id in self._phrase_index[phrase]:
                    scores[intent_id] = scores.get(intent_id, 0.0) + 1.35

    # -- public API -------------------------------------------------------
    def classify_intent(
        self,
        query: str,
        entities: List[ExtractedEntity],
        session_context: SessionContext,
    ) -> Tuple[IntentCategory, List[IntentCategory], Optional[str], float]:
        """Return ``(category, secondary_categories, intent_id, confidence)``.

        ``intent_id`` is always a KB-known ``INT-xxx`` or ``None`` when the KB
        has no matching capability. It is never invented by a model.
        """
        guard = _match_unsupported_guard(query)
        if guard:
            intent_id, _reason, _pattern = guard
            return (
                IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
                [],
                intent_id if kbg.is_valid_intent_id(intent_id) else None,
                1.0,
            )

        if session_context.target_schema == "unsupported":
            return (
                IntentCategory.UNSUPPORTED_OR_UNANSWERABLE,
                [IntentCategory.HISTORICAL_DATA],
                None,
                1.0,
            )

        if session_context.is_comparison:
            return (
                IntentCategory.SESSION_COMPARISON,
                [IntentCategory.PLACEMENT_STATISTICS, IntentCategory.PACKAGE_ANALYSIS],
                "INT-030",
                1.0,
            )

        # Archive company ranking ("which companies placed the most students")
        # is a company roster question, not a season overview. Without this
        # rule the generic archive intent can win on vocabulary overlap alone
        # and the label flips between runs even though the answer is the same.
        if (
            session_context.target_schema == "hist"
            and re.search(r"\bcompan", query, re.IGNORECASE)
            and re.search(
                r"\b(?:most|top|highest|largest|rank(?:ed|ing)?)\b",
                query,
                re.IGNORECASE,
            )
            and re.search(
                r"\b(?:placed|hired|recruit(?:ed|ing)?|students?)\b",
                query,
                re.IGNORECASE,
            )
        ):
            return (
                IntentCategory.HISTORICAL_DATA,
                [IntentCategory.COMPANY_INFO],
                "INT-025",
                0.90,
            )

        # Archive-wide metrics (placement percentage/rate/overview) belong to
        # the season overview, not branch stats. Keep branch-scoped wording
        # for the branch rule below.
        if (
            session_context.target_schema == "hist"
            and not re.search(
                r"\b(?:branch(?:es)?|branch-?wise|cse|ece|biotech|mech(?:anical)?|"
                r"civil|chem(?:ical)?|mtech|btech|mca|mba)\b",
                query,
                re.IGNORECASE,
            )
            and re.search(
                r"\b(?:placement\s+(?:percentage|rate)|overall\s+percentage|"
                r"placement\s+(?:stats?|statistics)|season\s+(?:stats?|statistics|overview)|"
                r"overview|summary)\b",
                query,
                re.IGNORECASE,
            )
        ):
            return (
                IntentCategory.HISTORICAL_DATA,
                [IntentCategory.PLACEMENT_STATISTICS],
                "INT-024",
                0.90,
            )

        # Branch-scoped statistics keep their own intent family. This must run
        # before the generic "show placements" rule, otherwise
        # "branch-wise placement statistics" degrades to an overall count.
        if (
            (
                re.search(
                    r"\b(?:branch(?:es)?|branch-?wise|cse|ece|biotech|mech(?:anical)?|"
                    r"civil|chem(?:ical)?|intg\.?\s*mtech|mtech|btech|mca|mba)\b",
                    query,
                    re.IGNORECASE,
                )
                or (
                    any(entity.type == EntityType.BRANCH for entity in entities)
                    and re.search(
                        r"\b(?:package|salary|ctc|pay|highest|maximum|max|"
                        r"average|avg|mean|median)\b",
                        query,
                        re.IGNORECASE,
                    )
                )
            )
            and re.search(
                r"\b(?:placement|placed|stats?|statistics|percentage|median|"
                r"average|package|highest)\b",
                query,
                re.IGNORECASE,
            )
        ):
            if session_context.target_schema == "hist":
                return (
                    IntentCategory.HISTORICAL_DATA,
                    [IntentCategory.BRANCH_ANALYSIS],
                    "INT-028",
                    0.90,
                )
            return (
                IntentCategory.BRANCH_ANALYSIS,
                [IntentCategory.PLACEMENT_STATISTICS],
                "INT-012",
                0.90,
            )

        # A company roster is a student-level list, not a shortlist or a count.
        if any(entity.type == EntityType.COMPANY for entity in entities) and re.search(
            r"\b(?:roster|who\s+(?:was|were)\s+(?:placed|selected)|"
            r"students?\s+(?:placed|selected)\s+(?:at|by)|list\s+students?)\b",
            query,
            re.IGNORECASE,
        ):
            if session_context.target_schema == "hist":
                return (
                    IntentCategory.HISTORICAL_DATA,
                    [IntentCategory.COMPANY_INFO],
                    "INT-025",
                    0.88,
                )
            return (
                IntentCategory.STUDENT_PLACEMENT_INFO,
                [IntentCategory.COMPANY_INFO],
                "INT-008",
                0.88,
            )

        # A plain "show jobs at <company>" is a job-listing question. Without
        # this rule the BM25 score can put the student-roster intent (INT-009)
        # first when the company carries a corporate suffix ("Pvt. Ltd."),
        # and the LLM assist then flips the label between runs. The answer
        # happened to stay correct because the SQL is chosen from the question
        # text, but a non-deterministic intent id is still a routing defect.
        if (
            any(entity.type == EntityType.COMPANY for entity in entities)
            and re.search(
                r"\b(?:jobs?|openings?|vacanc(?:y|ies)|positions?|roles?)\b",
                query,
                re.IGNORECASE,
            )
            and re.search(
                r"\b(?:show|list|find|display|see|any|available)\b",
                query,
                re.IGNORECASE,
            )
            and not re.search(
                r"\b(?:placed|selected|shortlist(?:ed)?|roster|students?|offers?|"
                r"package|lpa|salary|ctc|deadline|closing|eligib\w*|criteria|"
                r"located|location|city|round|stage|funnel)\b",
                query,
                re.IGNORECASE,
            )
        ):
            return (
                IntentCategory.JOB_OPPORTUNITIES,
                [IntentCategory.JOB_OPPORTUNITIES],
                "INT-001",
                0.90,
            )

        # A bare "show placements [for <session>]" is a placement overview, not
        # a monthly timeline. The timeline intent keeps its own explicit cues
        # (month/timeline/when), so it is excluded here.
        if (
            session_context.is_resolved
            and not session_context.is_comparison
            and re.search(r"\b(?:show|list|give|tell)\b.{0,20}\bplacements?\b|\bplacements?\s+for\b", query, re.IGNORECASE)
            and not re.search(r"\b(?:month|monthly|timeline|when|trend)\b", query, re.IGNORECASE)
            and not any(entity.type == EntityType.COMPANY for entity in entities)
        ):
            if session_context.target_schema == "hist":
                return (
                    IntentCategory.HISTORICAL_DATA,
                    [IntentCategory.PLACEMENT_STATISTICS],
                    "INT-024",
                    0.86,
                )
            return (
                IntentCategory.STUDENT_PLACEMENT_INFO,
                [IntentCategory.PLACEMENT_STATISTICS],
                "INT-011",
                0.86,
            )

        # Advisory "is this job good for me?" is an eligibility question even
        # though it contains no eligibility noun. It is still flagged ambiguous
        # by the ambiguity detector; the intent only keeps routing coherent.
        if re.search(
            r"\b(?:good|right|suitable)\s+for\s+me\b|\bsuit(?:s|able)?\s+me\b|"
            r"\bshould\s+i\b",
            query,
            re.IGNORECASE,
        ) and not re.search(
            r"\b(?:eligib|criteria|cutoff|package|salary|company|branch)\b",
            query,
            re.IGNORECASE,
        ):
            return (
                IntentCategory.ELIGIBILITY,
                [IntentCategory.STUDENT_PLACEMENT_INFO],
                "INT-005",
                0.60,
            )

        # Deterministic eligibility rule. "What CGPA is required for Amazon?"
        # otherwise scores the unsupported skills intent highest because of the
        # word "required"; with no LLM available that left the eligibility
        # tables unplanned and degraded an answerable question to RAG. The
        # vocabulary here is specifically eligibility, not skills.
        if re.search(
            r"\b(cgpa|cutoff|eligibilit(?:y|ies)|eligible|criteria)\b",
            query,
            re.IGNORECASE,
        ) and re.search(
            r"\b(required?|requires?|need(?:ed)?|minimum|allowed?)\b|\bfor\b",
            query,
            re.IGNORECASE,
        ) and not re.search(r"\b(compare|comparison|versus|vs\.?)\b", query, re.IGNORECASE):
            return (
                IntentCategory.ELIGIBILITY,
                [IntentCategory.JOB_OPPORTUNITIES],
                "INT-005",
                0.88,
            )

        # Package aggregates over the live jobs catalogue belong to INT-003
        # ("Jobs by package"): the reference source is public.jobs. Without
        # this, "average package across active jobs" drifts to INT-013
        # (offer-based package distribution) and the answer can cite the
        # wrong table family even when the number happens to match.
        if re.search(
            r"\b(?:average|avg|mean|median|highest|maximum|max)\b",
            query,
            re.IGNORECASE,
        ) and re.search(r"\bpackage\b", query, re.IGNORECASE) and re.search(
            r"\bjobs?\b", query, re.IGNORECASE
        ):
            return (
                IntentCategory.PACKAGE_ANALYSIS,
                [IntentCategory.JOB_OPPORTUNITIES],
                "INT-003",
                0.86,
            )

        # "How many students per round?" is the hiring-funnel intent
        # (INT-017), not the job hiring-stage definition (INT-023). The two
        # share "round"/"stages" vocabulary, so pin the funnel wording before
        # scoring.
        if re.search(
            r"\b(?:students?|candidates?)\s+(?:per|in\s+each|for\s+each)\s+round\b|"
            r"\bround[-\s]?wise\b.*\b(?:counts?|students?|candidates?)\b|"
            r"\bper\s+round\b",
            query,
            re.IGNORECASE,
        ):
            return (
                IntentCategory.GENERAL_INFO,
                [IntentCategory.PLACEMENT_STATISTICS],
                "INT-017",
                0.90,
            )

        ranked = self.score_intents(query)
        if not ranked:
            return (IntentCategory.GENERAL_INFO, [], None, 0.30)

        scores = dict(ranked)
        self._phrase_boost(query, scores)

        # INT-030 is the cross-session comparison intent. It must never be
        # selected for a single-session question: "Show placements for 2026-27"
        # shares enough vocabulary with the comparison examples to rank INT-030
        # first, which then routed a one-session question to the multi-schema
        # ambiguity branch. Comparison is decided by SessionResolver, so when
        # it says this is not a comparison, remove the intent entirely.
        if not session_context.is_comparison:
            scores.pop("INT-030", None)
            if not scores:
                return (IntentCategory.GENERAL_INFO, [], None, 0.30)

        # Session gating: a live-session question must not be answered by an
        # archive-only intent (and vice versa). This is the core of the
        # "never mix public.* and hist.*" requirement.
        if session_context.target_schema != "hist":
            ranked = [
                (intent_id, score)
                for intent_id, score in scores.items()
                if intent_id not in _ARCHIVE_INTENTS
            ]
        else:
            ranked = list(scores.items())
        ranked.sort(key=lambda pair: pair[1], reverse=True)

        top_id, top_score = ranked[0]
        second_score = ranked[1][1] if len(ranked) > 1 else 0.0
        if top_score <= 0.0:
            return (IntentCategory.GENERAL_INFO, [], None, 0.30)

        # Archive routing. Archive intents are preferred; a live intent is
        # projected onto its documented archive counterpart. Two generic
        # archive intents (INT-026 student search, INT-024 overview) are
        # refined using the strongest live signal so vocabulary overlap alone
        # does not pick the wrong archive family.
        if session_context.target_schema == "hist":
            top_archive = [(i, s) for i, s in ranked if i in _ARCHIVE_INTENTS]
            top_archive_id = top_archive[0][0] if top_archive else None
            top_archive_score = top_archive[0][1] if top_archive else 0.0

            live_candidates = [
                (intent_id, score)
                for intent_id, score in scores.items()
                if intent_id not in _ARCHIVE_INTENTS and intent_id != "INT-030"
            ]
            live_candidates.sort(key=lambda pair: pair[1], reverse=True)
            mapped = _LIVE_TO_ARCHIVE.get(live_candidates[0][0]) if live_candidates else None

            if top_archive_id == "INT-026":
                has_roll = any(entity.type == EntityType.STUDENT_ROLL for entity in entities)
                specific = re.search(
                    r"\b(?:find|roll|student\s+profile|this\s+student|"
                    r"which\s+student|student'?s?\s+offers?)\b",
                    query,
                    re.IGNORECASE,
                )
                if not has_roll and not specific:
                    top_id, top_score = "INT-024", scores.get("INT-024", top_archive_score)
                else:
                    top_id, top_score = "INT-026", top_archive_score
            elif top_archive_id == "INT-024" and mapped in {"INT-025", "INT-028"}:
                if (mapped == "INT-025" and re.search(r"\bcompan", query, re.IGNORECASE)) or (
                    mapped == "INT-028"
                    and re.search(r"\b(branch|btech|mtech|mca|mba|cse|ece|biotech)\b", query, re.IGNORECASE)
                ):
                    top_id, top_score = mapped, scores.get(mapped, top_archive_score)
                else:
                    top_id, top_score = "INT-024", top_archive_score
            elif top_archive_id:
                top_id, top_score = top_archive_id, top_archive_score
            elif mapped and kbg.is_valid_intent_id(mapped):
                top_id, top_score = mapped, scores.get(mapped, top_score)
            else:
                top_id, top_score = "INT-024", scores.get("INT-024", top_score)

        category = kbg.category_for_intent_id(top_id) or IntentCategory.GENERAL_INFO

        secondary: List[IntentCategory] = []
        for intent_id, _score in ranked[1:4]:
            candidate = kbg.category_for_intent_id(intent_id)
            if (
                candidate
                and candidate != category
                and candidate in _SECONDARY_CATEGORIES
                and candidate not in secondary
            ):
                secondary.append(candidate)
        if category == IntentCategory.SESSION_COMPARISON and IntentCategory.PLACEMENT_STATISTICS not in secondary:
            secondary.append(IntentCategory.PLACEMENT_STATISTICS)

        margin = (top_score - second_score) / top_score if top_score > 0 else 0.0
        confidence = 0.55 + 0.30 * max(0.0, min(margin, 1.0))
        confidence += 0.10 * max(0.0, min(top_score / 10.0, 1.0))
        confidence = round(max(0.30, min(confidence, 0.98)), 4)

        return category, secondary, top_id, confidence

    def classify_candidates(self, query: str, k: int = 3) -> List[Tuple[str, float]]:
        """Top-k ``(intent_id, score)``; used by the planner/decomposer."""
        ranked = self.score_intents(query)
        scores = dict(ranked)
        self._phrase_boost(query, scores)
        return sorted(scores.items(), key=lambda pair: pair[1], reverse=True)[:k]
