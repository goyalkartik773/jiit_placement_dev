"""Structure-Aware Ingestion Pipeline for JIIT Placement Knowledge Base.

Discovers, parses, and structures:
- Pre-existing 278 chunks from `retrieval_chunks.jsonl` (preserving all IDs & statuses)
- 12 Canonical Join Paths from `relationships/join_paths.md` (`CHUNK-JP-01` .. `CHUNK-JP-12`)
- Security boundaries & anonymous no-session architecture chunks
- Additional structured Markdown files and catalogs across `chatbot/database-knowledge-base/`
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional

from .config import RetrievalConfig
from .models import Chunk, ChunkMetadata, ChunkType, chunk_from_dict
from .enrichment import SourceEnricher

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Generated (derived) KB artifacts. Authoritative sources are never written.
# ---------------------------------------------------------------------------
GENERATED_DIR = "generated"
GENERATED_CHUNKS_FILE = "enriched_chunks.jsonl"
GENERATED_MANIFEST_FILE = "manifest.json"

# Paths are relative to the chatbot directory (parent of the KB root).
SOURCE_FILES = [
    "database-knowledge-base/retrieval_chunks.jsonl",
    "database-knowledge-base/business_knowledge/business_rules.md",
    "database-knowledge-base/business_knowledge/intent_catalog.json",
    "database-knowledge-base/business_knowledge/synonyms.json",
    "database-knowledge-base/query_knowledge/intent_to_tables.json",
    "database-knowledge-base/relationships/relationship_catalog.json",
    "database-knowledge-base/relationships/join_paths.md",
    "database-knowledge-base/functions/function_catalog.json",
]
# Code that deterministically produces enriched chunk content.
CODE_FILES = [
    "src/jiit_chatbot/retrieval/ingestion.py",
    "src/jiit_chatbot/retrieval/enrichment.py",
    "src/jiit_chatbot/retrieval/models.py",
]


def compute_source_hashes(chatbot_root: Path) -> Dict[str, str]:
    """SHA-256 of every source/code file that determines generated output."""
    hashes: Dict[str, str] = {}
    for rel in SOURCE_FILES + CODE_FILES:
        p = chatbot_root / rel
        hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "missing"
    return hashes


def compute_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class KnowledgeBaseIngestor:
    def __init__(self, config: Optional[RetrievalConfig] = None):
        self.config = config or RetrievalConfig()
        self.kb_root = self.config.kb_root
        self.chunks_by_id: Dict[str, Chunk] = {}
        # Observability: enrichment problems must never disappear silently.
        self.enrichment_errors: List[Dict[str, str]] = []
        self.enrichment_report: Dict[str, object] = {}
        self.generated_status: str = "not_checked"  # fresh|stale|missing|invalid|error:...

    def ingest_all(self) -> List[Chunk]:
        """Ingest all knowledge base chunks with structure awareness and deduplication.

        Prefers deterministic generated artifacts under ``generated/`` when their
        recorded source/code hashes still match the working tree; otherwise falls
        back to the authoritative source pipeline (which applies enrichment).
        """
        loaded = self._try_load_generated()
        if loaded is not None:
            return loaded
        return self._ingest_from_sources()

    def _ingest_from_sources(self) -> List[Chunk]:
        """Build chunks from authoritative sources + source-grounded enrichment."""
        self.chunks_by_id.clear()
        self.enrichment_errors = []
        self.enrichment_report = {}

        # 1. Ingest baseline retrieval chunks (preserves existing 278 IDs and fields)
        self._ingest_jsonl_chunks()

        # 2. Ingest canonical join paths (closes audit finding E1)
        self._ingest_join_paths()

        # 3. Ingest security boundary and no-session architecture chunks (closes audit findings D1-D4)
        self._ingest_security_boundary_chunks()

        # 4. Source-grounded enrichment: add student-language aliases/metadata from
        # documented catalogs without changing rule/relationship/function semantics.
        try:
            self.enrichment_report = SourceEnricher(self.kb_root).enrich_chunks(self.chunks_by_id) or {}
        except Exception as e:
            # Do not fail ingestion on enrichment; preserve baseline chunks,
            # but make the failure observable for evaluation artifacts/tests.
            err = {"stage": "enrichment", "error": repr(e)}
            self.enrichment_errors.append(err)
            self.enrichment_report = {"enriched": [], "skipped": [], "error": repr(e)}
            logger.warning("[ingestion] enrichment skipped: %s", e)

        # Refresh hashes after enrichment
        for _cid, chunk in self.chunks_by_id.items():
            chunk.metadata.content_hash = compute_sha256(chunk.searchable_text)

        # Return sorted by chunk ID for deterministic ordering
        return [self.chunks_by_id[cid] for cid in sorted(self.chunks_by_id.keys())]

    def _try_load_generated(self) -> Optional[List[Chunk]]:
        """Load ``generated/`` artifacts iff recorded source/code hashes match."""
        gen_dir = self.kb_root / GENERATED_DIR
        manifest_path = gen_dir / GENERATED_MANIFEST_FILE
        chunks_path = gen_dir / GENERATED_CHUNKS_FILE
        if not manifest_path.exists() or not chunks_path.exists():
            self.generated_status = "missing"
            return None
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            chatbot_root = self.kb_root.parent
            expected = compute_source_hashes(chatbot_root)
            recorded = manifest.get("source_hashes", {})
            if recorded != expected:
                mismatched = sorted(
                    k for k in set(recorded) | set(expected) if recorded.get(k) != expected.get(k)
                )
                self.generated_status = f"stale:{','.join(mismatched[:3])}"
                logger.info("[ingestion] generated artifacts stale (%s); rebuilding from sources", mismatched)
                return None
            chunks: List[Chunk] = []
            for line in chunks_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    chunks.append(chunk_from_dict(json.loads(line)))
            ids = [c.id for c in chunks]
            if (
                len(chunks) != manifest.get("chunk_count")
                or len(ids) != len(set(ids))
                or sorted(ids) != manifest.get("chunk_ids")
            ):
                self.generated_status = "invalid"
                logger.warning("[ingestion] generated artifacts invalid; rebuilding from sources")
                return None
            self.chunks_by_id = {c.id: c for c in chunks}
            self.generated_status = "fresh"
            return [self.chunks_by_id[cid] for cid in sorted(self.chunks_by_id.keys())]
        except Exception as e:
            self.generated_status = f"error:{e!r}"
            logger.warning("[ingestion] generated artifacts unreadable: %s", e)
            return None

    def _ingest_jsonl_chunks(self) -> None:
        """Parse `retrieval_chunks.jsonl` preserving all original properties."""
        chunks_file = self.kb_root / "retrieval_chunks.jsonl"
        if not chunks_file.exists():
            return

        type_mapping = {
            "table": ChunkType.TABLE_DEFINITION,
            "column": ChunkType.COLUMN_DEFINITION,
            "function": ChunkType.FUNCTION_DEFINITION,
            "relationship": ChunkType.RELATIONSHIP,
            "verified_relationship": ChunkType.RELATIONSHIP,
            "inferred_relationship": ChunkType.RELATIONSHIP,
            "intent": ChunkType.QUERY_INTENT,
            "rule": ChunkType.BUSINESS_RULE,
            "glossary": ChunkType.GENERAL_DOCUMENTATION,
            "domain": ChunkType.GENERAL_DOCUMENTATION,
        }

        for line in chunks_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            cid = item["id"]
            raw_type = item.get("object_type", "general")
            chunk_type = type_mapping.get(raw_type, ChunkType.GENERAL_DOCUMENTATION)

            # Detect refusal-bearing rules and boundaries
            refusal_ids = {
                "CHUNK-R-09", "CHUNK-R-28", "CHUNK-R-29", "CHUNK-R-30",
                "CHUNK-R-31", "CHUNK-R-32", "CHUNK-R-33",
                "CHUNK-INT-036", "CHUNK-INT-039"
            }
            is_refusal = cid in refusal_ids

            # Derive table/function/rule IDs from related objects
            rel_objs = item.get("related_objects", [])
            table_names = [o for o in rel_objs if o.startswith("public.") or o.startswith("hist.")]
            func_names = [o for o in rel_objs if o.startswith("fn_")]
            rule_ids = [cid.replace("CHUNK-", "")] if cid.startswith("CHUNK-R-") else []

            metadata = ChunkMetadata(
                chunk_id=cid,
                chunk_type=chunk_type,
                domain=item.get("domain", "general"),
                source_path=item.get("source_refs", ["retrieval_chunks.jsonl"])[0],
                source_refs=item.get("source_refs", []),
                verification_status=item.get("verification_status", "VERIFIED"),
                related_objects=rel_objs,
                concepts=item.get("concepts", []),
                synonyms=item.get("synonyms", []),
                table_names=table_names,
                function_names=func_names,
                relationship_ids=[o for o in rel_objs if o.startswith("IR-") or o.startswith("fk_")],
                business_rule_ids=rule_ids,
                is_refusal=is_refusal,
                content_hash=compute_sha256(item.get("text", "")),
            )

            # Derive title from text prefix or id
            text = item.get("text", "")
            title_match = re.match(r"^(?:Table|Function|Intent|Rule|Glossary)\s+([^\(\:]+)", text)
            title = title_match.group(1).strip() if title_match else cid

            self.chunks_by_id[cid] = Chunk(
                id=cid,
                title=title,
                text=text,
                metadata=metadata,
            )

    def _ingest_join_paths(self) -> None:
        """Parse `relationships/join_paths.md` into 12 structured join path chunks."""
        jp_file = self.kb_root / "relationships" / "join_paths.md"
        if not jp_file.exists():
            return

        content = jp_file.read_text(encoding="utf-8")
        sections = re.split(r"(?=^##\s+JP-\d+)", content, flags=re.MULTILINE)

        for sec in sections:
            sec = sec.strip()
            if not sec.startswith("## JP-"):
                continue

            # Header: ## JP-01 — Job → placements → students
            header_line = sec.splitlines()[0]
            m = re.match(r"^##\s+(JP-\d+)\s*[—\-:]\s*(.+)$", header_line)
            if not m:
                continue
            jp_id, title = m.group(1), m.group(2).strip()
            cid = f"CHUNK-{jp_id}"

            # Extract fields
            path_m = re.search(r"\*\*Path:\*\*\s*(.+)$", sec, re.MULTILINE)
            join_m = re.search(r"\*\*Join:\*\*\s*(.+)$", sec, re.MULTILINE)
            type_m = re.search(r"\*\*Type:\*\*\s*(.+)$", sec, re.MULTILINE)
            use_m = re.search(r"\*\*Use:\*\*\s*(.+)$", sec, re.MULTILINE)
            caveat_m = re.search(r"\*\*Caveat:\*\*\s*(.+)$", sec, re.MULTILINE)

            path_text = path_m.group(1).strip() if path_m else ""
            join_text = join_m.group(1).strip() if join_m else ""
            jp_type = type_m.group(1).strip() if type_m else "logical"
            use_text = use_m.group(1).strip() if use_m else ""
            caveat_text = caveat_m.group(1).strip() if caveat_m else ""

            # Extract tables in path
            tables = re.findall(r"(?:public|hist)\.[a-zA-Z0-9_]+", path_text)

            domain = "placements"
            if "hist." in path_text:
                domain = "historical_archive"
            elif "emails" in path_text or "opportunities" in path_text or "notices" in path_text:
                domain = "notices_email"
            elif "jobs" in path_text and "jobeligibilities" in path_text:
                domain = "jobs_catalogue"

            full_chunk_text = (
                f"Join Path {jp_id}: {title} in domain {domain}. "
                f"Path: {path_text}. Join Predicate: {join_text}. "
                f"Type: {jp_type}. Use Cases: {use_text}. Caveat: {caveat_text}."
            )

            metadata = ChunkMetadata(
                chunk_id=cid,
                chunk_type=ChunkType.JOIN_PATH,
                domain=domain,
                source_path="relationships/join_paths.md",
                source_refs=[f"chatbot/database-knowledge-base/relationships/join_paths.md ({jp_id})"],
                verification_status="VERIFIED",
                related_objects=tables + [jp_id],
                concepts=["Canonical Join Path", jp_id, title, "multi-table join", use_text],
                synonyms=[jp_id, jp_id.replace("-", ""), f"join {title.lower()}"],
                table_names=tables,
                join_path_ids=[jp_id],
                content_hash=compute_sha256(full_chunk_text),
            )

            self.chunks_by_id[cid] = Chunk(
                id=cid,
                title=f"Join Path {jp_id}: {title}",
                text=full_chunk_text,
                metadata=metadata,
            )

    def _ingest_security_boundary_chunks(self) -> None:
        """Ingest explicit read-boundary and anonymous student session chunks."""
        # 1. ChatbotDataAccess Read Allow-list
        cid_sec = "CHUNK-SEC-read-boundary"
        text_sec = (
            "Security Boundary: ChatbotDataAccess Read Allow-List and Prohibited Reads. "
            "Enforcement: The placement chatbot access layer operates strictly under ChatbotDataAccess. "
            "Guaranteed 9 Read Sources: (1) public.jobs (active job listings), (2) public.companies (recruiter registry), "
            "(3) public.offers (CTC, stipend, role summaries), (4) public.job_placed_students (placement rosters), "
            "(5) public.notices (placement cell announcements), (6) public.opportunities (campus drives), "
            "(7) public.student_branch_campus (aggregate branch statistics), (8) hist.companies & hist.seasons (archive), "
            "(9) public placement dashboard aggregate functions. "
            "PROHIBITED READS (Strict Refusal): The chatbot CANNOT and MUST NOT access: admin_* (admin_script_runs, admin_workers, admin_worker_logs), "
            "gmail* (gmailmessages, gmailattachments), emailextractions, raw unencrypted email bodies, credentials, API keys, or JWT tokens. "
            "All write, update, and delete functions require admin authentication and are completely forbidden to the chatbot."
        )
        self.chunks_by_id[cid_sec] = Chunk(
            id=cid_sec,
            title="ChatbotDataAccess Read Allow-List and Boundary",
            text=text_sec,
            metadata=ChunkMetadata(
                chunk_id=cid_sec,
                chunk_type=ChunkType.SECURITY_BOUNDARY,
                domain="security_boundary",
                source_path="cross_cutting/chatbot_read_boundary.md",
                source_refs=["docs/system-audit/SECURITY_AND_DATA_QUALITY.md (section ChatbotDataAccess)"],
                verification_status="VERIFIED",
                related_objects=["ChatbotDataAccess", "admin_script_runs", "admin_worker_logs", "gmailmessages"],
                concepts=["ChatbotDataAccess", "read allow-list", "security boundary", "prohibited reads"],
                synonyms=["read boundary", "allowed queries", "admin tables access", "security scope"],
                is_refusal=True,
                content_hash=compute_sha256(text_sec),
            ),
        )

        # 2. Anonymous Architecture (No student accounts / No personal session)
        cid_auth = "CHUNK-SEC-no-session"
        text_auth = (
            "Authentication Boundary: No Student Accounts, No End-User Sessions. "
            "Per JIIT Placement Architecture: There are no student login accounts and no authenticated student sessions. "
            "The chatbot and public web portal are entirely anonymous. "
            "Handling 'My' Queries: Questions asking 'show my placement status', 'eligible jobs for me', 'why was I rejected', "
            "or 'will I get placed' have no authenticated subject or student identity. "
            "Refusal Policy: The chatbot must politely refuse personal inquiries with: "
            "'The placement portal is anonymous and does not maintain student login sessions. To look up your placement records, "
            "please query by your specific roll number string in the public placement directory.'"
        )
        self.chunks_by_id[cid_auth] = Chunk(
            id=cid_auth,
            title="Anonymous Placement Portal & No Student Session Rule",
            text=text_auth,
            metadata=ChunkMetadata(
                chunk_id=cid_auth,
                chunk_type=ChunkType.REFUSAL_POLICY,
                domain="security_boundary",
                source_path="cross_cutting/session_architecture.md",
                source_refs=["docs/system-audit/SESSION_ARCHITECTURE.md (section 1.3)"],
                verification_status="VERIFIED",
                related_objects=["INT-010", "student_branch_campus", "job_placed_students"],
                concepts=["no student session", "anonymous portal", "my placement", "personal queries refusal"],
                synonyms=["my placement", "for me", "show my status", "will i get placed", "am i eligible"],
                is_refusal=True,
                content_hash=compute_sha256(text_auth),
            ),
        )
