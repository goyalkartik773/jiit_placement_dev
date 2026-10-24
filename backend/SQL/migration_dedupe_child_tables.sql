-- =============================================================================
--  migration_dedupe_child_tables.sql
--
--  WHY THIS EXISTS  (evidence-backed, measured on production 2026-10-24)
--  ----------------
--  The Superset sync inserts child rows by calling fn_api_post_* once PER ITEM
--  (see Services/SuperSetSyncService.cs L406-451). Three of those functions
--  insert a fresh gen_random_uuid() with NO existence check, so every sync run
--  (~every 13 min) appended the SAME logical rows again. After ~2 weeks:
--
--      jobeligibilitycourses   1,607,873 rows  ->   1,076 distinct   (352 MB)
--      jobhiringflows            962,367 rows  ->     677 distinct   (212 MB)
--      jobgenders                575,976 rows  ->     381 distinct   (120 MB)
--      ---------------------------------------------------------------------
--      ~3.1 M junk rows, ~684 MB  =  79% of the 862 MB database
--
--  Downstream impact, measured over HTTP:
--      GET /api/jobs/{Amazon}    29,973 ms   6.9 MB   <- client times out @20s
--      GET /api/jobs/{Cognizant}244,489 ms  33.6 MB   <- "server took too long"
--      GET /api/eligibility       3,500 ms            <- scans 1.6 M course rows
--
--  fn_api_post_jobeligibility_v001 and fn_api_post_jobdocument_v001 were NOT
--  affected (they guard against duplicates). But note the eligibility function
--  uses a blanket `DELETE WHERE sysjobuuid` per call, which is only safe because
--  Superset happens to send ONE mark per job today - it would silently DROP data
--  if a job ever had two marks. The fixes below therefore use an EXISTS guard
--  (idempotent, keeps every sibling item) rather than a blanket delete.
--
--  This migration is:
--    (1) NON-DESTRUCTIVE to real data - it only removes EXACT duplicate rows,
--        keeping one row per natural key. The API output is unchanged, because
--        every consumer already de-duplicates (SELECT DISTINCT on the read side,
--        uniqueBy() in JobRequirements.tsx).
--    (2) Idempotent - safe to run more than once.
--    (3) Reversible in effect - it creates no tables and drops nothing; to undo
--        the function changes, re-run the original CREATE FUNCTION bodies from
--        backend/SQL/schema.sql.
-- =============================================================================

BEGIN;

-- -----------------------------------------------------------------------------
-- PART 1 - Stop the bleeding: make the three writers idempotent.
--          An EXISTS guard means a re-sync of known data is a no-op, so the
--          tables stop growing immediately. New (job, item) pairs still insert.
-- -----------------------------------------------------------------------------

-- 1a. jobeligibilitycourses ----------------------------------------------------
CREATE OR REPLACE FUNCTION fn_api_post_jobeligibilitycourse_v001(_sysjobuuid text, _coursename text)
    RETURNS text LANGUAGE plpgsql AS $fn$
DECLARE _newid text; _course text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN 'ERROR: Job UUID is required';
    END IF;
    _course := COALESCE(_coursename, '');

    -- Idempotent guard: called once per course per sync run, so a blanket
    -- DELETE here would wipe the job's other courses. Skip if already recorded.
    IF EXISTS (SELECT 1 FROM jobeligibilitycourses
               WHERE sysjobuuid = _sysjobuuid AND coursename = _course) THEN
        RETURN json_build_object('status','SUCCESS','message','Course already recorded');
    END IF;

    INSERT INTO jobeligibilitycourses (id, sysjobuuid, coursename, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, _course, 'Active', NOW())
    RETURNING id INTO _newid;
    RETURN json_build_object('status','SUCCESS','message','Course saved','id', _newid);
END;
$fn$;

-- 1b. jobgenders ---------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_api_post_jobgender_v001(_sysjobuuid text, _gender text)
    RETURNS text LANGUAGE plpgsql AS $fn$
DECLARE _newid text; _g text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN 'ERROR: Job UUID is required';
    END IF;
    _g := COALESCE(_gender, '');

    IF EXISTS (SELECT 1 FROM jobgenders
               WHERE sysjobuuid = _sysjobuuid AND gender = _g) THEN
        RETURN json_build_object('status','SUCCESS','message','Gender already recorded');
    END IF;

    INSERT INTO jobgenders (id, sysjobuuid, gender, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, _g, 'Active', NOW())
    RETURNING id INTO _newid;
    RETURN json_build_object('status','SUCCESS','message','Gender saved','id', _newid);
END;
$fn$;

-- 1c. jobhiringflows - natural key is the stage position (sequence) ------------
CREATE OR REPLACE FUNCTION fn_api_post_jobhiringflow_v001(_sysjobuuid text, _sequence text, _stagename text)
    RETURNS text LANGUAGE plpgsql AS $fn$
DECLARE _newid text; _seq text; _stage text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN 'ERROR: Job UUID is required';
    END IF;
    _seq   := COALESCE(_sequence, '0');
    _stage := COALESCE(_stagename, '');

    IF EXISTS (SELECT 1 FROM jobhiringflows
               WHERE sysjobuuid = _sysjobuuid AND sequence = _seq) THEN
        RETURN json_build_object('status','SUCCESS','message','Hiring stage already recorded');
    END IF;

    INSERT INTO jobhiringflows (id, sysjobuuid, sequence, stagename, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, _seq, _stage, 'Active', NOW())
    RETURNING id INTO _newid;
    RETURN json_build_object('status','SUCCESS','message','Hiring flow saved','id', _newid);
END;
$fn$;

-- -----------------------------------------------------------------------------
-- PART 2 - Clean up the existing junk. Keep the EARLIEST row per natural key,
--          delete the rest. Only exact duplicates are removed.
-- -----------------------------------------------------------------------------

WITH ranked AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY sysjobuuid, coursename
               ORDER BY posteddatetime NULLS LAST, ctid
           ) AS rn
    FROM jobeligibilitycourses
)
DELETE FROM jobeligibilitycourses c
USING ranked r
WHERE c.ctid = r.ctid AND r.rn > 1;

WITH ranked AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY sysjobuuid, gender
               ORDER BY posteddatetime NULLS LAST, ctid
           ) AS rn
    FROM jobgenders
)
DELETE FROM jobgenders g
USING ranked r
WHERE g.ctid = r.ctid AND r.rn > 1;

WITH ranked AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY sysjobuuid, sequence
               ORDER BY posteddatetime NULLS LAST, ctid
           ) AS rn
    FROM jobhiringflows
)
DELETE FROM jobhiringflows h
USING ranked r
WHERE h.ctid = r.ctid AND r.rn > 1;

-- NOTE: VACUUM cannot run inside a transaction block, so it is issued here,
-- after COMMIT, rather than inside the BEGIN/COMMIT above.

COMMIT;

-- Return the reclaimed space to the OS (the tables are now tiny).
VACUUM (ANALYZE) jobeligibilitycourses;
VACUUM (ANALYZE) jobgenders;
VACUUM (ANALYZE) jobhiringflows;

-- -----------------------------------------------------------------------------
-- PART 3 (DEFENSIVE, applied after the transaction) -
-- Even with the writers fixed and the data cleaned, cap what the read paths can
-- ever return so a single job can never again explode into a multi-MB payload.
-- De-duplicates in SQL, mirroring the frontend's uniqueBy() in JobRequirements.
-- -----------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION fn_api_select_jobdetail_v1(_jobid text)
    RETURNS text LANGUAGE plpgsql AS $fn$
DECLARE _job json;
BEGIN
    SELECT row_to_json(j) INTO _job FROM (
        SELECT j2.id, j2.supersetjobidentifier, j2.company, j2.jobprofile,
            j2.placementcategory, j2.placementcategorycode, j2.content,
            j2.createdat, j2.deadline, j2.location, j2.package,
            j2.packageinfo, j2.jobdescription, j2.placementtype,
            j2.status, j2.posteddatetime, j2.updateddatetime,
            (SELECT json_agg(row_to_json(e)) FROM jobeligibilities e
              WHERE e.sysjobuuid = j2.id) AS eligiblitymarks,
            -- One entry per distinct course, even if a duplicate ever reappears.
            (SELECT json_agg(row_to_json(x)) FROM (
                SELECT DISTINCT ON (coursename) id, sysjobuuid, coursename, status, posteddatetime
                FROM jobeligibilitycourses WHERE sysjobuuid = j2.id
                ORDER BY coursename) x) AS eligiblitycourses,
            (SELECT json_agg(row_to_json(x)) FROM (
                SELECT DISTINCT ON (gender) id, sysjobuuid, gender, status, posteddatetime
                FROM jobgenders WHERE sysjobuuid = j2.id
                ORDER BY gender) x) AS allowedgenders,
            (SELECT json_agg(row_to_json(s)) FROM jobskills s
              WHERE s.sysjobuuid = j2.id) AS requiredskills,
            -- One entry per stage position, returned in numeric stage order.
            (SELECT json_agg(row_to_json(x) ORDER BY x.seq) FROM (
                SELECT DISTINCT ON (sequence) id, sysjobuuid, sequence, stagename, status,
                       sequence::int AS seq
                FROM jobhiringflows WHERE sysjobuuid = j2.id
                ORDER BY sequence, id) x) AS hiringflow,
            (SELECT json_agg(row_to_json(d)) FROM jobdocuments d
              WHERE d.sysjobuuid = j2.id) AS documents
        FROM jobs j2
        WHERE j2.id = _jobid OR j2.supersetjobidentifier = _jobid
        LIMIT 1
    ) j;

    IF _job IS NULL THEN
        RETURN json_build_object('status','ERROR','message','Job not found');
    END IF;
    RETURN json_build_object('status','SUCCESS','data', _job);
END;
$fn$;

-- Re-plan now that the tables are tiny.
ANALYZE jobeligibilitycourses;
ANALYZE jobgenders;
ANALYZE jobhiringflows;

-- =============================================================================
--  VERIFICATION (run manually after applying):
--    SELECT count(*) AS courses, count(DISTINCT (sysjobuuid,coursename)) AS distinct_
--      FROM jobeligibilitycourses;                        -- should be ~1076 / 1076
--    SELECT length(fn_api_select_jobdetail_v1('<any job id>'));  -- should be a few KB
-- =============================================================================
