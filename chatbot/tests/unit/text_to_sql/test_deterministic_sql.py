"""Regression tests for documented deterministic SQL patterns.

These pin the query shapes that previously fell through to the LLM and were
rejected by validation: shortlists, student event trails, job documents,
hiring-funnel round counts and the archive "hired without posting" gap.
No database or network access is required.
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "chatbot" / "src"))

from jiit_chatbot.text_to_sql.deterministic_sql import (  # noqa: E402
    build_deterministic_sql,
)
from jiit_chatbot.text_to_sql.models import (  # noqa: E402
    GroundedTable,
    SchemaContext,
)


def _context(schema: str, tables: list[str]) -> SchemaContext:
    return SchemaContext(
        session="2026-27" if schema == "public" else "2025-26",
        schema=schema,
        tables=[GroundedTable(name=table) for table in tables],
        is_complete=True,
    )


class TestDeterministicDocumentedPatterns(unittest.TestCase):
    def test_shortlist_by_company(self):
        ctx = _context(
            "public",
            [
                "public.shortlist_events",
                "public.shortlist_students",
                "public.companies",
                "public.emails",
            ],
        )
        sql = build_deterministic_sql("Who was shortlisted by Amazon?", ctx, "INT-018")
        self.assertIsNotNone(sql)
        self.assertIn("public.shortlist_students", sql)
        self.assertIn("public.shortlist_events", sql)
        self.assertIn("c.name ilike '%amazon%'", sql.lower())

    def test_student_event_trail(self):
        ctx = _context(
            "public",
            [
                "public.student_placement_events",
                "public.companies",
                "public.emails",
            ],
        )
        sql = build_deterministic_sql(
            "Show this student's events for 99999999.", ctx, "INT-019"
        )
        self.assertIsNotNone(sql)
        self.assertIn("e.roll_no AS student_roll", sql)
        self.assertIn("e.roll_no = '99999999'", sql)
        self.assertIn("ORDER BY e.event_date DESC", sql)

    def test_job_document_by_company(self):
        ctx = _context("public", ["public.jobdocuments", "public.jobs"])
        sql = build_deterministic_sql(
            "Give me the job brochure for Amazon.", ctx, "INT-020"
        )
        self.assertIsNotNone(sql)
        self.assertIn("public.jobdocuments", sql)
        self.assertIn("d.sysjobuuid = j.id", sql)
        self.assertIn("j.company ilike '%amazon%'", sql.lower())

    def test_hiring_funnel_round_counts(self):
        ctx = _context(
            "public", ["public.funnel_counts", "public.companies"]
        )
        sql = build_deterministic_sql("How many students per round?", ctx, "INT-017")
        self.assertIsNotNone(sql)
        self.assertIn("public.funnel_counts", sql)
        self.assertIn("max(f.count) AS students", sql)
        self.assertIn("GROUP BY c.name, f.round_name, f.round_order", sql)

    def test_archive_hired_without_posting(self):
        ctx = _context(
            "hist",
            ["hist.companies", "hist.placed_students", "hist.jobs", "hist.offers"],
        )
        sql = build_deterministic_sql(
            "Which companies hired without a posting in 2025-26?",
            ctx,
            "INT-029",
        )
        self.assertIsNotNone(sql)
        self.assertIn("FROM hist.companies c LEFT JOIN hist.jobs j", sql)
        self.assertIn("j.company = c.name AND j.season_id = c.season_id", sql)
        self.assertIn("j.company IS NULL", sql)
        self.assertIn("c.season_id = '202526'", sql)

    def test_live_branch_stats_percentages(self):
        ctx = _context("public", ["public.job_placed_students"])
        sql = build_deterministic_sql(
            "What are the branch-wise placement percentages this season?",
            ctx,
            "INT-012",
        )
        self.assertIsNotNone(sql)
        self.assertIn("FROM public.job_placed_students", sql)
        self.assertIn("AS placement_percentage", sql)
        self.assertIn("'23103000'", sql)  # CSE roll range
        self.assertIn("709", sql)  # documented CSE head-count denominator
        self.assertNotIn("fn_api_select_branch_stats", sql)

    def test_live_branch_stats_branch_filter(self):
        ctx = _context("public", ["public.job_placed_students"])
        sql = build_deterministic_sql(
            "What is the CSE placement percentage this season?", ctx, "INT-012"
        )
        self.assertIsNotNone(sql)
        self.assertIn("AND branch = 'CSE'", sql)

    def test_live_branch_stats_requires_grounded_table(self):
        ctx = _context("public", ["public.jobs"])
        sql = build_deterministic_sql(
            "What are the branch-wise placement percentages this season?",
            ctx,
            "INT-012",
        )
        self.assertIsNone(sql, "job_placed_students must be grounded first")

    def test_hired_without_posting_requires_grounded_postings_table(self):
        ctx = _context(
            "hist", ["hist.companies", "hist.placed_students", "hist.offers"]
        )
        sql = build_deterministic_sql(
            "Which companies hired without a posting in 2025-26?",
            ctx,
            "INT-029",
        )
        self.assertIsNone(sql, "hist.jobs must be grounded before joining it")

    def test_live_branch_stats_supports_all_documented_branches(self):
        ctx = _context("public", ["public.job_placed_students"])
        cases = {
            "What is the placement percentage for BT?": "BT",
            "What is the placement percentage for EC-ACT?": "EC-ACT",
            "What is the placement percentage for EE-VLSI?": "EE-VLSI",
            "What is the placement percentage for Intg. MTech?": "Intg. MTech",
            "What is the placement percentage for IT?": "IT",
            "What is the placement percentage for ECE?": "ECE",
            "What is the placement percentage for CSE?": "CSE",
        }
        for question, branch in cases.items():
            with self.subTest(question=question):
                sql = build_deterministic_sql(question, ctx, "INT-012")
                self.assertIsNotNone(sql)
                self.assertIn(f"AND branch = '{branch}'", sql)

    def test_live_branch_stats_does_not_mistake_it_pronoun(self):
        ctx = _context("public", ["public.job_placed_students"])
        sql = build_deterministic_sql("What is it this season?", ctx, "INT-012")
        self.assertIsNotNone(sql)
        self.assertNotIn("AND branch =", sql)

    def test_live_branch_package_aggregate_uses_offers(self):
        ctx = _context(
            "public", ["public.job_placed_students", "public.offers"]
        )
        sql = build_deterministic_sql(
            "What is the highest package for CSE?", ctx, "INT-012"
        )
        self.assertIsNotNone(sql)
        self.assertIn("highest_package_lpa", sql)
        self.assertIn("average_package_lpa", sql)
        self.assertIn("JOIN public.offers", sql)
        self.assertIn("max(o.ctc_total)", sql)
        self.assertIn("AND branch = 'CSE'", sql)
        self.assertNotIn("placement_percentage", sql)

    def test_live_branch_package_supports_average_and_median(self):
        ctx = _context(
            "public", ["public.job_placed_students", "public.offers"]
        )
        for question in (
            "What is the average package for ECE?",
            "What is the median package for IT?",
        ):
            with self.subTest(question=question):
                sql = build_deterministic_sql(question, ctx, "INT-012")
                self.assertIsNotNone(sql)
                self.assertIn("package_lpa", sql)

    def test_live_branch_stats_keeps_percentage_without_package_cue(self):
        ctx = _context(
            "public", ["public.job_placed_students", "public.offers"]
        )
        sql = build_deterministic_sql(
            "What is the CSE placement percentage this season?", ctx, "INT-012"
        )
        self.assertIsNotNone(sql)
        self.assertIn("placement_percentage", sql)
        self.assertNotIn("highest_package_lpa", sql)

    def test_live_branch_package_requires_offers_grounding(self):
        ctx = _context("public", ["public.job_placed_students"])
        self.assertIsNone(
            build_deterministic_sql(
                "What is the highest package for CSE?", ctx, "INT-012"
            )
        )

    def test_company_scoped_package_aggregates_filter_company(self):
        ctx = _context("public", ["public.jobs"])
        for question, marker in [
            ("What is the highest package at Infosys?", "highest_package_lpa"),
            ("What is the average package at Infosys?", "average_package_lpa"),
            ("What is the median package at Infosys?", "median_package_lpa"),
        ]:
            with self.subTest(question=question):
                sql = build_deterministic_sql(question, ctx, "INT-003")
                self.assertIsNotNone(sql)
                self.assertIn("company ILIKE '%infosys%'", sql)
                self.assertIn(marker, sql)

    def test_company_filter_strips_trailing_period(self):
        ctx = _context("public", ["public.jobs"])
        sql = build_deterministic_sql(
            "Show jobs at Servosys Solutions.", ctx, "INT-001"
        )
        self.assertIsNotNone(sql)
        self.assertIn("company ilike '%servosys solutions%'", sql.lower())
        self.assertNotIn("solutions.%'", sql.lower())

    def test_company_placement_count_is_a_count_not_a_roster(self):
        ctx = _context("public", ["public.job_placed_students"])
        for question in (
            "How many students were placed at Infosys?",
            "How many students placed at Infosys?",
            "How many students did Infosys select?",
        ):
            with self.subTest(question=question):
                sql = build_deterministic_sql(question, ctx, "INT-007")
                self.assertIsNotNone(sql)
                self.assertIn("count(*)", sql.lower())
                self.assertIn("company_name ilike '%infosys%'", sql.lower())
                self.assertNotIn("student_name, student_roll_no", sql.lower())

    def test_company_roster_without_count_stays_a_roster(self):
        ctx = _context("public", ["public.job_placed_students"])
        for question in (
            "Show the roster of students placed at Amazon.",
            "Which students were placed at Amazon?",
        ):
            with self.subTest(question=question):
                sql = build_deterministic_sql(question, ctx, "INT-008")
                self.assertIsNotNone(sql)
                self.assertIn("student_name, student_roll_no", sql.lower())
                self.assertNotIn("count(*)", sql.lower())


if __name__ == "__main__":
    unittest.main()
