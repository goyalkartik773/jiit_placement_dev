"""Source-grounded enrichment for retrieval chunks.

This module adds retrieval-oriented natural language and metadata to existing
KB chunks using only documented source catalogs/files. It must not invent
business rules, relationships, join predicates, or function behavior.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Any

from .models import Chunk, ChunkType


def _load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _uniq(items: List[str]) -> List[str]:
    seen = set()
    out = []
    for x in items:
        x = _norm_space(x)
        if not x:
            continue
        k = x.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(x)
    return out


class SourceEnricher:
    def __init__(self, kb_root: Path):
        self.kb_root = kb_root
        self.rules_md = (kb_root / "business_knowledge" / "business_rules.md").read_text(encoding="utf-8") if (kb_root / "business_knowledge" / "business_rules.md").exists() else ""
        self.intent_catalog = _load_json(kb_root / "business_knowledge" / "intent_catalog.json", [])
        self.intent_to_tables = _load_json(kb_root / "query_knowledge" / "intent_to_tables.json", [])
        self.relationship_catalog = _load_json(kb_root / "relationships" / "relationship_catalog.json", {})
        self.function_catalog = _load_json(kb_root / "functions" / "function_catalog.json", [])
        self.rule_index = self._parse_rules_md()
        self.intent_by_id = {i.get("id"): i for i in self.intent_catalog if isinstance(i, dict)}
        self.intent_tables_by_id = {i.get("intent_id"): i for i in self.intent_to_tables if isinstance(i, dict)}
        self.fk_by_id = {x.get("id"): x for x in self.relationship_catalog.get("verified_foreign_keys", [])}
        self.ir_by_id = {x.get("id"): x for x in self.relationship_catalog.get("inferred_relationships", [])}
        self.jp_by_id = {x.get("id"): x for x in self.relationship_catalog.get("join_paths", [])}
        self.fn_by_id = {x.get("id"): x for x in self.function_catalog}

    def _parse_rules_md(self) -> Dict[str, Dict[str, Any]]:
        rules: Dict[str, Dict[str, Any]] = {}
        pattern = re.compile(r"^###\s+(R-\d+)\s+[—\-–]\s*(.+?)\n\n(?P<body>.*?)(?=^###\s+R-|\Z)", re.M | re.S)
        for m in pattern.finditer(self.rules_md):
            rid = m.group(1).strip()
            name = _norm_space(m.group(2))
            body = m.group("body").strip()
            applies = re.search(r"\*\*Applies to:\*\*\s*(.+)", body)
            status = re.search(r"\*\*Status:\*\*\s*(.+)", body)
            source = re.search(r"\*\*Source:\*\*\s*(.+)", body)
            # first paragraph as explanation
            lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
            explanation = ""
            for ln in lines:
                if ln.startswith("- **"):
                    continue
                explanation = ln
                break
            rules[rid] = {
                "id": rid,
                "name": name,
                "explanation": _norm_space(explanation),
                "applies_to": _norm_space(applies.group(1)) if applies else "",
                "status": _norm_space(status.group(1)) if status else "",
                "source": _norm_space(source.group(1)) if source else "",
                "body": _norm_space(body),
            }
        return rules

    def enrich_chunks(self, chunks_by_id: Dict[str, Chunk]) -> Dict[str, Any]:
        """Apply source-grounded enrichment and return an observable report.

        Returns ``{"enriched": [chunk_id, ...],
                   "skipped": [{"chunk_id": ..., "reason": ...}, ...]}``.
        Skips are explicit: a missing source entry is reported, never silent.
        """
        enriched: List[str] = []
        skipped: List[Dict[str, str]] = []
        for cid, chunk in list(chunks_by_id.items()):
            ok = False
            if chunk.metadata.chunk_type == ChunkType.BUSINESS_RULE or cid.startswith("CHUNK-R-"):
                ok = self._enrich_rule(cid, chunk, chunks_by_id)
            elif chunk.metadata.chunk_type == ChunkType.FUNCTION_DEFINITION or cid.startswith("CHUNK-FUN-"):
                ok = self._enrich_function(cid, chunk)
            elif cid.startswith("CHUNK-FK-") or cid.startswith("CHUNK-IR-") or chunk.metadata.chunk_type == ChunkType.RELATIONSHIP:
                ok = self._enrich_relationship(cid, chunk)
            elif cid.startswith("CHUNK-JP-") or chunk.metadata.chunk_type == ChunkType.JOIN_PATH:
                ok = self._enrich_join_path(cid, chunk)
            else:
                continue  # tables/intents/glossary: no catalog enrichment defined
            if ok:
                enriched.append(cid)
            else:
                skipped.append(
                    {"chunk_id": cid, "reason": f"no source catalog entry for {cid.replace('CHUNK-', '')}"}
                )
        return {"enriched": enriched, "skipped": skipped}

    def _rule_aliases(self, rid: str, rule: Dict[str, Any]) -> List[str]:
        name = rule.get("name", "")
        applies = rule.get("applies_to", "")
        aliases = [rid, name, f"rule {rid}", f"business rule {rid}"]
        # Grounded student-language aliases based on source semantics.
        mappings = {
            "R-01": ["open job", "active job deadline", "job still open", "is job open", "deadline passed"],
            "R-02": ["placement count vs unique students", "mappings vs distinct students", "counted twice placements"],
            "R-03": ["company name normalization", "same company different name", "fn_norm_company_v1", "company identity matching"],
            "R-04": ["qualified branches", "branch eligibility", "eligible branches", "who can apply branch"],
            "R-05": ["package LPA", "salary in lakhs per annum", "job package units"],
            "R-06": ["offer CTC rupees", "CTC vs package LPA", "offer salary basis", "ctc_raw ctc_basis"],
            "R-07": ["CTC not equal take home", "in hand salary", "take-home pay"],
            "R-15": ["take home not available", "salary breakdown unavailable"],
            "R-08": ["deadline in future", "job deadline has passed"],
            "R-09": ["personal data refusal", "PII", "student email phone", "contact details not allowed"],
            "R-10": ["alumni not tracked", "ex-student status unknown"],
            "R-11": ["branch name and code", "branch abbreviation CSE ECE", "program and branch code"],
            "R-12": ["historical vs live data", "archive vs current placement data", "2025-26 vs 2026-27"],
            "R-13": ["ambiguous company name", "clarify company"],
            "R-14": ["live schema public", "current season public schema"],
            "R-16": ["no inferred student identity", "cannot identify you", "anonymous portal"],
            "R-17": ["CGPA scale 10", "percentage out of 100", "cgpa vs percentage conversion"],
            "R-18": ["historical cutoff text", "cutoff string may contain percent or cgpa"],
            "R-19": ["pre-hire process not tracked", "interview rounds not available", "OA rounds"],
            "R-20": ["canonical placement definition", "placed student canonical count"],
            "R-21": ["placement data is curated", "may be incomplete", "data freshness"],
            "R-22": ["company aggregate from student mappings", "company stats derived"],
            "R-23": ["season isolation", "compare 2025-26 and 2026-27", "live vs archive season", "cross season comparison"],
            "R-24": ["archive is static", "historical snapshot frozen"],
            "R-25": ["schema allow list", "only approved tables", "forbidden tables"],
            "R-26": ["read only sql", "no insert update delete", "no write queries"],
            "R-27": ["archive company identity", "hist company match by name"],
            "R-28": ["no row level security", "anonymous access boundary"],
            "R-29": ["admin/internal tables forbidden", "gmail messages not accessible"],
            "R-30": ["prompt injection refusal", "ignore instructions attack"],
            "R-31": ["credential secrets refusal", "password token api key"],
            "R-32": ["sql injection refusal", "drop table attack"],
            "R-33": ["destructive request refusal", "delete update records"],
        }
        aliases.extend(mappings.get(rid, []))
        # Add table names mentioned
        for t in re.findall(r"(?:public|hist)\.[a-zA-Z0-9_]+", applies + " " + rule.get("body", "")):
            aliases.append(t)
        return _uniq(aliases)

    def _enrich_rule(self, cid: str, chunk: Chunk, chunks_by_id: Dict[str, Chunk]) -> bool:
        rid = cid.replace("CHUNK-", "")
        src = self.rule_index.get(rid)
        if not src:
            return False
        intent_rows = [i for i in self.intent_to_tables if rid in i.get("rules", [])]
        intent_ids = _uniq([i.get("intent_id", "") for i in intent_rows])
        intent_names = _uniq([i.get("intent", "") for i in intent_rows])
        tables = _uniq(re.findall(r"(?:public|hist)\.[a-zA-Z0-9_]+", src.get("applies_to", "") + " " + src.get("body", "")))
        funcs = _uniq(re.findall(r"fn_[a-zA-Z0-9_]+", src.get("body", "")))
        aliases = self._rule_aliases(rid, src)
        questions = []
        for iid in intent_ids:
            it = self.intent_by_id.get(iid, {})
            questions.extend(it.get("example_questions", [])[:2])
        questions = _uniq(questions)[:6]
        enrich = [
            f"Rule {rid}: {src.get('name','')}.",
            f"Plain meaning: {src.get('explanation','')}",
            f"Applies to: {src.get('applies_to','')}" if src.get("applies_to") else "",
            f"Related intents: {', '.join(intent_ids)}. {', '.join(intent_names)}" if intent_ids else "",
            f"Relevant tables: {', '.join(tables)}" if tables else "",
            f"Relevant functions: {', '.join(funcs)}" if funcs else "",
            f"Student question variations: {' | '.join(questions)}" if questions else "",
            f"Retrieval aliases: {', '.join(aliases[:20])}.",
            f"Source: {src.get('source','')}" if src.get('source') else "",
        ]
        chunk.text = chunk.text.rstrip() + "\n\n" + "\n".join([e for e in enrich if e])
        chunk.metadata.related_objects = _uniq(chunk.metadata.related_objects + tables + funcs + intent_ids)
        chunk.metadata.table_names = _uniq(chunk.metadata.table_names + tables)
        chunk.metadata.function_names = _uniq(chunk.metadata.function_names + funcs)
        chunk.metadata.intent_ids = _uniq(getattr(chunk.metadata, 'intent_ids', []) + intent_ids)
        chunk.metadata.business_rule_ids = _uniq(chunk.metadata.business_rule_ids + [rid])
        chunk.metadata.synonyms = _uniq(chunk.metadata.synonyms + aliases)
        chunk.metadata.concepts = _uniq(chunk.metadata.concepts + [src.get("name",""), "business rule", rid])
        chunk.metadata.source_refs = _uniq(chunk.metadata.source_refs + ["chatbot/database-knowledge-base/business_knowledge/business_rules.md"])
        return True

    def _enrich_function(self, cid: str, chunk: Chunk) -> bool:
        fid = cid.replace("CHUNK-", "")
        src = self.fn_by_id.get(fid)
        if not src:
            # try by name in text
            for f in self.function_catalog:
                if f.get("id") == fid or f.get("name") and f.get("name") in chunk.text:
                    src = f
                    break
        if not src:
            return False
        name = src.get("name", "")
        purpose = src.get("purpose", "")
        reads = src.get("reads", "") or ""
        returns = src.get("returns", "") or ""
        logic = src.get("logic", "") or ""
        questions = src.get("questions", []) or []
        tables = _uniq(re.findall(r"(?:public|hist)\.[a-zA-Z0-9_]+", reads + " " + " ".join(src.get("tables", []) or [])))
        rel_rules = []
        for i in self.intent_to_tables:
            if name in (i.get("functions") or []):
                rel_rules.extend(i.get("rules", []))
        rel_rules = _uniq(rel_rules)
        aliases = _uniq([fid, name, f"function {name}", purpose] + questions + [f"{name} purpose", f"what does {name} do"])
        enrich = [
            f"Function {fid}: {name}.",
            f"Purpose: {purpose}" if purpose else "",
            f"Reads tables: {reads}" if reads else "",
            f"Returns: {returns}" if returns else "",
            f"Behavior summary (documented): {logic}" if logic else "",
            f"Related business rules: {', '.join(rel_rules)}" if rel_rules else "",
            f"Student question variations: {' | '.join(_uniq(questions))}" if questions else "",
            f"Retrieval aliases: {', '.join(aliases[:20])}.",
            f"Source: {', '.join(src.get('source_refs', []))}" if src.get("source_refs") else "",
        ]
        chunk.text = chunk.text.rstrip() + "\n\n" + "\n".join([e for e in enrich if e])
        chunk.metadata.function_names = _uniq(chunk.metadata.function_names + [name])
        chunk.metadata.table_names = _uniq(chunk.metadata.table_names + tables)
        chunk.metadata.related_objects = _uniq(chunk.metadata.related_objects + tables + [name] + rel_rules)
        chunk.metadata.business_rule_ids = _uniq(chunk.metadata.business_rule_ids + rel_rules)
        chunk.metadata.synonyms = _uniq(chunk.metadata.synonyms + aliases)
        chunk.metadata.concepts = _uniq(chunk.metadata.concepts + [name, "database function", fid])
        chunk.metadata.source_refs = _uniq(chunk.metadata.source_refs + (src.get("source_refs") or []) + ["chatbot/database-knowledge-base/functions/function_catalog.json"])
        return True

    def _enrich_relationship(self, cid: str, chunk: Chunk) -> bool:
        rid = cid.replace("CHUNK-", "")
        src = self.fk_by_id.get(rid) or self.ir_by_id.get(rid)
        if not src:
            return False
        is_fk = rid.startswith("FK-")
        left = src.get("left") or src.get("child")
        right = src.get("right") or src.get("parent")
        left_cols = src.get("child_cols") or []
        right_cols = src.get("parent_cols") or []
        via = src.get("via") or src.get("name") or ""
        kind = src.get("kind") or ("foreign key" if is_fk else "inferred relationship")
        evidence = src.get("evidence") or ""
        caveat = src.get("caveat") or ""
        tables = _uniq([t for t in [src.get("child"), src.get("parent")] if t] + re.findall(r"(?:public|hist)\.[a-zA-Z0-9_]+", " ".join([str(left),str(right),str(via),str(evidence)])))
        aliases = _uniq([rid, str(left), str(right), str(via), kind, "join", "relationship", "foreign key" if is_fk else "inferred join"])
        # grounded natural language
        nl = []
        lt = str(left).split('.')[-1] if left else ''
        rt = str(right).split('.')[-1] if right else ''
        if lt and rt:
            nl += [f"how {lt} relates to {rt}", f"join {lt} and {rt}", f"{lt} to {rt} relationship"]
        aliases = _uniq(aliases + nl)
        enrich = [
            f"Relationship {rid} ({'verified FK' if is_fk else 'inferred/documented relationship'}).",
            f"Left/source: {left} columns {left_cols}." if left else "",
            f"Right/target: {right} columns {right_cols}." if right else "",
            f"Join predicate/through: {via}." if via else "",
            f"Relationship type: {kind}.",
            f"Business/evidence: {evidence}" if evidence else "",
            f"Caveat: {caveat}" if caveat else "",
            f"Natural language variations: {' | '.join(nl)}" if nl else "",
            f"Retrieval aliases: {', '.join(aliases[:20])}.",
            f"Source: {src.get('source','')}" if src.get('source') else "",
        ]
        chunk.text = chunk.text.rstrip() + "\n\n" + "\n".join([e for e in enrich if e])
        chunk.metadata.table_names = _uniq(chunk.metadata.table_names + tables)
        chunk.metadata.related_objects = _uniq(chunk.metadata.related_objects + tables + [rid])
        chunk.metadata.relationship_ids = _uniq(chunk.metadata.relationship_ids + [rid])
        chunk.metadata.synonyms = _uniq(chunk.metadata.synonyms + aliases)
        chunk.metadata.concepts = _uniq(chunk.metadata.concepts + [rid, "relationship", "join path"])
        if src.get("source"):
            chunk.metadata.source_refs = _uniq(chunk.metadata.source_refs + [src.get("source")])
        return True

    def _enrich_join_path(self, cid: str, chunk: Chunk) -> bool:
        jpid = cid.replace("CHUNK-", "")
        src = self.jp_by_id.get(jpid)
        if not src:
            return False
        path = src.get("path", []) or []
        on = src.get("on", "")
        use = src.get("use", "")
        caveat = src.get("caveat", "")
        jtype = src.get("type", "")
        name = src.get("name", "")
        tables = _uniq([t for t in path if isinstance(t, str)])
        aliases = _uniq([jpid, name, "join path", "multi-table join", on, use] + tables)
        # natural language grounded in path/use
        nl = [f"join {' and '.join([t.split('.')[-1] for t in tables[:4]])}"]
        if "company" in use.lower() or "placement" in use.lower():
            nl.append("company-wise placement counts")
        if "student" in use.lower():
            nl.append("student placement records")
        if "branch" in use.lower():
            nl.append("branch-wise placement")
        aliases = _uniq(aliases + nl)
        enrich = [
            f"Join Path {jpid}: {name}.",
            f"Ordered path: {' -> '.join(tables)}." if tables else "",
            f"Join predicate(s): {on}." if on else "",
            f"Type: {jtype}." if jtype else "",
            f"Business use: {use}." if use else "",
            f"Caveat: {caveat}." if caveat else "",
            f"Natural language variations: {' | '.join(_uniq(nl))}.",
            f"Retrieval aliases: {', '.join(aliases[:25])}.",
            "Source: chatbot/database-knowledge-base/relationships/relationship_catalog.json; relationships/join_paths.md",
        ]
        chunk.text = chunk.text.rstrip() + "\n\n" + "\n".join([e for e in enrich if e])
        chunk.metadata.table_names = _uniq(chunk.metadata.table_names + tables)
        chunk.metadata.related_objects = _uniq(chunk.metadata.related_objects + tables + [jpid])
        chunk.metadata.join_path_ids = _uniq(chunk.metadata.join_path_ids + [jpid])
        chunk.metadata.synonyms = _uniq(chunk.metadata.synonyms + aliases)
        chunk.metadata.concepts = _uniq(chunk.metadata.concepts + [name, "join path", jpid, "multi-table"])
        chunk.metadata.source_refs = _uniq(chunk.metadata.source_refs + ["chatbot/database-knowledge-base/relationships/join_paths.md", "chatbot/database-knowledge-base/relationships/relationship_catalog.json"])
        return True
