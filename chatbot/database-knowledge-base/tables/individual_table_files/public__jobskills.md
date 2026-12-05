# `public.jobskills`

> **Object ID:** `TBL-public-jobskills` | **Domain:** `jobs_catalogue` | **Entity:** Skill requirement slot  
> **Verification:** VERIFIED (schema) | **Snapshot:** 0 rows / 24 kB  
> **Source:** `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobskills')`

## Purpose

Skill rows per job. Currently EMPTY (0 rows) - the sync writes them only when Superset supplies skills.

## Business entity and domain

This table represents **Skill requirement slot** in the **jobs_catalogue** domain. It is a production/source table.

## Columns

| # | Column | Type | Null | Default | Business meaning | Semantic status |
|---:|---|---|---|---|---|---|
| 1 | `id` | text | no | — | Surrogate primary identifier for a skill requirement slot row. | DOCUMENTED |
| 2 | `sysjobuuid` | text | no | — | UUID-style external/technical identifier for this skill requirement slot. | DOCUMENTED |
| 3 | `skillname` | text | no | — | Name attribute of the skill requirement slot. | DOCUMENTED |
| 4 | `status` | text | no | — | State/status field for the skill requirement slot; exact value vocabulary is not documented unless stated in the table notes. | INFERRED |
| 5 | `posteddatetime` | timestamp with time zone | no | — | Publication timestamp for the skill requirement slot (UTC where documented). | DOCUMENTED |
| 6 | `updateddatetime` | timestamp with time zone | yes | — | Date/time value for the skill requirement slot (UTC where documented). | DOCUMENTED |

### Column constraints and notes

- **`id`** — text; NOT NULL; PRIMARY KEY: PK_JobSkills - PRIMARY KEY (id)
- **`sysjobuuid`** — text; NOT NULL
- **`skillname`** — text; NOT NULL
- **`status`** — text; NOT NULL
- **`posteddatetime`** — timestamp with time zone; NOT NULL
- **`updateddatetime`** — timestamp with time zone; NULL

## Keys and indexes

- PRIMARY KEY: `PK_JobSkills` — `PRIMARY KEY (id)`

**Indexes:**

- `IX_JobSkills_SysJobUuid`

## Relationships

### Physically enforced

- None. Any relationship involving this table is logical/inferred, not a foreign key.

### Logical / inferred

- **IR-06** — `public.jobs.id` ↔ `public.jobskills.sysjobuuid` via `jobs.id = jobskills.sysjobuuid`; confidence HIGH. 

## Query capabilities

**Can answer:**
- Show skills only if rows exist (currently none).

**Cannot answer independently:**
- Answer skill questions; the table is empty.

**Useful filters:** `sysjobuuid`, `skillname`

**Useful aggregations:** `COUNT(*)`

**Relevant joins:** jobs.id = jobskills.sysjobuuid (logical, no FK)

## Natural-language questions

- What skills does Amazon require?

## SQL examples

```sql
SELECT * FROM public.jobskills LIMIT 25;
```

**Status:** SCHEMA-DERIVED CATALOG INSPECTION — **NOT_EXECUTED**. This is not a business answer; it only shows the object's shape.

## Caveats

- 0 rows at snapshot; Superset supplies no skills.

**PII/sensitivity:** none.

## Source references

- `docs/system-audit/COMPLETE_TABLE_CATALOG.md (section 'public.jobskills')`
- `docs/system-audit/DATABASE_OVERVIEW.md`
- `docs/system-audit/TABLE_RELATIONSHIPS.md`
