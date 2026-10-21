-- =============================================================================
--  migration_hist_202526.sql
--  Historical placement season storage (2025-26) for the JIIT Placement app.
--
--  WHY A SEPARATE SCHEMA.  The live pipeline is single-season by construction:
--  `fn_api_sync_offer_students_v2()` rebuilds `public.job_placed_students` from
--  `offer_students JOIN offers`, matching offers to jobs BY COMPANY NAME only
--  and DELETING any placed row not in the chosen set.  The aggregation
--  functions (`fn_api_select_company_placements_v1`, `fn_api_select_branch_stats_v1`)
--  also assume one season.  Dropping historical rows into `public.*` would let
--  the live sync rematch 2025-26 students onto 2026-27 jobs and delete history.
--
--  Historical data therefore lives in its OWN schema `hist`.  All live
--  functions use unqualified table names, which resolve via search_path to
--  `public` only — they literally cannot see `hist.*`.  This gives structural
--  season isolation with ZERO changes to the live tables or functions.
--
--  IDEMPOTENT: safe to run repeatedly (IF NOT EXISTS / CREATE OR REPLACE).
--  ADDITIVE ONLY: creates a new schema; touches no existing table.
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS hist;

-- ---------------------------------------------------------------------------
--  Season registry — the explicit "which season is this?" identifier.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.seasons (
    season_id   text        PRIMARY KEY,          -- '202526'
    label       text        NOT NULL,             -- '2025-26'
    batch_year  integer     NOT NULL,             -- graduation year (2026)
    source      text,                             -- provenance
    note        text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
--  hist.companies  <- stats_companies.csv  (per-company aggregate, per season)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.companies (
    season_id            text        NOT NULL,
    company_key          text        NOT NULL,    -- lower(trim(collapse-spaces(name)))
    name                 text        NOT NULL,
    students_count       integer,
    avg_package          numeric(16,4),           -- LPA
    fallback_package     numeric(16,4),           -- LPA
    on_campus_confidence double precision,
    campus_route         text,                    -- 'on' | 'ppo' | 'off' | ...
    campus_intern        boolean,
    campus_json          text,                    -- source's nested attribution blob (verbatim)
    PRIMARY KEY (season_id, company_key)
);

-- ---------------------------------------------------------------------------
--  hist.jobs  <- jobs.csv  (formal job postings; package already in RUPEES)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.jobs (
    season_id               text        NOT NULL,
    job_id                  text        NOT NULL, -- source UUID, kept verbatim
    company                 text        NOT NULL,
    job_profile             text        NOT NULL,
    placement_category      text,
    placement_category_code text,
    created_at              timestamptz,          -- epoch-ms -> timestamptz
    deadline                timestamptz,          -- nullable (12 blank in source)
    location                text,
    package_rupees          numeric(16,2),
    annum_months            text,
    PRIMARY KEY (season_id, job_id)
);

CREATE TABLE IF NOT EXISTS hist.job_eligibility (
    season_id text   NOT NULL,
    job_id    text   NOT NULL,
    level     text   NOT NULL,                    -- e.g. CLASS_XII
    criteria  numeric(16,4),                      -- e.g. 60
    PRIMARY KEY (season_id, job_id, level, criteria)
);

CREATE TABLE IF NOT EXISTS hist.job_eligibility_courses (
    season_id  text NOT NULL,
    job_id     text NOT NULL,
    course_name text NOT NULL,                    -- e.g. 'B.Tech - CSE'
    PRIMARY KEY (season_id, job_id, course_name)
);

-- ---------------------------------------------------------------------------
--  hist.offers  <- placement_offers.csv
--  COMPANY-LEVEL offer documents, email-less by design: the 2025-26 source is
--  a third-party API snapshot with NO mailbox, so there is no email to link
--  and we do NOT fabricate one.  This differs from public.offers (which is
--  email-centric) precisely because historical provenance has no emails.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.offers (
    season_id              text        NOT NULL,
    offer_id               text        NOT NULL,  -- source 24-hex id
    company                text        NOT NULL,
    roles                  text,                  -- ';'-joined, verbatim
    packages_lpa           text,                  -- ';'-joined LPA, verbatim
    job_location           text,
    number_of_offers       integer,
    students_selected_count integer,
    likely_on_campus       boolean,
    on_campus_confidence   double precision,
    on_campus_ppo          boolean,
    matched_job_id         text,                  -- nullable (33 blank in source)
    joining_date           text,                  -- raw; nullable
    PRIMARY KEY (season_id, offer_id)
);

-- ---------------------------------------------------------------------------
--  hist.placed_students  <- students_placed.csv  (PER-STUDENT records; contains
--  PII: student_name + enrollment_number).  Detailed records may list MORE
--  students than the authoritative headline (multi-offer + broader offer
--  documents) — that is expected and intentionally NOT reconciled.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.placed_students (
    season_id            text        NOT NULL,
    row_id               bigserial   NOT NULL,    -- surrogate key (source has no natural unique key)
    company              text        NOT NULL,
    student_name         text,                    -- PII
    enrollment_number    text,                    -- PII; nullable (3 blank)
    role                 text,
    package_lpa          numeric(16,4),
    package_rupees       numeric(16,2),           -- LPA * 100000
    likely_on_campus     boolean,
    on_campus_confidence double precision,
    PRIMARY KEY (season_id, row_id)
);

-- ---------------------------------------------------------------------------
--  hist.stats_summary  <- raw/stats_summary.json
--  THE AUTHORITATIVE HEADLINE for the season (placed, offers, packages).
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.stats_summary (
    season_id        text PRIMARY KEY,
    placed           integer,                     -- authoritative unique placed
    batch_total      integer,
    pct              numeric(10,4),
    avg_package      numeric(16,6),               -- LPA
    median_package   numeric(16,4),
    highest_package  numeric(16,4),
    total_offers     integer,                     -- authoritative total offers
    unique_students  integer,
    companies_total  integer,
    companies_with_data integer,
    campus_likely_offers integer,
    campus_pct       numeric(10,4),
    raw_json         text                         -- full source doc (provenance)
);

-- ---------------------------------------------------------------------------
--  hist.stats_branches  <- raw/stats.json -> branches.data.branches
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.stats_branches (
    season_id  text        NOT NULL,
    branch     text        NOT NULL,              -- CSE | ECE | IT | BT | Intg. MTech
    offers     integer,                           -- count
    placed     integer,                           -- uniqueCount
    avg_package numeric(16,6),
    highest    numeric(16,4),
    median     numeric(16,4),
    strength   integer,                           -- total (head-count denominator)
    pct        numeric(10,4),
    PRIMARY KEY (season_id, branch)
);

-- ---------------------------------------------------------------------------
--  hist.stats_timeline  <- stats_timeline.csv  (cumulative series)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.stats_timeline (
    season_id      text        NOT NULL,
    seq            integer     NOT NULL,          -- source row order
    date_label     text,                          -- 'Apr 2025'
    tstamp         timestamptz,                   -- epoch-ms -> timestamptz
    unique_students integer,
    total_offers   integer,
    avg_package    numeric(16,4),
    median_package numeric(16,4),
    PRIMARY KEY (season_id, seq)
);

-- ---------------------------------------------------------------------------
--  hist.import_log  — one row per import run (clear audit trail)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hist.import_log (
    id           bigserial PRIMARY KEY,
    season_id    text        NOT NULL,
    source_path  text,
    started_at   timestamptz NOT NULL,
    finished_at  timestamptz,
    status       text        NOT NULL,            -- 'SUCCESS' | 'FAILED'
    source_counts json,                           -- parsed-from-source counts
    inserted      json,                           -- rows written per table
    duplicates    json,                           -- removed duplicates
    validation    json,                           -- per-table checks
    error        text
);

-- ===========================================================================
--  READ FUNCTIONS  (public schema, fn_* convention, JSON-text return)
--  Each is season-scoped: it reads ONLY hist.* rows for the given season.
--  They mirror the live payload shapes so the frontend can reuse components.
-- ===========================================================================

-- Authoritative headline (stats_summary) + detail counts + the documented
-- discrepancy between headline 'placed' and the detailed student list.
CREATE OR REPLACE FUNCTION public.fn_hist_overview_v1(_season text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _result json;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR',
               'message','Unknown season: '||COALESCE(_season,'(null)'))::text;
    END IF;

    SELECT json_build_object(
        'status',  'SUCCESS',
        'season',  s.season_id,
        'label',   s.label,
        'batchYear', s.batch_year,
        'source',  s.source,
        'headline', COALESCE((
            SELECT json_build_object(
                'placed', ss.placed, 'batchTotal', ss.batch_total, 'pct', ss.pct,
                'avgPackage', ss.avg_package, 'medianPackage', ss.median_package,
                'highestPackage', ss.highest_package,
                'totalOffers', ss.total_offers,
                'uniqueStudentsWithOffers', ss.unique_students,
                'companiesTotal', ss.companies_total,
                'companiesWithData', ss.companies_with_data,
                'campusLikelyOffers', ss.campus_likely_offers,
                'campusPct', ss.campus_pct)
            FROM hist.stats_summary ss WHERE ss.season_id = s.season_id), '{}'::json),
        'details', json_build_object(
            'jobs',           (SELECT COUNT(*) FROM hist.jobs j           WHERE j.season_id = s.season_id),
            'offers',         (SELECT COUNT(*) FROM hist.offers o         WHERE o.season_id = s.season_id),
            'placedRows',     (SELECT COUNT(*) FROM hist.placed_students p WHERE p.season_id = s.season_id),
            'distinctStudents',(SELECT COUNT(DISTINCT p.enrollment_number)
                               FROM hist.placed_students p
                               WHERE p.season_id = s.season_id AND p.enrollment_number IS NOT NULL),
            'companies',      (SELECT COUNT(*) FROM hist.companies c      WHERE c.season_id = s.season_id),
            'timelinePoints', (SELECT COUNT(*) FROM hist.stats_timeline t WHERE t.season_id = s.season_id)),
        'discrepancy', json_build_object(
            'headlinePlaced', (SELECT ss.placed FROM hist.stats_summary ss WHERE ss.season_id = s.season_id),
            'detailDistinctStudents', (SELECT COUNT(DISTINCT p.enrollment_number)
                               FROM hist.placed_students p
                               WHERE p.season_id = s.season_id AND p.enrollment_number IS NOT NULL),
            'note', 'Authoritative headline comes from the source stats_summary. The detailed ' ||
                    'placed_students list may name additional students (multi-offer rows and ' ||
                    'broader offer documents). The two are intentionally NOT reconciled.')
    ) INTO _result FROM hist.seasons s WHERE s.season_id = _season;

    RETURN _result::text;
END;
$$;

-- Company list — one row per company that has detailed placements, with the
-- authoritative per-company aggregate (avgPackage / campusRoute) alongside.
-- Mirrors the live Items/TotalCount/Page envelope.
CREATE OR REPLACE FUNCTION public.fn_hist_company_placements_v1(
        _season text, _page integer, _pagesize integer, _search text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _total integer; _offset integer; _result json;
BEGIN
    _page     := GREATEST(COALESCE(_page,1),1);
    _pagesize := LEAST(GREATEST(COALESCE(_pagesize,20),1),200);
    _offset   := (_page-1)*_pagesize;
    _search   := COALESCE(_search,'');

    WITH placed AS (
        SELECT lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) AS ckey,
               min(p.company) AS company,
               count(DISTINCT p.enrollment_number) AS placedstudents,
               count(*) AS offer_rows
        FROM hist.placed_students p
        WHERE p.season_id = _season
        GROUP BY 1
    ),
    stats AS (
        SELECT c.company_key AS ckey, c.name,
               c.students_count, c.avg_package, c.campus_route
        FROM hist.companies c WHERE c.season_id = _season
    ),
    offs AS (
        SELECT lower(btrim(regexp_replace(o.company,'\s+',' ','g'))) AS ckey,
               count(*) AS offer_docs
        FROM hist.offers o WHERE o.season_id = _season
        GROUP BY 1
    ),
    role_counts AS (
        SELECT lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) AS ckey,
               p.role,
               count(DISTINCT p.enrollment_number) AS students
        FROM hist.placed_students p
        WHERE p.season_id = _season AND p.role IS NOT NULL AND btrim(p.role) <> ''
        GROUP BY 1, 2
    ),
    roles AS (
        SELECT ckey,
               json_agg(json_build_object('role', role, 'students', students)
                        ORDER BY students DESC, role) AS roles
        FROM role_counts
        GROUP BY ckey
    )
    SELECT count(*) INTO _total FROM placed pl
    WHERE _search = '' OR pl.company ILIKE '%'||_search||'%';

    -- plpgsql scopes a WITH to a single statement, so the CTEs are re-declared
    -- for the page query (a bare `FROM placed` would not resolve).
    WITH placed AS (
        SELECT lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) AS ckey,
               min(p.company) AS company,
               count(DISTINCT p.enrollment_number) AS placedstudents,
               count(*) AS offer_rows
        FROM hist.placed_students p
        WHERE p.season_id = _season
        GROUP BY 1
    ),
    stats AS (
        SELECT c.company_key AS ckey, c.name,
               c.students_count, c.avg_package, c.campus_route
        FROM hist.companies c WHERE c.season_id = _season
    ),
    offs AS (
        SELECT lower(btrim(regexp_replace(o.company,'\s+',' ','g'))) AS ckey,
               count(*) AS offer_docs
        FROM hist.offers o WHERE o.season_id = _season
        GROUP BY 1
    ),
    role_counts AS (
        SELECT lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) AS ckey,
               p.role,
               count(DISTINCT p.enrollment_number) AS students
        FROM hist.placed_students p
        WHERE p.season_id = _season AND p.role IS NOT NULL AND btrim(p.role) <> ''
        GROUP BY 1, 2
    ),
    roles AS (
        SELECT ckey,
               json_agg(json_build_object('role', role, 'students', students)
                        ORDER BY students DESC, role) AS roles
        FROM role_counts
        GROUP BY ckey
    )
    SELECT COALESCE(json_agg(row_to_json(t) ORDER BY t.placedstudents DESC, t.company), '[]'::json)
    INTO _result
    FROM (
        SELECT pl.company,
               pl.placedstudents,
               pl.offer_rows,
               COALESCE(oo.offer_docs,0) AS "offerDocuments",
               st.students_count AS "companyStudentsCount",
               st.avg_package    AS "avgPackageLpa",
               st.campus_route   AS "campusRoute",
               COALESCE(r.roles,'[]'::json) AS roles
        FROM placed pl
        LEFT JOIN stats st ON st.ckey = pl.ckey
        LEFT JOIN offs oo ON oo.ckey = pl.ckey
        LEFT JOIN roles r ON r.ckey = pl.ckey
        WHERE _search = '' OR pl.company ILIKE '%'||_search||'%'
        ORDER BY pl.placedstudents DESC, pl.company
        LIMIT _pagesize OFFSET _offset
    ) t;

    RETURN json_build_object(
        'Items', _result, 'TotalCount', _total,
        'Page', _page, 'PageSize', _pagesize,
        'TotalPages', CEIL(_total::numeric / _pagesize))::text;
END;
$$;

-- Branch statistics straight from the source's own per-branch aggregates.
CREATE OR REPLACE FUNCTION public.fn_hist_branch_stats_v1(_season text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _result json;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR',
               'message','Unknown season: '||COALESCE(_season,'(null)'))::text;
    END IF;

    SELECT json_build_object(
        'status','SUCCESS',
        'season', s.season_id, 'label', s.label,
        'branches', COALESCE((
            SELECT json_agg(json_build_object(
                'branch', b.branch, 'strength', b.strength, 'placed', b.placed,
                'offers', b.offers, 'pct', b.pct, 'avgPackage', b.avg_package,
                'median', b.median, 'highest', b.highest)
                ORDER BY b.placed DESC, b.branch)
            FROM hist.stats_branches b WHERE b.season_id = s.season_id), '[]'::json)
    ) INTO _result FROM hist.seasons s WHERE s.season_id = _season;

    RETURN _result::text;
END;
$$;

-- Per-company placed-student roster (detailed records; PII).
-- Mirrors the live placed-students status/company/placedCount/students shape.
CREATE OR REPLACE FUNCTION public.fn_hist_placed_students_v1(_season text, _company text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _ckey text; _result json;
BEGIN
    _ckey := lower(btrim(regexp_replace(COALESCE(_company,''),'\s+',' ','g')));

    SELECT COALESCE(json_agg(json_build_object(
        'name', p.student_name, 'roll', p.enrollment_number, 'role', p.role,
        'packageLpa', p.package_lpa, 'packageRupees', p.package_rupees,
        'onCampus', p.likely_on_campus, 'confidence', p.on_campus_confidence)
        ORDER BY p.package_lpa DESC NULLS LAST, p.student_name), '[]'::json)
    INTO _result
    FROM hist.placed_students p
    WHERE p.season_id = _season
      AND lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) = _ckey;

    RETURN json_build_object(
        'status','SUCCESS', 'season', _season, 'company', COALESCE(_company,''),
        'placedCount', (
            SELECT COUNT(DISTINCT p.enrollment_number)
            FROM hist.placed_students p
            WHERE p.season_id = _season
              AND lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) = _ckey),
        'offerRows', json_array_length(_result),
        'students', _result)::text;
END;
$$;
