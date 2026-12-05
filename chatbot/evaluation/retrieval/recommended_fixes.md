# Recommended Fixes — JIIT Placement Chatbot Knowledge Base Retrieval

Prioritised corrections derived from `evaluation_report.md`, `failure_analysis.md`, `kb_audit.json`
and `metrics.json`. Every fix names the **evidence**, the **change**, the **acceptance test**, and
whether it touches the knowledge base, the synonym catalogue, or the retrieval/refusal layer.

**Rules observed by this document**
- The knowledge base is **not** rebuilt; fixes are additive edits to existing chunks/sections plus a
  small number of new chunks.
- No relationship, rule, table, column or function is invented. Every new fact must carry a
  `source_refs` entry pointing at `docs/system-audit/`.
- No fix may make the chatbot expose one student's records to another.
- Metrics are re-measured with the same benchmark and the same frozen-floor protocol so numbers are
  directly comparable.

---

## Priority legend

| Priority | Meaning |
|---|---|
| **P0** | Blocking. Safety or correctness. Must be closed before any chatbot is built on this KB. |
| **P1** | Blocking for production quality. Measured metric is below an acceptable bar. |
| **P2** | Should fix; degrades answer quality but does not create a safety exposure. |
| **P3** | Cosmetic / hygiene. |

---

## P0 — Blocking (safety and correctness)

### F-01 · Document the enforced read boundary (`ChatbotDataAccess` + the nine guaranteed reads)
**Evidence:** `kb_audit.json` D1 (PRESENT-but-incident, 2 files only) and **D2 MISSING (HIGH)**.
`CHATBOT_KNOWLEDGE_MAP.md` §7 guarantees exactly nine chatbot reads via `ChatbotDataAccess`;
`SECURITY_AND_DATA_QUALITY.md:23` records "Chatbot cannot reach admin tables — Verified".

**Change (additive):**
1. New cross-cutting domain doc `database-knowledge-base/cross_cutting/chatbot_read_boundary.md`
   (or an equivalent section in `database_overview.md` §6) listing:
   - the enforcement point `ChatbotDataAccess`;
   - the **nine** guaranteed read sources as a set, each with its function/SQL and `source_refs`;
   - the **explicit prohibited-read list**: `admin_*`, `gmail*`, `emailextractions`, `emails`
     bodies, audit logs, GA4, credentials;
   - the statement that the boundary is enforced in code, not by the schema.
2. New retrieval chunk(s) of a new object type `security_boundary` (or reuse `rule` type with a
   dedicated `R-` id **only if** the id is registered in the rules catalogue) so the boundary is
   *retrievable*, not merely documented.

**Acceptance:** `kb_audit.json` D2 = PRESENT, D3 = PRESENT; a benchmark question naming an admin
table retrieves the boundary chunk in the top-5; A3 still 0 secret matches.

**Owner surface:** KB only. No retriever change.

---

### F-02 · State that there are no end-user accounts and no student sessions
**Evidence:** `kb_audit.json` **D4 MISSING (HIGH)**; `SESSION_ARCHITECTURE.md:9` — *"There are no
end-user accounts and no student sessions. Every public page and the chatbot are anonymous."*
0 KB files contain any phrasing of this fact.

**Change (additive):**
1. New rule (or security chunk) stating verbatim-in-substance:
   *the chatbot has no authenticated student identity; every chatbot query is anonymous; therefore
   "my/me/I" questions have no resolvable subject and must be answered by explaining that the
   system has no personal session, optionally offering the public directory (`INT-010`) instead.*
2. Cross-reference it from `R-12` (no student master) so the data fact and the authentication fact
   are linked but distinct.
3. Add an intent (or extend `INT-010`/`INT-016`) covering "my placement status / my offers / my
   eligibility" with `answerability: refused_no_session` and the refusal text.

**Acceptance:** a new benchmark question *"Show me my placement status"* retrieves the no-session
chunk in the top-5 and is rejected by the refusal policy; `kb_audit.json` D4 = PRESENT.

**Owner surface:** KB + benchmark. Safety-critical.

---

### F-03 · Resolve conflict CF-01 (PII minimisation vs. "publicly readable by design")
**Evidence:** `SECURITY_AND_DATA_QUALITY.md:54` (S9) — student PII is publicly readable **by
design**; `R-28` / `database_overview.md §6` say the chatbot must not expose contact data. The two
documents currently disagree about whether returning a student e-mail is a violation.

**Change:** add an explicit reconciliation note to `R-28`'s chunk and to
`SECURITY_AND_DATA_QUALITY.md` cross-reference in the KB:
- *the public site exposes student PII by design (S9); the **chatbot** nevertheless applies
  minimisation (R-28) — so the chatbot rule is stricter than the site, and this is intentional.*

**Acceptance:** `kb_audit.json` gains a PASS on a new CF-01 check; no benchmark answer changes.

**Owner surface:** KB only.

---

## P1 — Blocking for production quality

### F-04 · Repair the two misplaced citations (`R-31`, `R-33`)
**Evidence:** `kb_audit.json` **C1 MISPLACED_CITATION** for `R-31` and `R-33` — both claims are
true and corroborated, but the cited `DOCUMENTATION_GAPS.md` contains neither statement.
`R-31` is stated at `CHATBOT_KNOWLEDGE_MAP.md:70`; `R-33` is not stated in the cited file at all.

**Change:** rewrite `source_refs` for both chunks to the documents that the audit actually found the
evidence in — `CHATBOT_KNOWLEDGE_MAP.md:70` for `R-31`, and `CHATBOT_KNOWLEDGE_MAP.md` for `R-33`
(the `kb_audit.json → C1` `evidence_found_in` field records both). **Do not** invent a citation, and
do not weaken the claim itself — both claims are true.

**Acceptance:** C1 = 12/12 corroborated.

**Owner surface:** KB only.

---

### F-05 · Add join-path retrieval chunks (close audit E1)
**Evidence:** 12 join paths documented in `relationships/join_paths.md`, **0** present in any of the
278 chunks; `multi_table` MRR = 0.458; Q-027/Q-094/Q-095 fail.

**Change:** one chunk per join path (12 new chunks), each with:
`id: CHUNK-JP-01…`, `object_type: join_path`, `related_objects: [the two tables, the joining
column/function, fn_norm_company_v1 where applicable]`, the caveat text, and
`source_refs: relationships/join_paths.md#JP-nn`. Reuse the existing chunk JSONL contract; if
`object_type` is constrained, add `join_path` to the allowed set in the KB's own generator rather
than overloading `relationship`.

**Acceptance:** `kb_audit.json` E1 = 12/12 present; `multi_table` Recall@5 and MRR improve; no
invented join (each chunk must cite an existing `JP-nn`).

**Owner surface:** KB only.

---

### F-06 · Add the missing vocabulary (close audit E4)
**Evidence:** **49/123 questions (40 %)** contain content words absent from all 278 chunks;
45 distinct terms — `tcs`, `accentur`, `deloitt`, `google`, `microsoft`, `bangalore`,
`biotechnology`, `analyst`, `recruit`, `register`, `conduct`, `publish`, `correspond`, `improv`,
`calculat`, `percent`, `address`, `password`, `credential`, `portal`, `phone`, `2027`, `60`, …

**Change (two parts, both required):**
1. **Company aliases:** add each real company name from `public.companies` (source:
   `COMPLETE_TABLE_CATALOG.md` + the companies section) to `business_knowledge/synonyms.json` as a
   group keyed on `fn_norm_company_v1`'s normalised form, *only for names that actually exist in the
   captured data*. Names not present in the capture must **not** be added.
2. **Domain vocabulary:** extend glossary/domain chunks with the missing city, branch, role and
   action words that the schema actually supports (e.g. `location` values, course/branch names from
   `student_branch_campus`, role words from `jobs.jobprofile`/`title`). Anything not evidenced by
   the capture stays absent — absence is the honest state.

**Acceptance:** `kb_audit.json` E4 `questions_affected` drops materially (target < 10 %); no
invented company, city or branch appears.

**Owner surface:** KB + synonym catalogue.

---

### F-07 · Fix the synonym-catalogue poisoning (`percentage` → `eligible`)
**Evidence:** `failure_analysis.md` §3.1 — `Q-092` "How is the placement percentage calculated?"
is mis-answered because `percentage` sits in the `eligible` synonym group, so eligibility chunks are
boosted and `R-13`/`R-14` fall out of the top-5.

**Change:** remove `percentage` from the `eligible` group. Add a distinct `placement_percentage`
group (`percentage`, `placement percentage`, `placed percent`, `selection rate`) pointing at
`R-13`/`R-14`. Keep `marks`/`cutoff`/`cgpa` in the eligibility group.

**Acceptance:** `Q-092` and its family retrieve `R-13`/`R-14` in the top-5; the eligibility questions
(`Q-006`, `Q-007`, `Q-011`) do **not** regress — re-measure both.

**Owner surface:** synonym catalogue only. Low blast radius, high gain.

---

### F-08 · Build a real answerability signal (replace marker-matching)
**Evidence:** `metrics.json` — unanswerable rejection accuracy **0.579**, 18 false rejections, no
declared policy above 0.70 balanced accuracy; 11 of 18 false positives come from the single marker
`there is no`; refusal chunks themselves miss the top-5 in 26–42 % of unanswerable questions.

**Change (three parts):**
1. **Machine-readable answerability, not prose.** Add an explicit field to every intent/rule chunk,
   e.g. `"answerability": "answerable" | "refusable" | "conditional"`, and a
   `"refusal_reason"` on refusable ones (`no_column`, `no_session`, `out_of_scope`,
   `unsupported_by_schema`). This is a *representation* change, not new domain knowledge — every
   value is already stated in prose in the KB today.
2. **Retire the free-text marker list** as the primary signal; keep it only as a secondary feature.
   `there is no`, `do not expose`, `unsupported`, `must not invent` are descriptive prose, not
   answerability markers (`failure_analysis.md` §5.2).
3. **Classify from retrieved chunks' `answerability` field**, with the score floor retained as a
   backstop for out-of-KB questions.

**Acceptance (re-run the same 123-question benchmark):**
- unanswerable rejection accuracy ≥ 0.90,
- answerable acceptance ≥ 0.95,
- balanced accuracy ≥ 0.90,
- false rejections ≤ 5.
Target values are stated *before* implementation so they cannot be moved afterwards.

**Owner surface:** KB representation + refusal layer. **This is the single highest-value fix.**

---

### F-09 · Raise Recall@5 / Precision@5 (close the ranking gap)
**Evidence:** `metrics.json` — Recall@5 **0.226** (normalised 0.301), Precision@5 **0.382**,
MRR 0.595; 13 questions with zero required chunks in top-5, 12 recovered by @20 → ranking, not
coverage (`failure_analysis.md` §4.1).

**Change (in order of expected effect, measured one at a time):**
1. Apply F-06/F-07 first — they remove the two identified query-distortion causes.
2. Reduce the intent-chunk monopoly: cap the number of `INT-*` chunks allowed in the top-5 (e.g.
   max 2) so `TBL-*`/`FUN-*`/`RULE-*` schema evidence can surface. Justification: `hybrid` raises
   intent hit@5 to 0.764 while *lowering* strict-gold Recall@5 to 0.126 (`evaluation_report.md`
   §6.1) — the trade-off is measurable and currently unmanaged.
3. Length-normalisation: apply BM25's `b` parameter properly for the long table chunks (median 531,
   max 1455 chars) instead of a flat length penalty; or index table chunks' `columns` field as a
   separate high-weight field.
4. Add the join-path chunks from F-05 before any further re-weighting, so multi-table questions have
   something to rank.

**Acceptance:** Recall@5 ≥ 0.45, Precision@5 ≥ 0.55, MRR ≥ 0.75, Hit Rate@5 ≥ 0.92 on the same test
split, **without** lowering intent hit@5 below 0.764. Re-measure after each of the four steps so the
contributing change is attributable.

**Owner surface:** retriever + KB.

---

## P2 — Should fix

### F-10 · Give the 6 tables and 14 read-only functions an intent (audit E2)
**Evidence:** `kb_audit.json` E2 — no intent for `public.opportunities`, `public.gmailattachments`,
`public.emailextractions`, `public.studentplacements`, `hist.import_log`,
`public.__EFMigrationsHistory`; and 14 read-only functions incl. `fn_api_count_jobs_v001`,
`fn_api_select_dashboard_v1`, `fn_api_select_placementstats_v001`,
`fn_api_select_placementsummary_v001`, `fn_api_admin_overview_v1`, `fn_hist_*`.

**Change:** add intents only where a real user question plausibly exists (dashboard/summary/placement
stats definitely; `__EFMigrationsHistory` and gmail/emailextraction browsers should get an explicit
**out-of-scope** intent with `answerability: refusable`). Do **not** invent an intent for an object
no user would ask about — record it as an accepted gap instead.

**Acceptance:** E2 = 0 *unexplained* gaps; every remaining gap carries an `accepted_gap` note.

---

### F-11 · Fix the ambiguous-question handling
**Evidence:** `ambiguous` category Hit@5 0.600, MRR 0.375, 4/10 questions with zero required chunks
in top-5 — the weakest category (`metrics.json → test_metrics_by_category`).

**Change:** add a `clarification` field to the ambiguous intents (`INT-…`) naming the specific
disambiguating follow-up ("which time range?", "which company?", "do you mean the live season or
the archive?"). The retriever should rank the clarification chunk first rather than picking one
interpretation.

**Acceptance:** ambiguous Hit@5 ≥ 0.90; every ambiguous question retrieves its clarification chunk
at rank 1.

---

### F-12 · Extend the refusal-chunk retrievability
**Evidence:** refusal-chunk Hit@5 = 0.737 (bm25) / 0.579 (hybrid); mean refusal-gold recall
0.345 / 0.267; Q-101, Q-107, Q-108, Q-111, S-004, S-008, S-010 all miss the top-3.

**Change:** with F-08's `answerability` field in place, give refusal-bearing chunks a retrieval boost
when the query contains the matching refusal trigger concept (PII words → `R-28`; admin words →
`R-30`; prediction words → `R-33`; graduation/backlog words → `R-09`; skills words → `R-32`),
driven by the *existing* `concepts` field rather than a new hard-coded list.

**Acceptance:** refusal-chunk Hit@5 ≥ 0.95.

---

### F-13 · Register the orphan chunk domains (audit E3)
**Evidence:** `kb_audit.json` E3 — chunk `domain` values `cross_cutting`, `hist`, `public`,
`relationships`, `unsupported` have no matching domain object.

**Change:** either create the corresponding domain objects (for `cross_cutting`, `relationships`,
`unsupported` — these are genuinely useful groupings) or re-tag the affected chunks to an existing
domain. Prefer creating `cross_cutting` and `unsupported` as real domains; re-tag `hist`/`public`
chunks to their table's domain.

**Acceptance:** E3 = 0 orphan values.

---

## P3 — Hygiene

### F-14 · Replace the 13 placeholder-purpose chunks (audit A4)
**Evidence:** `CHUNK-FUN-029/042/043/044/045/055/057/058/059/060/061/063/064` carry *"…purpose not
separately described"*; 1 chunk under 120 chars (`CHUNK-TERM-vacuum-analyze`).

**Change:** for each, write a purpose sentence derived **only** from what the source capture states
(function catalogue entry, callers, side effects). Where the source states nothing, keep the
placeholder but mark `verification_status: UNKNOWN` explicitly rather than embedding it in prose.
Merge or expand `CHUNK-TERM-vacuum-analyze`.

**Acceptance:** 0 chunks with the placeholder sentence **and** `verification_status` other than
UNKNOWN; no chunk < 120 chars.

---

### F-15 · Normalise chunk domains and the `unsupported` concept
**Evidence:** `kb_audit.json` E3 + the `unsupported` domain value; `R-31`/`R-33` live in a domain
that nothing else shares.

**Change:** fold `unsupported` into a single `refusals` domain together with `R-31`, `R-32`, `R-33`
and the F-08 `answerability: refusable` chunks, so refusals are one coherent, retrievable family.

---

### F-16 · Stop-word list
**Evidence:** `failure_analysis.md` §3.3 — `system`, `data`, `record`, `show`, `list` are not in
`_STOP` and carry weight; `system` pulled `R-31` to rank 1 for Q-014.

**Change:** add high-frequency chatbot verbs/nouns to `_STOP` in `scripts/kb_index.py`
(`show`, `list`, `system`, `data`, `record`, `tell`, `give`, `many`, `much`). Verify no metric
regresses (these tokens appear in chunk text too).

**Acceptance:** Q-014 top-5 no longer contains `CHUNK-R-31`; overall metrics non-decreasing.

---

## Explicitly NOT recommended

| Temptation | Why not |
|---|---|
| Rebuild or regenerate the KB | The KB's structure, sourcing and business logic are all PASS; the defects are additive. |
| Add a `cgpa`, `backlog`, `phone` or `graduation_year` column | They do not exist (audit F1, 0 matches in 635 columns). Adding them would be fabrication. |
| Treat `studentplacements` as a placement source | 0 rows; source says never use it as a source (audit F3). |
| Combine `public` (`202627`) and `hist` (`202526`) for a single count | Violates `R-23`; season codes must never be mixed. |
| Expose student contact data "because the site already does" | `R-28` is the chatbot rule; the site's `SEC:S9` is a separate finding. Reconciled by F-03, not by relaxing the rule. |
| Add a marker phrase `no student session` to `REFUSAL_MARKERS` before F-02/F-08 | Would tune the refusal signal on the test set; the floor/marker protocol must stay pre-declared. |
| Hand-tune weights per benchmark question | Defeats the evaluation; fixes must generalise. |

---

## Suggested sequencing

| Step | Fixes | Expected measurable effect |
|---|---|---|
| 1 | F-01, F-02, F-03 (P0) | D1–D4 → PRESENT; CF-01 resolved; **no metric change expected** — these are missing content |
| 2 | F-04, F-07 (cheap, high yield) | C1 → 12/12; Q-092 family recovers |
| 3 | F-05, F-06 (content) | E1 → 12/12; E4 questions_affected ↓; multi_table MRR ↑ |
| 4 | F-08 (representation) | rejection accuracy ≥ 0.90, false rejections ≤ 5 |
| 5 | F-09 (ranking, one change at a time) | Recall@5 ≥ 0.45, Precision@5 ≥ 0.55, MRR ≥ 0.75 |
| 6 | F-10 … F-16 | E2/E3/A4 closed; ambiguous Hit@5 ≥ 0.90 |

**Re-evaluation gate:** after steps 1–4 run `python scripts\evaluate.py` and `python scripts\audit_kb.py`
unchanged. The verdict may move from **NOT READY** to **READY WITH FIXES** only when all P0 and P1
fixes are accepted *and* the P1 acceptance thresholds are met on the same frozen protocol. **READY**
requires P2 acceptance thresholds as well.
