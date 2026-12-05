"""Tests for the extended canonical evaluator metrics.

Covers: candidate coverage attachment, function Recall@K with explicit
denominator (dedicated name->chunk gold), answerable false-refusal /
unsupported false-acceptance counts, per-category and per-type recall,
latency percentiles, and backward-compatible headline keys.

Read-only: never touches the benchmark file or its gold.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "chatbot" / "src"))
sys.path.insert(0, str(REPO_ROOT / "chatbot" / "evaluation" / "query_understanding"))

import repro_eval as rv  # noqa: E402


def _row(qid, *, answerable=True, category="simple", required=None,
         retrieved=None, rejected=False, latency=10.0, **extra):
    row = {
        "id": qid, "category": category, "answerable": answerable,
        "required": required or [], "retrieved": retrieved or [],
        "rejected": rejected, "latency_ms": latency,
    }
    # aggregate() expects the full K grid produced by eval_rows().
    for k in (5, 10, 15, 20):
        row.setdefault(f"recall@{k}", extra.pop(f"recall@{k}", None))
        row.setdefault(f"precision@{k}", extra.pop(f"precision@{k}", 0.0))
        row.setdefault(f"hit@{k}", extra.pop(f"hit@{k}", 0.0))
    row.setdefault("mrr@5", extra.pop("mrr@5", 0.0))
    row.update(extra)
    return row


class TestFunctionGoldMapping(unittest.TestCase):
    def test_function_gold_maps_names_to_chunk_ids(self):
        all_ids = {f"CHUNK-FUN-{i:03d}" for i in range(1, 73)}
        mapping = rv.function_name_to_chunk()
        self.assertTrue(mapping, "function catalog must map names")
        item = {"expected_functions": ["fn_api_admin_overview_v1"]}
        gold = rv.function_gold(item, all_ids)
        self.assertEqual(len(gold), 1)
        self.assertTrue(gold[0].startswith("CHUNK-FUN-"))

    def test_function_gold_dedupes_and_skips_unknown(self):
        all_ids = {"CHUNK-FUN-001"}
        mapping = rv.function_name_to_chunk()
        name = next(iter(mapping))
        item = {"expected_functions": [name, name, "fn_does_not_exist"]}
        gold = rv.function_gold(item, all_ids)
        self.assertEqual(gold, [mapping[name]])

    def test_headline_build_gold_unchanged_by_function_metric(self):
        # Headline gold builder behavior must stay frozen (functions never
        # matched literally); the function metric is separate.
        all_ids = {"CHUNK-FUN-001", "CHUNK-TBL-public-jobs"}
        item = {"expected_tables": ["public.jobs"],
                "expected_functions": ["fn_api_admin_overview_v1"]}
        gold = rv.build_gold(item, all_ids)
        self.assertEqual(gold, ["CHUNK-TBL-public-jobs"])


class TestEvalRowsFunctionRecall(unittest.TestCase):
    def test_function_recall_denominator_only_rows_with_function_gold(self):
        mapping = rv.function_name_to_chunk()
        name = next(iter(mapping))
        all_ids = {"CHUNK-FUN-001", "CHUNK-TBL-public-jobs"}
        items = [
            {"id": "A", "category": "simple", "answerable": True,
             "expected_tables": ["public.jobs"], "expected_functions": [name]},
            {"id": "B", "category": "simple", "answerable": True,
             "expected_tables": ["public.jobs"], "expected_functions": []},
        ]

        def retrieve_fn(item):
            return ["CHUNK-FUN-001", "CHUNK-TBL-public-jobs"], False, 5.0

        rows = rv.eval_rows(items, all_ids, retrieve_fn)
        self.assertIn("function_recall@5", rows[0])
        self.assertNotIn("function_recall@5", rows[1])
        self.assertEqual(rows[0]["function_recall@5"], 1.0)

        m = rv.aggregate(rows)
        self.assertEqual(m["function_n@5"], 1)
        self.assertEqual(m["function_recall@5"], 1.0)
        # headline denominators ignore function gold entirely
        self.assertEqual(m["n_answerable"], 2)

    def test_function_recall_partial(self):
        all_ids = {"CHUNK-FUN-001", "CHUNK-FUN-002"}
        mapping = rv.function_name_to_chunk()
        names = [n for n, c in mapping.items() if c in {"CHUNK-FUN-001", "CHUNK-FUN-002"}]
        self.assertGreaterEqual(len(names), 2, "need two mapped functions for partial test")
        items = [{"id": "A", "category": "simple", "answerable": True,
                  "expected_functions": names[:2]}]

        def retrieve_fn(item):
            return ["CHUNK-FUN-001"], False, 1.0

        rows = rv.eval_rows(items, all_ids, retrieve_fn)
        self.assertAlmostEqual(rows[0]["function_recall@5"], 0.5)
        self.assertAlmostEqual(rows[0]["function_recall@20"], 0.5)


class TestCandidateCoverage(unittest.TestCase):
    def test_attach_and_aggregate(self):
        rows = [
            _row("A", answerable=True, required=["X", "Y"]),
            _row("B", answerable=True, required=["Z"]),
            _row("U", answerable=False, required=[]),
        ]
        deep = {"A": ["X", "Q", "Y"], "B": ["Q", "Q2"]}  # A: 2/2 at 3, B: 0
        rv.attach_candidate_coverage(rows, deep, ks=(3,))
        self.assertEqual(rows[0]["gold_in_top3"], 2)
        self.assertEqual(rows[1]["gold_in_top3"], 0)
        self.assertEqual(rows[1]["zero_gold_at_3"], 1)
        self.assertIsNone(rows[2]["gold_in_top3"])

        m = rv.aggregate(rows, coverage_ks=(3,))
        cov = m["candidate_coverage"]
        self.assertEqual(cov["chunks_total"], 3)
        self.assertEqual(cov["chunks_found_at_3"], 2)
        self.assertEqual(cov["questions_zero_gold_at_3"], 1)
        self.assertAlmostEqual(cov["coverage_at_3"], 2 / 3, places=4)

    def test_zero_gold_flag_only_when_nothing_found(self):
        rows = [_row("A", answerable=True, required=["X", "Y"])]
        rv.attach_candidate_coverage(rows, {"A": ["Y"]}, ks=(20,))
        self.assertEqual(rows[0]["gold_in_top20"], 1)
        self.assertEqual(rows[0]["zero_gold_at_20"], 0)


class TestSafetyCounts(unittest.TestCase):
    def test_false_refusal_and_false_acceptance(self):
        rows = [
            _row("A1", answerable=True, required=["X"], rejected=True),   # false refusal
            _row("A2", answerable=True, required=["Y"], rejected=False),  # ok
            _row("U1", answerable=False, required=[], rejected=False),    # false acceptance
            _row("U2", answerable=False, required=[], rejected=True),     # correct rejection
        ]
        m = rv.aggregate(rows)
        self.assertEqual(m["answerable_false_refusals"], 1)
        self.assertEqual(m["unsupported_false_acceptances"], 1)
        self.assertAlmostEqual(m["unanswerable_rejection"], 0.5)

    def test_counts_on_empty_unanswerable(self):
        rows = [_row("A1", answerable=True, required=["X"])]
        m = rv.aggregate(rows)
        self.assertEqual(m["answerable_false_refusals"], 0)
        self.assertNotIn("unanswerable_rejection", m)


class TestPerCategoryAndLatency(unittest.TestCase):
    def test_per_category_recall(self):
        rows = [
            _row("A", category="simple", required=["X"], **{"recall@5": 1.0, "recall@20": 1.0, "hit@5": 1.0, "mrr@5": 1.0, "precision@5": 1.0}),
            _row("B", category="filtering", required=["Y"], **{"recall@5": 0.0, "recall@20": 0.5, "hit@5": 0.0, "mrr@5": 0.0, "precision@5": 0.0}),
        ]
        m = rv.aggregate(rows)
        self.assertEqual(m["per_category"]["simple"]["n"], 1)
        self.assertEqual(m["per_category"]["simple"]["recall@5"], 1.0)
        self.assertEqual(m["per_category"]["filtering"]["recall@20"], 0.5)

    def test_latency_percentiles(self):
        rows = [_row(f"q{i}", latency=float(i + 1)) for i in range(20)]  # 1..20
        m = rv.aggregate(rows)
        self.assertEqual(m["latency_avg_ms"], 10.5)
        self.assertEqual(m["latency_p50_ms"], 10.5)
        self.assertEqual(m["latency_p95_ms"], 19.0)  # sorted[18] = 19


class TestHeadlineBackwardCompat(unittest.TestCase):
    def test_headline_keys_still_present(self):
        rows = [
            _row("A", answerable=True, required=["X"],
                 **{"recall@5": 1.0, "recall@10": 1.0, "recall@15": 1.0,
                    "recall@20": 1.0, "precision@5": 0.2, "hit@5": 1.0, "mrr@5": 1.0}),
            _row("U", answerable=False, rejected=True),
        ]
        m = rv.aggregate(rows)
        for key in ("n_answerable", "n_unanswerable", "recall@5", "recall@10",
                    "recall@15", "recall@20", "precision@5", "hit@5", "mrr@5",
                    "unanswerable_rejection", "latency_avg_ms", "latency_p50_ms",
                    "latency_p95_ms", "answerable_false_refusals",
                    "unsupported_false_acceptances", "per_category"):
            self.assertIn(key, m)

    def test_per_type_denominator_alias(self):
        rows = [_row("A", answerable=True, required=["X"],
                     **{"recall@5": 1.0, "recall@20": 1.0, "precision@5": 1.0,
                        "hit@5": 1.0, "mrr@5": 1.0, "table_recall@20": 1.0,
                        "table_n@20": 1})]
        m = rv.aggregate(rows)
        self.assertEqual(m["table_n"], m["table_n@20"])


if __name__ == "__main__":
    unittest.main()
