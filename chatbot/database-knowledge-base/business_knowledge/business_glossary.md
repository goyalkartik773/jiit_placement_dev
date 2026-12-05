# Business Glossary & Synonyms

Definitions are source-grounded. Synonyms are language aids, not schema aliases. The caution column is part of the definition: it tells the chatbot where a naive interpretation would be wrong.

| Term | Definition | Related objects | Synonyms | Caution / source |
|---|---|---|---|---|
| **placement / placed** | A row in job_placed_students: a job+student mapping produced by the offer sync. Not the same as a shortlist, an offer, or a unique student head. | `job_placed_students`, `job_placed_students.job_id`, `job_placed_students.student_roll_no` | selected, hire, placed | CHATBOT_KNOWLEDGE_MAP §1 |
| **mapping** | One job+student pair in job_placed_students. A student with two jobs has two mappings but is one unique head. | `job_placed_students` | selection, record | CHATBOT_KNOWLEDGE_MAP §1 |
| **unique student / head** | DISTINCT student_roll_no among placements. A student counts once regardless of the number of offers. | `job_placed_students.student_roll_no` | student count, unique placed | CHATBOT_KNOWLEDGE_MAP §1 |
| **offer** | An offer batch extracted from a placement email, with company/role/CTC fields. One offer can name several students in offer_students. | `offers`, `offer_students` | offer letter, CTC | schema; BUSINESS_LOGIC §6 |
| **open job** | status='Active' AND deadline in the future. A status-only filter is not sufficient. | `jobs.status`, `jobs.deadline` | open, hiring, active drive | CHATBOT_KNOWLEDGE_MAP §2 |
| **package (job)** | jobs.package numeric value in INR (annual CTC), not LPA; divide by 100000 for LPA. Not the same as offers.ctc_total (rupees). | `jobs.package` | salary, LPA, CTC | CHATBOT_KNOWLEDGE_MAP §2 |
| **CTC** | Offer total compensation from offers.ctc_total (rupees) or ctc_raw text; basis is in ctc_basis. jobs.package is also INR; divide it by 100000 for LPA. | `offers.ctc_total`, `offers.ctc_raw`, `offers.ctc_basis` | package, compensation | CHATBOT_KNOWLEDGE_MAP §2 |
| **eligibility** | Stored level+criteria+courses+gender rules evaluated deterministically by the backend. Missing criteria are unknown, not pass. | `jobeligibilities`, `jobeligibilitycourses`, `jobgenders` | eligible, cutoff, CGPA | BUSINESS_LOGIC §7 |
| **CGPA vs percentage** | criteria <= 10 is CGPA; > 10 is percentage; 0 means no bar. The same numeric column carries both units. | `jobeligibilities.criteria` | CGPA, percentage, cutoff | BUSINESS_LOGIC §7 |
| **shortlist** | A company's announced shortlist/rejection event and its students. A shortlist is not a placement. | `shortlist_events`, `shortlist_students` | shortlisted, interview list | BUSINESS_LOGIC §6 |
| **funnel / round count** | Per-round aggregate counts extracted from a mail (funnel_counts). Not per-student progress. | `funnel_counts` | rounds, funnel | schema; inferred semantics |
| **notice** | A placement-cell announcement in notices. Not a placement and not necessarily an email. | `notices` | announcement, notice board | fn_api_select_notices_v1 |
| **canonical email** | The representative email of a duplicate/revision cluster (is_canonical=true). Only these are surfaced by the email-notice browser. | `emails.is_canonical`, `emails.dedup_of`, `emails.revision_of` | dedup, main mail | CHATBOT_KNOWLEDGE_MAP §3 |
| **opportunity** | An extracted event/job opportunity from mail, with event_type/stages/eligibility/links. Not the same as a jobs catalogue row. | `opportunities` | event, competition, opportunity | schema |
| **student event** | A normalized per-student outcome event (placed/shortlisted/rejected) with a status and date. The vocabulary is not exhaustive. | `student_placement_events` | outcome, event | schema; inferred vocabulary |
| **branch/campus lookup** | student_branch_campus resolves a roll to branch/campus/batch. It is a lookup, not a complete student master. | `student_branch_campus` | branch, campus, batch | schema; fn_refresh_student_branch_campus_v1 |
| **company norm key** | fn_norm_company_v1(name): the normalised key used to compare companies across tables. It is not a FK and is not unique. | `companies`, `jobs.company`, `job_placed_students.company_name` | normalised company, same company | BUSINESS_LOGIC §4 |
| **role match score** | fn_role_job_score_v1 compares an offer role to a job profile for sync matching. It is a heuristic, not an equality join. | `offers.role`, `jobs.jobprofile` | role match, profile match | BUSINESS_LOGIC §6 |
| **season** | Live 202627 = public; archive 202526 = hist. No shared ids, no union, no cross-season FK. | `seasons`, `public.*`, `hist.*` | year, 2025-26, 2026-27 | BUSINESS_LOGIC §1 |
| **archive** | The frozen 2025-26 hist schema, served only by fn_hist_*/fn_api_hist_* functions. | `hist.*` | last season, historical | SESSION_ARCHITECTURE |
| **snapshot date** | The docs were captured 2026-11-12. Row counts/sizes are as-of that date, not live guarantees. | `all` | as of, freshness | COMPLETE_TABLE_CATALOG header |
| **admin run** | A row in admin_script_runs recording a sync/delete/import run with counters/output/error/duration. | `admin_script_runs` | sync run, admin job | fn_api_script_run_* |
| **worker** | A supervised background process (imap/matching/superset) with state/heartbeat/metrics in admin_workers. | `admin_workers` | service, worker | SESSION_ARCHITECTURE §5 |
| **canonical vs raw Gmail** | emails is the normalized canonical pipeline table; gmailmessages is the raw Gmail cache. They reconcile on Gmail message id (logical). | `emails`, `gmailmessages` | raw mail, canonical mail | BUSINESS_LOGIC §3 |
| **legacy studentplacement** | The empty legacy studentplacements table written by an unused function; not a source of truth. | `studentplacements` | old placements | COMPLETE_TABLE_CATALOG; function catalog |
| **backup table** | A frozen pre-fix snapshot (*_bak/_backup) with no PK/FK, never read by the application. | `*_bak`, `*_backup` | backup, snapshot | COMPLETE_TABLE_CATALOG |
| **app_test** | Pytest scratch schema mirroring a subset of public; not production data. | `app_test.*` | test schema | DATABASE_OVERVIEW; COMPLETE_TABLE_CATALOG |
| **VACUUM/ANALYZE** | Not documented as a business object; no KB object. | — | — | n/a |

## Contextual distinctions that must survive retrieval

- **placement vs shortlist vs offer:** placement = `job_placed_students`; shortlist = `shortlist_students`; offer = `offers`/`offer_students`. They are not interchangeable.
- **mappings vs unique students:** `COUNT(*)` on mappings vs `COUNT(DISTINCT student_roll_no)`. Always say which.
- **job package vs offer CTC:** `jobs.package` LPA vs `offers.ctc_total` rupees vs archive `package_lpa`/`package_rupees`.
- **live vs archive:** `public` 202627 vs `hist` 202526. No union.
- **notice vs placement:** `notices`/`emails` are announcements/evidence, not outcomes.
- **CGPA vs percentage:** same `criteria` column, unit depends on value.
- **mapping time vs mail time:** `placed_at` vs `emails.received_at`.
