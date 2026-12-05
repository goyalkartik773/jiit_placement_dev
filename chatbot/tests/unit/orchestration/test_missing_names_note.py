"""Regression tests for the deterministic "missing name" note.

The note exists to say that one side of a comparison has no rows.  It must not
contradict a non-null aggregate (for example "highest package at Infosys")
just because the aggregate text does not echo the company name.
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "chatbot" / "src"))

from jiit_chatbot.orchestration.chat_orchestrator import (  # noqa: E402
    _missing_names_note,
)


class _Processed:
    def __init__(self, rows, columns, row_count=None):
        self.rows = rows
        self.columns = columns
        self.row_count = len(rows) if row_count is None else row_count
        self.truncated = False


class TestMissingNamesNote(unittest.TestCase):
    def test_non_null_aggregate_does_not_claim_no_records(self):
        processed = _Processed(
            [{"highest_package_lpa": 7.0}], ["highest_package_lpa"]
        )
        note = _missing_names_note(
            "What is the highest package at Infosys?",
            "For 2026-27: highest package lpa: 7.0.",
            processed,
        )
        self.assertEqual(note, "")

    def test_null_aggregate_reports_missing_company(self):
        processed = _Processed(
            [{"highest_package_lpa": None}], ["highest_package_lpa"]
        )
        note = _missing_names_note(
            "What is the highest package at Infosys?",
            "For 2026-27: highest package lpa: None.",
            processed,
        )
        self.assertIn("Infosys", note)

    def test_result_without_entity_column_does_not_guess(self):
        processed = _Processed(
            [{"title": "A notice"}], ["title"]
        )
        note = _missing_names_note(
            "Show notices from Amazon.",
            "The database returned 1 matching record for 2026-27. title=A notice",
            processed,
        )
        self.assertEqual(note, "")

    def test_comparison_reports_absent_side(self):
        processed = _Processed(
            [{"company": "Amazon", "criteria": "6.5"}],
            ["company", "criteria"],
        )
        note = _missing_names_note(
            "Compare the eligibility criteria for Amazon and Google.",
            "For 2026-27: company: Amazon; criteria: 6.5.",
            processed,
        )
        self.assertIn("Google", note)
        self.assertNotIn("Amazon", note)


if __name__ == "__main__":
    unittest.main()
