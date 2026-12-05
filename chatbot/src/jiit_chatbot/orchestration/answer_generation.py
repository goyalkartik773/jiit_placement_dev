"""Answer generation: turn validated SQL results / retrieved knowledge into a
student-facing answer. Never fabricates; falls back to deterministic rendering
when the LLM is unavailable.
"""

from __future__ import annotations

import json
import re
from typing import Any, List, Optional

from jiit_chatbot.query_understanding.llm_classifier import LLMClassifier


def _llm(config_provider: Optional[Any] = None) -> Optional[LLMClassifier]:
    try:
        llm = LLMClassifier()
    except Exception:  # noqa: BLE001
        return None
    if not getattr(llm, "is_available", False):
        return None
    return llm


def _safe_complete(prompt: str) -> Optional[str]:
    llm = _llm()
    if llm is None:
        return None
    try:
        return llm.complete(prompt)
    except Exception:  # noqa: BLE001
        return None


def generate_sql_answer(
    question: str,
    session: Optional[str],
    schema: Optional[str],
    processed_result: Any,
    tables_used: List[str],
    columns_used: List[str],
    truncated: bool,
) -> str:
    """Render a SQL-backed answer. Uses the LLM only to phrase verified numbers."""
    # Build a deterministic fallback first.
    if getattr(processed_result, "success", False) is False:
        return (
            f"I could not retrieve the requested data for the {session or 'selected'} session: "
            f"{getattr(processed_result, 'error', 'execution failed')}."
        )
    rows = getattr(processed_result, "rows", []) or []
    row_count = getattr(processed_result, "row_count", len(rows))
    columns = getattr(processed_result, "columns", []) or []
    if getattr(processed_result, "empty", False) or row_count == 0:
        openness = re.search(
            r"\b(hiring|open|opening|openings|available|accepting|vacanc(?:y|ies))\b",
            question or "",
            re.IGNORECASE,
        )
        if openness and any("jobs" in table for table in tables_used):
            if re.search(r"\b(how\s+many|count|number\s+of)\b", question or "", re.IGNORECASE):
                return (
                    f"There are 0 open jobs in the {session or 'selected'} placement session. "
                    "A job counts as open only when its status is 'Active' and its deadline is in the future (R-01)."
                )
            return (
                f"No open jobs were found for the {session or 'selected'} placement session. "
                "A job counts as open only when its status is 'Active' and its deadline is in the future (R-01)."
            )
        return (
            f"No matching records were found for the {session or 'selected'} placement session."
        )

    # Compact evidence for the LLM.
    evidence_lines = []
    evidence_lines.append(f"Question: {question}")
    evidence_lines.append(f"Session: {session} (schema: {schema})")
    evidence_lines.append(f"Tables used: {', '.join(tables_used)}")
    evidence_lines.append(f"Columns used: {', '.join(columns_used)}")
    evidence_lines.append(f"Row count: {row_count} (truncated={truncated})")
    for row in rows[:20]:
        evidence_lines.append("ROW: " + json.dumps(row, default=str))
    evidence = "\n".join(evidence_lines)

    prompt = (
        "You are the JIIT placement chatbot. Answer the student's question using ONLY "
        "the verified database result below. Do not invent numbers, companies, or records. "
        "If the result was truncated, say so. Keep the answer to 2-4 sentences and include "
        "the academic session.\n\n"
        "UNIT RULE: public.jobs.package is stored in INR (annual CTC), not LPA. Convert to "
        "LPA by dividing by 100000 before calling it LPA; never append 'LPA' to a raw INR "
        "value. hist.stats_summary/hist.stats_branches package fields are already LPA. "
        "If a result column is already named *_lpa, report it as LPA directly.\n\n"
        + evidence
        + "\n\nAnswer:"
    )
    text = _safe_complete(prompt)
    if text and text.strip():
        cleaned = text.strip()
        if not cleaned.startswith(("{", "[", "```")):
            return cleaned
    # Deterministic fallback.
    if row_count == 1 and len(columns) <= 4:
        row = rows[0]
        parts = [f"{col}={row.get(col)}" for col in columns]
        return f"For the {session} session: " + ", ".join(parts) + "."
    return f"Found {row_count} record(s) for the {session} placement session."


def _sanitize_rag_context(retrieval_context: str) -> str:
    """Convert chunk-formatted retrieval context into readable plain evidence."""
    if not retrieval_context:
        return ""
    text = retrieval_context.replace("\r\n", "\n")
    lines: List[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        if low.startswith("### relevant placement database context"):
            continue
        if line.startswith("#### [") and "CHUNK-" in line:
            continue
        if line.startswith("- **"):
            if any(low.startswith(p) for p in ["- **domain**:", "- **related objects**:", "- **status**:", "- **verification**:"]):
                continue
            line = re.sub(r"^-\s*\*\*([^*]+)\*\*:\s*", "", line)
        line = line.lstrip("#").strip()
        if line.startswith("|"):
            continue
        line = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        line = re.sub(r"\s+", " ", line).strip()
        # Remove internal identifiers/noise but keep meaning.
        line = re.sub(r"\bCHUNK-[A-Za-z0-9\-]+\b", "", line)
        line = re.sub(r"\bINT-\d+\s*[:\-]?\s*", "", line)
        line = re.sub(r"\bJP-\d+\s*[:\-]?\s*", "", line)
        line = re.sub(r"\bR-\d+\s*[—-]\s*", "", line)
        line = re.sub(r"\b(query_intent|table_definition|join_path|business_rule|function_definition|general_documentation)\b", "", line, flags=re.I)
        line = re.sub(r"\s+", " ", line).strip(" -:;|")
        if not line:
            continue
        low2 = line.lower()
        if any(low2.startswith(p) for p in ["domain:", "status:", "related objects:", "path:", "join predicate", "type:", "use cases:", "function public.", "function hist."]):
            continue
        if any(p in low2 for p in ["join predicate", "ordered path", "path: public.", "path: hist.", "signature:"]) or "→" in line or "->" in line:
            continue
        # Drop catalog metadata sentences, keep human-readable descriptions/rules.
        if low2.startswith("example questions:") or low2.startswith("aliases:") or low2.startswith("tables:") or low2.startswith("columns:"):
            continue
        if "example questions:" in low2:
            line = line.split("Example questions:")[0].split("example questions:")[0].strip(" -:;|")
        if "aliases:" in low2:
            line = re.split(r"\bAliases:", line, maxsplit=1, flags=re.I)[0].strip(" -:;|")
        line = re.sub(r"\s+", " ", line).strip()
        if len(line) < 30:
            continue
        # Avoid leaking raw catalog phrasing that is not student-friendly.
        if line.lower().startswith("intent ") or line.lower().startswith("join path "):
            line = re.sub(r"^(intent|join path)\s+", "", line, flags=re.I).strip(" -:;|")
        if len(line) < 30:
            continue
        lines.append(line)
    seen = set()
    cleaned: List[str] = []
    for line in lines:
        key = " ".join(line.lower().split())
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned.append(line[:320])
        if len(cleaned) >= 12:
            break
    return "\n".join(cleaned)


def generate_rag_answer(question: str, retrieval_context: str, session: Optional[str]) -> str:
    """Render a knowledge-backed answer from retrieved context only."""
    clean_context = _sanitize_rag_context(retrieval_context)
    if not clean_context:
        return "I could not find verified placement information for this question."
    prompt = (
        "You are the JIIT placement chatbot. Answer using ONLY the verified knowledge "
        "below. Write a direct, human-readable answer for a student. Do not mention chunk IDs, "
        "domains, related objects, retrieval metadata, or internal labels. Do not invent facts. "
        "If the context does not contain the answer, say so clearly. Keep to 2-4 sentences.\n\n"
        f"Question: {question}\nSession: {session or 'unspecified'}\n\nVerified knowledge:\n{clean_context}\n\nAnswer:"
    )
    text = _safe_complete(prompt)
    if text and text.strip():
        cleaned = text.strip()
        if not cleaned.startswith(("{", "[", "```")) and "CHUNK-" not in cleaned.upper():
            return cleaned
    # Deterministic fallback: concise readable summary.
    snippets: List[str] = []
    for line in clean_context.splitlines():
        norm = re.sub(r"\s+", " ", line.strip())
        if len(norm) < 40:
            continue
        if any(x in norm.lower() for x in ["example questions", "aliases:", "tables:", "columns:", "intent ", "query_intent"]):
            continue
        snippets.append(norm[:240].rstrip(" ,;:"))
        if len(snippets) >= 2:
            break
    if snippets:
        prefix = f"For the {session} placement session, " if session else ""
        return prefix + " ".join(snippets)
    return "I could not find verified placement information for this question."


def generate_hybrid_answer(
    question: str,
    session: Optional[str],
    sql_answer: str,
    rag_context: str,
) -> str:
    if not rag_context or not rag_context.strip():
        return sql_answer
    prompt = (
        "Combine the database result and the verified knowledge below into one coherent "
        "answer. Do not invent facts. Keep to 3-5 sentences and include the academic session.\n\n"
        f"Question: {question}\nSession: {session}\n\nDatabase result:\n{sql_answer}\n\n"
        f"Verified knowledge:\n{rag_context.strip()[:2000]}\n\nAnswer:"
    )
    text = _safe_complete(prompt)
    if text and text.strip():
        return text.strip()
    return sql_answer


__all__ = ["generate_sql_answer", "generate_rag_answer", "generate_hybrid_answer"]
