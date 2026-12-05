"""Reproducible source-to-KB coverage matrix builder.

Enumerates every source item (rules, FK, IR, join paths, functions, intents),
maps each to its canonical production chunk ID, and measures discoverability
of that chunk with a source-grounded query (built ONLY from the item's own
source fields -- never from benchmark questions).

Modes measured per item (identical conditions, top-100, fresh index):
  bm25   -- lexical index only
  dense  -- embedding index only
  hybrid -- full RRF fusion without hints (baseline ranking)

Outputs (chatbot/evaluation/retrieval/):
  source_kb_coverage_matrix.csv
  source_kb_coverage_report.md

Run from the chatbot directory:
  python evaluation/retrieval/build_source_kb_coverage.py
"""
from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CHATBOT = REPO / "chatbot"
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from jiit_chatbot.retrieval import HybridRetriever  # noqa: E402
from jiit_chatbot.retrieval.enrichment import SourceEnricher  # noqa: E402
from jiit_chatbot.retrieval.config import RetrievalConfig  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
TOP_K = 100
KS = (20, 50, 100)


def build_items(enricher: SourceEnricher) -> list:
    """All source items with canonical chunk ids and source-grounded queries."""
    items = []

    # 1. Business rules (business_rules.md)
    for rid, r in sorted(enricher.rule_index.items()):
        query = r.get("name") or r.get("explanation", "")[:120]
        items.append({
            "type": "rule", "id": rid, "chunk_id": f"CHUNK-{rid}",
            "query": query,
            "source_file": "chatbot/database-knowledge-base/business_knowledge/business_rules.md",
            "key_fields": {"name": r.get("name"), "explanation": r.get("explanation"),
                           "applies_to": r.get("applies_to"), "source": r.get("source")},
            "required_fields": ["name", "explanation"],
        })

    # 2. Verified foreign keys (relationship_catalog.json)
    for fk in enricher.relationship_catalog.get("verified_foreign_keys", []):
        child, parent = fk.get("child", ""), fk.get("parent", "")
        query = f"join {child} and {parent}"
        items.append({
            "type": "verified_relationship", "id": fk.get("id"), "chunk_id": f"CHUNK-{fk.get('id')}",
            "query": query,
            "source_file": "chatbot/database-knowledge-base/relationships/relationship_catalog.json#verified_foreign_keys",
            "key_fields": {"child": child, "parent": parent,
                           "child_cols": fk.get("child_cols"), "parent_cols": fk.get("parent_cols"),
                           "evidence": fk.get("evidence")},
            "required_fields": ["child", "parent", "child_cols", "parent_cols", "evidence"],
        })

    # 3. Inferred relationships
    for ir in enricher.relationship_catalog.get("inferred_relationships", []):
        left = str(ir.get("left", "")).split(".")[0]
        right = str(ir.get("right", "")).split(".")[0]
        query = f"join {left} and {right} via {ir.get('via', '')}"
        items.append({
            "type": "inferred_relationship", "id": ir.get("id"), "chunk_id": f"CHUNK-{ir.get('id')}",
            "query": query,
            "source_file": "chatbot/database-knowledge-base/relationships/relationship_catalog.json#inferred_relationships",
            "key_fields": {"left": ir.get("left"), "right": ir.get("right"),
                           "via": ir.get("via"), "kind": ir.get("kind"),
                           "evidence": ir.get("evidence")},
            "required_fields": ["left", "right", "via", "kind", "evidence"],
        })

    # 4. Join paths
    for jp in enricher.relationship_catalog.get("join_paths", []):
        query = jp.get("name") or jp.get("use", "")
        items.append({
            "type": "join_path", "id": jp.get("id"), "chunk_id": f"CHUNK-{jp.get('id')}",
            "query": query,
            "source_file": "chatbot/database-knowledge-base/relationships/join_paths.md",
            "key_fields": {"name": jp.get("name"), "path": jp.get("path"),
                           "on": jp.get("on"), "use": jp.get("use"), "caveat": jp.get("caveat")},
            "required_fields": ["name", "path", "on", "use"],
        })

    # 5. Functions (function_catalog.json)
    for fn in enricher.function_catalog:
        query = fn.get("purpose") or f"what does {fn.get('name', '')} do"
        items.append({
            "type": "function", "id": fn.get("id"), "chunk_id": f"CHUNK-{fn.get('id')}",
            "query": query,
            "source_file": "chatbot/database-knowledge-base/functions/function_catalog.json",
            "key_fields": {"name": fn.get("name"), "purpose": fn.get("purpose"),
                           "returns": fn.get("returns"), "questions": fn.get("questions"),
                           "reads": fn.get("reads")},
            "required_fields": ["name", "purpose", "returns"],
        })

    # 6. Intents (intent_catalog.json)
    for intent in enricher.intent_catalog:
        query = (intent.get("questions") or [""])[0] or intent.get("name", "")
        items.append({
            "type": "intent", "id": intent.get("id"), "chunk_id": f"CHUNK-{intent.get('id')}",
            "query": query,
            "source_file": "chatbot/database-knowledge-base/business_knowledge/intent_catalog.json",
            "key_fields": {"name": intent.get("name"), "questions": intent.get("questions"),
                           "aliases": intent.get("aliases"), "tables": intent.get("tables")},
            "required_fields": ["name", "questions", "tables"],
        })

    return items


def rank_of(ids: list, chunk_id: str) -> int | None:
    try:
        return ids.index(chunk_id) + 1
    except ValueError:
        return None


def discovered_at_k(ranks: dict) -> str:
    best = min([r for r in ranks.values() if r is not None], default=None)
    if best is None:
        return "missing"
    for k in KS:
        if best <= k:
            return str(k)
    return "missing"


def main() -> None:
    t_start = time.perf_counter()
    cfg = RetrievalConfig()
    enricher = SourceEnricher(cfg.kb_root)

    retriever = HybridRetriever()
    retriever.initialize()
    all_ids = set(retriever.chunks_by_id.keys())

    items = build_items(enricher)
    rows = []
    for it in items:
        cid = it["chunk_id"]
        indexed = cid in all_ids

        bm25_rank = dense_rank = hybrid_rank = None
        hybrid_gate = ""
        if indexed:
            b = retriever.bm25.retrieve(it["query"], top_k=TOP_K)
            bm25_rank = rank_of([x[0] for x in b], cid)
            d = retriever.dense.retrieve(it["query"], top_k=TOP_K)
            dense_rank = rank_of([x[0] for x in d], cid)
            h = retriever.retrieve(it["query"], top_k=TOP_K, candidate_k=TOP_K)
            hybrid_rank = rank_of([sc.chunk.id for sc in h.chunks], cid)
            if h.is_rejected:
                hybrid_gate = (h.rejection_reason or "refused")[:80]

        ranks = {"bm25": bm25_rank, "dense": dense_rank, "hybrid": hybrid_rank}
        missing = []
        if not indexed:
            missing.append("chunk_not_in_index")
        if indexed and hybrid_gate:
            # Deterministic safety/refusal gate fired for this probe query;
            # NOT a discoverability failure (bm25/dense ranks still recorded).
            missing.append(f"hybrid_probe_gated:{hybrid_gate}")
        elif indexed and all(r is None for r in ranks.values()):
            missing.append("not_discoverable_in_top100")
        for f in it["required_fields"]:
            v = it["key_fields"].get(f)
            if v in (None, "", [], {}):
                missing.append(f"source_missing:{f}")

        rows.append({
            "source_type": it["type"],
            "source_id": it["id"],
            "chunk_id": cid,
            "indexed": "yes" if indexed else "no",
            "source_query": it["query"],
            "bm25_rank": bm25_rank if bm25_rank is not None else "",
            "dense_rank": dense_rank if dense_rank is not None else "",
            "hybrid_rank": hybrid_rank if hybrid_rank is not None else "",
            "best_rank": min([r for r in ranks.values() if r is not None], default=""),
            "discovered_at_k": discovered_at_k(ranks) if indexed else "missing",
            "missing_information": ";".join(missing),
            "source_file": it["source_file"],
        })

    # ---- CSV
    csv_path = EVAL_DIR / "source_kb_coverage_matrix.csv"
    fieldnames = ["source_type", "source_id", "chunk_id", "indexed", "source_query",
                  "bm25_rank", "dense_rank", "hybrid_rank", "best_rank",
                  "discovered_at_k", "missing_information", "source_file"]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    # ---- Markdown report
    types = ["rule", "verified_relationship", "inferred_relationship",
             "join_path", "function", "intent"]
    lines = ["# Source-to-KB Coverage Report", "",
             f"Generated by `python evaluation/retrieval/build_source_kb_coverage.py` "
             f"in {time.perf_counter() - t_start:.1f}s. Every row is one authoritative "
             f"source item mapped to its canonical production chunk. Discoverability "
             f"queries are built only from the item's own source fields (never from "
             f"benchmark questions). Ranks are best-of over {TOP_K} for each mode.", "",
             "| Source type | Items | Indexed | BM25@100 | Dense@100 | Hybrid@100 | Hybrid@20 | Missing |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    totals = {"n": 0, "idx": 0, "b": 0, "d": 0, "h": 0, "h20": 0, "miss": 0}
    for t in types:
        rs = [r for r in rows if r["source_type"] == t]
        n = len(rs)
        idx = sum(1 for r in rs if r["indexed"] == "yes")
        b = sum(1 for r in rs if r["bm25_rank"] not in ("", None) and int(r["bm25_rank"]) <= TOP_K)
        d = sum(1 for r in rs if r["dense_rank"] not in ("", None) and int(r["dense_rank"]) <= TOP_K)
        h = sum(1 for r in rs if r["hybrid_rank"] not in ("", None) and int(r["hybrid_rank"]) <= TOP_K)
        h20 = sum(1 for r in rs if r["hybrid_rank"] not in ("", None) and int(r["hybrid_rank"]) <= 20)
        miss = sum(1 for r in rs if r["missing_information"])
        for k, v in [("n", n), ("idx", idx), ("b", b), ("d", d), ("h", h), ("h20", h20), ("miss", miss)]:
            totals[k] += v
        lines.append(f"| {t} | {n} | {idx} | {b} | {d} | {h} | {h20} | {miss} |")
    lines.append(f"| **total** | **{totals['n']}** | **{totals['idx']}** | **{totals['b']}** | "
                 f"**{totals['d']}** | **{totals['h']}** | **{totals['h20']}** | **{totals['miss']}** |")

    # Missing / problems detail
    problems = [r for r in rows if r["missing_information"]]
    lines += ["", "## Items with missing information", ""]
    if problems:
        lines += ["| source_type | source_id | chunk_id | missing_information |",
                  "|---|---|---|---|"]
        for r in problems:
            lines.append(f"| {r['source_type']} | {r['source_id']} | {r['chunk_id']} | "
                         f"{r['missing_information']} |")
    else:
        lines.append("_None._")

    # Not hybrid-discoverable detail (excluding deterministic safety-gate probes)
    undis = [r for r in rows if r["indexed"] == "yes" and
             not r["missing_information"].startswith("hybrid_probe_gated") and
             (r["hybrid_rank"] in ("", None) or int(r["hybrid_rank"]) > TOP_K)]
    gated = [r for r in rows if r["missing_information"].startswith("hybrid_probe_gated")]
    lines += ["", f"## Indexed chunks not hybrid-discoverable at top-{TOP_K}", "",
              f"_{len(gated)} items were excluded here because the deterministic "
              f"safety/refusal gate blocked their probe query (see "
              f"`missing_information` in the CSV); their BM25/dense ranks are "
              f"still recorded and were counted in the table above only if within "
              f"top-{TOP_K} for those modes._", ""]
    if undis:
        lines += ["| source_type | source_id | bm25_rank | dense_rank | source_query |",
                  "|---|---|---:|---:|---|"]
        for r in undis:
            lines.append(f"| {r['source_type']} | {r['source_id']} | {r['bm25_rank'] or '-'} | "
                         f"{r['dense_rank'] or '-'} | {r['source_query'][:80]} |")
    else:
        lines.append("_None._")

    md_path = EVAL_DIR / "source_kb_coverage_report.md"
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({
        "csv": str(csv_path), "report": str(md_path),
        "items": totals,
        "problems": len(problems), "undiscoverable": len(undis),
        "elapsed_s": round(time.perf_counter() - t_start, 1),
    }, indent=2))


if __name__ == "__main__":
    main()
