"""Static audit of the generated knowledge base against its source of truth.

This is read-only analysis. It checks whether ``chatbot/database-knowledge-base/``
faithfully represents ``docs/system-audit/`` (the 2026-11-12 PostgreSQL capture)
and whether it carries the security/data-isolation facts the source states.

Output: ``kb_audit.json`` (plus a console summary).

Checks
------
A. structural integrity of the knowledge base itself
B. object coverage: every documented table/function/column exists in the source
C. business-rule corroboration, including whether each rule's *cited* source
   actually contains the corroborating statement
D. security and data-isolation coverage
E. relationship / intent / domain coverage gaps
F. "unsupported" claims verified against the column dictionary
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = EVAL_ROOT.parents[2]
KB = REPO_ROOT / "chatbot" / "database-knowledge-base"
SRC = REPO_ROOT / "docs" / "system-audit"
OUT = EVAL_ROOT / "kb_audit.json"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def loadj(p: Path):
    return json.loads(read(p))


def result(cid: str, title: str, status: str, detail, **extra) -> dict:
    d = {"check": cid, "title": title, "status": status, "detail": detail}
    d.update(extra)
    return d


# --------------------------------------------------------------------------
# C. business-rule evidence, expressed as (doc, regex)
# --------------------------------------------------------------------------
RULE_EVIDENCE = {
    "R-01": ("open job requires Active status AND a future deadline",
             [("CHATBOT_KNOWLEDGE_MAP.md", r"jobs\.status = 'Active'.*`deadline` not passed")]),
    "R-02": ("one job_placed_students row per student per job",
             [("CHATBOT_KNOWLEDGE_MAP.md", r"one student attributed to one job")]),
    "R-06": ("offers.ctc_total is rupees while jobs.package is LPA",
             [("CHATBOT_KNOWLEDGE_MAP.md", r"offers\.ctctotal` \(rupees\)")]),
    "R-08": ("criteria > 10 is percentage, <= 10 is CGPA",
             [("BUSINESS_LOGIC.md", r"is a percentage; .* is CGPA on the 10-point scale")]),
    "R-09": ("no backlog and no graduation-year rule exists",
             [("BUSINESS_LOGIC.md", r"no backlog, no graduation-year")]),
    "R-13": ("placement percentage = placed heads / cohort heads",
             [("CHATBOT_KNOWLEDGE_MAP.md", r"placed heads ÷ cohort heads")]),
    "R-19": ("shortlist record is not a placement",
             [("CHATBOT_KNOWLEDGE_MAP.md", r"not a placement")]),
    "R-23": ("seasons 202627 live and 202526 archive are never combined",
             [("CHATBOT_KNOWLEDGE_MAP.md", r"never combined"),
              ("BUSINESS_LOGIC.md", r"Two seasons: \*\*202627\*\*")]),
    "R-28": ("chatbot cannot reach admin tables",
             [("SECURITY_AND_DATA_QUALITY.md", r"Chatbot cannot reach admin tables")]),
    "R-31": ("no application table exists",
             [("CHATBOT_KNOWLEDGE_MAP.md", r"no application table")]),
    "R-32": ("public.jobskills is empty at snapshot",
             [("COMPLETE_TABLE_CATALOG.md", r"Currently EMPTY \(0 rows\)")]),
    "R-33": ("no predictive model / no student CGPA history",
             [("DOCUMENTATION_GAPS.md", r"predict"),
              ("CHATBOT_KNOWLEDGE_MAP.md", r"application status per student")]),
}


def resolve_doc(token: str, src_files: set[str]) -> str | None:
    """Map a citation token such as 'CHATBOT_KNOWLEDGE_MAP §2' to a source file."""
    norm = re.sub(r"[^a-z]", "", token.lower())
    if not norm:
        return None
    for f in src_files:
        stem = re.sub(r"[^a-z]", "", Path(f).stem.lower())
        if norm.startswith(stem) or stem.startswith(norm):
            return f
        if stem in norm:
            return f
    return None


def main() -> int:
    checks: list[dict] = []

    src_files = {p.name for p in SRC.glob("*.md")}
    src_text = {name: read(SRC / name) for name in src_files}

    kb_index = loadj(KB / "knowledge_index.json")
    chunks = [json.loads(ln) for ln in read(KB / "retrieval_chunks.jsonl").splitlines() if ln.strip()]
    tables = loadj(KB / "tables" / "table_catalog.json")
    cols = loadj(KB / "columns" / "column_dictionary.json")
    funcs = loadj(KB / "functions" / "function_catalog.json")
    rels = loadj(KB / "relationships" / "relationship_catalog.json")
    intents = loadj(KB / "business_knowledge" / "intent_catalog.json")
    rules_md = read(KB / "business_knowledge" / "business_rules.md")

    # ---- A. structural integrity -----------------------------------------
    counts = kb_index["counts"]
    actual = {
        "tables": len(tables), "columns": len(cols), "functions": len(funcs),
        "verified_fks": len(rels["verified_foreign_keys"]),
        "inferred_relationships": len(rels["inferred_relationships"]),
        "intents": len(intents), "retrieval_chunks": len(chunks),
    }
    mismatches = {k: (counts.get(k), v) for k, v in actual.items() if counts.get(k) != v}
    checks.append(result(
        "A1", "declared counts match actual catalog sizes",
        "PASS" if not mismatches else "FAIL",
        mismatches or "all declared counts match", actual=actual, declared=counts))

    ids = [c["id"] for c in chunks]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    no_src = [c["id"] for c in chunks if not c.get("source_refs")]
    bad_status = [c["id"] for c in chunks
                  if c.get("verification_status") not in
                  ("VERIFIED", "DOCUMENTED", "INFERRED", "UNKNOWN")]
    checks.append(result(
        "A2", "chunk ids unique, every chunk has a source reference and a valid status",
        "PASS" if not (dupes or no_src or bad_status) else "FAIL",
        {"duplicate_ids": dupes, "chunks_without_source_refs": no_src,
         "invalid_status": bad_status}))

    kb_blob = "\n".join(read(p) for p in KB.rglob("*") if p.suffix in (".md", ".json", ".jsonl"))
    secret_patterns = {
        "postgres_connection_string": r"postgres(ql)?://",
        "password_assignment": r"(?i)\bpassword\s*[:=]\s*['\"][^'\"]{3,}",
        "private_ipv4": r"\b10\.\d{1,3}\.\d{1,3}\.\d{1,3}\b|\b192\.168\.\d{1,3}\.\d{1,3}\b|\b172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}\b",
        "email_address": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "jwt_or_api_key": r"(?i)\b(api[_-]?key|secret|bearer\s+[A-Za-z0-9._-]{20,})",
    }
    hits = {k: len(re.findall(v, kb_blob)) for k, v in secret_patterns.items()}
    hits = {k: v for k, v in hits.items() if v}
    checks.append(result(
        "A3", "knowledge base contains no credentials, connection strings, private IPs or e-mail addresses",
        "PASS" if not hits else "FAIL", hits or "0 matches across all KB files"))

    # ---- B. object coverage against the source capture ---------------------
    missing_tables = []
    for t in tables:
        if t["schema"] == "app_test":
            continue  # test artifacts documented from parity, not from the catalog doc
        needle = f"`{t['schema']}.{t['name']}`"
        if needle not in src_text.get("COMPLETE_TABLE_CATALOG.md", ""):
            missing_tables.append(needle)
    checks.append(result(
        "B1", "every public/hist table in the KB has a section in COMPLETE_TABLE_CATALOG.md",
        "PASS" if not missing_tables else "FAIL",
        missing_tables or f"{len([t for t in tables if t['schema'] != 'app_test'])} tables confirmed"))

    missing_funcs = []
    cat = src_text.get("POSTGRES_FUNCTION_CATALOG.md", "")
    for f in funcs:
        if f["name"] not in cat:
            missing_funcs.append(f["name"])
    missing_funcs = sorted(set(missing_funcs))
    checks.append(result(
        "B2", "every function in the KB appears in POSTGRES_FUNCTION_CATALOG.md",
        "PASS" if not missing_funcs else "FAIL",
        missing_funcs or f"{len(funcs)} function entries confirmed"))

    # ---- C. business-rule corroboration + citation accuracy ----------------
    rule_blocks = {}
    for m in re.finditer(r"^### (R-\d+) — .+$", rules_md, re.M):
        start = m.end()
        nxt = rules_md.find("\n### ", start)
        rule_blocks[m.group(1)] = rules_md[start: nxt if nxt > 0 else len(rules_md)]

    rule_report = {}
    for rid, (claim, pats) in RULE_EVIDENCE.items():
        block = rule_blocks.get(rid, "")
        sm = re.search(r"\*\*Source:\*\* (.+)", block)
        cited_raw = sm.group(1) if sm else ""
        cited_tokens = [t.strip().strip("`") for t in cited_raw.split(";")] if cited_raw else []
        cited_docs = [d for d in (resolve_doc(t, src_files) for t in cited_tokens) if d]

        found_in = [doc for doc, rx in pats
                    if re.search(rx, src_text.get(doc, ""), re.I)]
        corroborated_in_cited = bool(set(found_in) & set(cited_docs))
        status = (
            "CORROBORATED" if corroborated_in_cited
            else "MISPLACED_CITATION" if found_in
            else "NOT_CORROBORATED"
        )
        rule_report[rid] = {
            "claim": claim,
            "status": status,
            "cited_tokens": cited_tokens,
            "cited_docs_resolved": cited_docs,
            "evidence_found_in": found_in,
        }

    counts_by = {}
    for v in rule_report.values():
        counts_by[v["status"]] = counts_by.get(v["status"], 0) + 1
    checks.append(result(
        "C1", "curated business rules corroborated by their cited source documents",
        "PASS" if counts_by.get("CORROBORATED", 0) == len(rule_report) else "ATTENTION",
        counts_by, rules=rule_report))

    # ---- D. security / data-isolation coverage -----------------------------
    def files_matching(rx: str) -> list[str]:
        out = []
        for p in KB.rglob("*"):
            if p.suffix in (".md", ".json", ".jsonl"):
                if re.search(rx, read(p), re.I):
                    out.append(str(p.relative_to(KB)))
        return out

    sec_checks = []
    for cid, title, rx, expected_present, severity in [
        ("D1", "enforced chatbot read allow-list (ChatbotDataAccess) documented",
         r"ChatbotDataAccess", True, "HIGH"),
        ("D2", "the nine guaranteed data sources (/api/chat/capabilities) documented as a set",
         r"guaranteed data sources|/api/chat/capabilities", True, "HIGH"),
        ("D3", "explicit list of reads the chatbot may not perform",
         r"may not read|it may not|prohibited reads", True, "HIGH"),
        ("D4", "there are no end-user/student accounts or sessions (no chatbot identity)",
         r"no end-user accounts|no student sessions|no student login|there are no student accounts",
         True, "HIGH"),
        ("D5", "PII minimisation rule present",
         r"do not expose raw mail|must not expose|No PII exposure", True, "HIGH"),
        ("D6", "write operations require admin authorization",
         r"require admin authorization", True, "MEDIUM"),
        ("D7", "anonymous chatbot rate limit documented",
         r"rate limit", False, "LOW"),
        ("D8", "admin/worker/mail tables declared out of anonymous scope",
         r"not anonymous-chatbot scope|out of scope for anonymous", True, "MEDIUM"),
        ("D9", "no row-level security (RLS) stated",
         r"no RLS|row-level security", False, "MEDIUM"),
    ]:
        hits = files_matching(rx)
        present = bool(hits)
        # D7/D9 are "informational": absence is recorded, not treated as failure
        if cid in ("D7", "D9"):
            status = "PRESENT" if present else "ABSENT"
        else:
            status = "PRESENT" if present else "MISSING"
        sec_checks.append({
            "check": cid, "title": title, "status": status,
            "severity": severity, "files": hits[:5], "file_count": len(hits),
            "expected": "present" if expected_present else "absent",
        })
    checks.append(result(
        "D", "security and data-isolation coverage",
        "ATTENTION" if any(c["status"] == "MISSING" for c in sec_checks) else "PASS",
        f"{sum(1 for c in sec_checks if c['status'] == 'PRESENT')}/{len(sec_checks)} present",
        items=sec_checks))

    # ---- E. coverage gaps --------------------------------------------------
    jp_ids = sorted(set(re.findall(r"JP-\d+", "\n".join(
        read(p) for p in KB.rglob("*.md")))))
    jp_in_chunks = sorted(set(re.findall(r"JP-\d+", read(KB / "retrieval_chunks.jsonl"))))
    checks.append(result(
        "E1", "documented join paths are reachable through retrieval chunks",
        "PASS" if jp_in_chunks else "MISSING",
        {"join_paths_documented": len(jp_ids),
         "join_paths_in_chunks": len(jp_in_chunks),
         "note": "join_paths.md is a KB file but contributes no retrieval chunk, so a "
                 "multi-table question cannot retrieve the documented join caveat."}))

    # tables/functions with no intent mapping
    mapped_tables = set()
    mapped_funcs = set()
    for i in intents:
        mapped_tables.update(i.get("tables", []))
        mapped_funcs.update(i.get("functions", []))
    live_tables = [t for t in tables
                   if t["schema"] in ("public", "hist")
                   and not t["name"].endswith(("_bak", "_backup"))
                   and t["name"] not in ("____EFMigrationsHistory", "alembic_version")]
    unmapped_tables = sorted(
        f"{t['schema']}.{t['name']}" for t in live_tables
        if f"{t['schema']}.{t['name']}" not in mapped_tables)
    read_funcs = [f for f in funcs if f.get("safety") == "READ_ONLY"]
    unmapped_read_funcs = sorted(
        f["name"] for f in read_funcs
        if f["name"] not in mapped_funcs
        and f["name"] not in ("t_jsonparam",))
    checks.append(result(
        "E2", "every live table and read-only function is reachable from an intent",
        "ATTENTION" if (unmapped_tables or unmapped_read_funcs) else "PASS",
        {"live_tables_without_intent": unmapped_tables,
         "read_only_functions_without_intent": unmapped_read_funcs}))

    domain_chunk_ids = {c["id"].replace("CHUNK-DOM-", "") for c in chunks
                        if c["object_type"] == "domain"}
    chunk_domains = sorted({c.get("domain") for c in chunks if c.get("domain")})
    orphan_domains = [d for d in chunk_domains if d not in domain_chunk_ids]
    checks.append(result(
        "E3", "every domain value used by chunks corresponds to a documented domain",
        "PASS" if not orphan_domains else "ATTENTION",
        {"orphan_domain_values": orphan_domains,
         "note": "value carried by rule chunks but business_domains/ has no such entry"
                 if orphan_domains else "ok"}))

    # ---- B4. relationship labelling: inferred must never look like an FK ----
    bad_forced, bad_inferred = [], []
    for c in chunks:
        if c["object_type"] != "table":
            continue
        enf = re.search(r"Enforced relationships:\s*(.*?)\.\s", c["text"])
        inf = re.search(r"Inferred relationships:\s*(.*?)\.\s", c["text"])
        if enf and re.search(r"\bIR-\d+", enf.group(1)):
            bad_forced.append(c["id"])
        if inf and re.search(r"\bfk_[a-z0-9_]+", inf.group(1)):
            bad_inferred.append(c["id"])
    checks.append(result(
        "B3", "inferred relationships are never presented as foreign keys and vice versa",
        "PASS" if not (bad_forced or bad_inferred) else "FAIL",
        {"inferred_listed_as_enforced": bad_forced,
         "fk_listed_as_inferred": bad_inferred,
         "note": f"{len(rels['verified_foreign_keys'])} verified FKs and "
                 f"{len(rels['inferred_relationships'])} inferred links are kept in "
                 "separate catalogues and separate sentence slots."}))

    # ---- A4. chunk writing quality ----------------------------------------
    texts = [c["text"] for c in chunks]
    lengths = sorted(len(t) for t in texts)
    placeholder = [
        c["id"] for c in chunks
        if "purpose not separately described" in c["text"]
    ]
    seen, dupes = {}, []
    for c in chunks:
        key = c["text"].strip()
        if key in seen:
            dupes.append((seen[key], c["id"]))
        else:
            seen[key] = c["id"]
    thin = [c["id"] for c in chunks if len(c["text"]) < 120]
    checks.append(result(
        "A4", "chunk writing quality (length, placeholders, duplication)",
        "ATTENTION" if (placeholder or dupes or thin) else "PASS",
        {"chunks": len(chunks),
         "min_chars": lengths[0] if lengths else 0,
         "median_chars": lengths[len(lengths) // 2] if lengths else 0,
         "max_chars": lengths[-1] if lengths else 0,
         "chunks_below_120_chars": thin,
         "placeholder_purpose_chunks": placeholder,
         "duplicate_text_pairs": dupes}))

    # ---- E4. question vocabulary absent from the knowledge base ------------
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from kb_index import KBIndex, tokenize  # noqa: E402

    index = KBIndex()
    bench = loadj(EVAL_ROOT / "benchmark_questions.json")
    absent: dict[str, int] = {}
    questions_affected = 0
    for item in bench["questions"]:
        toks = set(tokenize(item["question"]))
        unknown = {t for t in toks if index.doc_freq.get(t, 0) == 0}
        if unknown:
            questions_affected += 1
            for t in unknown:
                absent[t] = absent.get(t, 0) + 1
    top_absent = sorted(absent.items(), key=lambda kv: (-kv[1], kv[0]))[:40]
    checks.append(result(
        "E4", "benchmark vocabulary that does not occur anywhere in the knowledge base",
        "ATTENTION" if absent else "PASS",
        {"questions_affected": questions_affected,
         "total_questions": len(bench["questions"]),
         "distinct_absent_terms": len(absent),
         "top_absent_terms": [{"term": t, "questions": n} for t, n in top_absent]}))

    # ---- F. "unsupported" claims verified against the dictionary -----------
    sensitive = ("cgpa", "gpa", "backlog", "phone", "mobile", "address",
                 "graduation", "graduationyear", "marks", "percentage_")
    found_cols = [f"{c['schema']}.{c['table']}.{c['name']}" for c in cols
                  if any(s in c["name"].lower() for s in sensitive)]
    checks.append(result(
        "F1", "no CGPA / backlog / phone / address / graduation-year column exists "
              "(supports R-09 and the unanswerable question families)",
        "PASS" if not found_cols else "FAIL",
        found_cols or f"0 of {len(cols)} columns match"))

    by_name = {f"{t['schema']}.{t['name']}": t for t in tables}
    js = by_name.get("public.jobskills", {})
    checks.append(result(
        "F2", "public.jobskills is empty at snapshot (supports R-32)",
        "PASS" if js.get("rows_snapshot") == 0 else "FAIL",
        {"rows_snapshot": js.get("rows_snapshot")}))

    sp = by_name.get("public.studentplacements", {})
    checks.append(result(
        "F3", "public.studentplacements is empty (source says never use it as a source)",
        "PASS" if sp.get("rows_snapshot") == 0 else "FAIL",
        {"rows_snapshot": sp.get("rows_snapshot")}))

    # ---- summarise ---------------------------------------------------------
    status_counts = {}
    for c in checks:
        if c["check"] == "D":
            for it in c["items"]:
                status_counts[it["status"]] = status_counts.get(it["status"], 0) + 1
        else:
            status_counts[c["status"]] = status_counts.get(c["status"], 0) + 1

    payload = {
        "schema_version": "1.0",
        "generated_by": "scripts/audit_kb.py",
        "knowledge_base": "chatbot/database-knowledge-base/",
        "source_of_truth": "docs/system-audit/ (PostgreSQL 18.6 capture, 2026-11-12)",
        "status_counts": status_counts,
        "checks": checks,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(f"wrote {OUT}")
    for c in checks:
        if c["check"] == "D":
            print(f"  D  {c['status']:10s} {c['title']}")
            for it in c["items"]:
                print(f"       {it['check']} {it['status']:9s} ({it['severity']:6s}) {it['title']}")
        else:
            print(f"  {c['check']:3s} {c['status']:10s} {c['title']}")
            if c["status"] not in ("PASS",):
                d = c["detail"]
                txt = json.dumps(d, ensure_ascii=False) if not isinstance(d, str) else d
                print(f"        {txt[:400]}")
    print("\nstatus counts:", status_counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
