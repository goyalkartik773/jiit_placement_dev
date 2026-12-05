# Chatbot Knowledge Map

> **Deployment status:** the chatbot (`ChatController`, `Services/Chatbot`, `Models/Chatbot`) is **untracked / working-tree only** at inspection and is **not served in production**. This map documents the implemented design and the data boundaries it is built on, so it is ready when the chatbot is deployed.

What the data can answer, which function/endpoint answers it, and where the answer must be qualified. This map is derived from the live functions and the chatbot's own scope contract (`ChatbotCapabilities`), not from assumptions about placement cells in general.

---

## 1. Canonical definitions (use these, not colloquial ones)

| Term | Definition in this system | Source |
|------|---------------------------|--------|
| **Placed student** | a row in `job_placed_students` — one student attributed to one job, rebuilt by the v2 sync | `fn_api_sync_offer_students_v2` |
| **Offer** | an extracted offer batch in `offers` (company, role, CTC, date), belonging to one email | `offers` |
| **Offer student** | a student named inside an offer (`offer_students`), the *input* to the mapping | `offer_students` |
| **Selected / hired** | the same as placed, i.e. mapped; "selected" is not a separate state | `job_placed_students` |
| **Shortlisted** | a `shortlist_events` + `shortlist_students` record, not a placement | `shortlist_*` |
| **Open job** | `jobs.status = 'Active'` **and** `deadline` not passed | `fn_api_select_jobs_v1` |
| **Package** | `jobs.package` (numeric, LPA) for postings; `offers.ctctotal` (rupees) or `offers.ctcraw` (text) for offers | both |
| **Placement percentage** | placed heads ÷ cohort heads, computed in branch stats | `fn_api_select_branch_stats_v1` |
| **Season** | `202627` (live) or `202526` (archive) — never combined | routing layer |
| **Year of selection** | the **offer-mail arrival date** (`emails.received_at`), not the academic year | per capability contract |

Two independent notions of "count" exist and must not be mixed:

* **mappings** — `job_placed_students` (one per job+student pair; a student with two jobs counts twice);
* **students** — distinct roll numbers (a student counts once regardless of offers).

Always state which one an answer uses.

---

## 2. Question → source matrix

| Question family | Intent | Primary function / endpoint | Key fields | Mandatory qualifications |
|-----------------|--------|-----------------------------|-----------|--------------------------|
| Is company X hiring? What are its open drives? | Hiring | `fn_api_select_jobs_v1` → `/api/jobs` | `company`, `status`, `deadline`, `jobprofile` | "open" = Active + future deadline; catalogue is 15-min fresh |
| What is the package/deadline for X? | Job facts | `fn_api_select_jobdetail_v1` → `/api/jobs/{id}` | `package`, `deadline`, `location`, `jobdescription` | package may be absent (`packageinfo` text instead) |
| Which jobs pay above N LPA? | Jobs by package | `fn_api_select_jobs_v1` (filter) | `package` | `package` is numeric; postings without a number cannot match |
| Am I eligible for X? | Eligibility | `EligibilityEvaluator` + `jobeligibilities` / courses / genders | `level`, `criteria`, `coursename`, `gender` | only stored criteria; no backlog/graduation-year rule exists |
| Compare eligibility across companies | Compare | same as above | — | say when a criterion is not recorded rather than assuming it passes |
| How many students did X select? | Selections | `fn_api_select_company_placements_v1` / `fn_api_select_placed_students_v1` | `placedstudents`, `students[]` | as-of last sync; count is mappings, not necessarily unique heads |
| How many were selected in 2025? | Selections by year | company rollup + `emails.received_at` bucketing | `firstplacedat`, `lastplacedat` | year = mail arrival year, not academic year — flag it |
| Overall placement statistics | Stats | `fn_api_select_branch_stats_v1` → `/api/placements/branch-stats` | `branches`, `totals`, `distribution`, `timeline` | quote batch + generated-at; median is per-head |
| Branch-wise stats | Stats | same | `branches[]` | branch resolution uses `student_branch_campus` then roll mapper |
| Look up a student / roll number | Students | `fn_api_select_student_search_v1` → `/api/placements/students` | `rollno`, `studentname`, `offers[]` | public directory fields only; email is exposed by this endpoint |
| Latest notices / shortlists | Notices | `fn_api_select_notices_v1`, `fn_api_select_email_notices_v1` | `subject`, `classification`, `receivedat` | canonical emails only |
| Show the job/brochure link | Documents | `fn_api_select_jobdetail_v1` + `/api/jobs/{jobId}/documents/{documentId}` | document metadata | link only; contents are never read |
| What happened in 2025-26? | Historical | `fn_hist_overview_v1`, `fn_api_hist_*` with `season=202526` | archive headline, roster | archive is a frozen snapshot; never mixed with live |

---

## 3. Answerability matrix

Legend: **Y** verified and exposable · **P** partial / must be qualified · **N** not available.

| Topic | Answerable | Why / limit |
|-------|:---------:|-------------|
| Company list, roles, packages, deadlines | **Y** | `jobs` + child catalogue |
| Open vs closed drives | **Y** | `status` + `deadline` |
| Eligibility from CGPA/class XII/course/gender | **Y** | stored marks + deterministic rules |
| Eligibility from backlog / graduation year | **N** | no such columns or criteria exist anywhere |
| Number placed at a company | **P** | mappings; may count a student more than once across jobs; as-of last sync |
| Number of unique students placed | **Y** | `student_search` dedups by roll |
| Placement percentage / median / average / highest | **Y** | branch stats (per-head, cohort-based) |
| Branch-wise and campus-wise split | **P** | campus inferred from roll or recorded cell; some rolls unresolved |
| Offer CTC details | **P** | recorded fields only (`ctctotal` / `ctcraw` / basis / stipend); no breakdown |
| Interview dates / rounds | **P** | only what the email recorded (`shortlist_events.interview_dates`, `funnel_counts`) |
| Shortlist status per student | **P** | shortlist rows exist, but absence of a row does **not** prove rejection |
| Application status per student | **N** | no application table; the system only records outcomes found in mail |
| Why a student was rejected | **N** | no per-student rejection reason is stored |
| Number of applicants / competition ratio | **N** | not recorded |
| Job description text | **Y** | `jobs.jobdescription` |
| Document contents (PDF text) | **N** | documents are links only; the chatbot is forbidden from reading them |
| Historical 2025-26 headline and roster | **Y** | `hist` schema, season-scoped |
| Cross-season comparison | **P** | two separate calls; the backend never unions them |
| Admin/worker/run/credential data | **N** | out of scope by design |
| GA4 traffic metrics | **N** | separate admin surface, not in chatbot scope |
| Predictions ("will I get placed") | **N** | not a data question; must be refused |
| Contact details of the placement cell | **N** | not stored in these tables |

---

## 4. Answer construction rules

1. **State the as-of time** for any placement count (the mapping is rebuilt every 10 minutes).
2. **State the unit** — "X mappings" vs "X unique students".
3. **Name the season** when the question is ambiguous; default live, and say so.
4. **Year questions** use the offer-mail arrival year (`emails.received_at`); say "calendar year of the offer mail" and do not silently translate "2025-26" into it.
5. **Eligibility** — list the criteria used and mark any criterion that could not be evaluated. Never assume a missing criterion is satisfied.
6. **Package** — quote the number and its basis (LPA for postings; CTC/stipend for offers). If only `packageinfo` text exists, quote the text and say it is unstructured.
7. **Openings** — `Active` **and** `deadline >= now`; a past deadline means closed even if the status still says Active.
8. **Company names** — resolve through `fn_norm_company_v1`; if several display names collapse to one key, say which one was used.
9. **Absence of evidence** — "no record" ≠ "did not happen". Say "no record in the placement data".
10. **Never** present a computed count as a prediction or infer missing rows.

---

## 5. Worked question patterns

These show the correct retrieval path, not canned answers.

| User asks | Do this | Then qualify |
|-----------|---------|-------------|
| "How many students did Amazon select?" | `company_placements` for `Amazon`; read `placedstudents` | mappings vs unique heads; as-of time |
| "How many in 2025?" | same + filter `placedat`/offer-mail year | calendar year of mail |
| "Which companies are hiring for CSE?" | `jobs` where status Active, deadline future, courses contain CSE | course matching is normalised; a missing course list means "not restricted", not "CSE" |
| "Am I eligible with CGPA 7?" | evaluator over all live jobs | list unmet criteria; say which inputs were missing |
| "Compare Amazon and Infosys eligibility" | two job-detail reads | per-criterion table; do not average criteria |
| "What's the median package?" | branch stats `totals.medianpackage` | per-head, cohort-based, season |
| "Show me roll 22XXXXXX" | student search | public fields; email is exposed |
| "What happened in 2025-26?" | `season=202526` historical endpoints | frozen snapshot; do not merge with live |
| "Any notices about shortlists?" | notices + email notices, `type`/classification | canonical mail only; a missing notice is not proof |
| "Send me the brochure" | job documents metadata | link only; contents unavailable |

---

## 6. Known ambiguities the chatbot must surface

| Ambiguity | Correct handling |
|-----------|------------------|
| "Placements" | could mean mappings or unique students — ask or state both |
| "2025" vs "2025-26" | the data buckets by mail arrival year; explain the difference |
| "Package" | posting package vs offer CTC; they can disagree |
| "Selected" | mapped placement only; shortlist is separate |
| Company name variants | normalised key; mention the canonical name used |
| Multiple offers for one student | stats use one best package per head; company counts may count the student at each company |
| Missing `jobskills` | skills data is absent — say so |
| Empty legacy table | `studentplacements` is empty; never use it as a source |
| Campus | inferred from roll; unresolved rolls are reported as unknown |
| Live vs archive | never mix; route explicitly |

---

## 7. Guaranteed data sources (from `/api/chat/capabilities`)

The chatbot is allowed to read exactly:

* `fn_api_select_jobs_v1` — job listings, eligibility marks, documents;
* `fn_api_select_jobdetail_v1` — one job with courses/genders/skills/flow;
* `fn_api_select_company_placements_v1` — company rollup and placed counts;
* `fn_api_select_placed_students_v1` — per-job roster with offer-mail dates;
* `fn_api_select_branch_stats_v1` — analytics figures and reporting period;
* `fn_api_select_email_notices_v1` / `fn_api_select_email_notice_detail_v1` — public email notices;
* `fn_api_select_notices_v1` — portal notices;
* `fn_api_select_student_search_v1` — public student directory;
* constant read-only SQL using `fn_norm_company_v1`, distinct courses/genders/company names.

It may **not** read `admin_*`, `gmail*`, `emailextractions`, `emails` bodies, audit logs, GA4, or any credential. Those restrictions are enforced in `ChatbotDataAccess`, not merely by prompt.
