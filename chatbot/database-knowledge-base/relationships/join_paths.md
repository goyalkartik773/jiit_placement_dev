# Canonical Join Paths

These are the documented/recommended paths for common questions. `FK` means enforced; `logical` means inferred. Every SQL skeleton is **NOT_EXECUTED** and must be validated for the exact question.

## JP-01 — Job → placements → students

**Path:** `public.jobs` → `public.job_placed_students` → `public.student_branch_campus`  
**Join:** `jobs.id = job_placed_students.job_id; student_branch_campus.roll_no = job_placed_students.student_roll_no`  
**Type:** FK + logical  
**Use:** Roster, company counts, branch stats  
**Caveat:** LEFT JOIN the lookup to keep unresolved rolls.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.jobs -> public.job_placed_students -> public.student_branch_campus
-- Predicate: jobs.id = job_placed_students.job_id; student_branch_campus.roll_no = job_placed_students.student_roll_no
```

## JP-02 — Placement → offer email

**Path:** `public.job_placed_students` → `public.emails`  
**Join:** `job_placed_students.offer_email_id = emails.id`  
**Type:** FK CASCADE  
**Use:** Evidence/date attribution  
**Caveat:** Use emails.received_at for mail year, not placed_at.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.job_placed_students -> public.emails
-- Predicate: job_placed_students.offer_email_id = emails.id
```

## JP-03 — Offer → students → company

**Path:** `public.offers` → `public.offer_students` → `public.companies`  
**Join:** `offers.id = offer_students.offer_id; offers.company_id = companies.id`  
**Type:** FK  
**Use:** Offer rosters/CTC  
**Caveat:** company_id may be NULL.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.offers -> public.offer_students -> public.companies
-- Predicate: offers.id = offer_students.offer_id; offers.company_id = companies.id
```

## JP-04 — Normalised company rollup

**Path:** `public.jobs` → `public.companies`  
**Join:** `fn_norm_company_v1(jobs.company) = fn_norm_company_v1(companies.name)`  
**Type:** logical  
**Use:** Company job counts  
**Caveat:** No FK; normalisation is not unique.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.jobs -> public.companies
-- Predicate: fn_norm_company_v1(jobs.company) = fn_norm_company_v1(companies.name)
```

## JP-05 — Job detail children

**Path:** `public.jobs` → `public.jobeligibilities` → `public.jobeligibilitycourses` → `public.jobgenders` → `public.jobhiringflows` → `public.jobdocuments`  
**Join:** `jobs.id = child.sysjobuuid`  
**Type:** logical  
**Use:** Job detail page  
**Caveat:** All child joins are logical; use LEFT JOIN.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.jobs -> public.jobeligibilities -> public.jobeligibilitycourses -> public.jobgenders -> public.jobhiringflows -> public.jobdocuments
-- Predicate: jobs.id = child.sysjobuuid
```

## JP-06 — Email → shortlist → students

**Path:** `public.emails` → `public.shortlist_events` → `public.shortlist_students`  
**Join:** `emails.id = shortlist_events.email_id; shortlist_events.id = shortlist_students.shortlist_event_id`  
**Type:** FK  
**Use:** Shortlist browser  
**Caveat:** Shortlist ≠ placement.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.emails -> public.shortlist_events -> public.shortlist_students
-- Predicate: emails.id = shortlist_events.email_id; shortlist_events.id = shortlist_students.shortlist_event_id
```

## JP-07 — Email → funnel/round counts

**Path:** `public.emails` → `public.funnel_counts` → `public.companies`  
**Join:** `emails.id = funnel_counts.email_id; funnel_counts.company_id = companies.id`  
**Type:** FK  
**Use:** Round counts  
**Caveat:** Count semantics inferred.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.emails -> public.funnel_counts -> public.companies
-- Predicate: emails.id = funnel_counts.email_id; funnel_counts.company_id = companies.id
```

## JP-08 — Email → opportunity

**Path:** `public.emails` → `public.opportunities` → `public.companies`  
**Join:** `emails.id = opportunities.email_id; opportunities.company_id = companies.id`  
**Type:** FK  
**Use:** Event/opportunity browser  
**Caveat:** Revision self-link.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.emails -> public.opportunities -> public.companies
-- Predicate: emails.id = opportunities.email_id; opportunities.company_id = companies.id
```

## JP-09 — Raw Gmail reconciliation

**Path:** `public.gmailmessages` → `public.gmailattachments` → `public.emailextractions` → `public.emails`  
**Join:** `gmailmessages.gmailmessageid = emails.gmail_message_id; gmailmessages.id = child.sysgmailmessageuuid`  
**Type:** logical  
**Use:** Pipeline debugging  
**Caveat:** Admin-only; contains PII.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.gmailmessages -> public.gmailattachments -> public.emailextractions -> public.emails
-- Predicate: gmailmessages.gmailmessageid = emails.gmail_message_id; gmailmessages.id = child.sysgmailmessageuuid
```

## JP-10 — Archive jobs → eligibility

**Path:** `hist.jobs` → `hist.job_eligibility` → `hist.job_eligibility_courses`  
**Join:** `season_id = season_id AND job_id = job_id`  
**Type:** logical  
**Use:** 2025-26 job detail  
**Caveat:** No FKs; season must match.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: hist.jobs -> hist.job_eligibility -> hist.job_eligibility_courses
-- Predicate: season_id = season_id AND job_id = job_id
```

## JP-11 — Archive company → roster

**Path:** `hist.companies` → `hist.placed_students` → `hist.offers`  
**Join:** `normalised company_key/display company; season_id must match`  
**Type:** logical  
**Use:** Archive company page  
**Caveat:** Exact normalisation not documented.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: hist.companies -> hist.placed_students -> hist.offers
-- Predicate: normalised company_key/display company; season_id must match
```

## JP-12 — Archive season scope

**Path:** `hist.seasons` → `hist.stats_summary` → `hist.stats_branches` → `hist.stats_timeline`  
**Join:** `seasons.season_id = stats.season_id`  
**Type:** logical  
**Use:** Archive headline/branch/timeline  
**Caveat:** One season only; never union with public.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: hist.seasons -> hist.stats_summary -> hist.stats_branches -> hist.stats_timeline
-- Predicate: seasons.season_id = stats.season_id
```

## JP-13 - Archive company postings

**Path:** `hist.companies` `hist.jobs`  
**Join:** `hist.companies.name = hist.jobs.company AND hist.companies.season_id = hist.jobs.season_id`  
**Type:** logical  
**Use:** Detect archive companies whose students were placed without a matching job posting (INT-029)  
**Caveat:** Exact company-name equality, mirroring `fn_hist_hired_no_posting_v1`; no normalisation.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: hist.companies -> hist.jobs
-- Predicate: name = company AND season_id = season_id
```

## JP-14 - Placement to offer CTC

**Path:** `public.job_placed_students` -> `public.offers`  
**Join:** `job_placed_students.offer_email_id = offers.email_id`  
**Type:** logical  
**Use:** Per-student package aggregates (branch highest/average/median CTC, INT-012)  
**Caveat:** One offer email may carry several offers; aggregate `MAX(ctc_total)` per student. Mirrors `fn_api_select_branch_stats_v1`.

```sql
-- Skeleton only; NOT_EXECUTED. Add filters/aliases for the real question.
-- Path: public.job_placed_students -> public.offers
-- Predicate: job_placed_students.offer_email_id = offers.email_id
```

## Grain reminders

- `job_placed_students` is one row per job+student **mapping**; `COUNT(DISTINCT student_roll_no)` is unique heads.
- `offers` is one offer batch; `offer_students` is the named-student grain.
- `shortlist_students` is not a placement.
- `emails` is canonical email grain; `gmailmessages` is raw cache grain.
- `hist` is season-scoped and has no FKs.
