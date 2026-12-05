"""Join-path retrieval evaluation for the 15 documented multi-table cases.

Scope: the 15 test-split `multi_table` benchmark questions (the benchmark's
own join-path denominator, untouched). For each case we evaluate whether the
retriever surfaces ALL required relationship chunks (from
`expected_relationships`) with their documented join predicates, within the
canonical final depth (top-20).

Strict success (per case):
  - every required relationship chunk (CHUNK-FK-* / CHUNK-IR-*) is retrieved
    within top-20, AND
  - the retrieved chunk text carries the documented predicate:
      FK -> child_cols/parent_cols column names appear
      IR -> the `via` expression appears

Reported per case and per mode (baseline = fresh HybridRetriever without
hints; qi = full Query Understanding pipeline with soft hints), plus a root
cause for every failure:
  - candidate_missing: chunk not in the candidate pool (top-160 probe)
  - rank_failure: in candidate pool but not in final top-20
  - predicate_missing: retrieved but predicate text absent
  - qi_gate: QI refusal/ambiguity prevented retrieval

Outputs: chatbot/evaluation/retrieval/join_path_evaluation.{json,md}
Run: python evaluation/retrieval/evaluate_join_paths.py   (from chatbot/)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CHATBOT = REPO / "chatbot"
sys.path.insert(0, str(CHATBOT))
sys.path.insert(0, str(CHATBOT / "src"))

from jiit_chatbot.retrieval import HybridRetriever  # noqa: E402
from jiit_chatbot.retrieval.config import RetrievalConfig  # noqa: E402
from jiit_chatbot.retrieval.enrichment import SourceEnricher  # noqa: E402
from jiit_chatbot.query_understanding.router import QueryRouter  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
FINAL_K = 20
CANDIDATE_K = 160  # canonical default: max(40, top_k*8) for top_k=20


def load_cases():
    bench = json.loads((EVAL_DIR / "benchmark_questions.json").read_text(encoding="utf-8"))
    return [q for q in bench["questions"]
            if q.get("category") == "multi_table" and q["split"] == "test"]


def predicate_terms(rel_id: str, enricher: SourceEnricher) -> list:
    """Documented predicate material that must appear in the chunk text."""
    fk = enricher.fk_by_id.get(rel_id)
    if fk:
        return [str(c) for c in (fk.get("child_cols") or []) + (fk.get("parent_cols") or [])]
    ir = enricher.ir_by_id.get(rel_id)
    if ir and ir.get("via"):
        return [str(ir["via"])]
    return []


def main() -> None:
    t0 = time.perf_counter()
    cfg = RetrievalConfig()
    enricher = SourceEnricher(cfg.kb_root)
    cases = load_cases()

    retriever = HybridRetriever()
    retriever.initialize()
    all_ids = set(retriever.chunks_by_id.keys())
    router = QueryRouter(retriever=retriever)
    router.initialize()

    jp_catalog = enricher.relationship_catalog.get("join_paths", [])

    results = []
    for q in cases:
        required = [f"CHUNK-{r}" for r in q.get("expected_relationships", [])]
        indexed = {r: (r in all_ids) for r in required}

        # Grounded JP mapping: catalog path fully contained in expected tables.
        exp_tables = set(q.get("expected_tables", []))
        mapped_jps = [jp["id"] for jp in jp_catalog
                      if set(jp.get("path") or []) <= exp_tables]

        predicates = {r: predicate_terms(r, enricher) for r in required}

        def evaluate(ids, label, pool_ids=None, *, required=required, predicates=predicates):
            """Strict check on `ids` (final depth); pool_ids (default=ids) used
            only to attribute candidate_missing vs rank_failure."""
            top = ids[:FINAL_K]
            pool = set(pool_ids if pool_ids is not None else ids)
            per_rel = {}
            all_ok = True
            for r in required:
                rank = (ids.index(r) + 1) if r in ids else None
                pool_rank = (pool_ids.index(r) + 1) if (pool_ids and r in pool_ids) else None
                in_top = rank is not None and rank <= FINAL_K
                pred_ok = None
                if in_top:
                    text = retriever.chunks_by_id[r].text if r in retriever.chunks_by_id else ""
                    terms = predicates[r]
                    pred_ok = all(t.lower() in text.lower() for t in terms) if terms else True
                ok = bool(in_top and pred_ok)
                all_ok = all_ok and ok
                per_rel[r] = {"rank": rank, "pool_rank": pool_rank, "in_top20": in_top,
                              "predicate_present": pred_ok,
                              "in_candidate_pool": r in pool}
            # root cause
            if all_ok:
                cause = None
            elif any(not v["in_candidate_pool"] for v in per_rel.values()):
                absent = [r for r, v in per_rel.items() if not v["in_candidate_pool"]]
                cause = (f"candidate_missing: {absent} not in candidate pool "
                         f"(probed to depth {len(pool_ids or ids)})")
            elif any(not v["in_top20"] for v in per_rel.values()):
                late = [f"{r}@pool{v['pool_rank']}" for r, v in per_rel.items()
                        if not v["in_top20"]]
                cause = f"rank_failure: {late} beyond top-{FINAL_K}"
            else:
                nopred = [r for r, v in per_rel.items() if v["predicate_present"] is False]
                cause = f"predicate_missing: {nopred}"
            return {"mode": label, "success": all_ok, "per_relationship": per_rel,
                    "root_cause": cause, "top20": top,
                    "jp_chunks_in_top20": [c for c in top if c.startswith("CHUNK-JP-")]}

        # --- baseline: fresh retriever, no hints, canonical depth/pool
        base_res = retriever.retrieve(q["question"], top_k=FINAL_K, candidate_k=CANDIDATE_K)
        base_ids = [sc.chunk.id for sc in base_res.chunks]
        # candidate probe (deeper) for root-cause attribution
        base_probe = retriever.retrieve(q["question"], top_k=CANDIDATE_K, candidate_k=CANDIDATE_K)
        base_probe_ids = [sc.chunk.id for sc in base_probe.chunks]

        # --- qi: full pipeline with soft hints
        ctx = router.process_query(q["question"], frontend_session="2026-27",
                                   top_k=FINAL_K, candidate_k=CANDIDATE_K)
        qi_ids = list(ctx.retrieved_chunk_ids)
        qi_probe_ctx = router.process_query(q["question"], frontend_session="2026-27",
                                            top_k=CANDIDATE_K, candidate_k=CANDIDATE_K)
        qi_probe_ids = list(qi_probe_ctx.retrieved_chunk_ids)

        base = evaluate(base_ids, "baseline", pool_ids=base_probe_ids)
        base["final_top20"] = base_ids
        base["candidate_probe_depth"] = len(base_probe_ids)

        qi = evaluate(qi_ids, "qi", pool_ids=qi_probe_ids)
        qi["final_top20"] = qi_ids
        qi["candidate_probe_depth"] = len(qi_probe_ids)
        if ctx.is_refusal:
            qi["root_cause"] = f"qi_gate: refusal ({ctx.refusal_reason})"
            qi["success"] = False
        elif ctx.ambiguity.is_ambiguous and not qi_ids:
            qi["root_cause"] = "qi_gate: ambiguity clarification, no retrieval by design"
            qi["success"] = False
        elif ctx.ambiguity.is_ambiguous:
            qi["root_cause"] = (qi.get("root_cause") or "") + " (+qi ambiguity clarification active)"

        results.append({
            "question_id": q["id"],
            "question": q["question"],
            "expected_tables": q.get("expected_tables", []),
            "mapped_join_paths": mapped_jps,
            "required_relationships": required,
            "indexed": indexed,
            "baseline": base,
            "qi": qi,
        })

    n = len(results)
    summary = {
        "cases": n,
        "baseline_strict_success": sum(1 for r in results if r["baseline"]["success"]),
        "qi_strict_success": sum(1 for r in results if r["qi"]["success"]),
        "baseline_root_causes": {},
        "qi_root_causes": {},
    }
    for r in results:
        for mode, key in (("baseline_root_causes", "baseline"), ("qi_root_causes", "qi")):
            c = r[key]["root_cause"] or "success"
            kind = c.split(":")[0]
            summary[mode][kind] = summary[mode].get(kind, 0) + 1

    out = {
        "definition": {
            "cases": "15 test-split multi_table benchmark questions (benchmark untouched)",
            "strict_success": (f"all required relationship chunks in final top-{FINAL_K} AND "
                               "documented predicate material present in chunk text"),
            "final_k": FINAL_K, "candidate_k": CANDIDATE_K,
            "modes": {"baseline": "fresh HybridRetriever, no hints",
                      "qi": "full Query Understanding pipeline, soft hints"},
        },
        "summary": summary,
        "cases": results,
        "generated_by": "evaluation/retrieval/evaluate_join_paths.py",
        "elapsed_s": round(time.perf_counter() - t0, 1),
    }
    (EVAL_DIR / "join_path_evaluation.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- Markdown
    lines = ["# Join-Path Evaluation (15 documented cases)", "",
             f"Strict success: all required relationship chunks (from `expected_relationships`) "
             f"retrieved within top-{FINAL_K} **and** their documented join predicates present "
             f"in the retrieved chunk text. Candidate pool {CANDIDATE_K} for root-cause probes.", "",
             "| Mode | Strict success | Rate |", "|---|---:|---:|",
             f"| baseline | {summary['baseline_strict_success']}/{n} | "
             f"{summary['baseline_strict_success']/n:.1%} |",
             f"| qi | {summary['qi_strict_success']}/{n} | "
             f"{summary['qi_strict_success']/n:.1%} |", "",
             "## Root causes", "",
             "| Case | Mapped JP | Baseline | QI |", "|---|---|---|---|"]
    for r in results:
        b = "OK" if r["baseline"]["success"] else (r["baseline"]["root_cause"] or "fail")
        q_ = "OK" if r["qi"]["success"] else (r["qi"]["root_cause"] or "fail")
        lines.append(f"| {r['question_id']} | {', '.join(r['mapped_join_paths']) or '-'} | "
                     f"{b} | {q_} |")
    lines += ["", "## Baseline root-cause counts", ""]
    for k, v in sorted(summary["baseline_root_causes"].items()):
        lines.append(f"- {k}: {v}")
    lines += ["", "## QI root-cause counts", ""]
    for k, v in sorted(summary["qi_root_causes"].items()):
        lines.append(f"- {k}: {v}")
    (EVAL_DIR / "join_path_evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
