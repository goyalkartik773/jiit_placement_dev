"""Ambiguity detection for placement questions.

A question is ambiguous when the KB cannot produce one deterministic answer
without a user decision. The detector is deliberately narrow: it flags only
gaps that the documented schema itself exposes, and it never flags a question
just because it is long or unusual.

Documented sources for each rule:

* ranking without a metric — "best/good" has no column in the schema;
* count grain — R-02 / INT-007 / INT-011 (mappings vs unique heads);
* broad request — the capability matrix needs a data category;
* comparison target — a comparison needs two dimensions;
* personal advice — the portal has no student session/profile (SESSION_ARCHITECTURE);
* deictic "this job/company" in an advisory question — no conversation state.
"""

from __future__ import annotations

import re
from typing import List, Optional

from .models import AmbiguityInfo, EntityType, ExtractedEntity, IntentCategory


_RANKING_WORDS = re.compile(r"\b(?:best|better|greatest|top|worst|good|recommend(?:ed)?|worth)\b", re.IGNORECASE)
_METRIC_WORDS = re.compile(
    r"\b(?:package|salary|ctc|lpa|selection|selections|placed|placement\s+"
    r"percentage|percentage|median|average|mean|count|number|total|offers?|"
    r"cutoff|criteria)\b",
    re.IGNORECASE,
)
_TARGET_WORDS = re.compile(r"\b(?:compan(?:y|ies)|branch(?:es)?|college|job|jobs|role|roles|option|options)\b", re.IGNORECASE)

_COUNT_GRAIN = re.compile(
    r"\b(?:how\s+many\s+(?:students?|people|heads?)|number\s+of\s+students?)\b"
    r".{0,40}\b(?:placed|got\s+placed|selected|hired|offers?)\b|"
    r"\bhow\s+many\s+(?:placements?|selections?|offers?)\b",
    re.IGNORECASE,
)
_COUNT_GRAIN_QUALIFIED = re.compile(
    r"\b(?:unique|distinct|at\s+least\s+one|one\s+offer|head|heads|mapping|"
    r"mappings|per\s+student|deduplicat)\b",
    re.IGNORECASE,
)

_BROAD_EXACT = {
    "placement data", "placements", "placement info", "placement information",
    "show data", "show placement data", "tell me about placements",
    "placement statistics", "placement stats", "statistics", "data",
}

_COMPARE_WITHOUT_TARGET = re.compile(
    r"\bcompare\b.*\b(?:placement|placements|branch|branches|companies|company|"
    r"jobs|packages?)\b|"
    r"\bwhich\s+(?:branch|company|job)\s+is\s+(?:the\s+)?better\b|"
    r"\bwhich\s+is\s+better\b",
    re.IGNORECASE,
)
_COMPARE_TARGET_PRESENT = re.compile(
    r"\b(?:2025[-/ ]?26|2026[-/ ]?27|between|vs\.?|versus|cse|ece|biotech|"
    r"information\s+technology|branch\s+and|company\s+and)\b",
    re.IGNORECASE,
)

_ADVISORY = re.compile(
    r"\b(?:good\s+for\s+me|suit(?:s|able)?\s+me|worth\s+it|should\s+i|"
    r"is\s+this\s+(?:job|company|role)\s+good|good\s+option|for\s+me)\b",
    re.IGNORECASE,
)
_PROFILE_TERMS = re.compile(
    r"\b(?:branch|department|cgpa|gpa|percentage|marks?|skills?|interest|"
    r"preference|location|package)\b",
    re.IGNORECASE,
)


class AmbiguityDetector:
    """Detects questions that need one clarification before retrieval."""

    def detect_ambiguity(
        self,
        query: str,
        primary_intent: IntentCategory,
        entities: List[ExtractedEntity],
        session_context: Optional[object] = None,
    ) -> AmbiguityInfo:
        if primary_intent == IntentCategory.UNSUPPORTED_OR_UNANSWERABLE:
            return AmbiguityInfo()

        q_lower = query.lower().strip().rstrip("?.!")
        words = re.findall(r"[a-z0-9']+", q_lower)
        target_schema = getattr(session_context, "target_schema", None)

        # 1. Subjective ranking without a metric (skip when this is personal advice).
        if _RANKING_WORDS.search(q_lower) and _TARGET_WORDS.search(q_lower) and not _ADVISORY.search(q_lower):
            if not _METRIC_WORDS.search(q_lower):
                return AmbiguityInfo(
                    is_ambiguous=True,
                    ambiguity_reason=(
                        "'best'/'good' has no column in the schema; ranking needs a metric "
                        "(package, selections, percentage, cutoff)."
                    ),
                    missing_information=["ranking_metric (package | selections | placement_percentage | cutoff)"],
                    clarification_question=(
                        "Would you like to rank companies by highest package, total selections, "
                        "or number of students placed?"
                    ),
                )

        # 2. Count grain: mappings vs unique student heads (R-02). The archive
        #    projection is already head-scoped, so this ambiguity is live-only.
        if (
            target_schema != "hist"
            and _COUNT_GRAIN.search(q_lower)
            and not _COUNT_GRAIN_QUALIFIED.search(q_lower)
        ):
            return AmbiguityInfo(
                is_ambiguous=True,
                ambiguity_reason=(
                    "A student can have more than one job mapping, so 'how many placed' "
                    "can mean mapping rows or unique student heads (R-02)."
                ),
                missing_information=["count_grain (unique_students | placement_mappings)"],
                clarification_question=(
                    "Should I count unique students placed, or the total number of "
                    "job/student placement mappings?"
                ),
            )

        # 3. Broad requests with no data category. A named company, branch,
        #    session or job profile already supplies the category ("Tell me
        #    about Amazon placements" is company-scoped, not broad).
        named_anchor = any(
            entity.type in {
                EntityType.COMPANY,
                EntityType.BRANCH,
                EntityType.SESSION,
                EntityType.JOB_PROFILE,
            }
            for entity in entities
        )
        stripped = re.sub(r"\s+", " ", q_lower).strip()
        if not named_anchor and (
            stripped in _BROAD_EXACT
            or (len(words) <= 3 and "placement" in q_lower)
        ):
            return AmbiguityInfo(
                is_ambiguous=True,
                ambiguity_reason="The request does not name a data category, so many different tables could answer it.",
                missing_information=["data_category (jobs | companies | branch_stats | offers | notices)"],
                clarification_question=(
                    "Would you like open jobs, company-wise selections, branch placement "
                    "percentages, or recent notices?"
                ),
            )

        # 4. Comparison without two targets.
        if _COMPARE_WITHOUT_TARGET.search(q_lower) and not _COMPARE_TARGET_PRESENT.search(q_lower):
            if len(q_lower.split()) <= 8 or "which" in q_lower:
                return AmbiguityInfo(
                    is_ambiguous=True,
                    ambiguity_reason="A comparison needs two named dimensions (sessions, branches, or companies).",
                    missing_information=["comparison_targets (e.g. 2025-26 vs 2026-27, CSE vs ECE, Amazon vs Infosys)"],
                    clarification_question=(
                        "What should I compare: two sessions (2025-26 vs 2026-27), "
                        "two branches, or two companies?"
                    ),
                )

        # 5. Personal advice without a profile.
        if _ADVISORY.search(q_lower) and not _PROFILE_TERMS.search(q_lower):
            return AmbiguityInfo(
                is_ambiguous=True,
                ambiguity_reason=(
                    "The portal has no student session or profile, so advice needs the "
                    "student's branch, CGPA and preferences to be stated."
                ),
                missing_information=["student_branch", "cgpa_or_percentage", "target_job_or_preference"],
                clarification_question=(
                    "Which job or company are you asking about, and what are your branch "
                    "and CGPA/percentage?"
                ),
            )

        # 6. Advisory deictic reference ("is this job good?") with no company/job.
        has_job_anchor = any(
            entity.type in {EntityType.COMPANY, EntityType.JOB_PROFILE, EntityType.STUDENT_ROLL}
            for entity in entities
        )
        if not has_job_anchor and re.search(
            r"\bis\s+(?:this|that)\s+(?:job|company|role)\b", q_lower
        ):
            return AmbiguityInfo(
                is_ambiguous=True,
                ambiguity_reason="'this job/company' has no referent in a stateless request.",
                missing_information=["job_or_company_reference"],
                clarification_question="Which job or company posting do you mean? Please share the company name or job ID.",
            )

        return AmbiguityInfo()
