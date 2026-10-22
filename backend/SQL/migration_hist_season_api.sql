-- =============================================================================
--  migration_hist_season_api.sql
--  Season-aware, SAME-SHAPE read functions for the archived 2025-26 season.
--
--  WHY. The public placement endpoints now accept an optional `season` query
--  param. For the live season (202627, the default) they keep calling the
--  existing `public.fn_api_select_*` functions over the live tables with ZERO
--  behavioural change. For the historical season (202526) they call the
--  `public.fn_api_hist_*` functions below, which read ONLY the isolated `hist`
--  schema and emit the SAME JSON envelope as their live counterparts — so the
--  frontend service layer needs no per-season shape handling.
--
--  HONEST FIELDS. The 2025-26 snapshot has no per-student branch, campus,
--  email or placement date. Those fields are returned as JSON null (or an
--  empty array) rather than invented. Branch-level and timeline figures come
--  from the snapshot's own aggregates (hist.stats_branches / hist.stats_timeline).
--
--  ADDITIVE ONLY: creates new functions; touches no live table or function.
--  IDEMPOTENT: safe to run repeatedly (CREATE OR REPLACE).
-- =============================================================================

-- ---------------------------------------------------------------------------
--  fn_api_hist_company_v1 — company-wise placements (live envelope).
--  Items[]: { company, jobcount, activejobs, placedstudents, firstplacedat,
--             lastplacedat, jobs[], roles[{role,students,ctcmax}],
--             branches[], campuses[] }
--  branches/campuses are empty (no per-student branch/campus in the snapshot);
--  firstplacedat/lastplacedat are null (no placement dates); activejobs is 0
--  (every archived role is closed). roles[].ctcmax is the best package in INR.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.fn_api_hist_company_v1(
        _season text, _page integer, _pagesize integer, _search text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _page_i integer; _size_i integer; _off integer; _q text; _result json;
BEGIN
    _page_i := GREATEST(COALESCE(_page,1),1);
    _size_i := LEAST(GREATEST(COALESCE(_pagesize,20),1),100);
    _off    := (_page_i-1)*_size_i;
    _q      := COALESCE(_search,'');

    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR','message','Unknown season: '||_season)::text;
    END IF;

    WITH base AS (
        SELECT lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) AS ckey,
               min(p.company) AS company,
               COUNT(DISTINCT COALESCE(p.enrollment_number, p.student_name, '#'||p.row_id)) AS placedstudents,
               COUNT(*) AS offer_rows
        FROM hist.placed_students p
        WHERE p.season_id = _season
        GROUP BY 1
    ),
    page AS (
        SELECT b.company, b.placedstudents, b.offer_rows,
               COUNT(*) OVER () AS totalcount,
               (SELECT COALESCE(json_agg(json_build_object(
                          'role', ra.role, 'students', ra.students, 'ctcmax', ra.ctcmax)
                          ORDER BY ra.students DESC, ra.role), '[]'::json)
                  FROM (SELECT p2.role,
                               COUNT(DISTINCT COALESCE(p2.enrollment_number, p2.student_name, '#'||p2.row_id)) AS students,
                               MAX(p2.package_rupees) AS ctcmax
                          FROM hist.placed_students p2
                         WHERE p2.season_id = _season
                           AND lower(btrim(regexp_replace(p2.company,'\s+',' ','g'))) = b.ckey
                           AND p2.role IS NOT NULL AND btrim(p2.role) <> ''
                         GROUP BY p2.role) ra) AS roles,
               (SELECT COUNT(*) FROM hist.offers o
                 WHERE o.season_id = _season
                   AND lower(btrim(regexp_replace(o.company,'\s+',' ','g'))) = b.ckey) AS offer_docs,
               (SELECT COALESCE(json_agg(json_build_object(
                          'id', o.offer_id, 'company', o.company, 'jobprofile', o.roles,
                          'package', NULL, 'packageinfo', NULL, 'location', o.job_location,
                          'deadline', NULL, 'status', 'Archived', 'posteddatetime', NULL)
                          ORDER BY o.offer_id), '[]'::json)
                  FROM hist.offers o
                 WHERE o.season_id = _season
                   AND lower(btrim(regexp_replace(o.company,'\s+',' ','g'))) = b.ckey) AS jobs
          FROM base b
         WHERE _q = '' OR b.company ILIKE '%'||_q||'%'
         ORDER BY b.placedstudents DESC, b.company
         LIMIT _size_i OFFSET _off
    )
    SELECT json_build_object(
        'Items', COALESCE(json_agg(json_build_object(
            'company', company,
            'jobcount', GREATEST(offer_docs, offer_rows),
            'activejobs', 0,
            'placedstudents', placedstudents,
            'firstplacedat', NULL,
            'lastplacedat', NULL,
            'jobs', jobs,
            'roles', roles,
            'branches', '[]'::json,
            'campuses', '[]'::json)
            ORDER BY placedstudents DESC, company), '[]'::json),
        'TotalCount', COALESCE(MAX(totalcount), 0),
        'Page', _page_i,
        'PageSize', _size_i,
        'TotalPages', COALESCE(CEIL(MAX(totalcount)::numeric / _size_i), 0))
    INTO _result
    FROM page;

    RETURN _result::text;
END;
$$;


-- ---------------------------------------------------------------------------
--  fn_api_hist_students_v1 — student directory (live envelope).
--  Items[]: { rollno, studentname, email, branch, program, college,
--             offercount, bestpackage, offers[{...,source:'placed'}] }
--  email/branch/program/college are null (absent from the snapshot). offers[]
--  carries source:'placed' so the client-side Dashboard counts them exactly as
--  it counts live placed offers. bestpackage/ctctotal are annual INR.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.fn_api_hist_students_v1(
        _season text, _page integer, _pagesize integer, _search text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _page_i integer; _size_i integer; _off integer; _q text; _result json;
BEGIN
    _page_i := GREATEST(COALESCE(_page,1),1);
    _size_i := LEAST(GREATEST(COALESCE(_pagesize,20),1),100);
    _off    := (_page_i-1)*_size_i;
    _q      := COALESCE(_search,'');

    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR','message','Unknown season: '||_season)::text;
    END IF;

    WITH base AS (
        SELECT COALESCE(p.enrollment_number, p.student_name, '#'||p.row_id) AS skey,
               min(p.enrollment_number) AS rollno,
               min(p.student_name)     AS studentname,
               COUNT(*)                AS offercount,
               MAX(p.package_rupees)   AS bestpackage
        FROM hist.placed_students p
        WHERE p.season_id = _season
        GROUP BY 1
    ),
    page AS (
        SELECT b.*,
               COUNT(*) OVER () AS totalcount,
               (SELECT COALESCE(json_agg(json_build_object(
                          'company', o.company, 'role', o.role, 'ctctotal', o.ctctotal,
                          'ctcraw', NULL, 'ctcbasis', NULL, 'stipend', NULL,
                          'employmenttype', NULL, 'placedat', NULL, 'jobid', NULL,
                          'jobprofile', o.role, 'offerat', NULL, 'offeremailid', NULL,
                          'advertised', false, 'packageinfo', NULL, 'source', 'placed')
                          ORDER BY o.ctctotal DESC NULLS LAST, o.company), '[]'::json)
                  FROM (SELECT p2.company, p2.role, p2.package_rupees AS ctctotal
                          FROM hist.placed_students p2
                         WHERE p2.season_id = _season
                           AND COALESCE(p2.enrollment_number, p2.student_name, '#'||p2.row_id) = b.skey
                         ORDER BY p2.package_rupees DESC NULLS LAST) o) AS offers
          FROM base b
         WHERE _q = ''
            OR b.studentname ILIKE '%'||_q||'%'
            OR COALESCE(b.rollno,'') ILIKE '%'||_q||'%'
         ORDER BY b.bestpackage DESC NULLS LAST, b.studentname
         LIMIT _size_i OFFSET _off
    )
    SELECT json_build_object(
        'Items', COALESCE(json_agg(json_build_object(
            'rollno', rollno,
            'studentname', studentname,
            'email', NULL,
            'branch', NULL,
            'program', NULL,
            'college', NULL,
            'offercount', offercount,
            'bestpackage', bestpackage,
            'offers', offers)
            ORDER BY bestpackage DESC NULLS LAST, studentname), '[]'::json),
        'TotalCount', COALESCE(MAX(totalcount), 0),
        'Page', _page_i,
        'PageSize', _size_i,
        'TotalPages', COALESCE(CEIL(MAX(totalcount)::numeric / _size_i), 0))
    INTO _result
    FROM page;

    RETURN _result::text;
END;
$$;


-- ---------------------------------------------------------------------------
--  fn_api_hist_branchstats_v1 — branch-wise statistics (live envelope).
--  Branch rows + totals come from hist.stats_branches / hist.stats_summary;
--  the monthly timeline is the snapshot's cumulative series (hist.stats_timeline)
--  decomposed into per-period deltas + cumulative twins. distribution /
--  finedistribution / daily / branchtimeline are empty (not captured in the
--  snapshot) rather than fabricated.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.fn_api_hist_branchstats_v1(_season text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _result json;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR','message','Unknown season: '||_season)::text;
    END IF;

    SELECT json_build_object(
        'batch',           COALESCE((SELECT label        FROM hist.seasons WHERE season_id=_season), '2025-26'),
        'graduatingbatch', COALESCE((SELECT batch_year   FROM hist.seasons WHERE season_id=_season), 2026),
        'generatedat',     NOW(),
        'currency',        'LPA',
        'branches', (
            SELECT COALESCE(json_agg(json_build_object(
                'branch',              b.branch,
                'totalstudents',       b.strength,
                'placedstudents',      b.placed,
                'placementpercentage', COALESCE(b.pct, 0),
                'totaloffers',         b.offers,
                'companies',           NULL,
                'studentswithpackage', b.placed,
                'averagepackage',      b.avg_package,
                'medianpackage',       b.median,
                'highestpackage',      b.highest,
                'distribution',        '[]'::json,
                'finedistribution',    '[]'::json)
                ORDER BY b.placed DESC NULLS LAST, b.branch), '[]'::json)
            FROM hist.stats_branches b
            WHERE b.season_id = _season
        ),
        'totals', (
            SELECT json_build_object(
                'totalstudents',       s.batch_total,
                'placedstudents',      s.placed,
                'placementpercentage', COALESCE(s.pct, 0),
                'totaloffers',         s.total_offers,
                'companies',           s.companies_with_data,
                'studentswithpackage', s.unique_students,
                'averagepackage',      s.avg_package,
                'medianpackage',       s.median_package,
                'highestpackage',      s.highest_package,
                'distribution',        '[]'::json,
                'finedistribution',    '[]'::json)
            FROM hist.stats_summary s
            WHERE s.season_id = _season
        ),
        -- TIMELINE. hist.stats_timeline stores the season THREE times over: a
        -- cumulative monthly series (seq 1-17, ending exactly on the
        -- authoritative 946 offers / 734 students), a cumulative daily series,
        -- and a monthly delta series. The old behaviour dumped ALL of them and
        -- took LAG deltas across the seams, which spiked negative at every
        -- series boundary and rendered 151 interleaved bars as an unreadable
        -- pile. We keep ONLY the cumulative monthly series — the rows whose
        -- running total never falls, which is precisely the block that reaches
        -- stats_summary.total_offers — re-derive each month's offer/student
        -- delta over that clean run, and label the bucket ISO YYYY-MM so the
        -- chart parses it exactly like the live season's timeline. One series,
        -- per-month bars, honest numbers that still foot to the headline.
        'timeline', (
            SELECT COALESCE(json_agg(json_build_object(
                'month', t.month_iso,
                'offers', t.delta_offers,
                'students', t.delta_students,
                'companies', NULL,
                'cumoffers', t.total_offers,
                'cumstudents', t.unique_students,
                'studentswithpackage', t.unique_students,
                'averagepackage', t.avg_package,
                'medianpackage', t.median_package,
                'cumstudentswithpackage', t.unique_students,
                'cumaveragepackage', t.avg_package,
                'cummedianpackage', t.median_package)
                ORDER BY t.seq), '[]'::json)
            FROM (SELECT c.seq,
                         to_char(to_date(c.date_label, 'Mon FMYYYY'), 'YYYY-MM') AS month_iso,
                         c.total_offers, c.unique_students, c.avg_package, c.median_package,
                         c.total_offers    - COALESCE(LAG(c.total_offers)    OVER (ORDER BY c.seq), 0) AS delta_offers,
                         c.unique_students - COALESCE(LAG(c.unique_students) OVER (ORDER BY c.seq), 0) AS delta_students
                    FROM (SELECT m.seq, m.date_label, m.total_offers, m.unique_students,
                                 m.avg_package, m.median_package
                            FROM (SELECT tl.*,
                                         MAX(tl.total_offers) OVER (ORDER BY tl.seq
                                               ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS run_max_prev
                                    FROM hist.stats_timeline tl
                                   WHERE tl.season_id = _season
                                     AND tl.date_label ~ '^[A-Z][a-z]{2} \d{4}$') m
                           WHERE m.total_offers >= COALESCE(m.run_max_prev, -1)
                           ORDER BY m.seq) c) t
        ),
        'daily',          '[]'::json,
        'branchtimeline', '[]'::json
    ) INTO _result;

    RETURN _result::text;
END;
$$;


-- ---------------------------------------------------------------------------
--  fn_api_hist_jobs_v1 — ACTIVE JOB LISTING for the archived season.
--  Same envelope + item shape as public.fn_api_select_jobs_v1, read ONLY from
--  hist.jobs (the snapshot's frozen job feed) with hist.job_eligibility marks.
--  HONEST NULLS. The snapshot preserves no job content, description, package
--  info text, placement type, posted/updated stamps or attachments — those
--  fields are JSON null (documents is []: nothing downloadable survives the
--  snapshot). status is 'Archived', the same convention the hist roster and
--  company rows already use. These are last season's postings, never the
--  live feed: the ids come from the snapshot and cannot collide with live
--  rows (the live function never reads hist.*).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.fn_api_hist_jobs_v1(
        _season text, _page integer, _pagesize integer, _company text, _search text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _page_i integer; _size_i integer; _off integer; _co text; _q text; _result json;
BEGIN
    _page_i := GREATEST(COALESCE(_page,1),1);
    _size_i := LEAST(GREATEST(COALESCE(_pagesize,20),1),100);
    _off    := (_page_i-1)*_size_i;
    _co     := COALESCE(_company,'');
    _q      := COALESCE(_search,'');

    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR','message','Unknown season: '||_season)::text;
    END IF;

    WITH page AS (
        SELECT j.*, COUNT(*) OVER () AS totalcount
        FROM hist.jobs j
        WHERE j.season_id = _season
          AND (_co = '' OR j.company ILIKE '%'||_co||'%')
          AND (_q  = '' OR j.job_profile ILIKE '%'||_q||'%' OR j.company ILIKE '%'||_q||'%')
        ORDER BY j.created_at DESC NULLS LAST, j.job_id
        LIMIT _size_i OFFSET _off
    )
    SELECT json_build_object(
        'Items', COALESCE(json_agg(json_build_object(
            'id', p.job_id,
            'supersetjobidentifier', NULL,
            'company', p.company,
            'jobprofile', p.job_profile,
            'placementcategory', p.placement_category,
            'placementcategorycode', p.placement_category_code,
            'content', NULL,
            'createdat', p.created_at,
            'deadline', p.deadline,
            'location', p.location,
            'package', p.package_rupees,
            'packageinfo', NULL,
            'jobdescription', NULL,
            'placementtype', NULL,
            'status', 'Archived',
            'posteddatetime', NULL,
            'updateddatetime', NULL,
            'eligiblitymarks', (SELECT COALESCE(json_agg(json_build_object(
                    'id', NULL, 'sysjobuuid', NULL, 'level', m.level,
                    'criteria', m.criteria, 'status', 'Archived',
                    'posteddatetime', NULL, 'updateddatetime', NULL)), '[]'::json)
                FROM (SELECT DISTINCT e.level,
                             trim(trailing '.' from trim(trailing '0' from e.criteria::text)) AS criteria
                        FROM hist.job_eligibility e
                       WHERE e.season_id = _season AND e.job_id = p.job_id) m),
            'documents', '[]'::json)
            ORDER BY p.created_at DESC NULLS LAST, p.job_id), '[]'::json),
        'TotalCount', COALESCE(MAX(p.totalcount), 0),
        'Page', _page_i,
        'PageSize', _size_i,
        'TotalPages', COALESCE(CEIL(MAX(p.totalcount)::numeric / _size_i), 0))
    INTO _result
    FROM page p;

    RETURN _result::text;
END;
$$;


-- ---------------------------------------------------------------------------
--  fn_api_hist_jobdetail_v1 — job detail for the archived season.
--  Same envelope + data shape as public.fn_api_select_jobdetail_v1, read from
--  hist.jobs + hist.job_eligibility(_courses). eligiblitycourses carries the
--  snapshot's real course names; allowedgenders / requiredskills / hiringflow
--  are null and documents is [] (not captured in the snapshot — never faked).
--  The id is the snapshot's own job_id, so a live id cannot resolve here.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.fn_api_hist_jobdetail_v1(_jobid text, _season text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _job json;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR','message','Unknown season: '||_season)::text;
    END IF;

    SELECT json_build_object(
        'status', 'SUCCESS',
        'data', json_build_object(
            'id', j.job_id,
            'supersetjobidentifier', NULL,
            'company', j.company,
            'jobprofile', j.job_profile,
            'placementcategory', j.placement_category,
            'placementcategorycode', j.placement_category_code,
            'content', NULL,
            'createdat', j.created_at,
            'deadline', j.deadline,
            'location', j.location,
            'package', j.package_rupees,
            'packageinfo', NULL,
            'jobdescription', NULL,
            'placementtype', NULL,
            'status', 'Archived',
            'posteddatetime', NULL,
            'updateddatetime', NULL,
            'eligiblitymarks', (SELECT COALESCE(json_agg(json_build_object(
                    'id', NULL, 'sysjobuuid', NULL, 'level', m.level,
                    'criteria', m.criteria, 'status', 'Archived',
                    'posteddatetime', NULL, 'updateddatetime', NULL)), '[]'::json)
                FROM (SELECT DISTINCT e.level,
                             trim(trailing '.' from trim(trailing '0' from e.criteria::text)) AS criteria
                        FROM hist.job_eligibility e
                       WHERE e.season_id = _season AND e.job_id = j.job_id) m),
            'eligiblitycourses', (SELECT COALESCE(json_agg(json_build_object(
                    'id', NULL, 'sysjobuuid', NULL, 'coursename', c.coursename,
                    'status', 'Archived', 'posteddatetime', NULL, 'updateddatetime', NULL)), '[]'::json)
                FROM (SELECT DISTINCT c2.course_name AS coursename
                        FROM hist.job_eligibility_courses c2
                       WHERE c2.season_id = _season AND c2.job_id = j.job_id) c),
            'allowedgenders', NULL,
            'requiredskills', NULL,
            'hiringflow', NULL,
            'documents', '[]'::json))
    INTO _job
    FROM hist.jobs j
    WHERE j.season_id = _season AND j.job_id = _jobid
    LIMIT 1;

    IF _job IS NULL THEN
        RETURN json_build_object('status','ERROR','message','Job not found')::text;
    END IF;
    RETURN _job::text;
END;
$$;


-- ---------------------------------------------------------------------------
--  fn_api_hist_roster_v1 — placed-student roster for one company (live envelope).
--  Returns { status, message?, job, placedCount, students[...] }. The synthetic
--  `job` carries status 'Archived' and null posting fields (the snapshot has no
--  job postings behind a roster). Student rows keep the live key names; branch/
--  campus/email/dates are null (absent from the snapshot), role + package (INR)
--  are real.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.fn_api_hist_roster_v1(_company text, _season text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _ckey text; _count integer; _result json;
BEGIN
    _ckey := lower(btrim(regexp_replace(COALESCE(_company,''),'\s+',' ','g')));

    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR','message','Unknown season: '||_season)::text;
    END IF;

    SELECT COUNT(DISTINCT COALESCE(p.enrollment_number, p.student_name, '#'||p.row_id))
      INTO _count
      FROM hist.placed_students p
     WHERE p.season_id = _season
       AND lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) = _ckey;

    IF _count IS NULL OR _count = 0 THEN
        RETURN json_build_object('status','ERROR','message','Company not found for season '||_season)::text;
    END IF;

    SELECT json_build_object(
        'status', 'SUCCESS',
        'job', json_build_object(
            'id', NULL, 'supersetjobidentifier', NULL,
            'company', min(p.company), 'jobprofile', NULL,
            'package', NULL, 'packageinfo', NULL, 'location', NULL,
            'deadline', NULL, 'status', 'Archived', 'posteddatetime', NULL),
        'placedCount', _count,
        'students', COALESCE(json_agg(json_build_object(
            'id', p.row_id,
            'rollno', p.enrollment_number,
            'studentname', p.student_name,
            'companyname', p.company,
            'placedat', NULL,
            'offeremailid', NULL,
            'branch', NULL,
            'program', NULL,
            'email', NULL,
            'role', p.role,
            'ctctotal', p.package_rupees,
            'ctcraw', NULL,
            'ctcbasis', NULL,
            'stipend', NULL,
            'employmenttype', NULL,
            'offersubject', NULL,
            'offerreceivedat', NULL,
            'branchfromroll', NULL,
            'batchyear', COALESCE((SELECT batch_year FROM hist.seasons WHERE season_id=_season), 2026),
            'campusfromroll', NULL,
            'campusextracted', NULL,
            'campus', NULL,
            'rolelevel', NULL)
            ORDER BY p.package_rupees DESC NULLS LAST, p.student_name), '[]'::json))
    INTO _result
    FROM hist.placed_students p
    WHERE p.season_id = _season
      AND lower(btrim(regexp_replace(p.company,'\s+',' ','g'))) = _ckey;

    RETURN _result::text;
END;
$$;


-- ---------------------------------------------------------------------------
--  fn_hist_hired_no_posting_v1 — "Also hired in the season, no archived
--  posting". The archived Jobs page lists the snapshot's real job POSTINGS
--  (hist.jobs). But the placement records (hist.companies / hist.placed_students)
--  cover many MORE companies — firms that hired students yet whose posting was
--  never captured in the snapshot. This function returns exactly those: every
--  company with a placement record for the season that has NO row in hist.jobs.
--
--  HONEST FIELDS ONLY. It returns what the snapshot actually recorded — company
--  name, students placed, average package (or the fallback), and the distinct
--  roles they were hired for (aggregated from placed_students, capped at 8 with
--  a rolecount hint). It deliberately does NOT invent a job profile, deadline,
--  eligibility criteria or description: none of that exists for these companies,
--  and faking it would blur postings with outcomes. This is an OUTCOME list,
--  never a posting list — the two must not be mixed.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.fn_hist_hired_no_posting_v1(_season text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _result json;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR','message','Unknown season: '||_season)::text;
    END IF;

    WITH roleagg AS (
        SELECT ps.company,
               ARRAY_AGG(DISTINCT ps.role ORDER BY ps.role) AS roles
        FROM hist.placed_students ps
        WHERE ps.season_id = _season
          AND ps.role IS NOT NULL AND btrim(ps.role) <> ''
        GROUP BY ps.company
    )
    SELECT COALESCE(json_agg(json_build_object(
        'company', c.name,
        'studentsplaced', c.students_count,
        'avgpackage', COALESCE(c.avg_package, c.fallback_package),
        'roles', (SELECT STRING_AGG(x, ' · ') FROM unnest(r.roles[1:8]) x),
        'rolecount', COALESCE(array_length(r.roles, 1), 0)
       ) ORDER BY c.students_count DESC NULLS LAST, c.name), '[]'::json)
    INTO _result
    FROM hist.companies c
    LEFT JOIN roleagg r ON r.company = c.name
    WHERE c.season_id = _season
      AND NOT EXISTS (
        SELECT 1 FROM hist.jobs j
        WHERE j.season_id = _season AND j.company = c.name
      );

    RETURN _result::text;
END;
$$;


-- ---------------------------------------------------------------------------
--  fn_hist_company_names_v1 — the plain list of company names with a placement
--  record for the season (from hist.companies). Historical-only. The LIVE
--  Placements screen cross-references this lightweight list to badge a live
--  company that ALSO appears in the archived season ("this firm hired in
--  2025-26 too"). It is a read-only annotation: the live API response is never
--  altered, and the badge only states that the company is present in last
--  season's records — it never blends the two seasons' figures.
--
--  Returns a bare JSON array of names (so the shared ReadFn passes it straight
--  through as Data), or {"status":"ERROR",...} for an unknown season.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.fn_hist_company_names_v1(_season text)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE _result json;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM hist.seasons WHERE season_id = _season) THEN
        RETURN json_build_object('status','ERROR','message','Unknown season: '||_season)::text;
    END IF;

    SELECT COALESCE(json_agg(d.name ORDER BY d.name), '[]'::json)
      INTO _result
      FROM (SELECT DISTINCT btrim(c.name) AS name
              FROM hist.companies c
             WHERE c.season_id = _season
               AND c.name IS NOT NULL
               AND btrim(c.name) <> '') d;

    RETURN _result::text;
END;
$$;
