-- ================================================================
-- Migration: student search (READ-SIDE ONLY, additive)
--
--   GET /api/placements/students?search=&page=&pageSize=
--     -> fn_api_select_student_search_v1(_page, _pagesize, _search)
--
-- The reader types a NAME, a ROLL NUMBER or an EMAIL and gets back the
-- student's placements: company, role, package, and the date they landed.
--
-- WHY ONE ROW PER STUDENT AND NOT PER (STUDENT, COMPANY):
--   a student legitimately holds two or three offers — 443 distinct
--   (roll, normalised-company) pairs across 403 rolls — so paginating the
--   pairs would let the same name appear on two different pages. The
--   offers ride along as a JSON array instead, so one result row is one
--   identity with everything attached. That is also what the reader asked
--   for: search a person, see ALL of their companies and packages.
--
-- SOURCES — nothing here is new, every column already exists:
--   offer_students          roll no / name / email / branch / program /
--                           college, aggregated PER ROLL first. Contact
--                           details are a property of the STUDENT, and 157
--                           of the 492 rows carry no email at all, so
--                           reading them off the one offer the reader
--                           happened to match would drop an address that
--                           sits on a sibling row.
--   offers + companies      role, CTC, stipend, employment type; one row
--                           per (roll, normalised company), highest CTC
--                           wins when two rows share a company.
--   job_placed_students
--     + jobs                the placement itself: the company DISPLAY
--                           name (which is the key /placements/:company
--                           looks up), placed_at and the job id.
--   fn_norm_company_v1      applied to BOTH sides, because that is exactly
--                           how fn_api_sync_offer_students_v1 decided the
--                           pair in the first place — matching on anything
--                           looser would silently drop pairs the sync
--                           accepted.
--
-- ROW SOURCES (verified against live data before shipping):
--   'placed'  420  every row of job_placed_students. All 420 match an
--                  offer by (roll, normalised company), so the LEFT JOIN
--                  to `offer` never has to invent a row.
--   'offer'    23  an offer for a company the student was never recorded
--                  as placed by. Omitting these would make a search that
--                  promises "everything about this student" quietly
--                  incomplete.
--
-- `_search` matches name, roll no, email and company, case-insensitively
-- (ILIKE), and a COMPANY match pulls back the whole student rather than
-- just that one offer — "who got placed at Infosys" is answered by showing
-- every offer that person holds.
--
-- Applying this file:
--   psql -U postgres -d jiit_placement -f SQL/migration_student_search.sql
-- ================================================================

CREATE OR REPLACE FUNCTION fn_api_select_student_search_v1(
    _page integer, _pagesize integer, _search text) RETURNS text AS $function$
DECLARE
    _total integer;
    _offset integer;
    _needle text;
    _result json;
BEGIN
    _offset := (_page - 1) * _pagesize;
    -- NULL would otherwise poison every `ILIKE '%' || _search || '%'` into a
    -- NULL predicate and return zero rows for an empty search box.
    _needle := COALESCE(btrim(_search), '');

    WITH student AS (
        -- One row per IDENTITY: the identity half of the answer.
        --
        -- 16 of the 492 offer rows carry no roll number (the MCA / BCA
        -- intake), and one of those carries no email either. Dropping them
        -- would make an email search miss a real person, so their key falls
        -- back to their name — every one of the 16 has a name. The DISPLAY
        -- roll stays NULL for them, so the UI prints an em dash rather than
        -- "nm:pranshu goel".
        SELECT COALESCE(NULLIF(btrim(os.roll_no), ''),
                        'nm:' || lower(btrim(os.name))) AS rollkey,
               NULLIF(btrim(os.roll_no), '') AS rollno,
               max(NULLIF(btrim(os.name), ''))    AS name,
               max(NULLIF(btrim(os.email), ''))   AS email,
               max(NULLIF(btrim(os.branch), ''))  AS branch,
               max(NULLIF(btrim(os.program), '')) AS program,
               max(NULLIF(btrim(os.college), '')) AS college
        FROM offer_students os
        WHERE COALESCE(NULLIF(btrim(os.roll_no), ''), btrim(os.name)) IS NOT NULL
        GROUP BY COALESCE(NULLIF(btrim(os.roll_no), ''),
                          'nm:' || lower(btrim(os.name))),
                 NULLIF(btrim(os.roll_no), '')
    ),
    placement AS (
        -- One row per placement. `company` is taken from JOBS, not from
        -- job_placed_students.company_name, because /placements/:company is
        -- keyed on the job's own spelling and a link built from the sync's
        -- copy would not always resolve.
        --
        -- `placedat` is the ARRIVAL of the congratulation mail
        -- (emails.received_at). `job_placed_students.placed_at` is a sync
        -- stamp: all 420 rows were backfilled with one of two timestamps on
        -- 2026-09-30, so reading it printed "Placed 30 September 2026" for
        -- everybody and made the newest-first offer ordering meaningless.
        -- The stamp survives only as a fallback when the mail link is gone.
        SELECT trim(jps.student_roll_no) AS rollkey,
               trim(jps.student_roll_no) AS rollno,
               COALESCE(fn_norm_company_v1(j.company), 'unknown') AS ckey,
               NULLIF(btrim(j.company), '') AS company,
               NULLIF(btrim(jps.student_name), '') AS placedname,
               COALESCE(em.received_at, jps.placed_at) AS placedat,
               jps.job_id AS jobid,
               NULLIF(btrim(j.jobprofile), '') AS jobprofile,
               jps.offer_email_id AS offeremailid,
               -- The POSTING's own numbers. Four of the five Infosys offers
               -- carry no ctc_total at all, so without these every one of
               -- them would read "Not disclosed" while the posting states
               -- 10 + 1, 6.25, 16 and 21 LPA outright. Both are trimmed
               -- down in `rowset`, which is where it is known whether the
               -- offer already carried a figure — shipping a job's whole
               -- packageinfo HTML on a hundred rows that do not need it
               -- would be pure weight.
               j.package AS advertised,
               j.packageinfo AS packageinfo
        FROM job_placed_students jps
        JOIN jobs j ON j.id = jps.job_id
        LEFT JOIN emails em ON em.id = jps.offer_email_id
        WHERE jps.student_roll_no IS NOT NULL
          AND btrim(jps.student_roll_no) <> ''
    ),
    offer AS (
        -- One row per (roll, company). DISTINCT ON rather than a GROUP BY so
        -- that role / ctc_raw / ctc_basis are the ones BELONGING to the CTC
        -- that won — a bare max() over each column independently could print
        -- one offer's number beside another offer's wording.
        SELECT DISTINCT ON (COALESCE(NULLIF(btrim(os.roll_no), ''),
                                     'nm:' || lower(btrim(os.name))),
                            COALESCE(fn_norm_company_v1(c.name), 'unknown'))
               COALESCE(NULLIF(btrim(os.roll_no), ''),
                        'nm:' || lower(btrim(os.name))) AS rollkey,
               NULLIF(btrim(os.roll_no), '') AS rollno,
               COALESCE(fn_norm_company_v1(c.name), 'unknown') AS ckey,
               NULLIF(btrim(c.name), '') AS company,
               NULLIF(btrim(COALESCE(NULLIF(btrim(os.role), ''), o.role)), '') AS role,
               o.ctc_total AS ctctotal,
               NULLIF(btrim(o.ctc_raw), '') AS ctcraw,
               o.ctc_basis AS ctcbasis,
               o.stipend AS stipend,
               NULLIF(btrim(o.employment_type), '') AS employmenttype,
               o.created_at AS offerat,
               o.email_id AS offeremailid
        FROM offer_students os
        JOIN offers o ON o.id = os.offer_id
        LEFT JOIN companies c ON c.id = o.company_id
        WHERE COALESCE(NULLIF(btrim(os.roll_no), ''), btrim(os.name)) IS NOT NULL
        ORDER BY COALESCE(NULLIF(btrim(os.roll_no), ''),
                          'nm:' || lower(btrim(os.name))),
                 COALESCE(fn_norm_company_v1(c.name), 'unknown'),
                 o.ctc_total DESC NULLS LAST,
                 o.created_at DESC,
                 o.id DESC
    ),
    rowset AS (
        SELECT p.rollkey,
               p.rollno,
               p.company,
               p.placedname,
               p.placedat,
               p.jobid,
               p.jobprofile,
               COALESCE(p.offeremailid, off.offeremailid) AS offeremailid,
               off.role,
               off.ctctotal,
               off.ctcraw,
               off.ctcbasis,
               off.stipend,
               off.employmenttype,
               off.offerat,
               -- Answered only when the offer itself said nothing: see the
               -- note in `placement`. A missing offer row (LEFT JOIN miss)
               -- also lands here, because there is nothing disclosed either.
               p.advertised,
               CASE WHEN off.ctctotal IS NOT NULL OR off.ctcraw IS NOT NULL
                    THEN NULL
                    ELSE p.packageinfo END AS packageinfo,
               'placed' AS source
        FROM placement p
        LEFT JOIN offer off ON off.rollkey = p.rollkey AND off.ckey = p.ckey

        UNION ALL

        SELECT off.rollkey,
               off.rollno,
               COALESCE(off.company, 'Not disclosed') AS company,
               NULL AS placedname,
               NULL::timestamptz AS placedat,
               NULL AS jobid,
               NULL AS jobprofile,
               off.offeremailid,
               off.role,
               off.ctctotal,
               off.ctcraw,
               off.ctcbasis,
               off.stipend,
               off.employmenttype,
               off.offerat,
               -- No job attached, so there is no posting to fall back to.
               NULL::real AS advertised,
               NULL AS packageinfo,
               'offer' AS source
        FROM offer off
        WHERE NOT EXISTS (
            SELECT 1 FROM placement p
            WHERE p.rollkey = off.rollkey AND p.ckey = off.ckey
        )
    ),
    matched AS (
        -- Which students qualify. Run on the per-offer rows so a company
        -- search works, then used as a SET of identities so that every offer
        -- of a qualifying student is returned, not only the row that matched.
        SELECT DISTINCT r.rollkey
        FROM rowset r
        LEFT JOIN student s ON s.rollkey = r.rollkey
        WHERE _needle = ''
           OR COALESCE(s.name, '')    ILIKE '%' || _needle || '%'
           OR COALESCE(r.rollno, '')  ILIKE '%' || _needle || '%'
           OR COALESCE(s.email, '')   ILIKE '%' || _needle || '%'
           OR COALESCE(r.company, '') ILIKE '%' || _needle || '%'
    ),
    page AS (
        -- One page of STUDENTS, ordered the way a directory is read: by
        -- name, then identity as the tie-break for blank names.
        SELECT m.rollkey
        FROM matched m
        LEFT JOIN student s ON s.rollkey = m.rollkey
        ORDER BY lower(COALESCE(s.name, '')), m.rollkey
        LIMIT _pagesize OFFSET _offset
    ),
    items AS (
        SELECT p.rollkey,
               -- The real roll number, or NULL for the 16 roll-less rows.
               max(r.rollno) AS rollno,
               -- `placedname` (from job_placed_students) is the fallback for
               -- a roll whose offer row has no name; every placement has one,
               -- so a matched student is never rendered as a blank card.
               COALESCE(max(s.name), max(r.placedname)) AS studentname,
               max(s.email) AS email,
               max(s.branch) AS branch,
               max(s.program) AS program,
               max(s.college) AS college,
               count(*) AS offercount,
               -- Highest DISCLOSED package across this student's offers.
               -- Null when none of them reports one — reported as null, never
               -- as zero, so the UI can print an em dash instead of "0".
               max(r.ctctotal) AS bestpackage,
               json_agg(
                   json_build_object(
                       'company', r.company,
                       'role', r.role,
                       'ctctotal', r.ctctotal,
                       'ctcraw', r.ctcraw,
                       'ctcbasis', r.ctcbasis,
                       'stipend', r.stipend,
                       'employmenttype', r.employmenttype,
                       'placedat', r.placedat,
                       'jobid', r.jobid,
                       'jobprofile', r.jobprofile,
                       'offerat', r.offerat,
                       'offeremailid', r.offeremailid,
                       'advertised', r.advertised,
                       'packageinfo', r.packageinfo,
                        'source', r.source
                   )
                   -- Newest placement first: the most recent outcome is the
                   -- one a reader is looking for, and the date is what makes
                   -- two offers from the same company distinguishable.
                   ORDER BY r.placedat DESC NULLS LAST, r.company NULLS LAST
               ) AS offers
        FROM page p
        JOIN rowset r ON r.rollkey = p.rollkey
        LEFT JOIN student s ON s.rollkey = r.rollkey
        GROUP BY p.rollkey
    )
    -- `rollkey` deliberately stays out of the payload: for the roll-less
    -- intake rows it is a synthetic `nm:<name>` value that would mean
    -- nothing to a reader. The display roll (`rollno`) is NULL there and is
    -- rendered as an em dash.
    SELECT (SELECT COUNT(*) FROM matched),
           COALESCE(json_agg(
                       json_build_object(
                           'rollno', i.rollno,
                           'studentname', i.studentname,
                           'email', i.email,
                           'branch', i.branch,
                           'program', i.program,
                           'college', i.college,
                           'offercount', i.offercount,
                           'bestpackage', i.bestpackage,
                           'offers', i.offers
                       )
                       ORDER BY lower(COALESCE(i.studentname, '')), i.rollkey),
                    '[]'::json)
    INTO _total, _result
    FROM items i;

    RETURN json_build_object(
        'Items', COALESCE(_result, '[]'::json),
        'TotalCount', _total,
        'Page', _page,
        'PageSize', _pagesize,
        'TotalPages', CEIL(_total::numeric / _pagesize))::text;
END;
$function$ LANGUAGE plpgsql;

COMMENT ON FUNCTION fn_api_select_student_search_v1(integer, integer, text) IS
    'Read-side student directory: one row per student, their offers as a JSON array. Matches on name / roll no / email / company.';
