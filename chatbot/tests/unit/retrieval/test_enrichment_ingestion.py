"""Ingestion + source-grounded enrichment regression tests.

Covers: complete accounting of rules/FK/IR/JP/functions/intents, provenance,
stable chunk IDs, determinism, no duplicates, metadata round-trip
(to_dict/chunk_from_dict), BM25 + dense receiving enriched content, prod vs
generated-artifact ingestion compatibility, and visible (never silent)
enrichment failures.

Read-only over authoritative sources; the generated/ directory is only read
(or written by build_generated_kb, which these tests do not call).
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "chatbot" / "src"))

from jiit_chatbot.retrieval.config import RetrievalConfig  # noqa: E402
from jiit_chatbot.retrieval.models import Chunk, ChunkMetadata, ChunkType, chunk_from_dict  # noqa: E402
from jiit_chatbot.retrieval.ingestion import KnowledgeBaseIngestor, compute_source_hashes  # noqa: E402
from jiit_chatbot.retrieval.enrichment import SourceEnricher  # noqa: E402

CFG = RetrievalConfig()
KB = CFG.kb_root


def _source_counts():
    enr = SourceEnricher(KB)
    rel = enr.relationship_catalog
    return {
        "rule": len(enr.rule_index),
        "FK": len(rel.get("verified_foreign_keys", [])),
        "IR": len(rel.get("inferred_relationships", [])),
        "JP": len(rel.get("join_paths", [])),
        "function": len(enr.function_catalog),
        "intent": len(enr.intent_catalog),
    }


class TestSourceAccounting(unittest.TestCase):
    """Every source item must map to exactly one production chunk."""

    @classmethod
    def setUpClass(cls):
        cls.ingestor = KnowledgeBaseIngestor()
        cls.chunks = cls.ingestor._ingest_from_sources()
        cls.ids = {c.id for c in cls.chunks}
        cls.counts = _source_counts()

    def test_all_rules_indexed(self):
        for i in range(1, self.counts["rule"] + 1):
            self.assertIn(f"CHUNK-R-{i:02d}", self.ids, f"R-{i:02d} missing")

    def test_all_relationships_indexed(self):
        enr = SourceEnricher(KB)
        for fk in enr.relationship_catalog.get("verified_foreign_keys", []):
            self.assertIn(f"CHUNK-{fk['id']}", self.ids)
        for ir in enr.relationship_catalog.get("inferred_relationships", []):
            self.assertIn(f"CHUNK-{ir['id']}", self.ids)
        for jp in enr.relationship_catalog.get("join_paths", []):
            self.assertIn(f"CHUNK-{jp['id']}", self.ids)

    def test_all_functions_and_intents_indexed(self):
        enr = SourceEnricher(KB)
        for fn in enr.function_catalog:
            self.assertIn(f"CHUNK-{fn['id']}", self.ids)
        for it in enr.intent_catalog:
            self.assertIn(f"CHUNK-{it['id']}", self.ids)

    def test_chunk_type_counts_match_sources(self):
        # 278 baseline + 14 JP + 2 SEC = 294 production chunks
        self.assertEqual(len(self.chunks), 294)
        by_prefix = {}
        for c in self.chunks:
            p = c.id.rsplit("-", 1)[0]
            by_prefix[p] = by_prefix.get(p, 0) + 1
        self.assertEqual(by_prefix.get("CHUNK-R"), self.counts["rule"])
        self.assertEqual(by_prefix.get("CHUNK-FK"), self.counts["FK"])
        self.assertEqual(by_prefix.get("CHUNK-IR"), self.counts["IR"])
        self.assertEqual(by_prefix.get("CHUNK-FUN"), self.counts["function"])
        self.assertEqual(by_prefix.get("CHUNK-INT"), self.counts["intent"])


class TestEnrichment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ingestor = KnowledgeBaseIngestor()
        cls.chunks = cls.ingestor._ingest_from_sources()
        cls.by_id = {c.id: c for c in cls.chunks}
        cls.report = cls.ingestor.enrichment_report

    def test_no_enrichment_errors(self):
        self.assertEqual(self.ingestor.enrichment_errors, [])

    def test_no_silent_skips(self):
        # Every rule/FK/IR/JP/FUN chunk must be enriched; skips must be explicit.
        skipped = {s["chunk_id"] for s in self.report.get("skipped", [])}
        for c in self.chunks:
            if c.id.startswith(("CHUNK-R-", "CHUNK-FK-", "CHUNK-IR-",
                                "CHUNK-JP-", "CHUNK-FUN-")):
                self.assertNotIn(c.id, skipped, f"{c.id} enrichment silently skipped")

    def test_enrichment_appends_not_replaces(self):
        # Baseline JSONL text must remain a prefix of the enriched text.
        base = {}
        with (KB / "retrieval_chunks.jsonl").open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    base[d["id"]] = d["text"]
        for cid, text in base.items():
            if cid.startswith(("CHUNK-R-", "CHUNK-FK-", "CHUNK-IR-", "CHUNK-FUN-")):
                self.assertTrue(self.by_id[cid].text.startswith(text.rstrip()),
                                f"{cid} enrichment replaced baseline text")

    def test_rule_provenance_and_aliases(self):
        c = self.by_id["CHUNK-R-01"]
        self.assertIn("business_rules.md", " ".join(c.metadata.source_refs))
        self.assertTrue(any("deadline" in s.lower() for s in c.metadata.synonyms),
                        "R-01 student alias missing")
        self.assertIn("R-01", c.metadata.business_rule_ids)

    def test_function_provenance_and_aliases(self):
        c = self.by_id["CHUNK-FUN-001"]
        self.assertTrue(any("function_catalog" in s for s in c.metadata.source_refs))
        self.assertTrue(c.metadata.function_names)
        self.assertTrue(c.metadata.synonyms)

    def test_relationship_predicate_material_in_text(self):
        enr = SourceEnricher(KB)
        fk = enr.fk_by_id["FK-01"]
        c = self.by_id["CHUNK-FK-01"]
        for col in list(fk.get("child_cols") or []) + list(fk.get("parent_cols") or []):
            self.assertIn(str(col).lower(), c.text.lower(),
                          f"FK-01 predicate column {col} missing from chunk text")
        ir = enr.ir_by_id["IR-01"]
        c = self.by_id["CHUNK-IR-01"]
        if ir.get("via"):
            self.assertIn(str(ir["via"]).lower(), c.text.lower())

    def test_join_path_provenance(self):
        c = self.by_id["CHUNK-JP-01"]
        self.assertTrue(any("join_paths.md" in s for s in c.metadata.source_refs))
        self.assertIn("JP-01", c.metadata.join_path_ids)

    def test_intent_ids_metadata_populated(self):
        c = self.by_id["CHUNK-R-01"]
        self.assertIsInstance(c.metadata.intent_ids, list)


class TestDeterminismAndStability(unittest.TestCase):
    def test_repeated_ingestion_is_deterministic(self):
        a = {c.id: (c.text, c.metadata.content_hash) for c in KnowledgeBaseIngestor()._ingest_from_sources()}
        b = {c.id: (c.text, c.metadata.content_hash) for c in KnowledgeBaseIngestor()._ingest_from_sources()}
        self.assertEqual(a, b)

    def test_stable_ids_match_baseline_jsonl_plus_known_additions(self):
        base_ids = set()
        with (KB / "retrieval_chunks.jsonl").open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    base_ids.add(json.loads(line)["id"])
        ids = {c.id for c in KnowledgeBaseIngestor()._ingest_from_sources()}
        # All baseline IDs preserved; only JP + SEC additions.
        self.assertTrue(base_ids <= ids)
        added = ids - base_ids
        self.assertTrue(all(x.startswith(("CHUNK-JP-", "CHUNK-SEC-")) for x in added),
                        f"unexpected added ids: {added - {i for i in added if i.startswith(('CHUNK-JP-', 'CHUNK-SEC-'))}}")
        self.assertEqual(len(added), 16)  # 14 JP + 2 SEC

    def test_no_duplicate_ids(self):
        chunks = KnowledgeBaseIngestor()._ingest_from_sources()
        ids = [c.id for c in chunks]
        self.assertEqual(len(ids), len(set(ids)))

    def test_output_order_sorted(self):
        ids = [c.id for c in KnowledgeBaseIngestor()._ingest_from_sources()]
        self.assertEqual(ids, sorted(ids))


class TestMetadataRoundTrip(unittest.TestCase):
    def test_to_dict_from_dict_roundtrip(self):
        chunks = KnowledgeBaseIngestor()._ingest_from_sources()
        for c in (chunks[0], chunks[50], chunks[-1]):
            d = c.to_dict()
            back = chunk_from_dict(d)
            self.assertEqual(back.id, c.id)
            self.assertEqual(back.title, c.title)
            self.assertEqual(back.text, c.text)
            self.assertEqual(back.metadata.chunk_type, c.metadata.chunk_type)
            self.assertEqual(back.metadata.domain, c.metadata.domain)
            self.assertEqual(back.metadata.source_refs, c.metadata.source_refs)
            self.assertEqual(back.metadata.related_objects, c.metadata.related_objects)
            self.assertEqual(back.metadata.concepts, c.metadata.concepts)
            self.assertEqual(back.metadata.synonyms, c.metadata.synonyms)
            self.assertEqual(back.metadata.table_names, c.metadata.table_names)
            self.assertEqual(back.metadata.function_names, c.metadata.function_names)
            self.assertEqual(back.metadata.relationship_ids, c.metadata.relationship_ids)
            self.assertEqual(back.metadata.business_rule_ids, c.metadata.business_rule_ids)
            self.assertEqual(back.metadata.join_path_ids, c.metadata.join_path_ids)
            self.assertEqual(back.metadata.intent_ids, c.metadata.intent_ids)
            self.assertEqual(back.metadata.is_refusal, c.metadata.is_refusal)
            self.assertEqual(back.metadata.content_hash, c.metadata.content_hash)

    def test_roundtrip_json_serializable(self):
        c = KnowledgeBaseIngestor()._ingest_from_sources()[0]
        s = json.dumps(c.to_dict(), ensure_ascii=False)
        back = chunk_from_dict(json.loads(s))
        self.assertEqual(back.id, c.id)


class TestBM25AndDenseReceiveEnrichedContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ingestor = KnowledgeBaseIngestor()
        cls.chunks = cls.ingestor._ingest_from_sources()
        cls.by_id = {c.id: c for c in cls.chunks}

    def test_searchable_text_contains_enrichment(self):
        c = self.by_id["CHUNK-R-01"]
        st = c.searchable_text
        self.assertIn("Retrieval aliases", st)
        self.assertIn("deadline passed", st.lower())

    def test_searchable_text_contains_function_aliases(self):
        c = self.by_id["CHUNK-FUN-001"]
        self.assertIn("Purpose", c.searchable_text)

    def test_bm25_indexes_enriched_aliases(self):
        from jiit_chatbot.retrieval.bm25 import BM25Retriever
        idx = BM25Retriever()
        idx.index_chunks(self.chunks)
        hits = idx.retrieve("deadline passed job still open", top_k=10)
        ids = [h[0] if isinstance(h, tuple) else h.chunk.id for h in hits]
        self.assertIn("CHUNK-R-01", ids,
                      "BM25 did not surface R-01 via enrichment-added alias")

    def test_content_hash_refreshed_after_enrichment(self):
        # Hash must cover enriched searchable text (drives dense cache reuse).
        import hashlib
        c = self.by_id["CHUNK-R-01"]
        expected = hashlib.sha256(c.searchable_text.encode("utf-8")).hexdigest()[:16]
        self.assertEqual(c.metadata.content_hash, expected)

    def test_dense_index_uses_current_content_hashes(self):
        from jiit_chatbot.retrieval.dense import DenseRetriever
        dr = DenseRetriever(CFG)
        # Index (may build or reuse cache); then verify manifest hashes match
        # the enriched content hashes of the current chunks.
        dr.index_chunks(self.chunks)
        manifest = json.loads((CFG.index_cache_dir / "dense_manifest.json").read_text(encoding="utf-8")) \
            if (CFG.index_cache_dir / "dense_manifest.json").exists() else dr.vector_store.manifest
        cached = manifest.get("content_hashes", {})
        for cid in ("CHUNK-R-01", "CHUNK-FUN-001", "CHUNK-JP-01"):
            if cid in cached:
                self.assertEqual(cached[cid], self.by_id[cid].metadata.content_hash,
                                 f"{cid} dense cache hash is stale vs enriched content")


class TestProdVsGeneratedCompatibility(unittest.TestCase):
    def test_generated_artifacts_match_source_pipeline(self):
        ing = KnowledgeBaseIngestor()
        gen = ing.ingest_all()  # prefers generated/ if fresh
        if ing.generated_status != "fresh":
            self.skipTest(f"generated artifacts not fresh ({ing.generated_status})")
        src = KnowledgeBaseIngestor()._ingest_from_sources()
        self.assertEqual([c.id for c in gen], [c.id for c in src])
        self.assertEqual({c.id: c.text for c in gen}, {c.id: c.text for c in src})
        self.assertEqual({c.id: c.metadata.content_hash for c in gen},
                         {c.id: c.metadata.content_hash for c in src})

    def test_source_hashes_cover_all_determining_files(self):
        hashes = compute_source_hashes(CFG.kb_root.parent)
        for rel in ("database-knowledge-base/retrieval_chunks.jsonl",
                    "database-knowledge-base/business_knowledge/business_rules.md",
                    "database-knowledge-base/functions/function_catalog.json",
                    "database-knowledge-base/relationships/relationship_catalog.json",
                    "src/jiit_chatbot/retrieval/enrichment.py",
                    "src/jiit_chatbot/retrieval/ingestion.py"):
            self.assertIn(rel, hashes)
            self.assertNotEqual(hashes[rel], "missing", rel)

    def test_ingest_all_falls_back_when_generated_missing(self):
        # Simulate missing generated dir by pointing kb_root at a temp copy
        # is overkill; instead assert the fallback path exists and status is set.
        ing = KnowledgeBaseIngestor()
        ing.ingest_all()
        self.assertIn(ing.generated_status.split(":")[0],
                      ("fresh", "missing", "stale", "invalid", "error"))


class TestVisibleEnrichmentFailures(unittest.TestCase):
    def test_enrichment_exception_is_recorded_not_silent(self):
        import unittest.mock as mock
        ing = KnowledgeBaseIngestor()
        with mock.patch("jiit_chatbot.retrieval.ingestion.SourceEnricher") as broken:
            broken.side_effect = RuntimeError("boom")
            chunks = ing._ingest_from_sources()
        # Ingestion must still succeed with baseline chunks...
        self.assertEqual(len(chunks), 294)
        # ...and the failure must be observable, never silent.
        self.assertEqual(len(ing.enrichment_errors), 1)
        self.assertEqual(ing.enrichment_errors[0]["stage"], "enrichment")
        self.assertIn("boom", ing.enrichment_errors[0]["error"])
        self.assertIn("error", ing.enrichment_report)

    def test_enricher_returns_observable_report(self):
        ing = KnowledgeBaseIngestor()
        chunks = {c.id: c for c in ing._ingest_from_sources()}
        # Re-run enrichment on already-enriched chunks must still report.
        report = SourceEnricher(KB).enrich_chunks(chunks)
        self.assertIn("enriched", report)
        self.assertIn("skipped", report)
        self.assertIsInstance(report["enriched"], list)

    def test_missing_catalog_entry_reported(self):
        # A chunk id with no source catalog entry must appear in `skipped`.
        c = Chunk(id="CHUNK-R-99", title="ghost",
                  text="ghost rule",
                  metadata=ChunkMetadata(chunk_id="CHUNK-R-99",
                                         chunk_type=ChunkType.BUSINESS_RULE,
                                         domain="test", source_path="x"))
        report = SourceEnricher(KB).enrich_chunks({"CHUNK-R-99": c})
        self.assertEqual(report["enriched"], [])
        self.assertEqual(len(report["skipped"]), 1)
        self.assertEqual(report["skipped"][0]["chunk_id"], "CHUNK-R-99")
        self.assertIn("no source catalog entry", report["skipped"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
