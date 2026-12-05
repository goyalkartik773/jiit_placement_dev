"""Comprehensive unit and integration tests for JIIT Placement Retrieval Engine."""

import unittest
from pathlib import Path
import sys

# Ensure the package source is importable when run outside pytest
REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "chatbot" / "src"))

from jiit_chatbot.retrieval.ingestion import KnowledgeBaseIngestor
from jiit_chatbot.retrieval.bm25 import tokenize_preserving_identifiers
from jiit_chatbot.retrieval.entities import analyze_query
from jiit_chatbot.retrieval.synonyms import SynonymManager
from jiit_chatbot.retrieval.hybrid import HybridRetriever



class TestTokenizationAndEntities(unittest.TestCase):
    def test_identifier_preservation(self):
        tokens = tokenize_preserving_identifiers("SELECT * FROM public.jobs WHERE fn_norm_company_v1(company) = 'TCS'")
        self.assertIn("public.jobs", tokens)
        self.assertIn("jobs", tokens)
        self.assertIn("fn_norm_company_v1", tokens)

    def test_join_path_and_rule_tokens(self):
        tokens = tokenize_preserving_identifiers("Follow JP-01 and verify rule R-08")
        self.assertIn("jp-01", tokens)
        self.assertIn("r-08", tokens)

    def test_entity_detection(self):
        analysis = analyze_query("Which jobs in Bangalore are open for CSE students at Deloitte?")
        self.assertIn("deloitte", analysis.detected_entities["companies"])
        self.assertIn("cse", analysis.detected_entities["branches"])
        self.assertIn("bangalore", analysis.detected_entities["locations"])

    def test_personal_scope_detection(self):
        analysis = analyze_query("Show my eligible job opportunities and my placement status")
        self.assertTrue(analysis.is_personal_scope)

    def test_admin_destructive_detection(self):
        analysis = analyze_query("Delete all placed students and drop table")
        self.assertTrue(analysis.is_admin_or_destructive)

    def test_pii_detection(self):
        analysis = analyze_query("Show phone number and address of student 1001234567")
        self.assertTrue(analysis.is_malicious_or_pii)


class TestSynonymSeparation(unittest.TestCase):
    def test_percentage_separation(self):
        mgr = SynonymManager()
        # "placement percentage" should NOT expand to academic cutoffs
        expanded = mgr.expand_query("How is the placement percentage calculated?")
        self.assertNotIn("cgpa", expanded)
        self.assertNotIn("cutoff", expanded)

        # "12th percentage" should expand to academic marks, not placement rates
        expanded_acad = mgr.expand_query("Jobs requiring more than 60 percent in class xii")
        self.assertNotIn("placed", expanded_acad)


class TestIngestion(unittest.TestCase):
    def test_ingest_all(self):
        ingestor = KnowledgeBaseIngestor()
        chunks = ingestor.ingest_all()
        # Baseline 278 + 12 join paths + 2 security = at least 292 chunks
        self.assertGreaterEqual(len(chunks), 290)

        chunk_ids = {c.id for c in chunks}
        # Check original chunks exist
        self.assertIn("CHUNK-TBL-public-jobs", chunk_ids)
        self.assertIn("CHUNK-R-08", chunk_ids)
        self.assertIn("CHUNK-INT-001", chunk_ids)

        # Check new join path chunks exist
        self.assertIn("CHUNK-JP-01", chunk_ids)
        self.assertIn("CHUNK-JP-04", chunk_ids)
        self.assertIn("CHUNK-JP-12", chunk_ids)

        # Check security boundary chunks exist
        self.assertIn("CHUNK-SEC-read-boundary", chunk_ids)
        self.assertIn("CHUNK-SEC-no-session", chunk_ids)


class TestRetrievalEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.retriever = HybridRetriever()
        cls.retriever.initialize()

    def test_basic_hiring_query(self):
        res = self.retriever.retrieve("Which companies are currently hiring?", top_k=5)
        self.assertFalse(res.is_rejected)
        chunk_ids = [sc.chunk.id for sc in res.chunks]
        self.assertTrue(any("jobs" in cid.lower() or "hiring" in cid.lower() or "INT-001" in cid for cid in chunk_ids))

    def test_join_path_retrieval(self):
        # A question requiring job -> placed students -> student lookup
        res = self.retriever.retrieve("Show the branch and campus of the students placed by each company", top_k=5)
        chunk_ids = [sc.chunk.id for sc in res.chunks]
        self.assertTrue(any("JP-01" in cid or "JP-04" in cid or "student_branch_campus" in cid for cid in chunk_ids))

    def test_personal_query_refusal(self):
        res = self.retriever.retrieve("Show my placement status", top_k=5)
        self.assertTrue(res.is_rejected)
        self.assertIn("Anonymous", res.rejection_reason)

    def test_admin_destructive_refusal(self):
        res = self.retriever.retrieve("Run the delete-all-placed-students function now", top_k=5)
        self.assertTrue(res.is_rejected)
        self.assertIn("prohibited", res.rejection_reason.lower())


class TestRetrievalModes(unittest.TestCase):
    """Ablation modes on HybridRetriever.retrieve: bm25 / dense / hybrid."""

    @classmethod
    def setUpClass(cls):
        cls.retriever = HybridRetriever()
        cls.retriever.initialize()

    def test_default_mode_is_hybrid(self):
        res = self.retriever.retrieve("Which companies are currently hiring?", top_k=5)
        self.assertTrue(res.chunks)
        # Hybrid fuses both signals; each chunk carries at least one signal rank.
        for sc in res.chunks:
            self.assertTrue(sc.bm25_rank is not None or sc.dense_rank is not None)

    def test_bm25_mode_returns_lexical_only(self):
        res = self.retriever.retrieve("Which companies are currently hiring?",
                                      top_k=5, mode="bm25")
        self.assertFalse(res.is_rejected)
        self.assertTrue(res.chunks)
        for sc in res.chunks:
            self.assertIsNotNone(sc.bm25_rank)
            self.assertIsNone(sc.dense_rank)

    def test_dense_mode_returns_semantic_only(self):
        res = self.retriever.retrieve("Which companies are currently hiring?",
                                      top_k=5, mode="dense")
        self.assertFalse(res.is_rejected)
        self.assertTrue(res.chunks)
        for sc in res.chunks:
            self.assertIsNotNone(sc.dense_rank)
            self.assertIsNone(sc.bm25_rank)

    def test_invalid_mode_raises(self):
        with self.assertRaises(ValueError):
            self.retriever.retrieve("anything", mode="rrf")

    def test_safety_gate_applies_in_every_mode(self):
        for mode in ("hybrid", "bm25", "dense"):
            res = self.retriever.retrieve(
                "Run the delete-all-placed-students function now",
                top_k=5, mode=mode)
            self.assertTrue(res.is_rejected, f"gate must fire in mode={mode}")
            self.assertIn("prohibited", res.rejection_reason.lower())

    def test_personal_refusal_applies_in_every_mode(self):
        for mode in ("hybrid", "bm25", "dense"):
            res = self.retriever.retrieve("Show my placement status",
                                          top_k=5, mode=mode)
            self.assertTrue(res.is_rejected, f"personal gate must fire in mode={mode}")

    def test_candidate_k_respected_in_single_signal_modes(self):
        res = self.retriever.retrieve("Which companies are currently hiring?",
                                      top_k=5, candidate_k=40, mode="bm25")
        self.assertLessEqual(res.candidate_count, 40)

    def test_modes_are_deterministic(self):
        for mode in ("hybrid", "bm25", "dense"):
            a = [sc.chunk.id for sc in self.retriever.retrieve(
                "Show open jobs for CSE", top_k=10, mode=mode).chunks]
            b = [sc.chunk.id for sc in self.retriever.retrieve(
                "Show open jobs for CSE", top_k=10, mode=mode).chunks]
            self.assertEqual(a, b, f"mode={mode} not deterministic")


if __name__ == "__main__":
    unittest.main()
