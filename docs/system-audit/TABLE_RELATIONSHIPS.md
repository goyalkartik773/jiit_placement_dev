# Table Relationships

**Verified 2026-11-12** from `pg_constraint` (18 foreign keys in `public`, 0 in `hist`) and from the join clauses inside the function bodies. Where a relationship is real but *not* enforced by a constraint, it is called out explicitly — that distinction matters, because a chatbot must not assume referential integrity that the database does not enforce.

---

## 1. Live model (`public`) — enforced relationships

```mermaid
erDiagram
    companies ||--o{ offers : "company_id (SET NULL)"
    companies ||--o{ opportunities : "company_id (SET NULL)"
    companies ||--o{ shortlist_events : "company_id (SET NULL)"
    companies ||--o{ student_placement_events : "company_id (SET NULL)"
    companies ||--o{ funnel_counts : "company_id (SET NULL)"

    emails ||--o{ email_attachments : "email_id (CASCADE)"
    emails ||--o{ offers : "email_id (CASCADE)"
    emails ||--o{ opportunities : "email_id (CASCADE)"
    emails ||--o{ shortlist_events : "email_id (CASCADE)"
    emails ||--o{ student_placement_events : "email_id (CASCADE)"
    emails ||--o{ funnel_counts : "email_id (CASCADE)"
    emails ||--o{ job_placed_students : "offer_email_id (CASCADE)"
    emails ||--o| emails : "dedup_of / revision_of (SET NULL)"

    offers ||--o{ offer_students : "offer_id (CASCADE)"
    shortlist_events ||--o{ shortlist_students : "shortlist_event_id (CASCADE)"
    jobs ||--o{ job_placed_students : "job_id (CASCADE)"

    emails ||--o{ opportunities : "is_revision_of (SET NULL)"
```

### Cardinalities that the constraints guarantee

| Parent | Child | Cardinality | On delete |
|--------|-------|-------------|-----------|
| `emails.id` | `email_attachments.email_id` | 1 : 0..n | CASCADE |
| `emails.id` | `offers.email_id` | 1 : 0..n | CASCADE |
| `emails.id` | `opportunities.email_id` | 1 : 0..n | CASCADE |
| `emails.id` | `shortlist_events.email_id` | 1 : 0..n | CASCADE |
| `emails.id` | `student_placement_events.email_id` | 1 : 0..n | CASCADE |
| `emails.id` | `funnel_counts.email_id` | 1 : 0..n | CASCADE |
| `emails.id` | `job_placed_students.offer_email_id` | 1 : 0..n | CASCADE |
| `emails.id` | `emails.dedup_of` | 0..1 : 0..1 | SET NULL |
| `emails.id` | `emails.revision_of` | 0..1 : 0..1 | SET NULL |
| `offers.id` | `offer_students.offer_id` | 1 : 0..n | CASCADE |
| `shortlist_events.id` | `shortlist_students.shortlist_event_id` | 1 : 0..n | CASCADE |
| `jobs.id` | `job_placed_students.job_id` | 1 : 0..n | CASCADE |
| `companies.id` | `offers/opportunities/shortlist_events/student_placement_events/funnel_counts.company_id` | 1 : 0..n | SET NULL |
| `opportunities.is_revision_of` | `emails.id` | 0..1 : 0..1 | SET NULL |

### Unique keys (what "one row per" actually means)

| Table | Unique key | Meaning |
|-------|-----------|---------|
| `jobs` | `supersetjobidentifier` | one row per Superset posting |
| `notices` | `supersetidentifier` | one row per Superset notice |
| `jobdocuments` | `documentidentifier` | one row per remote document |
| `companies` | `name` | one row per normalised company name |
| `emails` | `gmail_message_id` | one row per Gmail message |
| `gmailmessages` | `gmailmessageid` | one row per cached Gmail message |
| `gmailattachments` | `gmailattachmentid` | one row per Gmail attachment |
| `emailextractions` | `sysgmailmessageuuid` | one extraction per message |
| `job_placed_students` | `(job_id, student_roll_no)` | a student appears at most once per job |
| `student_placement_events` | `(email_id, roll_no, event_type)` | one event of each type per mail per student |
| `student_branch_campus` | `roll_no` (PK) | one branch/campus per roll |

## 2. Live model — **logical** relationships with no FK

These joins exist in SQL and in the application, but the database does not enforce them. A chatbot (or a data-quality check) must treat them as best-effort.

| From | To | Join key | Used by |
|------|----|----------|---------|
| `gmailattachments.sysgmailmessageuuid` | `gmailmessages.id` | message UUID | Gmail sync / detail reads |
| `emailextractions.sysgmailmessageuuid` | `gmailmessages.id` | message UUID | legacy extraction screen |
| `emails.gmail_message_id` | `gmailmessages.gmailmessageid` | Gmail id string | reconciliation, delete-all-gmail |
| `jobs.id` | `jobeligibilities.sysjobuuid`, `jobeligibilitycourses.sysjobuuid`, `jobgenders.sysjobuuid`, `jobhiringflows.sysjobuuid`, `jobskills.sysjobuuid`, `jobdocuments.sysjobuuid` | `jobs.id` = `sysjobuuid` | job detail / eligibility |
| `offer_students.roll_no` | `student_branch_campus.roll_no` | roll number | branch attribution |
| `job_placed_students.student_roll_no` | `student_branch_campus.roll_no` | roll number | branch stats / campus |
| `shortlist_students.roll_no` | `offer_students.roll_no` | roll number | funnel counts |
| `job_placed_students.(company, roll)` | `offer_students.(company, roll)` | normalised company + roll | v2 sync scoring |
| `jobs.company` | `companies.name` | **normalised** name (`fn_norm_company_v1`) | company rollups, chatbot |

The company comparison is **not** string equality: `fn_norm_company_v1` strips suffixes/spacing/punctuation and reorders tokens canonically, and `fn_norm_role_v1` does the same for roles. Two rows with different display names can therefore belong to the same company.

## 3. Historical model (`hist`) — no foreign keys at all

```mermaid
erDiagram
    seasons ||--o{ jobs : "season_id"
    seasons ||--o{ offers : "season_id"
    seasons ||--o{ placed_students : "season_id"
    seasons ||--o{ companies : "season_id"
    seasons ||--o{ job_eligibility : "season_id"
    seasons ||--o{ job_eligibility_courses : "season_id"
    seasons ||--o{ stats_branches : "season_id"
    seasons ||--o{ stats_summary : "season_id"
    seasons ||--o{ stats_timeline : "season_id"

    jobs ||--o{ job_eligibility : "season_id + job_id"
    jobs ||--o{ job_eligibility_courses : "season_id + job_id"
    companies ||--o{ placed_students : "season_id + normalised company"
    companies ||--o{ offers : "season_id + normalised company"
```

Every `hist` table is keyed by `season_id` (currently exactly `202526`), and the primary key includes it. There are **no FK constraints**, so the joins above are logical only; they are performed inside the `fn_hist_*` functions.

`hist.companies.company_key` is the normalised key; `hist.jobs.company`, `hist.offers.company` and `hist.placed_students.company` are display strings joined through normalisation.

## 4. Season boundary

```mermaid
flowchart LR
    API["API request<br/>season=202627 (default)"] --> LIVE["public.fn_api_*<br/>unqualified tables"]
    API2["API request<br/>season=202526"] --> HIST["public.fn_api_hist_*<br/>hist.* only"]
    API3["anything else"] --> E400["HTTP 400<br/>before DB access"]
    LIVE --> PUB[("public schema")]
    HIST --> HIS[("hist schema")]
    PUB -. "no FK, no join, no union" .- HIS
```

The isolation is structural, not a convention:

* live functions cannot see `hist` (unqualified names resolve to `public`);
* historical functions name `hist.*` explicitly and reference no `public` table (verified across all `fn_hist_*` and `fn_api_hist_*` bodies);
* `PlacementSeason` rejects every other season value at the controller boundary.

## 5. Referential-integrity checks performed

| Check | Orphans |
|-------|--------:|
| `job_placed_students.job_id` → `jobs.id` | **0** |
| `offer_students.offer_id` → `offers.id` | **0** |
| `offers.company_id` → `companies.id` | **0** |
| `emails.dedup_of` / `revision_of` → `emails.id` | not checked (self-FK; expected 0 by construction) |
| `email_attachments`, `funnel_counts`, `opportunities`, `shortlist_*`, `student_placement_events` → parents | not checked |
| `hist.*` logical joins | not checked (no FKs exist) |

The three checks that were run are clean. The rest are recorded in `DOCUMENTATION_GAPS.md` as unverified rather than assumed clean.

## 6. Practical consequences

1. **Deleting an email cascades** into offers, opportunity rows, shortlist rows, placement events and — through `job_placed_students.offer_email_id` — into the mapping table that drives the public dashboard. This is why `DELETE /api/admin/gmail` is destructive to placements.
2. **Deleting a job cascades** into `job_placed_students` for that job, but the child catalogue tables (`jobeligibilities` etc.) have no FK and are cleaned by the delete function explicitly.
3. `job_placed_students` is a *projection*, not a source of truth: it is rebuilt from `offer_students` + `offers` + `jobs` by `fn_api_sync_offer_students_v2`, and can legitimately shrink (the function removes mappings that no longer score).
4. A student is identified by **roll number string** everywhere; there is no student entity table. Name/email are denormalised onto each row.
5. Company identity is **normalised text**, not an id, in most read paths — `companies.id` exists but joins in the analytics functions go through `fn_norm_company_v1`.
