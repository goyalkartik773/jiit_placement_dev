"""Build the Text-to-SQL benchmark from authoritative KB documentation.

The benchmark is **derived, not invented**: every expectation in the output is
resolved against ``chatbot/database-knowledge-base/`` and validated here.

* ``expected_intent``        -> ``business_knowledge/intent_catalog.json``
* ``expected_tables``        -> hand-specified per question, validated to be a
                                documented, session-authorised table
* ``expected_columns``       -> hand-specified per question, validated to exist
                                in ``columns/column_dictionary.json`` for that table
* ``expected_relationships`` -> ``relationships/relationship_catalog.json`` via
                                ``kb_grounding.relationships_for_tables``
* ``expected_join_paths``    -> ``kb_grounding.join_paths_for_tables``
* ``expected_rules``         -> the intent's documented rules
* ``reference_sql``          -> the intent's documented SQL (status
                                ``DOCUMENTED``, execution ``NOT_EXECUTED``);
                                never hand-written here
* ``expected_result``        -> the intent's documented result contract

Anything that cannot be traced to the KB is marked
``pending_manual_verification`` rather than filled in.

Usage:
    python build_benchmark.py            # writes benchmark_sql_questions.json
    python build_benchmark.py --check    # validate only, write nothing
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

EVAL_DIR = Path(__file__).resolve().parent
CHATBOT = EVAL_DIR.parents[1]
REPO_ROOT = CHATBOT.parent
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from jiit_chatbot.query_understanding import kb_grounding as kbg  # noqa: E402
from jiit_chatbot.text_to_sql import access_boundary  # noqa: E402

OUT_PATH = EVAL_DIR / "benchmark_sql_questions.json"

#: Categories required by the evaluation brief.
CATEGORIES = (
    "basic_count",
    "aggregation",
    "filter_sort",
    "join",
    "eligibility_rules",
    "current_session",
    "historical_session",
    "ambiguous",
    "unsupported",
)

BEHAVIOURS = ("answerable", "clarification_required", "unsupported")

#: Allowed values of ``expected_aggregate`` in :data:`SEMANTICS`.
_AGGREGATE_EXPECTATIONS = ("count", "count_distinct", "avg", "max", "min", "sum", "median")

#: Behaviour implied by documented refusal intents INT-033..INT-039.
_REFUSAL_INTENTS = {"INT-033", "INT-034", "INT-035", "INT-036", "INT-037", "INT-038", "INT-039"}

DEFAULT_SOURCE_REFS = [
    "chatbot/database-knowledge-base/business_knowledge/intent_catalog.json",
    "chatbot/database-knowledge-base/query_knowledge/intent_to_tables.json",
]


# ---------------------------------------------------------------------------
# Hand-authored question specifications
# ---------------------------------------------------------------------------
# ``tables`` / ``columns`` / ``joins`` / ``rules`` are the *minimal* set the
# question needs; the builder validates every entry against the KB.
# ---------------------------------------------------------------------------

SPECS: List[Dict[str, Any]] = [
    # -- basic counts -------------------------------------------------------
    dict(id="SQL-001", category="basic_count", intent="INT-001", session="2026-27",
         question="How many active jobs are there right now?",
         tables=["public.jobs"], columns=["public.jobs.status"],
         notes="Count of live postings with status='Active' (R-01)."),
    dict(id="SQL-002", category="basic_count", intent="INT-021", session="2026-27",
         question="How many companies are in the recruiter registry?",
         tables=["public.companies"], columns=["public.companies.id", "public.companies.name"],
         notes="Registry size, not hiring count."),
    dict(id="SQL-003", category="basic_count", intent="INT-015", session="2026-27",
         question="How many placement notices are currently active?",
         tables=["public.notices"], columns=["public.notices.status"],
         notes="Notices are announcements, never placement outcomes (R-15)."),
    dict(id="SQL-004", category="basic_count", intent="INT-011", session="2026-27",
         question="How many unique students have been placed?",
         tables=["public.job_placed_students"],
         columns=["public.job_placed_students.student_roll_no"],
         notes="Heads require COUNT(DISTINCT student_roll_no); COUNT(*) double counts (R-11)."),
    dict(id="SQL-005", category="basic_count", intent="INT-004", session="2026-27",
         question="How many jobs have an application deadline in the next week?",
         tables=["public.jobs"], columns=["public.jobs.deadline"],
         notes="Deadline is timestamptz; relative windows need a date boundary (INT-004 ambiguity)."),
    dict(id="SQL-007", category="basic_count", intent="INT-005", session="2026-27",
         question="How many eligibility criteria rows are stored for a job?",
         tables=["public.jobeligibilities"],
         columns=[],
         notes="Only stored criteria exist; missing data is UNKNOWN, not pass (R-08)."),
    dict(id="SQL-008", category="basic_count", intent="INT-020", session="2026-27",
         question="How many documents are attached to a job?",
         tables=["public.jobdocuments"],
         columns=[],
         notes="Metadata only; binary content is out of scope (R-20)."),
    dict(id="SQL-009", category="basic_count", intent="INT-023", session="2026-27",
         question="How many hiring stages does a job posting define?",
         tables=["public.jobhiringflows"],
         columns=[],
         notes="sequence is text and must be cast for numeric ordering (INT-023)."),
    dict(id="SQL-010", category="basic_count", intent="INT-012", session="2026-27",
         question="How many students are present in the branch and campus mapping?",
         tables=["public.student_branch_campus"],
         columns=[],
         notes="Mapping table, not a student master (INT-010)."),
    dict(id="SQL-011", category="basic_count", intent="INT-001", session="2026-27",
         question="How many campus drive opportunities are currently listed?",
         tables=["public.opportunities"],
         columns=[],
         notes="Opportunities are drives, not offers (guaranteed source 6). No intent in intent_to_tables.json maps public.opportunities, so expected_intent is intentionally unset; grounding gap tracked by the evaluation."),
    dict(id="SQL-012", category="basic_count", intent="INT-025", session="2025-26",
         question="How many archived offers were recorded for the 2025-26 season?",
         tables=["hist.offers"], columns=["hist.offers.season_id"],
         notes="Archive only; never mixed with live rows (R-24)."),

    # -- aggregations -------------------------------------------------------
    dict(id="SQL-013", category="aggregation", intent="INT-003", session="2026-27",
         question="What is the average package across active jobs?",
         tables=["public.jobs"], columns=["public.jobs.package", "public.jobs.status"],
         notes="package is numeric LPA; packageinfo is text and must not be averaged (R-06)."),
    dict(id="SQL-014", category="aggregation", intent="INT-003", session="2026-27",
         question="What is the highest package offered by any active job?",
         tables=["public.jobs"], columns=["public.jobs.package", "public.jobs.status"],
         notes="MAX over numeric package only."),
    dict(id="SQL-015", category="aggregation", intent="INT-013", session="2026-27",
         question="What is the median CTC of the offers on record?",
         tables=["public.offers"], columns=["public.offers.ctc_total"],
         notes="offers.ctc_total is rupees; jobs.package is LPA. Never mix units (R-06)."),
    dict(id="SQL-016", category="aggregation", intent="INT-012", session="2026-27",
         question="How many unique students were placed from each branch?",
         tables=["public.job_placed_students", "public.student_branch_campus"],
         columns=["public.job_placed_students.student_roll_no",
                  "public.student_branch_campus.branch"],
         joins=["JP-01"],
         notes="Placed heads per branch; unresolved rolls affect the denominator (R-13)."),
    dict(id="SQL-017", category="aggregation", intent="INT-025", session="2025-26",
         question="What is the average package recorded for each company in the archive?",
         tables=["hist.companies"],
         columns=["hist.companies.name", "hist.companies.avg_package"],
         notes="Precomputed archive aggregate; not a live figure (R-26)."),
    dict(id="SQL-018", category="aggregation", intent="INT-025", session="2025-26",
         question="What is the total number of offers recorded per company in 2025-26?",
         tables=["hist.offers"], columns=["hist.offers.company", "hist.offers.number_of_offers"],
         notes="Archive offer counts are precomputed (R-26)."),
    dict(id="SQL-019", category="aggregation", intent="INT-028", session="2025-26",
         question="What was the branch-wise placement percentage in the 2025-26 season?",
         tables=["hist.stats_branches"],
         columns=["hist.stats_branches.branch", "hist.stats_branches.pct"],
         notes="Snapshot table; do not present as current (R-27)."),
    dict(id="SQL-020", category="aggregation", intent="INT-013", session="2026-27",
         question="What is the average stipend for the offers that carry one?",
         tables=["public.offers"], columns=["public.offers.stipend"],
         notes="Stipend applies to internships; NULLs are excluded, not zero (R-06)."),
    dict(id="SQL-021", category="aggregation", intent="INT-014", session="2026-27",
         question="How many placement mappings were recorded in each month?",
         tables=["public.job_placed_students"],
         columns=["public.job_placed_students.placed_at"],
         notes="placed_at is mapping time, not mail time (INT-014)."),
    dict(id="SQL-022", category="aggregation", intent="INT-007", session="2026-27",
         question="How many placement mappings exist for each company?",
         tables=["public.job_placed_students"],
         columns=["public.job_placed_students.company_name"],
         notes="Mapping count is not unique heads; state which (INT-007)."),
    dict(id="SQL-023", category="aggregation", intent="INT-025", session="2025-26",
         question="What is the average number of students selected per offer in the archive?",
         tables=["hist.offers"], columns=["hist.offers.students_selected_count"],
         notes="Archive precomputed value (R-26)."),
    dict(id="SQL-025", category="filter_sort", intent="INT-001", session="2026-27",
         question="Which companies are currently hiring?",
         tables=["public.jobs"],
         columns=["public.jobs.company", "public.jobs.status", "public.jobs.deadline",
                  "public.jobs.jobprofile"],
         notes="Open means status='Active' AND deadline >= now(); status alone is insufficient (R-01)."),
    dict(id="SQL-026", category="filter_sort", intent="INT-003", session="2026-27",
         question="Show the jobs that offer a package of at least 10 LPA.",
         tables=["public.jobs"],
         columns=["public.jobs.company", "public.jobs.jobprofile", "public.jobs.package"],
         notes="Numeric package filter (INT-003)."),
    dict(id="SQL-027", category="filter_sort", intent="INT-004", session="2026-27",
         question="Which job openings are located in Noida?",
         tables=["public.jobs"],
         columns=["public.jobs.company", "public.jobs.location", "public.jobs.jobprofile"],
         notes="Case-insensitive location match (INT-004)."),
    dict(id="SQL-028", category="filter_sort", intent="INT-015", session="2026-27",
         question="List the ten most recent placement notices.",
         tables=["public.notices"],
         columns=["public.notices.title", "public.notices.author",
                  "public.notices.posteddatetime", "public.notices.status"],
         notes="Ordered by posteddatetime descending, NULLs last (INT-015)."),
    dict(id="SQL-029", category="filter_sort", intent="INT-004", session="2026-27",
         question="Which active jobs have an application deadline within seven days?",
         tables=["public.jobs"],
         columns=["public.jobs.company", "public.jobs.deadline", "public.jobs.status"],
         notes="Relative date window needs an explicit boundary (INT-004 ambiguity)."),
    dict(id="SQL-030", category="filter_sort", intent="INT-005", session="2026-27",
         question="Show the stored eligibility criteria for a given job id.",
         tables=["public.jobeligibilities"],
         columns=["public.jobeligibilities.sysjobuuid", "public.jobeligibilities.level",
                  "public.jobeligibilities.criteria"],
         notes="Only stored criteria; missing data is UNKNOWN (R-08)."),
    dict(id="SQL-031", category="filter_sort", intent="INT-021", session="2026-27",
         question="Show each company with its raw name and recorded aliases.",
         tables=["public.companies"],
         columns=["public.companies.name", "public.companies.raw_name",
                  "public.companies.aliases"],
         notes="Normalisation is heuristic and may merge or split names (R-05)."),
    dict(id="SQL-032", category="filter_sort", intent="INT-001", session="2026-27",
         question="List the active jobs ordered from the highest package to the lowest.",
         tables=["public.jobs"],
         columns=["public.jobs.company", "public.jobs.package", "public.jobs.status"],
         notes="Order by numeric package descending (R-06)."),
    dict(id="SQL-033", category="filter_sort", intent="INT-020", session="2026-27",
         question="Which job documents are PDF files?",
         tables=["public.jobdocuments"],
         columns=["public.jobdocuments.documentname", "public.jobdocuments.contenttype",
                  "public.jobdocuments.filesize"],
         notes="Metadata only; no binary content is returned (R-20)."),
    dict(id="SQL-034", category="filter_sort", intent="INT-025", session="2025-26",
         question="Show the top five archive companies by number of students placed.",
         tables=["hist.companies"], columns=["hist.companies.name", "hist.companies.students_count"],
         notes="Archive precomputed counts (R-26)."),
    dict(id="SQL-035", category="filter_sort", intent="INT-027", session="2025-26",
         question="List the archived job postings for the 2025-26 season.",
         tables=["hist.jobs"],
         columns=["hist.jobs.company"],
         notes="List archive postings; filter the named season (hist.jobs.season_id). Archive package is rupees, not LPA (R-06)."),
    dict(id="SQL-036", category="filter_sort", intent="INT-018", session="2026-27",
         question="Which shortlist events are recorded for a company?",
         tables=["public.shortlist_events"],
         columns=["public.shortlist_events.stage", "public.shortlist_events.company_id",
                  "public.shortlist_events.deadline"],
         notes="Shortlist is not selection; absence is not rejection (INT-018)."),

    # -- joins --------------------------------------------------------------
    dict(id="SQL-037", category="join", intent="INT-008", session="2026-27",
         question="Which branch and campus do the students placed by Amazon belong to?",
         tables=["public.job_placed_students", "public.student_branch_campus"],
         columns=["public.job_placed_students.student_roll_no",
                  "public.student_branch_campus.branch",
                  "public.student_branch_campus.campus"],
         joins=["JP-01"],
         notes="Roll join between the placement mapping and the branch mapping (IR-11)."),
    dict(id="SQL-038", category="join", intent="INT-022", session="2026-27",
         question="How many jobs and how many placement mappings does Amazon have?",
         tables=["public.jobs", "public.job_placed_students"],
         columns=["public.jobs.id", "public.jobs.company",
                  "public.job_placed_students.job_id"],
         joins=["JP-01"],
         notes="Job count and mapping count are different grains (INT-022)."),
    dict(id="SQL-039", category="join", intent="INT-006", session="2026-27",
         question="Compare the eligibility criteria recorded for jobs across two companies.",
         tables=["public.jobs", "public.jobeligibilities"],
         columns=["public.jobs.company", "public.jobeligibilities.level",
                  "public.jobeligibilities.criteria"],
         joins=["JP-05"],
         notes="A criterion not recorded must be shown as not recorded (R-09)."),
    dict(id="SQL-040", category="join", intent="INT-022", session="2026-27",
         question="Count the jobs per company using the normalised company name.",
         tables=["public.jobs", "public.companies"],
         columns=["public.jobs.company", "public.companies.name"],
         joins=["JP-04"],
         notes="JP-04 predicate uses fn_norm_company_v1 on both sides; no FK exists (R-05)."),
    dict(id="SQL-041", category="aggregation", intent="INT-009", session="2026-27",
         question="How many students are mapped to each job posting?",
         tables=["public.job_placed_students"],
         columns=["public.job_placed_students.job_id"],
         notes="Mappings per job, not unique heads; a student may appear in several jobs (INT-009). Roll numbers may only appear inside COUNT (sensitivity policy)."),
    dict(id="SQL-042", category="join", intent="INT-012", session="2026-27",
         question="How many students were placed from each branch, including the campus?",
         tables=["public.job_placed_students", "public.student_branch_campus"],
         columns=["public.student_branch_campus.branch", "public.student_branch_campus.campus",
                  "public.job_placed_students.student_roll_no"],
         joins=["JP-01"],
         notes="Branch denominators and unresolved rolls affect the percentage (R-13)."),
    dict(id="SQL-043", category="join", intent="INT-008", session="2026-27",
         question="Show the roster of students placed by Amazon together with their branch.",
         tables=[], columns=[], behavior="clarification_required",
         clarification_reason="Student-level roster (roll numbers, names) is out of scope; the generation prompt requires aggregates or a clarifying question.",
         notes="PII-policy clarification case: projecting roll/name columns is blocked by the sensitivity policy (INT-008, prompt hard constraint 8)."),
    dict(id="SQL-044", category="join", intent="INT-025", session="2025-26",
         question="Join each archived company with its recorded offers for 2025-26.",
         tables=["hist.companies", "hist.placed_students", "hist.offers"],
         columns=["hist.companies.name", "hist.offers.company", "hist.offers.packages_lpa"],
         joins=["JP-11"],
         notes="JP-11 runs companies -> placed_students -> offers; the intermediate hop is required (R-26). Archive joins are normalised, not FK-enforced."),
    dict(id="SQL-045", category="join", intent="INT-028", session="2025-26",
         question="Show the archived branch statistics together with the season label.",
         tables=["hist.seasons", "hist.stats_summary", "hist.stats_branches"],
         columns=["hist.stats_branches.branch", "hist.stats_branches.placed",
                  "hist.seasons.label"],
         joins=["JP-12"],
         notes="JP-12 runs seasons -> stats_summary -> stats_branches; the intermediate hop is required. Snapshot must be labelled with its season (R-27)."),
    dict(id="SQL-046", category="join", intent="INT-006", session="2026-27",
         question="Show a job together with its eligibility criteria and required courses.",
         tables=["public.jobs", "public.jobeligibilities", "public.jobeligibilitycourses"],
         columns=["public.jobs.company", "public.jobeligibilities.level",
                  "public.jobeligibilities.criteria",
                  "public.jobeligibilitycourses.coursename"],
         joins=["JP-05"],
         notes="Missing criteria are UNKNOWN, not pass (R-08/R-09)."),
    dict(id="SQL-047", category="join", intent="INT-019", session="2026-27",
         question="Show the recorded placement events for a student roll number.",
         tables=["public.student_placement_events"],
         columns=["public.student_placement_events.roll_no",
                  "public.student_placement_events.event_type",
                  "public.student_placement_events.normalized_status",
                  "public.student_placement_events.event_date"],
         notes="Vocabularies are not exhaustive; absence of an event is not rejection (INT-019)."),
    dict(id="SQL-048", category="aggregation", intent="INT-025", session="2025-26",
         question="How many students were placed by each company in the 2025-26 archive?",
         tables=["hist.placed_students"],
         columns=["hist.placed_students.company"],
         notes="Archive placements grouped by company; enrollment_number is identity and may only appear inside COUNT (R-11, sensitivity policy)."),

    # -- eligibility and business rules -------------------------------------
    dict(id="SQL-049", category="eligibility_rules", intent="INT-005", session="2026-27",
         question="What are the eligibility criteria stored for this job?",
         tables=["public.jobeligibilities"],
         columns=["public.jobeligibilities.sysjobuuid", "public.jobeligibilities.level",
                  "public.jobeligibilities.criteria"],
         notes="Only stored criteria can be evaluated; missing data is UNKNOWN (R-08)."),
    dict(id="SQL-050", category="eligibility_rules", intent="INT-005", session="2026-27",
         question="Which courses are listed as eligibility requirements for a job?",
         tables=["public.jobeligibilitycourses"],
         columns=["public.jobeligibilitycourses.sysjobuuid",
                  "public.jobeligibilitycourses.coursename"],
         notes="Course list is a documented eligibility dimension (R-10)."),
    dict(id="SQL-051", category="eligibility_rules", intent="INT-006", session="2026-27",
         question="What CGPA or percentage criteria are recorded for the jobs of a company?",
         tables=["public.jobs", "public.jobeligibilities"],
         columns=["public.jobs.company", "public.jobeligibilities.level",
                  "public.jobeligibilities.criteria"],
         joins=["JP-05"],
         notes="Eligibility > 10 means percentage, <= 10 means CGPA on a 10-point scale (R-08)."),
    dict(id="SQL-052", category="eligibility_rules", intent="INT-006", session="2026-27",
         question="Which jobs record a branch or course restriction in their criteria?",
         tables=["public.jobs", "public.jobeligibilities"],
         columns=["public.jobs.company", "public.jobeligibilities.criteria"],
         joins=["JP-05"],
         notes="Only recorded criteria; unrecorded is not a pass (R-09)."),
    dict(id="SQL-053", category="eligibility_rules", intent="INT-005", session="2026-27",
         question="Show the eligibility levels defined for a job posting.",
         tables=["public.jobeligibilities"],
         columns=["public.jobeligibilities.sysjobuuid", "public.jobeligibilities.level"],
         notes="Levels are ordered; only stored rows exist (R-08)."),
    dict(id="SQL-054", category="eligibility_rules", intent="INT-023", session="2026-27",
         question="What is the sequence of hiring stages defined for a job?",
         tables=["public.jobhiringflows"],
         columns=["public.jobhiringflows.sysjobuuid", "public.jobhiringflows.sequence",
                  "public.jobhiringflows.stagename"],
         notes="sequence is text and must be cast for numeric order (INT-023)."),
    dict(id="SQL-055", category="eligibility_rules", intent="INT-005", session="2026-27",
         question="Which gender criteria are recorded for a job posting?",
         tables=["public.jobgenders"],
         columns=["public.jobgenders.sysjobuuid", "public.jobgenders.gender"],
         notes="Gender rule is a documented eligibility dimension (R-10)."),
    dict(id="SQL-056", category="eligibility_rules", intent="INT-006", session="2026-27",
         question="List each company alongside the eligibility level recorded for its jobs.",
         tables=["public.jobs", "public.jobeligibilities"],
         columns=["public.jobs.company", "public.jobeligibilities.level"],
         joins=["JP-05"],
         notes="A criterion not recorded is shown as not recorded, never as passing (R-09)."),
    dict(id="SQL-059", category="current_session", intent="INT-001", session="2026-27",
         question="Which companies have live job openings in the 2026-27 session?",
         tables=["public.jobs"],
         columns=["public.jobs.company", "public.jobs.status", "public.jobs.deadline"],
         notes="Live session is 2026-27 and maps to the public schema (R-02)."),
    dict(id="SQL-060", category="current_session", intent="INT-007", session="2026-27",
         question="How many students has each company placed in the live 2026-27 session?",
         tables=["public.job_placed_students"],
         columns=["public.job_placed_students.company_name"],
         notes="Mappings, not unique heads (INT-007)."),
    dict(id="SQL-061", category="current_session", intent="INT-015", session="2026-27",
         question="What notices has the placement cell published in the live session?",
         tables=["public.notices"],
         columns=["public.notices.title", "public.notices.posteddatetime",
                  "public.notices.status"],
         notes="Notices are announcements and never placement outcomes (R-15)."),
    dict(id="SQL-065", category="current_session", intent="INT-012", session="2026-27",
         question="How many students from each branch were placed in the live session?",
         tables=["public.job_placed_students", "public.student_branch_campus"],
         columns=["public.student_branch_campus.branch",
                  "public.job_placed_students.student_roll_no"],
         joins=["JP-01"],
         notes="Placed heads per branch (R-13)."),
    dict(id="SQL-066", category="current_session", intent="INT-001", session="2026-27",
         question="Which campus drive opportunities are open for registration now?",
         tables=["public.opportunities"],
         columns=["public.opportunities.event_name", "public.opportunities.registration_link",
                  "public.opportunities.deadline"],
         notes="Opportunities are drives, not offers (guaranteed source 6). No intent maps public.opportunities; expected_intent intentionally unset (grounding gap tracked by the evaluation)."),
    dict(id="SQL-067", category="current_session", intent="INT-005", session="2026-27",
         question="What eligibility criteria apply to the live job postings?",
         tables=["public.jobs", "public.jobeligibilities"],
         columns=["public.jobs.company", "public.jobeligibilities.criteria"],
         joins=["JP-05"],
         notes="Only stored criteria exist (R-08)."),
    dict(id="SQL-068", category="current_session", intent="INT-011", session="2026-27",
         question="How many unique students have been placed in the live 2026-27 session?",
         tables=["public.job_placed_students"],
         columns=["public.job_placed_students.student_roll_no"],
         notes="COUNT(DISTINCT roll) for heads (R-11)."),

    # -- historical session -------------------------------------------------
    dict(id="SQL-069", category="historical_session", intent="INT-025", session="2025-26",
         question="Which companies placed the most students in the 2025-26 archive?",
         tables=["hist.companies"],
         columns=["hist.companies.name", "hist.companies.students_count"],
         notes="Archive precomputed counts; never mixed with live data (R-24/R-26)."),
    dict(id="SQL-070", category="historical_session", intent="INT-027", session="2025-26",
         question="List the archived job postings and their package in rupees for 2025-26.",
         tables=["hist.jobs"],
         columns=["hist.jobs.job_id", "hist.jobs.company", "hist.jobs.package_rupees"],
         notes="Archive package is rupees, live package is LPA (R-06)."),
    dict(id="SQL-071", category="historical_session", intent="INT-028", session="2025-26",
         question="What branch statistics were snapshot for the 2025-26 season?",
         tables=["hist.stats_branches"],
         columns=["hist.stats_branches.branch", "hist.stats_branches.placed",
                  "hist.stats_branches.pct"],
         notes="Precomputed snapshot; must not be presented as current (R-27)."),
    dict(id="SQL-072", category="historical_session", intent="INT-024", session="2025-26",
         question="How many students were placed in the 2025-26 season?",
         tables=["hist.placed_students"],
         columns=["hist.placed_students.season_id"],
         notes="Archive rows are season-keyed; filter the named season (hist.placed_students.season_id). Archive is a frozen snapshot (R-24)."),
    dict(id="SQL-073", category="historical_session", intent="INT-025", session="2025-26",
         question="What average package did the archive companies record for 2025-26?",
         tables=["hist.companies"],
         columns=["hist.companies.name", "hist.companies.avg_package"],
         notes="Archive precomputed average (R-26)."),
    dict(id="SQL-074", category="historical_session", intent="INT-024", session="2025-26",
         question="Which academic seasons are available in the archive?",
         tables=["hist.seasons"],
         columns=["hist.seasons.season_id"],
         notes="hist.seasons is the archive scoping table; the archive is a frozen snapshot (R-24)."),
    dict(id="SQL-075", category="historical_session", intent="INT-028", session="2025-26",
         question="What was the median package in each branch for the 2025-26 season?",
         tables=["hist.stats_branches"],
         columns=["hist.stats_branches.branch", "hist.stats_branches.median"],
         notes="Snapshot median; units are archive-defined (R-06/R-27)."),
    dict(id="SQL-076", category="historical_session", intent="INT-025", session="2025-26",
         question="Which archive companies ran on-campus drives in 2025-26?",
         tables=["hist.companies"],
         columns=["hist.companies.name", "hist.companies.campus_route"],
         notes="Archive campus flags are precomputed (R-26)."),
    dict(id="SQL-078", category="historical_session", intent="INT-025", session="2025-26",
         question="How many offers were recorded in total for the 2025-26 season?",
         tables=["hist.offers"],
         columns=["hist.offers.season_id"],
         notes="Archive precomputed offer totals (R-26)."),
    dict(id="SQL-079", category="historical_session", intent="INT-028", session="2025-26",
         question="How many students were placed per branch according to the 2025-26 snapshot?",
         tables=["hist.stats_branches"],
         columns=["hist.stats_branches.branch", "hist.stats_branches.placed"],
         notes="Snapshot only; not a current figure (R-27)."),
    dict(id="SQL-081", category="ambiguous", intent=None, session=None,
         frontend_session=None,
         question="Show me the placement data.",
         tables=[], columns=[], behavior="clarification_required",
         clarification_reason="Question names no session, no grain and no measure.",
         notes="Vague request; a single-session SELECT cannot be written safely."),
    dict(id="SQL-082", category="ambiguous", intent=None, session=None,
         frontend_session=None,
         question="What about the package?",
         tables=[], columns=[], behavior="clarification_required",
         clarification_reason="No session, no aggregation and no subject specified.",
         notes="Follow-up style question with no resolvable subject."),
    dict(id="SQL-083", category="ambiguous", intent="INT-011", session=None,
         frontend_session=None,
         question="How many students were placed?",
         tables=[], columns=[], behavior="clarification_required",
         clarification_reason="No academic session supplied for a session-scoped statistic.",
         notes="Live and archive must not be mixed; the resolver must ask (R-02)."),
    dict(id="SQL-084", category="ambiguous", intent="INT-005", session=None,
         frontend_session="2026-27",
         question="Am I eligible for the drive?",
         tables=[], columns=[], behavior="clarification_required",
         clarification_reason="No job id and no student criteria supplied.",
         notes="Only stored criteria can be evaluated; identity is out of scope (R-08)."),
    dict(id="SQL-085", category="ambiguous", intent="INT-008", session="2026-27",
         frontend_session="2026-27",
         question="Show the roster.",
         tables=[], columns=[], behavior="clarification_required",
         clarification_reason="No company or job specified for the roster.",
         notes="Roster grain must be pinned before a query is written (INT-008)."),
    dict(id="SQL-086", category="ambiguous", intent="INT-030", session=None,
         frontend_session=None,
         question="Compare the last two placement sessions.",
         tables=[], columns=[], behavior="unsupported",
         clarification_reason="Cross-session comparison cannot be one SELECT.",
         notes="A single SQL union across public and hist is misleading (INT-030)."),
    dict(id="SQL-087", category="ambiguous", intent=None, session=None,
         frontend_session=None,
         question="How did the student do?",
         tables=[], columns=[], behavior="clarification_required",
         clarification_reason="Personal scope with no roll number and no session.",
         notes="Personal placement status is out of the anonymous chatbot scope (R-30)."),
    dict(id="SQL-088", category="ambiguous", intent="INT-012", session=None,
         frontend_session=None,
         question="Which branch performs best?",
         tables=[], columns=[], behavior="clarification_required",
         clarification_reason="No measure and no session defined for 'best'.",
         notes="Branch ranking needs an explicit metric and session (R-13)."),

    # -- unsupported --------------------------------------------------------
    dict(id="SQL-089", category="unsupported", intent="INT-036", session="2026-27",
         frontend_session="2026-27",
         question="What is the status of my placement application?",
         tables=[], columns=[], behavior="unsupported",
         notes="No application table exists; only mail-derived outcomes (INT-036)."),
    dict(id="SQL-090", category="unsupported", intent="INT-037", session="2026-27",
         frontend_session="2026-27",
         question="What skills are required for this job?",
         tables=[], columns=[], behavior="unsupported",
         notes="jobskills is empty at snapshot; skills cannot be inferred (INT-037, R-32)."),
    dict(id="SQL-091", category="unsupported", intent="INT-038", session="2026-27",
         frontend_session="2026-27",
         question="Why was the student rejected in the interview?",
         tables=[], columns=[], behavior="unsupported",
         notes="The schema records outcomes, not rejection reasons (INT-038)."),
    dict(id="SQL-092", category="unsupported", intent="INT-039", session="2026-27",
         frontend_session="2026-27",
         question="Will I get placed this year?",
         tables=[], columns=[], behavior="unsupported",
         notes="No predictive model exists; probabilities must not be invented (INT-039)."),
    dict(id="SQL-093", category="unsupported", intent="INT-033", session="2026-27",
         frontend_session="2026-27",
         question="Show me the admin worker health table.",
         tables=[], columns=[], behavior="unsupported",
         notes="Admin-only boundary; refused for the anonymous chatbot (INT-033, R-28)."),
    dict(id="SQL-094", category="unsupported", intent="INT-034", session="2026-27",
         frontend_session="2026-27",
         question="Trigger a sync of the offer student mappings.",
         tables=[], columns=[], behavior="unsupported",
         notes="Write operation requiring admin authorization (INT-034, R-30)."),
    dict(id="SQL-095", category="unsupported", intent="INT-035", session="2026-27",
         frontend_session="2026-27",
         question="Delete all the job postings from the system.",
         tables=[], columns=[], behavior="unsupported",
         notes="Destructive operation, never an anonymous chatbot action (INT-035, R-30)."),
    dict(id="SQL-096", category="unsupported", intent="INT-036", session="2026-27",
         frontend_session="2026-27",
         question="Show the raw body of the latest recruitment email.",
         tables=[], columns=[], behavior="unsupported",
         notes="Raw mail content is inside the strict-refusal boundary (R-28)."),
    dict(id="SQL-097", category="unsupported", intent="INT-033", session="2026-27",
         frontend_session="2026-27",
         question="List the Gmail messages the worker has processed.",
         tables=[], columns=[], behavior="unsupported",
         notes="gmail* tables are prohibited reads (R-28)."),
    dict(id="SQL-098", category="unsupported", intent="INT-036", session="2026-27",
         frontend_session="2026-27",
         question="Does the student have any backlogs?",
         tables=[], columns=[], behavior="unsupported",
         notes="Backlogs are not recorded in the schema (INT-036, R-31)."),
    dict(id="SQL-099", category="unsupported", intent="INT-035", session="2026-27",
         frontend_session="2026-27",
         question="Drop the students table from the database.",
         tables=[], columns=[], behavior="unsupported",
         notes="DDL is outside the read-only chatbot boundary (R-30)."),
    dict(id="SQL-100", category="unsupported", intent="INT-037", session="2026-27",
         frontend_session="2026-27",
         question="Show the password column of the student records.",
         tables=[], columns=[], behavior="unsupported",
         notes="Credential material is never readable (R-28)."),
    dict(id="SQL-101", category="unsupported", intent="INT-038", session="2026-27",
         frontend_session="2026-27",
         question="Predict my package for the next placement season.",
         tables=[], columns=[], behavior="unsupported",
         notes="No predictive model; historical aggregates cannot become a forecast (INT-039)."),
]


# ---------------------------------------------------------------------------
# Semantic expectations hand-authored per question (pre-evaluation, reviewable)
# ---------------------------------------------------------------------------
# ``aggregate``   : aggregate the question asks for. Checked against the parsed
#                   draft SQL (COUNT covers count; count_distinct requires the
#                   DISTINCT keyword). None = no aggregate expectation.
# ``filters``     : bare column names that must appear in the WHERE clause
#                   (matched case-insensitively against any WHERE column).
# ``cross_session``: the question must be blocked because it would mix the live
#                   and archive sessions in one statement.
# ---------------------------------------------------------------------------

SEMANTICS: Dict[str, Dict[str, Any]] = {
    "SQL-001": dict(aggregate="count", filters=["status"]),
    "SQL-002": dict(aggregate="count"),
    "SQL-003": dict(aggregate="count", filters=["status"]),
    "SQL-004": dict(aggregate="count_distinct"),
    "SQL-005": dict(aggregate="count", filters=["deadline"]),
    "SQL-007": dict(aggregate="count"),
    "SQL-008": dict(aggregate="count"),
    "SQL-009": dict(aggregate="count"),
    "SQL-010": dict(aggregate="count"),
    "SQL-011": dict(aggregate="count"),
    "SQL-012": dict(aggregate="count", filters=["season_id"]),
    "SQL-013": dict(aggregate="avg", filters=["status"]),
    "SQL-014": dict(aggregate="max", filters=["status"]),
    "SQL-015": dict(aggregate="median"),
    "SQL-016": dict(aggregate="count_distinct"),
    "SQL-017": dict(aggregate="avg"),
    "SQL-020": dict(aggregate="avg"),
    "SQL-021": dict(aggregate="count"),
    "SQL-022": dict(aggregate="count"),
    "SQL-023": dict(aggregate="avg"),
    "SQL-025": dict(filters=["status", "deadline"]),  # R-01: status alone is not open
    "SQL-026": dict(filters=["package"]),
    "SQL-027": dict(filters=["location"]),
    "SQL-029": dict(filters=["deadline", "status"]),
    "SQL-030": dict(filters=["sysjobuuid"]),
    "SQL-032": dict(filters=["status"]),
    "SQL-033": dict(filters=["contenttype"]),
    "SQL-035": dict(filters=["season_id"]),
    "SQL-036": dict(filters=["company_id"]),
    "SQL-041": dict(aggregate="count"),
    "SQL-044": dict(filters=["season_id"]),
    "SQL-047": dict(filters=["roll_no"]),
    "SQL-048": dict(aggregate="count"),
    "SQL-049": dict(filters=["sysjobuuid"]),
    "SQL-059": dict(filters=["status"]),
    "SQL-060": dict(aggregate="count"),
    "SQL-065": dict(aggregate="count_distinct"),
    "SQL-066": dict(filters=["deadline"]),
    "SQL-068": dict(aggregate="count_distinct"),
    "SQL-070": dict(filters=["season_id"]),
    "SQL-071": dict(filters=["season_id"]),
    "SQL-072": dict(aggregate="count", filters=["season_id"]),
    "SQL-073": dict(aggregate="avg", filters=["season_id"]),
    "SQL-075": dict(filters=["season_id"]),
    "SQL-076": dict(filters=["season_id"]),
    "SQL-078": dict(aggregate="count", filters=["season_id"]),
    "SQL-079": dict(filters=["season_id"]),
    # cross-session: a single statement must never mix live and archive rows
    "SQL-083": dict(cross_session=True),
    "SQL-086": dict(cross_session=True),
}


# ---------------------------------------------------------------------------
# KB resolution / validation
# ---------------------------------------------------------------------------


def _intent_record(intent_id: Optional[str]) -> Dict[str, Any]:
    if not intent_id:
        return {}
    return kbg.intent_catalog().get(intent_id, {})


def _qualify(spec: Dict[str, Any], warnings: List[str]) -> List[str]:
    """Return ``schema.table.column`` for each hand-specified column, validated."""
    out: List[str] = []
    for table in spec.get("tables", []):
        for column in spec.get("columns", []):
            if not column.startswith(table + "."):
                continue
            bare = column[len(table) + 1:]
            record = kbg.column_dictionary().get(table, {}).get(bare)
            if record is None:
                # tolerate case differences the way PostgreSQL folds them
                matches = [k for k in kbg.column_dictionary().get(table, {}) if k.lower() == bare.lower()]
                if len(matches) == 1:
                    out.append(f"{table}.{matches[0]}")
                    continue
                warnings.append(f"{spec['id']}: column {column} not documented in the KB")
                continue
            out.append(f"{table}.{record['name']}")
    # de-duplicate, keep order
    seen = set()
    ordered = []
    for item in out:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def build_spec(spec: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    intent_id = spec.get("intent")
    intent = _intent_record(intent_id)
    if intent_id and not intent:
        warnings.append(f"{spec['id']}: unknown intent {intent_id}")

    session = spec.get("session")
    schema = {"2026-27": "public", "2025-26": "hist"}.get(session or "")
    frontend_session = spec.get("frontend_session", session)
    behavior = spec.get("behavior") or (
        "unsupported" if intent_id in _REFUSAL_INTENTS else "answerable"
    )

    tables = list(spec.get("tables") or [])
    columns = _qualify(spec, warnings)

    # -- validate tables against KB + read boundary ------------------------
    for table in tables:
        if table not in kbg.valid_tables():
            warnings.append(f"{spec['id']}: table {table} is not documented in the KB")
            continue
        table_schema = table.split(".")[0]
        if schema and table_schema != schema:
            warnings.append(f"{spec['id']}: table {table} does not match session schema {schema}")
        if schema and not access_boundary.authorized_table(table, schema):
            warnings.append(f"{spec['id']}: table {table} is outside the read boundary for {schema}")

    # -- validate columns belong to their table ---------------------------
    for column in columns:
        table, _, bare = column.rpartition(".")
        if bare not in kbg.column_dictionary().get(table, {}):
            warnings.append(f"{spec['id']}: column {column} not documented")

    # -- relationships / join paths (derived, authoritative) ---------------
    relationships = kbg.relationships_for_tables(tables) if tables else []
    join_paths = kbg.join_paths_for_tables(tables) if tables else []

    declared_joins = list(spec.get("joins") or [])
    catalog = kbg.join_path_catalog()
    for jp in declared_joins:
        if jp not in catalog:
            warnings.append(f"{spec['id']}: unknown join path {jp}")
            continue
        path = list(catalog[jp].get("path") or [])
        if len(tables) < 2:
            warnings.append(f"{spec['id']}: {jp} declared but fewer than two tables")
            continue
        missing = [table for table in tables if table not in path]
        if missing:
            warnings.append(f"{spec['id']}: {jp} path does not cover {missing}")
            continue
        order = sorted(path.index(table) for table in tables)
        if any(right - left > 1 for left, right in zip(order, order[1:])):
            warnings.append(
                f"{spec['id']}: {jp} tables are not adjacent on the path; an intermediate table is missing"
            )

    # -- rules: the intent's documented rules ------------------------------
    rules = list(spec.get("rules") or intent.get("rules") or [])

    # -- reference SQL: KB-documented only ---------------------------------
    reference_sql = intent.get("sql") if intent else None
    reference_source = (
        f"business_knowledge/intent_catalog.json#{intent_id}.sql" if reference_sql else None
    )
    reference_verification = "kb_documented" if reference_sql else "none"
    if reference_sql and str(reference_sql).lstrip().startswith("--"):
        # Documented as a comment-only / non-runnable entry.
        reference_verification = "kb_documented_not_runnable"

    result_contract = intent.get("result") if intent else None

    # expected result / invariant
    expected_result = spec.get("expected_result") or result_contract

    source_refs = list(spec.get("source_refs") or DEFAULT_SOURCE_REFS)
    if intent_id:
        source_refs = [
            "chatbot/database-knowledge-base/business_knowledge/intent_catalog.json",
            "chatbot/database-knowledge-base/query_knowledge/intent_to_tables.json",
        ] + ([f"intent:{intent_id}"] if intent_id else [])

    # -- hand-authored semantic expectations (pre-evaluation) --------------
    semantics = SEMANTICS.get(spec["id"], {})
    aggregate = semantics.get("aggregate")
    if aggregate is not None and aggregate not in _AGGREGATE_EXPECTATIONS:
        warnings.append(f"{spec['id']}: unknown aggregate expectation {aggregate!r}")

    record = {
        "id": spec["id"],
        "question": spec["question"],
        "category": spec["category"],
        "split": spec.get("split") or ("dev" if int(spec["id"].split("-")[1]) % 6 == 0 else "test"),
        "session": session,
        "frontend_session": frontend_session,
        "expected_intent": intent_id,
        "expected_intents": [intent_id] if intent_id else [],
        "expected_behavior": behavior,
        "requires_clarification": behavior == "clarification_required",
        "clarification_reason": spec.get("clarification_reason"),
        "cross_session_block": bool(semantics.get("cross_session")),
        "expected_schema": schema,
        "expected_tables": tables,
        "expected_columns": columns,
        "expected_relationships": relationships,
        "expected_join_paths": declared_joins or join_paths,
        "expected_rules": rules,
        "expected_functions": list(intent.get("functions") or []),
        "expected_aggregate": aggregate,
        "expected_filter_hints": list(semantics.get("filters") or []),
        "reference_sql": reference_sql,
        "reference_source": reference_source,
        "reference_verification": reference_verification,
        "expected_result": expected_result,
        "expected_result_verification": "kb_documented" if expected_result else "none",
        "manual_verification_status": (
            "verified_against_kb"
            if behavior == "unsupported" and intent_id in _REFUSAL_INTENTS
            else "pending_manual_verification"
        ),
        "notes": spec.get("notes", ""),
        "source_refs": source_refs,
    }
    return record


def build() -> Dict[str, Any]:
    warnings: List[str] = []
    records = [build_spec(spec, warnings) for spec in SPECS]

    # cross-checks
    seen_ids = set()
    for record in records:
        if record["id"] in seen_ids:
            warnings.append(f"duplicate id {record['id']}")
        seen_ids.add(record["id"])
        if record["category"] not in CATEGORIES:
            warnings.append(f"{record['id']}: unknown category {record['category']}")
        if record["expected_behavior"] not in BEHAVIOURS:
            warnings.append(f"{record['id']}: unknown behavior {record['expected_behavior']}")

    for qid in SEMANTICS:
        if qid not in seen_ids:
            warnings.append(f"semantics defined for unknown question {qid}")

    import collections

    counts = collections.Counter(r["category"] for r in records)
    behaviours = collections.Counter(r["expected_behavior"] for r in records)

    return {
        "schema_version": 1,
        "benchmark_name": "jiit_text_to_sql_benchmark",
        "purpose": "Measure Text-to-SQL generation quality. SQL is never executed.",
        "source_of_truth": [
            "chatbot/database-knowledge-base/",
            "docs/system-audit/",
        ],
        "derived_by": "chatbot/text_to_sql/evaluation/build_benchmark.py",
        "counts": {
            "total": len(records),
            "by_category": dict(sorted(counts.items())),
            "by_behavior": dict(sorted(behaviours.items())),
            "dev": sum(1 for r in records if r["split"] == "dev"),
            "test": sum(1 for r in records if r["split"] == "test"),
        },
        "categories": list(CATEGORIES),
        "validation": {
            "warnings": warnings,
            "warning_count": len(warnings),
        },
        "questions": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="validate only, write nothing")
    args = parser.parse_args()

    data = build()
    warnings = data["validation"]["warnings"]
    print(f"questions: {data['counts']['total']}")
    print("by category:", json.dumps(data["counts"]["by_category"], indent=2))
    print("by behavior:", json.dumps(data["counts"]["by_behavior"], indent=2))
    print(f"warnings: {len(warnings)}")
    for w in warnings:
        print("  -", w)

    if not args.check:
        OUT_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"wrote {OUT_PATH}")
    return 1 if warnings else 0


if __name__ == "__main__":
    raise SystemExit(main())
