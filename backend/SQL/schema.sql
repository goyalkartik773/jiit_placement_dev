--
-- PostgreSQL database dump
--

\restrict QxbPrsfPMO6pUTO37ncCfWnhPLkt4Qr09Vydo3w24BE4lM389f5TstXU0TqweeU

-- Dumped from database version 18.4
-- Dumped by pg_dump version 18.4

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: app_test; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA app_test;


--
-- Name: pg_trgm; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;


--
-- Name: EXTENSION pg_trgm; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION pg_trgm IS 'text similarity measurement and index searching based on trigrams';


--
-- Name: fn_api_admin_overview_v1(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_admin_overview_v1() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _mailbox_total integer;
    _result json;
BEGIN
    SELECT COUNT(*) INTO _mailbox_total FROM gmailmessages;

    SELECT json_build_object(
        'counts', (
            SELECT json_build_object(
                'jobs', (SELECT COUNT(*) FROM jobs),
                'jobsActive', (SELECT COUNT(*) FROM jobs WHERE status = 'Active'),
                'notices', (SELECT COUNT(*) FROM notices),
                'gmailMessages', (SELECT COUNT(*) FROM gmailmessages),
                'gmailAttachments', (SELECT COUNT(*) FROM gmailattachments),
                'emails', (SELECT COUNT(*) FROM emails),
                'emailsCanonical', (SELECT COUNT(*) FROM emails WHERE is_canonical = TRUE),
                'offers', (SELECT COUNT(*) FROM offers),
                'offerStudents', (SELECT COUNT(*) FROM offer_students),
                'mappings', (SELECT COUNT(*) FROM job_placed_students),
                'shortlistEvents', (SELECT COUNT(*) FROM shortlist_events),
                'shortlistStudents', (SELECT COUNT(*) FROM shortlist_students),
                'opportunities', (SELECT COUNT(*) FROM opportunities)
            )
        ),
        'mailbox', (
            SELECT json_build_object(
                'total', _mailbox_total,
                'processed', COUNT(*) FILTER (WHERE processingstatus = 'PROCESSED'),
                'reviewRequired', COUNT(*) FILTER (WHERE processingstatus = 'REVIEW_REQUIRED'),
                'irrelevant', COUNT(*) FILTER (WHERE processingstatus = 'IRRELEVANT'),
                'received', COUNT(*) FILTER (WHERE processingstatus = 'RECEIVED'),
                'failed', COUNT(*) FILTER (WHERE processingstatus NOT IN
                        ('PROCESSED', 'REVIEW_REQUIRED', 'IRRELEVANT', 'RECEIVED')),
                'finishedRate', CASE WHEN _mailbox_total = 0 THEN NULL ELSE
                    ROUND(100.0 * COUNT(*) FILTER (WHERE processingstatus IN ('PROCESSED', 'IRRELEVANT'))
                          / _mailbox_total, 1) END,
                'reviewRate', CASE WHEN _mailbox_total = 0 THEN NULL ELSE
                    ROUND(100.0 * COUNT(*) FILTER (WHERE processingstatus = 'REVIEW_REQUIRED')
                          / _mailbox_total, 1) END
            )
            FROM gmailmessages
        ),
        'classification', (
            SELECT json_build_object(
                'canonical', (SELECT COUNT(*) FROM emails WHERE is_canonical = TRUE),
                'classified', (SELECT COUNT(*) FROM emails
                               WHERE is_canonical = TRUE AND classification IS NOT NULL),
                'coverage', CASE
                    WHEN (SELECT COUNT(*) FROM emails WHERE is_canonical = TRUE) = 0 THEN NULL
                    ELSE ROUND(100.0 * (SELECT COUNT(*) FROM emails
                                        WHERE is_canonical = TRUE AND classification IS NOT NULL)
                               / (SELECT COUNT(*) FROM emails WHERE is_canonical = TRUE), 1) END,
                'shortlistedStudents', (SELECT COUNT(*) FROM shortlist_students)
            )
        ),
        'matching', (
            SELECT json_build_object(
                'studentsConsidered', (SELECT COUNT(DISTINCT TRIM(roll_no)) FROM offer_students
                                       WHERE roll_no IS NOT NULL AND TRIM(roll_no) <> ''),
                'studentsMapped', (SELECT COUNT(DISTINCT student_roll_no) FROM job_placed_students),
                'jobsMatched', (SELECT COUNT(DISTINCT job_id) FROM job_placed_students),
                'jobsWithoutPlacements', (SELECT GREATEST((SELECT COUNT(*) FROM jobs)
                                            - (SELECT COUNT(DISTINCT job_id) FROM job_placed_students), 0)),
                'companiesMatched', (SELECT COUNT(DISTINCT company_name) FROM job_placed_students),
                'companiesSkipped', (
                    SELECT COUNT(*) FROM (
                        SELECT DISTINCT fn_norm_company_v1(c.name) AS ckey
                        FROM offer_students os
                        JOIN offers o ON o.id = os.offer_id
                        JOIN companies c ON c.id = o.company_id
                        WHERE os.roll_no IS NOT NULL AND TRIM(os.roll_no) <> ''
                    ) oc
                    WHERE NOT EXISTS (SELECT 1 FROM jobs j WHERE fn_norm_company_v1(j.company) = oc.ckey)
                ),
                'lastRunAt', (SELECT MAX(startedat) FROM admin_script_runs WHERE script = 'offer_sync')
            )
        ),
        'integrity', (
            SELECT json_build_object(
                'orphanMappings', (SELECT COUNT(*) FROM job_placed_students jps
                                   WHERE NOT EXISTS (SELECT 1 FROM jobs j WHERE j.id = jps.job_id)),
                'orphanOffers', (SELECT COUNT(*) FROM job_placed_students jps
                                 WHERE NOT EXISTS (SELECT 1 FROM emails e WHERE e.id = jps.offer_email_id)),
                'duplicateMappings', (SELECT COUNT(*) FROM (
                    SELECT job_id, student_roll_no FROM job_placed_students
                    GROUP BY job_id, student_roll_no HAVING COUNT(*) > 1) d),
                'blankRolls', (SELECT COUNT(*) FROM job_placed_students
                               WHERE student_roll_no IS NULL OR TRIM(student_roll_no) = '')
            )
        ),
        'session', (
            SELECT json_build_object(
                'lastLogin', (SELECT startedat FROM admin_script_runs
                              WHERE script = 'login' AND status = 'completed'
                              ORDER BY startedat DESC LIMIT 1),
                'previousLogin', (SELECT startedat FROM (
                    SELECT startedat FROM admin_script_runs
                    WHERE script = 'login' AND status = 'completed'
                    ORDER BY startedat DESC OFFSET 1 LIMIT 1) p),
                'lastLogout', (SELECT startedat FROM admin_script_runs
                               WHERE script = 'logout'
                               ORDER BY startedat DESC LIMIT 1),
                'logins', (SELECT COUNT(*) FROM admin_script_runs
                           WHERE script = 'login' AND status = 'completed')
            )
        ),
        'lastRuns', (
            SELECT COALESCE(json_agg(row_to_json(l) ORDER BY l.startedat DESC), '[]'::json)
            FROM (
                SELECT DISTINCT ON (script) script, status, message, durationms, startedat, finishedat
                FROM admin_script_runs
                WHERE script <> 'login' AND script <> 'logout'
                ORDER BY script, startedat DESC
            ) l
        )
    ) INTO _result;

    RETURN _result::text;
END;
$$;


--
-- Name: fn_api_count_jobs_v001(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_count_jobs_v001() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _total integer;
BEGIN
    SELECT COUNT(*) INTO _total FROM jobs;
    RETURN json_build_object('totalJobs', _total);
END;
$$;


--
-- Name: fn_api_delete_all_gmail_v001(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_delete_all_gmail_v001() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _started timestamp with time zone := clock_timestamp();
    _attachments integer; _extractions integer; _messages integer;
    _attachments_before integer; _messages_before integer; _extractions_before integer;
BEGIN
    SELECT COUNT(*) INTO _attachments_before FROM gmailattachments;
    SELECT COUNT(*) INTO _extractions_before FROM emailextractions;
    SELECT COUNT(*) INTO _messages_before FROM gmailmessages;

    DELETE FROM gmailattachments;
    GET DIAGNOSTICS _attachments = ROW_COUNT;

    DELETE FROM emailextractions;
    GET DIAGNOSTICS _extractions = ROW_COUNT;

    DELETE FROM gmailmessages;
    GET DIAGNOSTICS _messages = ROW_COUNT;

    RETURN json_build_object(
        'status', 'SUCCESS',
        'message', 'Synced mailbox deleted',
        'messagesBefore', _messages_before,
        'attachmentsBefore', _attachments_before,
        'extractionsBefore', _extractions_before,
        'messagesDeleted', _messages,
        'attachmentsDeleted', _attachments,
        'extractionsDeleted', _extractions,
        'durationMs', EXTRACT(EPOCH FROM (clock_timestamp() - _started)) * 1000)::text;
END;
$$;


--
-- Name: fn_api_delete_all_jobs_v001(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_delete_all_jobs_v001() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _jobs integer;
    _doc_rows integer;
    _paths jsonb;
BEGIN
    SELECT COALESCE(jsonb_agg(documentpath), '[]'::jsonb)
      INTO _paths
      FROM jobdocuments
     WHERE documentpath IS NOT NULL AND documentpath <> '';

    DELETE FROM jobdocuments;
    GET DIAGNOSTICS _doc_rows = ROW_COUNT;
    DELETE FROM jobeligibilities;
    DELETE FROM jobeligibilitycourses;
    DELETE FROM jobgenders;
    DELETE FROM jobhiringflows;
    DELETE FROM jobskills;
    DELETE FROM jobs;
    GET DIAGNOSTICS _jobs = ROW_COUNT;

    RETURN json_build_object(
        'jobsDeleted', _jobs,
        'documentRowsDeleted', _doc_rows,
        'documentPaths', _paths);
END;
$$;


--
-- Name: fn_api_delete_all_placed_students_v001(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_delete_all_placed_students_v001() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _started timestamp with time zone := clock_timestamp();
    _rows integer;
    _students integer;
    _companies integer;
    _before integer;
BEGIN
    SELECT COUNT(*),
           COUNT(DISTINCT student_roll_no),
           COUNT(DISTINCT company_name)
    INTO _before, _students, _companies
    FROM job_placed_students;

    DELETE FROM job_placed_students;
    GET DIAGNOSTICS _rows = ROW_COUNT;

    RETURN json_build_object(
        'status', 'SUCCESS',
        'message', 'Job to student mappings deleted',
        'mappingsBefore', _before,
        'mappingsDeleted', _rows,
        'studentsCleared', _students,
        'companiesCleared', _companies,
        'durationMs', EXTRACT(EPOCH FROM (clock_timestamp() - _started)) * 1000)::text;
END;
$$;


--
-- Name: fn_api_insert_gmailattachment_v001(text, text, text, text, bigint, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_insert_gmailattachment_v001(_sysgmailmessageuuid text, _gmailattachmentid text, _filename text, _mimetype text, _filesize bigint, _filepath text, _extractedtext text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _sysgmailmessageuuid IS NULL OR TRIM(_sysgmailmessageuuid) = '' THEN
        RETURN json_build_object('status','ERROR','message','Gmail message UUID is required');
    END IF;

    INSERT INTO gmailattachments (id, sysgmailmessageuuid, gmailattachmentid, filename, mimetype, filesize, filepath, extractedtext, status, createdat)
    VALUES (gen_random_uuid()::text, _sysgmailmessageuuid, COALESCE(_gmailattachmentid,''), COALESCE(_filename,''), COALESCE(_mimetype,'application/octet-stream'), COALESCE(_filesize, 0), _filepath, _extractedtext, 'Active', NOW())
    ON CONFLICT (gmailattachmentid)
    DO UPDATE SET
        filename = EXCLUDED.filename,
        mimetype = EXCLUDED.mimetype,
        filesize = EXCLUDED.filesize,
        filepath = EXCLUDED.filepath,
        extractedtext = CASE WHEN EXCLUDED.extractedtext IS NOT NULL AND EXCLUDED.extractedtext != ''
            THEN EXCLUDED.extractedtext ELSE gmailattachments.extractedtext END,
        updatedat = NOW()
    RETURNING id INTO _newid;

    IF _newid IS NULL THEN
        SELECT id INTO _newid FROM gmailattachments WHERE gmailattachmentid = _gmailattachmentid;
    END IF;

    RETURN json_build_object('status','SUCCESS','message','Attachment saved','id', _newid);
END;
$$;


--
-- Name: fn_api_insert_gmailmessage_v001(text, text, text, text, text, text, text, text, text, text, text, text, text, text, boolean, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_insert_gmailmessage_v001(_gmailmessageid text, _gmailthreadid text, _sourcegroup text, _sourcegroupemail text, _sender text, _recipient text, _cc text, _bcc text, _replyto text, _subject text, _receivedat text, _bodytext text, _bodyhtml text, _snippet text, _hasattachments boolean, _labelids text, _rawpayload text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
DECLARE _existingid text;
BEGIN
    IF _gmailmessageid IS NULL OR TRIM(_gmailmessageid) = '' THEN
        RETURN json_build_object('status','ERROR','message','Gmail message ID is required');
    END IF;

    -- Check if already exists
    SELECT id INTO _existingid FROM gmailmessages WHERE gmailmessageid = _gmailmessageid;

    IF _existingid IS NOT NULL THEN
        -- Update existing
        UPDATE gmailmessages SET
            gmailthreadid = COALESCE(NULLIF(_gmailthreadid,''), gmailthreadid),
            sourcegroup = COALESCE(NULLIF(_sourcegroup,''), sourcegroup),
            sourcegroupemail = COALESCE(NULLIF(_sourcegroupemail,''), sourcegroupemail),
            sender = COALESCE(NULLIF(_sender,''), sender),
            recipient = COALESCE(NULLIF(_recipient,''), recipient),
            cc = COALESCE(NULLIF(_cc,''), cc),
            bcc = COALESCE(NULLIF(_bcc,''), bcc),
            replyto = COALESCE(NULLIF(_replyto,''), replyto),
            subject = COALESCE(NULLIF(_subject,''), subject),
            receivedat = COALESCE(NULLIF(_receivedat,''), receivedat),
            bodytext = COALESCE(NULLIF(_bodytext,''), bodytext),
            bodyhtml = COALESCE(NULLIF(_bodyhtml,''), bodyhtml),
            snippet = COALESCE(NULLIF(_snippet,''), snippet),
            hasattachments = COALESCE(_hasattachments, hasattachments),
            labelids = COALESCE(NULLIF(_labelids,''), labelids),
            rawpayload = COALESCE(NULLIF(_rawpayload,''), rawpayload),
            updatedat = NOW()
        WHERE gmailmessageid = _gmailmessageid
        RETURNING id INTO _newid;

        RETURN json_build_object('status','SUCCESS','message','Gmail message updated','id', _newid);
    ELSE
        -- Insert new
        INSERT INTO gmailmessages (id, gmailmessageid, gmailthreadid, sourcegroup, sourcegroupemail,
            sender, recipient, cc, bcc, replyto, subject, receivedat,
            bodytext, bodyhtml, snippet, hasattachments, labelids, rawpayload,
            processingstatus, createdat)
        VALUES (gen_random_uuid()::text, _gmailmessageid, COALESCE(NULLIF(_gmailthreadid,''), ''),
            NULLIF(_sourcegroup,''), NULLIF(_sourcegroupemail,''), NULLIF(_sender,''), NULLIF(_recipient,''),
            NULLIF(_cc,''), NULLIF(_bcc,''), NULLIF(_replyto,''), NULLIF(_subject,''), NULLIF(_receivedat,''),
            NULLIF(_bodytext,''), NULLIF(_bodyhtml,''), NULLIF(_snippet,''), COALESCE(_hasattachments, false),
            NULLIF(_labelids,''), NULLIF(_rawpayload,''), 'RECEIVED', NOW())
        RETURNING id INTO _newid;

        RETURN json_build_object('status','SUCCESS','message','Gmail message created','id', _newid);
    END IF;
END;
$$;


--
-- Name: fn_api_insert_studentplacement_v001(text, text, text, text, text, text, text, text, text, text, text, text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_insert_studentplacement_v001(_gmailmessageid text, _gmailmessageuuid text, _sourcegroup text, _sourcegroupemail text, _studentname text, _studentemail text, _companyname text, _jobprofile text, _package text, _location text, _batch text, _placementtype text, _jobuuid text, _notes text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
DECLARE _existingid text;
BEGIN
    IF _gmailmessageid IS NULL OR TRIM(_gmailmessageid) = '' THEN
        RETURN json_build_object('status','ERROR','message','Gmail message ID is required');
    END IF;

    -- Check if already exists for this message + student combo
    SELECT id INTO _existingid FROM studentplacements 
    WHERE gmailmessageid = _gmailmessageid 
    AND LOWER(TRIM(studentname)) = LOWER(TRIM(COALESCE(_studentname, '')));

    IF _existingid IS NOT NULL THEN
        -- Update existing
        UPDATE studentplacements SET
            companyname = COALESCE(NULLIF(_companyname,''), companyname),
            jobprofile = COALESCE(NULLIF(_jobprofile,''), jobprofile),
            package = COALESCE(NULLIF(_package,''), package),
            location = COALESCE(NULLIF(_location,''), location),
            batch = COALESCE(NULLIF(_batch,''), batch),
            placementtype = COALESCE(NULLIF(_placementtype,''), placementtype),
            jobuuid = COALESCE(NULLIF(_jobuuid,''), jobuuid),
            notes = COALESCE(NULLIF(_notes,''), notes),
            updatedat = NOW()
        WHERE id = _existingid
        RETURNING id INTO _newid;

        RETURN json_build_object('status','SUCCESS','message','Student placement updated','id', _newid);
    ELSE
        -- Insert new
        INSERT INTO studentplacements (id, gmailmessageid, gmailmessageuuid, sourcegroup, sourcegroupemail,
            studentname, studentemail, companyname, jobprofile, package, location, batch, placementtype,
            jobuuid, notes, status, createdat)
        VALUES (gen_random_uuid()::text, _gmailmessageid, NULLIF(_gmailmessageuuid,''), 
            NULLIF(_sourcegroup,''), NULLIF(_sourcegroupemail,''),
            NULLIF(_studentname,''), NULLIF(_studentemail,''),
            NULLIF(_companyname,''), NULLIF(_jobprofile,''), NULLIF(_package,''),
            NULLIF(_location,''), NULLIF(_batch,''), NULLIF(_placementtype,''),
            NULLIF(_jobuuid,''), NULLIF(_notes,''), 'EXTRACTED', NOW())
        RETURNING id INTO _newid;

        RETURN json_build_object('status','SUCCESS','message','Student placement created','id', _newid);
    END IF;
END;
$$;


--
-- Name: fn_api_offer_sync_changes_v1(timestamp with time zone); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_offer_sync_changes_v1(_since timestamp with time zone) RETURNS text
    LANGUAGE plpgsql
    AS $$
BEGIN
    RETURN (
        WITH new_rows AS (
            SELECT company_name, student_roll_no
            FROM job_placed_students
            WHERE placed_at >= _since
        )
        SELECT json_build_object(
            'mappingsInserted', (SELECT COUNT(*) FROM new_rows),
            'studentsAdded', (SELECT COUNT(DISTINCT student_roll_no) FROM new_rows),
            'companiesTouched', (SELECT COUNT(DISTINCT company_name) FROM new_rows),
            'changes', COALESCE((
                SELECT json_agg(x ORDER BY x.students DESC, x.company)
                FROM (SELECT company_name AS company, COUNT(*) AS students
                      FROM new_rows GROUP BY company_name) x), '[]'::json)
        )
    )::text;
END;
$$;


--
-- Name: fn_api_post_job_v001(text, text, text, text, text, text, text, text, text, text, numeric, text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_post_job_v001(_sysjobuuid text, _supersetjobidentifier text, _company text, _jobprofile text, _placementcategory text, _placementcategorycode text, _content text, _createdat text, _deadline text, _location text, _package numeric, _packageinfo text, _jobdescription text, _placementtype text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _supersetjobidentifier IS NULL OR TRIM(_supersetjobidentifier) = '' THEN
        RETURN 'ERROR: SuperSet job identifier is required';
    END IF;

    IF EXISTS (SELECT 1 FROM jobs WHERE supersetjobidentifier = _supersetjobidentifier) THEN
        UPDATE jobs
        SET company = COALESCE(_company, company),
            jobprofile = COALESCE(_jobprofile, jobprofile),
            placementcategory = COALESCE(_placementcategory, placementcategory),
            placementcategorycode = COALESCE(_placementcategorycode, placementcategorycode),
            content = COALESCE(_content, content),
            location = COALESCE(_location, location),
            package = COALESCE(_package, package),
            packageinfo = COALESCE(_packageinfo, packageinfo),
            jobdescription = COALESCE(_jobdescription, jobdescription),
            placementtype = COALESCE(_placementtype, placementtype),
            updateddatetime = NOW()
        WHERE supersetjobidentifier = _supersetjobidentifier;
        RETURN json_build_object('status','SUCCESS','message','Job updated',
            'id', (SELECT id FROM jobs WHERE supersetjobidentifier = _supersetjobidentifier));
    ELSE
        INSERT INTO jobs (id, supersetjobidentifier, company, jobprofile, placementcategory,
            placementcategorycode, content, createdat, deadline, location, package,
            packageinfo, jobdescription, placementtype, status, posteddatetime)
        VALUES (gen_random_uuid()::text, _supersetjobidentifier,
            COALESCE(_company,''), COALESCE(_jobprofile,''), COALESCE(_placementcategory,''),
            COALESCE(_placementcategorycode,''), COALESCE(_content,''),
            CASE WHEN _createdat IS NOT NULL AND _createdat <> '' THEN _createdat::timestamptz ELSE NULL END,
            CASE WHEN _deadline IS NOT NULL AND _deadline <> '' THEN _deadline::timestamptz ELSE NULL END,
            COALESCE(_location,'Unknown'), COALESCE(_package,0),
            COALESCE(_packageinfo,''), COALESCE(_jobdescription,''),
            COALESCE(_placementtype,''), 'Active', NOW())
        RETURNING id INTO _newid;
        RETURN json_build_object('status','SUCCESS','message','Job created','id', _newid);
    END IF;
END;
$$;


--
-- Name: fn_api_post_jobdocument_v001(text, text, text, text, text, bigint); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_post_jobdocument_v001(_sysjobuuid text, _documentidentifier text, _documentname text, _documentpath text, _contenttype text, _filesize bigint) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN json_build_object('status','ERROR','message','Job UUID is required');
    END IF;

    -- UPSERT: update if exists, insert if new
    INSERT INTO jobdocuments (id, sysjobuuid, documentidentifier, documentname, documentpath, contenttype, filesize, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, COALESCE(_documentidentifier,''), COALESCE(_documentname,''), COALESCE(_documentpath,''), COALESCE(_contenttype,'application/octet-stream'), COALESCE(_filesize, 0), 'Active', NOW())
    ON CONFLICT (documentidentifier)
    DO UPDATE SET
        documentname = EXCLUDED.documentname,
        documentpath = EXCLUDED.documentpath,
        contenttype = EXCLUDED.contenttype,
        filesize = EXCLUDED.filesize,
        updateddatetime = NOW()
    RETURNING id INTO _newid;

    IF _newid IS NULL THEN
        SELECT id INTO _newid FROM jobdocuments WHERE documentidentifier = _documentidentifier;
    END IF;

    RETURN json_build_object('status','SUCCESS','message','Document saved','id', _newid);
END;
$$;


--
-- Name: fn_api_post_jobeligibility_v001(text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_post_jobeligibility_v001(_sysjobuuid text, _level text, _criteria text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN 'ERROR: Job UUID is required';
    END IF;
    DELETE FROM jobeligibilities WHERE sysjobuuid = _sysjobuuid;
    INSERT INTO jobeligibilities (id, sysjobuuid, level, criteria, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, COALESCE(_level,''), COALESCE(_criteria,''), 'Active', NOW())
    RETURNING id INTO _newid;
    RETURN json_build_object('status','SUCCESS','message','Eligibility saved','id', _newid);
END;
$$;


--
-- Name: fn_api_post_jobeligibilitycourse_v001(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_post_jobeligibilitycourse_v001(_sysjobuuid text, _coursename text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN 'ERROR: Job UUID is required';
    END IF;
    INSERT INTO jobeligibilitycourses (id, sysjobuuid, coursename, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, COALESCE(_coursename,''), 'Active', NOW())
    RETURNING id INTO _newid;
    RETURN json_build_object('status','SUCCESS','message','Course saved','id', _newid);
END;
$$;


--
-- Name: fn_api_post_jobgender_v001(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_post_jobgender_v001(_sysjobuuid text, _gender text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN 'ERROR: Job UUID is required';
    END IF;
    INSERT INTO jobgenders (id, sysjobuuid, gender, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, COALESCE(_gender,''), 'Active', NOW())
    RETURNING id INTO _newid;
    RETURN json_build_object('status','SUCCESS','message','Gender saved','id', _newid);
END;
$$;


--
-- Name: fn_api_post_jobhiringflow_v001(text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_post_jobhiringflow_v001(_sysjobuuid text, _sequence text, _stagename text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN 'ERROR: Job UUID is required';
    END IF;
    INSERT INTO jobhiringflows (id, sysjobuuid, sequence, stagename, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, COALESCE(_sequence,'0'), COALESCE(_stagename,''), 'Active', NOW())
    RETURNING id INTO _newid;
    RETURN json_build_object('status','SUCCESS','message','Hiring flow saved','id', _newid);
END;
$$;


--
-- Name: fn_api_post_jobskill_v001(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_post_jobskill_v001(_sysjobuuid text, _skillname text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _sysjobuuid IS NULL OR TRIM(_sysjobuuid) = '' THEN
        RETURN 'ERROR: Job UUID is required';
    END IF;
    INSERT INTO jobskills (id, sysjobuuid, skillname, status, posteddatetime)
    VALUES (gen_random_uuid()::text, _sysjobuuid, COALESCE(_skillname,''), 'Active', NOW())
    RETURNING id INTO _newid;
    RETURN json_build_object('status','SUCCESS','message','Skill saved','id', _newid);
END;
$$;


--
-- Name: fn_api_post_notice_v001(text, text, text, text, text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_post_notice_v001(_sysidentifier text, _title text, _content text, _author text, _createdat text, _updatedat text, _postedby text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    IF _sysidentifier IS NULL OR TRIM(_sysidentifier) = '' THEN
        RETURN 'ERROR: SuperSet identifier is required';
    END IF;

    IF EXISTS (SELECT 1 FROM notices WHERE supersetidentifier = _sysidentifier) THEN
        UPDATE notices
        SET title = _title,
            content = COALESCE(_content, content),
            author = COALESCE(_author, author),
            createdat = CASE WHEN _createdat IS NOT NULL AND _createdat <> '' THEN _createdat::timestamptz ELSE createdat END,
            updatedat = CASE WHEN _updatedat IS NOT NULL AND _updatedat <> '' THEN _updatedat::timestamptz ELSE updatedat END,
            updateddatetime = NOW()
        WHERE supersetidentifier = _sysidentifier;
        RETURN json_build_object('status','SUCCESS','message','Notice updated',
            'id', (SELECT id FROM notices WHERE supersetidentifier = _sysidentifier));
    ELSE
        INSERT INTO notices (id, supersetidentifier, title, content, author, createdat, updatedat, status, posteddatetime)
        VALUES (gen_random_uuid()::text, _sysidentifier, _title, COALESCE(_content,''), COALESCE(_author,''),
            CASE WHEN _createdat IS NOT NULL AND _createdat <> '' THEN _createdat::timestamptz ELSE NULL END,
            CASE WHEN _updatedat IS NOT NULL AND _updatedat <> '' THEN _updatedat::timestamptz ELSE NULL END,
            'Active', NOW())
        RETURNING id INTO _newid;
        RETURN json_build_object('status','SUCCESS','message','Notice created','id', _newid);
    END IF;
END;
$$;


--
-- Name: fn_api_save_emailextraction_v001(text, text, boolean, text, text, text, text, text, text, numeric, text, text, text, text, text, text, text, text, text, text, text, text, text, text, text, text, text, text, text, text, text, integer, text, text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_save_emailextraction_v001(_sysgmailmessageuuid text, _category text, _isrelevant boolean, _rejectionreason text, _title text, _content text, _source text, _company text, _role text, _packagelpa numeric, _packagedetails text, _jobtype text, _location text, _joiningdate text, _deadline text, _interviewdate text, _round text, _venue text, _eventname text, _topic text, _speaker text, _startdate text, _enddate text, _registrationdeadline text, _registrationlink text, _prizepool text, _teamsize text, _organizer text, _eligibilitycriteria text, _hiringflow text, _students text, _totalstudents integer, _links text, _additionalinfo text, _processingstatus text, _validationmessage text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text; _existingid text;
BEGIN
    IF _sysgmailmessageuuid IS NULL OR TRIM(_sysgmailmessageuuid) = '' THEN
        RETURN json_build_object('status','ERROR','message','Gmail message UUID is required');
    END IF;

    -- Check if extraction exists
    SELECT id INTO _existingid FROM emailextractions WHERE sysgmailmessageuuid = _sysgmailmessageuuid;

    IF _existingid IS NOT NULL THEN
        UPDATE emailextractions SET
            category = COALESCE(_category, category),
            isrelevant = COALESCE(_isrelevant, isrelevant),
            rejectionreason = _rejectionreason,
            title = _title,
            content = _content,
            source = _source,
            company = _company,
            role = _role,
            packagelpa = _packagelpa,
            packagedetails = _packagedetails,
            jobtype = _jobtype,
            location = _location,
            joiningdate = _joiningdate,
            deadline = _deadline,
            interviewdate = _interviewdate,
            round = _round,
            venue = _venue,
            eventname = _eventname,
            topic = _topic,
            speaker = _speaker,
            startdate = _startdate,
            enddate = _enddate,
            registrationdeadline = _registrationdeadline,
            registrationlink = _registrationlink,
            prizepool = _prizepool,
            teamsize = _teamsize,
            organizer = _organizer,
            eligibilitycriteria = _eligibilitycriteria,
            hiringflow = _hiringflow,
            students = _students,
            totalstudents = COALESCE(_totalstudents, 0),
            links = _links,
            additionalinfo = _additionalinfo,
            processingstatus = COALESCE(_processingstatus, processingstatus),
            validationmessage = _validationmessage,
            updatedat = NOW()
        WHERE id = _existingid
        RETURNING id INTO _newid;

        RETURN json_build_object('status','SUCCESS','message','Extraction updated','id', _newid);
    ELSE
        INSERT INTO emailextractions (id, sysgmailmessageuuid, category, isrelevant, rejectionreason,
            title, content, source, company, role, packagelpa, packagedetails, jobtype, location,
            joiningdate, deadline, interviewdate, round, venue, eventname, topic, speaker,
            startdate, enddate, registrationdeadline, registrationlink, prizepool, teamsize,
            organizer, eligibilitycriteria, hiringflow, students, totalstudents, links,
            additionalinfo, processingstatus, validationmessage, createdat)
        VALUES (gen_random_uuid()::text, _sysgmailmessageuuid, COALESCE(_category,'irrelevant'),
            COALESCE(_isrelevant, false), _rejectionreason, _title, _content, _source, _company, _role,
            _packagelpa, _packagedetails, _jobtype, _location, _joiningdate, _deadline, _interviewdate,
            _round, _venue, _eventname, _topic, _speaker, _startdate, _enddate, _registrationdeadline,
            _registrationlink, _prizepool, _teamsize, _organizer, _eligibilitycriteria, _hiringflow,
            _students, COALESCE(_totalstudents, 0), _links, _additionalinfo,
            COALESCE(_processingstatus,'RECEIVED'), _validationmessage, NOW())
        RETURNING id INTO _newid;

        RETURN json_build_object('status','SUCCESS','message','Extraction saved','id', _newid);
    END IF;
END;
$$;


--
-- Name: fn_api_script_run_begin_v1(text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_script_run_begin_v1(_script text, _username text, _message text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    INSERT INTO admin_script_runs (id, script, status, username, message, startedat)
    VALUES (gen_random_uuid()::text, _script, 'running',
            NULLIF(TRIM(COALESCE(_username, '')), ''), _message, NOW())
    RETURNING id INTO _newid;

    RETURN json_build_object('status', 'SUCCESS', 'id', _newid)::text;
END;
$$;


--
-- Name: fn_api_script_run_begin_v1(text, text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_script_run_begin_v1(_script text, _username text, _message text, _run_trigger text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    INSERT INTO admin_script_runs (id, script, status, username, message, run_trigger, startedat)
    VALUES (gen_random_uuid()::text, _script, 'running',
            NULLIF(TRIM(COALESCE(_username, '')), ''), _message,
            NULLIF(TRIM(COALESCE(_run_trigger, '')), ''), NOW())
    RETURNING id INTO _newid;

    RETURN json_build_object('status', 'SUCCESS', 'id', _newid)::text;
END;
$$;


--
-- Name: fn_api_script_run_finish_v1(text, text, text, text, text, text, integer); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_script_run_finish_v1(_id text, _status text, _message text, _counters text, _output text, _error text, _durationms integer) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _updated integer;
BEGIN
    UPDATE admin_script_runs
    SET status = _status,
        message = _message,
        counters = NULLIF(COALESCE(_counters, ''), '')::jsonb,
        output = NULLIF(COALESCE(_output, ''), '')::jsonb,
        error = NULLIF(TRIM(COALESCE(_error, '')), ''),
        durationms = _durationms,
        finishedat = NOW()
    WHERE id = _id AND status = 'running';

    GET DIAGNOSTICS _updated = ROW_COUNT;

    RETURN json_build_object(
        'status', CASE WHEN _updated = 1 THEN 'SUCCESS' ELSE 'ERROR' END,
        'message', CASE WHEN _updated = 1 THEN 'Run recorded'
                        ELSE 'Run not found or already finished' END)::text;
END;
$$;


--
-- Name: fn_api_script_run_log_v1(text, text, text, text, text, text, integer); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_script_run_log_v1(_script text, _status text, _username text, _message text, _counters text, _output text, _durationms integer) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid text;
BEGIN
    INSERT INTO admin_script_runs
        (id, script, status, username, message, counters, output, durationms, startedat, finishedat)
    VALUES (gen_random_uuid()::text, _script, COALESCE(NULLIF(_status, ''), 'completed'),
            NULLIF(TRIM(COALESCE(_username, '')), ''), _message,
            NULLIF(COALESCE(_counters, ''), '')::jsonb,
            NULLIF(COALESCE(_output, ''), '')::jsonb,
            _durationms, NOW(), NOW())
    RETURNING id INTO _newid;

    RETURN json_build_object('status', 'SUCCESS', 'id', _newid)::text;
END;
$$;


--
-- Name: fn_api_select_branch_stats_v1(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_branch_stats_v1() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _result json;
BEGIN
    WITH
    -- Head-count denominators - see DATA CONTRACT (1).  `ord` is the display
    -- order the reference uses; it rides along into the response array order.
    denominators(ord, branch, totalstudents) AS (
        VALUES (1, 'CSE',         709),
               (2, 'ECE',         325),
               (3, 'IT',           62),
               (4, 'BT',           55),
               (5, 'Intg. MTech',  57),
               (6, 'EC-ACT',       52),
               (7, 'EE-VLSI',      62)
    ),
    -- JIIT's three official CTC bands plus our honest "never said" bucket.
    -- Thresholds are rupees: 6.00 L = 600000, 13.00 L = 1300000.
    bands(ord, band) AS (
        VALUES (1, 'Upto 5.99 L'),
               (2, '6.00 - 12.99 L'),
               (3, '13.00 L and above'),
               (4, 'Not disclosed')
    ),
    -- Fine-grained buckets for the Analytics distribution chart.  FIXED
    -- edges, approved as-is: 0-3, 3-4, 4-5, 5-6, 6-8, 8-10, 10-12, 12-15,
    -- 15-20, 20-25, 25-30, 30-40, 40-50, 50+ (LPA), then the honest
    -- "Not disclosed" tail so the columns still sum to `totaloffers`.
    -- `lo`/`hi` are RUPEES and exclusive at the top; NULL means no edge.
    fine_bands(ord, band, lo, hi) AS (
        VALUES (1,  '0 - 3 L',    0::numeric,   300000::numeric),
               (2,  '3 - 4 L',         300000,        400000),
               (3,  '4 - 5 L',         400000,        500000),
               (4,  '5 - 6 L',         500000,        600000),
               (5,  '6 - 8 L',         600000,        800000),
               (6,  '8 - 10 L',        800000,      1000000),
               (7,  '10 - 12 L',      1000000,      1200000),
               (8,  '12 - 15 L',      1200000,      1500000),
               (9,  '15 - 20 L',      1500000,      2000000),
               (10, '20 - 25 L',      2000000,      2500000),
               (11, '25 - 30 L',      2500000,      3000000),
               (12, '30 - 40 L',      3000000,      4000000),
               (13, '40 - 50 L',      4000000,      5000000),
               (14, '50+ L',          5000000, 999999999999),
               (15, 'Not disclosed',  NULL,          NULL)
    ),

    -- One row per placed (student, company) pair straight out of the sync table.
    placed AS (
        SELECT btrim(jps.student_roll_no) AS roll,
               jps.company_name,
               jps.offer_email_id
        FROM job_placed_students jps
        WHERE jps.student_roll_no IS NOT NULL
          AND btrim(jps.student_roll_no) <> ''
    ),
    -- Same rows tagged by the roll rule - an IMMUTABLE pure function of the
    -- roll, so one roll always yields one branch.
    cohort AS (
        SELECT p.roll,
               p.company_name,
               p.offer_email_id,
               fn_branch_from_roll_v1(p.roll)       AS branch,
               fn_batch_year_from_roll_v1(p.roll)   AS batch_year
        FROM placed p
    ),
    focus AS (
        SELECT c.*
        FROM cohort c
        WHERE c.branch IN ('CSE','ECE','IT','BT','EC-ACT','EE-VLSI','Intg. MTech')
          AND (c.batch_year = 2023
               OR (c.branch = 'Intg. MTech' AND c.batch_year = 2022))
    ),

    -- DISTINCT roll in the cohort + its branch (one branch per roll, so this
    -- is the "one row per head" spine every per-student figure hangs off).
    roll_branch AS (
        SELECT DISTINCT roll, branch FROM focus
    ),
    -- Best disclosed CTC per student, in rupees.  Joining offers on
    -- email_id can return several offers for one mail, which MAX folds away.
    best AS (
        SELECT f.roll, MAX(o.ctc_total) AS ctc
        FROM focus f
        JOIN offers o ON o.email_id = f.offer_email_id
        WHERE o.ctc_total IS NOT NULL AND o.ctc_total > 0
        GROUP BY f.roll
    ),
    -- One row per student, its branch, and the band it falls into.
    student_rows AS (
        SELECT rb.roll,
               rb.branch,
               b.ctc,
               CASE WHEN b.ctc IS NULL               THEN 4
                    WHEN b.ctc <  600000             THEN 1
                    WHEN b.ctc < 1300000             THEN 2
                    ELSE 3 END AS bno
        FROM roll_branch rb
        LEFT JOIN best b ON b.roll = rb.roll
    ),

    -- ---- fine-grained offer bands (ANALYTICS EXTENSION) -------------------
    -- ONE row per offer (the `focus` key), with that offer's OWN figure - an
    -- e-mail may carry several roles, so MAX folds them.  Deliberately NOT
    -- the per-student max: this chart counts offers, not heads.
    offer_rows AS (
        SELECT rb.branch,
               f.roll,
               f.company_name,
               f.offer_email_id,
               MAX(o.ctc_total) FILTER (WHERE o.ctc_total > 0) AS ctc
        FROM focus f
        JOIN roll_branch rb ON rb.roll = f.roll
        LEFT JOIN offers o  ON o.email_id = f.offer_email_id
        GROUP BY rb.branch, f.roll, f.company_name, f.offer_email_id
    ),
    -- `fine_bands` is the single source of truth for the edges.  Band 15 has
    -- no edges, so it can only be reached by COALESCE below - which is exactly
    -- the "no figure was ever disclosed" answer.
    fine_offer AS (
        SELECT r.branch,
               r.roll,
               COALESCE(fb.ord, 15) AS fbno
        FROM offer_rows r
        LEFT JOIN fine_bands fb
          ON r.ctc IS NOT NULL
         AND r.ctc >= fb.lo
         AND (fb.hi IS NULL OR r.ctc < fb.hi)
    ),

    -- ---- per-branch aggregates -------------------------------------------
    branch_counts AS (
        SELECT f.branch,
               COUNT(DISTINCT f.roll)      AS placedstudents,
               COUNT(*)                    AS totaloffers,
               COUNT(DISTINCT f.company_name) AS companies
        FROM focus f
        GROUP BY f.branch
    ),
    branch_pkg AS (
        -- AVG / median / MAX all run over ONE value per head (s.ctc), never
        -- over the offer rows - otherwise a student with 4 offers would be
        -- counted four times in the average.
        SELECT s.branch,
               COUNT(s.ctc)                                             AS studentswithpackage,
               ROUND(AVG(s.ctc) / 100000, 2)                            AS averagepackage,
               ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY s.ctc::double precision))::numeric
                     / 100000, 2)                                       AS medianpackage,
               ROUND(MAX(s.ctc)::numeric / 100000, 2)                   AS highestpackage
        FROM student_rows s
        WHERE s.ctc IS NOT NULL
        GROUP BY s.branch
    ),
    total_pkg AS (
        SELECT COUNT(s.ctc)                                             AS studentswithpackage,
               ROUND(AVG(s.ctc) / 100000, 2)                            AS averagepackage,
               ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY s.ctc::double precision))::numeric
                     / 100000, 2)                                       AS medianpackage,
               ROUND(MAX(s.ctc)::numeric / 100000, 2)                   AS highestpackage
        FROM student_rows s
        WHERE s.ctc IS NOT NULL
    ),

    -- ---- distribution ------------------------------------------------------
    -- The spine is denominators x bands, so a branch with zero placed
    -- students still returns all four bands at 0 instead of an empty array.
    dist_branch AS (
        SELECT d.branch, b.band, b.ord,
               COALESCE(n.students, 0) AS students
        FROM denominators d
        CROSS JOIN bands b
        LEFT JOIN (SELECT s.branch, s.bno, COUNT(*) AS students
                   FROM student_rows s
                   GROUP BY s.branch, s.bno) n
               ON n.branch = d.branch AND n.bno = b.ord
    ),
    dist_total AS (
        SELECT b.band, b.ord, COALESCE(n.students, 0) AS students
        FROM bands b
        LEFT JOIN (SELECT s.bno, COUNT(*) AS students
                   FROM student_rows s
                   GROUP BY s.bno) n ON n.bno = b.ord
    ),

    -- ---- fine-grained distribution (ANALYTICS EXTENSION, counted in OFFERS)
    -- Spine is denominators x fine_bands so an empty branch still returns all
    -- fifteen columns at 0 rather than a short array (chart axis stability).
    fine_dist_branch AS (
        SELECT d.branch, fb.band, fb.ord, COALESCE(n.offers, 0) AS offers
        FROM denominators d
        CROSS JOIN fine_bands fb
        LEFT JOIN (SELECT x.branch, x.fbno, COUNT(*) AS offers
                   FROM fine_offer x
                   GROUP BY x.branch, x.fbno) n
               ON n.branch = d.branch AND n.fbno = fb.ord
    ),
    fine_dist_total AS (
        SELECT fb.band, fb.ord, COALESCE(n.offers, 0) AS offers
        FROM fine_bands fb
        LEFT JOIN (SELECT x.fbno, COUNT(*) AS offers
                   FROM fine_offer x
                   GROUP BY x.fbno) n ON n.fbno = fb.ord
    ),

    -- ---- timeline (months are ISO YYYY-MM, sorted lexicographically) -------
    timeline AS (
        SELECT to_char(date_trunc('month', e.received_at), 'YYYY-MM') AS month,
               COUNT(*)                AS offers,
               COUNT(DISTINCT f.roll)  AS students,
               COUNT(DISTINCT f.company_name) AS companies
        FROM focus f
        JOIN emails e ON e.id = f.offer_email_id
        GROUP BY 1
    ),
    branch_timeline AS (
        SELECT f.branch,
               to_char(date_trunc('month', e.received_at), 'YYYY-MM') AS month,
               COUNT(*)               AS offers,
               COUNT(DISTINCT f.roll) AS students
        FROM focus f
        JOIN emails e ON e.id = f.offer_email_id
        GROUP BY 1, 2
    ),

    -- ---- timeline package overlays (ANALYTICS EXTENSION) ------------------
    -- One figure per head PER BUCKET: a student who appears twice in a month
    -- contributes their best offer of that month once.  The bucket is chosen
    -- from the SAME received_at that buckets the bar, so a later, better offer
    -- can never leak backwards into an earlier month's line.
    timeline_pkg AS (
        SELECT to_char(date_trunc('month', e.received_at), 'YYYY-MM') AS month,
               f.roll,
               MAX(o.ctc_total) FILTER (WHERE o.ctc_total > 0) AS ctc
        FROM focus f
        JOIN emails e ON e.id = f.offer_email_id
        LEFT JOIN offers o ON o.email_id = f.offer_email_id
        GROUP BY 1, f.roll
    ),
    timeline_stats AS (
        SELECT t.month,
               COUNT(t.ctc)                                    AS studentswithpackage,
               ROUND(AVG(t.ctc) / 100000, 2)                   AS averagepackage,
               ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY t.ctc::double precision))::numeric
                     / 100000, 2)                              AS medianpackage
        FROM timeline_pkg t
        GROUP BY 1
    ),
    -- Same three numbers bucketed by day - feeds the Month/Day switch.
    daily AS (
        SELECT to_char(date_trunc('day', e.received_at), 'YYYY-MM-DD') AS day,
               COUNT(*)               AS offers,
               COUNT(DISTINCT f.roll) AS students,
               COUNT(DISTINCT f.company_name) AS companies
        FROM focus f
        JOIN emails e ON e.id = f.offer_email_id
        GROUP BY 1
    ),
    daily_pkg AS (
        SELECT to_char(date_trunc('day', e.received_at), 'YYYY-MM-DD') AS day,
               f.roll,
               MAX(o.ctc_total) FILTER (WHERE o.ctc_total > 0) AS ctc
        FROM focus f
        JOIN emails e ON e.id = f.offer_email_id
        LEFT JOIN offers o ON o.email_id = f.offer_email_id
        GROUP BY 1, f.roll
    ),
    daily_stats AS (
        SELECT d.day,
               COUNT(d.ctc)                       AS studentswithpackage,
               ROUND(AVG(d.ctc) / 100000, 2)      AS averagepackage,
               ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY d.ctc::double precision))::numeric
                     / 100000, 2)                 AS medianpackage
        FROM daily_pkg d
        GROUP BY 1
    ),
    -- ---- CUMULATIVE overlays (ANALYTICS EXTENSION) ------------------------
    -- For cutoff `c` the pool is every figure that had already landed by the
    -- END of `c`, folded to ONE per head (their best so far), then averaged
    -- and medianed over that pool.  Rebuilt from the raw per-student figures
    -- on purpose: an average of per-bucket averages and - worse - an average
    -- of per-bucket MEDIANS would both be wrong, so the cumulative line never
    -- derives from the individual line.
    cum_month AS (
        SELECT c.month AS cutoff, p.roll, MAX(p.ctc) AS ctc
        FROM (SELECT DISTINCT month FROM timeline) c
        JOIN timeline_pkg p ON p.month <= c.month
        GROUP BY 1, 2
    ),
    cum_month_stats AS (
        SELECT m.cutoff                                AS month,
               COUNT(m.ctc)                            AS studentswithpackage,
               ROUND(AVG(m.ctc) / 100000, 2)           AS averagepackage,
               ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY m.ctc::double precision))::numeric
                     / 100000, 2)                      AS medianpackage
        FROM cum_month m
        GROUP BY 1
    ),
    cum_day AS (
        SELECT c.day AS cutoff, p.roll, MAX(p.ctc) AS ctc
        FROM (SELECT DISTINCT day FROM daily) c
        JOIN daily_pkg p ON p.day <= c.day
        GROUP BY 1, 2
    ),
    cum_day_stats AS (
        SELECT d.cutoff                          AS day,
               COUNT(d.ctc)                      AS studentswithpackage,
               ROUND(AVG(d.ctc) / 100000, 2)     AS averagepackage,
               ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY d.ctc::double precision))::numeric
                     / 100000, 2)                AS medianpackage
        FROM cum_day d
        GROUP BY 1
    ),
    -- Cumulative COUNTERS.  `cumoffers` is a plain running sum (every offer
    -- lands in exactly one bucket), but `cumstudents` has to be a genuine
    -- COUNT(DISTINCT roll): a running sum of the per-month unique counts would
    -- count a student once per month they appear in - 360 here, against a
    -- cohort of 345 - so it would overstate the bar every single month.
    cum_counts_month AS (
        SELECT c.cutoff,
               COUNT(*)               AS offers,
               COUNT(DISTINCT f.roll) AS students
        FROM (SELECT DISTINCT month AS cutoff FROM timeline) c
        CROSS JOIN focus f
        JOIN emails e ON e.id = f.offer_email_id
        WHERE to_char(date_trunc('month', e.received_at), 'YYYY-MM') <= c.cutoff
        GROUP BY 1
    ),
    -- Materialised so this runs ONCE. Left to the planner it gets inlined
    -- into `daily LEFT JOIN ... ON cm.cutoff = d.day`, where the text
    -- comparison `to_char(...) <= c.cutoff` cannot be estimated and reads as
    -- 1 row — so it joins as a NESTED LOOP, re-running the whole aggregate
    -- for every one of the 54 day rows. Measured: 588,593 index scans on
    -- `emails`, 1,765,779 buffer hits, 4.4s of a 4.6s request. Materialising
    -- pins the answer to one evaluation and does not alter a single value.
    cum_counts_day AS MATERIALIZED (
        SELECT c.cutoff,
               COUNT(*)               AS offers,
               COUNT(DISTINCT f.roll) AS students
        FROM (SELECT DISTINCT day AS cutoff FROM daily) c
        CROSS JOIN focus f
        JOIN emails e ON e.id = f.offer_email_id
        WHERE to_char(date_trunc('day', e.received_at), 'YYYY-MM-DD') <= c.cutoff
        GROUP BY 1
    ),

    -- ---- final per-branch rows --------------------------------------------
    branch_rows AS (
        SELECT d.ord,
               d.branch,
               d.totalstudents,
               COALESCE(cc.placedstudents, 0) AS placedstudents,
               COALESCE(cc.totaloffers,   0)  AS totaloffers,
               COALESCE(cc.companies,      0)  AS companies,
               COALESCE(bp.studentswithpackage, 0) AS studentswithpackage,
               bp.averagepackage,
               bp.medianpackage,
               bp.highestpackage
        FROM denominators d
        LEFT JOIN branch_counts cc ON cc.branch = d.branch
        LEFT JOIN branch_pkg    bp ON bp.branch = d.branch
    ),
    totals AS (
        SELECT (SELECT SUM(totalstudents) FROM denominators) AS totalstudents,
               (SELECT COUNT(DISTINCT roll)  FROM focus)     AS placedstudents,
               (SELECT COUNT(*)              FROM focus)     AS totaloffers,
               (SELECT COUNT(DISTINCT company_name) FROM focus) AS companies,
               tp.*
        FROM total_pkg tp
    )

    -- No FROM clause -> exactly one row, so INTO takes the whole object.
    SELECT json_build_object(
        'batch',            '2026-27',
        'graduatingbatch',  2027,
        'generatedat',      NOW(),
        'currency',         'LPA',
        'branches', (
            SELECT COALESCE(json_agg(json_build_object(
                       'branch',               br.branch,
                       'totalstudents',        br.totalstudents,
                       'placedstudents',       br.placedstudents,
                       'placementpercentage',  CASE WHEN br.totalstudents > 0
                                                    THEN ROUND(br.placedstudents * 100.0
                                                               / br.totalstudents, 2)
                                                    ELSE 0 END,
                       'totaloffers',          br.totaloffers,
                       'companies',            br.companies,
                       'studentswithpackage',  br.studentswithpackage,
                       'averagepackage',       br.averagepackage,
                       'medianpackage',        br.medianpackage,
                       'highestpackage',       br.highestpackage,
                       'distribution', (
                           SELECT COALESCE(json_agg(json_build_object(
                                      'band', d.band, 'students', d.students)
                                      ORDER BY d.ord), '[]'::json)
                           FROM dist_branch d WHERE d.branch = br.branch
                       ),
                       'finedistribution', (
                           SELECT COALESCE(json_agg(json_build_object(
                                      'band', d.band, 'offers', d.offers)
                                      ORDER BY d.ord), '[]'::json)
                           FROM fine_dist_branch d WHERE d.branch = br.branch
                       )) ORDER BY br.ord), '[]'::json)
            FROM branch_rows br
        ),
        'totals', (
            SELECT json_build_object(
                       'totalstudents',        t.totalstudents,
                       'placedstudents',       t.placedstudents,
                       'placementpercentage',  CASE WHEN t.totalstudents > 0
                                                    THEN ROUND(t.placedstudents * 100.0
                                                               / t.totalstudents, 2)
                                                    ELSE 0 END,
                       'totaloffers',          t.totaloffers,
                       'companies',            t.companies,
                       'studentswithpackage',  t.studentswithpackage,
                       'averagepackage',       t.averagepackage,
                       'medianpackage',        t.medianpackage,
                       'highestpackage',       t.highestpackage,
                       'distribution', (
                           SELECT COALESCE(json_agg(json_build_object(
                                      'band', d.band, 'students', d.students)
                                      ORDER BY d.ord), '[]'::json)
                           FROM dist_total d),
                       'finedistribution', (
                           SELECT COALESCE(json_agg(json_build_object(
                                      'band', d.band, 'offers', d.offers)
                                      ORDER BY d.ord), '[]'::json)
                           FROM fine_dist_total d)
            ) FROM totals t
        ),
        'timeline', (
            SELECT COALESCE(json_agg(json_build_object(
                       'month', tl.month, 'offers', tl.offers,
                       'students', tl.students, 'companies', tl.companies,
                       'cumoffers', COALESCE(cm.offers, 0),
                       'cumstudents', COALESCE(cm.students, 0),
                       'studentswithpackage', COALESCE(ts.studentswithpackage, 0),
                       'averagepackage', ts.averagepackage,
                       'medianpackage', ts.medianpackage,
                       'cumstudentswithpackage', COALESCE(cs.studentswithpackage, 0),
                       'cumaveragepackage', cs.averagepackage,
                       'cummedianpackage', cs.medianpackage)
                       ORDER BY tl.month), '[]'::json)
            FROM timeline tl
            LEFT JOIN timeline_stats ts ON ts.month = tl.month
            LEFT JOIN cum_month_stats cs ON cs.month = tl.month
            LEFT JOIN cum_counts_month cm ON cm.cutoff = tl.month
        ),
        'daily', (
            SELECT COALESCE(json_agg(json_build_object(
                       'day', d.day, 'offers', d.offers,
                       'students', d.students, 'companies', d.companies,
                       'cumoffers', COALESCE(cm.offers, 0),
                       'cumstudents', COALESCE(cm.students, 0),
                       'studentswithpackage', COALESCE(ds.studentswithpackage, 0),
                       'averagepackage', ds.averagepackage,
                       'medianpackage', ds.medianpackage,
                       'cumstudentswithpackage', COALESCE(cds.studentswithpackage, 0),
                       'cumaveragepackage', cds.averagepackage,
                       'cummedianpackage', cds.medianpackage)
                       ORDER BY d.day), '[]'::json)
            FROM daily d
            LEFT JOIN daily_stats ds ON ds.day = d.day
            LEFT JOIN cum_day_stats cds ON cds.day = d.day
            LEFT JOIN cum_counts_day cm ON cm.cutoff = d.day
        ),
        'branchtimeline', (
            SELECT COALESCE(json_agg(json_build_object(
                       'branch', bl.branch, 'month', bl.month,
                       'offers', bl.offers, 'students', bl.students)
                       ORDER BY bl.branch, bl.month), '[]'::json)
            FROM branch_timeline bl
        )
    ) INTO _result;

    RETURN _result::text;
END;
$$;


--
-- Name: fn_api_select_company_placements_v1(integer, integer, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_company_placements_v1(_page integer, _pagesize integer, _search text) RETURNS text
    LANGUAGE plpgsql
    AS $_$
DECLARE
    _total integer;
    _offset integer;
    _result json;
BEGIN
    _offset := (_page - 1) * _pagesize;

    -- One row per distinct (normalised) company in the Jobs table
    SELECT COUNT(DISTINCT fn_norm_company_v1(company)) INTO _total
    FROM jobs
    WHERE _search = '' OR company ILIKE '%' || _search || '%';

    WITH job_company AS (
        SELECT id, company, jobprofile, package, packageinfo, location, deadline,
               status, posteddatetime, fn_norm_company_v1(company) AS ckey
        FROM jobs
    ),
    company_jobs AS (
        SELECT ckey,
               MIN(company) AS company,
               COUNT(*) AS jobcount,
               COUNT(*) FILTER (WHERE status = 'Active') AS activejobs,
               json_agg(json_build_object(
                   'id', j.id, 'company', j.company, 'jobprofile', j.jobprofile,
                   'package', j.package, 'packageinfo', j.packageinfo,
                   'location', j.location, 'deadline', j.deadline,
                   'status', j.status, 'posteddatetime', j.posteddatetime
               ) ORDER BY j.posteddatetime DESC NULLS LAST) AS jobs
        FROM job_company j
        GROUP BY ckey
    ),
    company_placed AS (
        -- THE DATE IS THE MAIL'S ARRIVAL, NOT THE SYNC STAMP.
        --
        -- `job_placed_students.placed_at` defaults to NOW() and was backfilled
        -- in bulk: all 420 rows carry one of two timestamps, both on
        -- 2026-09-30. Reading MIN/MAX of it therefore printed
        -- "Last offer 30 September 2026" for every single company and left
        -- "Recently placed / Newest offers first" ordering on an arbitrary
        -- tie — the list looked live but said nothing.
        --
        -- `emails.received_at` is when the congratulation mail actually landed
        -- (77 distinct dates from 2025-08-02 to 2026-09-29 across the same 420
        -- rows), which is the honest answer to "when was this student placed".
        -- The sync stamp is only kept as a defensive fallback for a row whose
        -- mail link is missing — zero rows take it in the live corpus.
        SELECT jc.ckey,
               COUNT(DISTINCT jps.student_roll_no) AS placedstudents,
               MIN(COALESCE(em.received_at, jps.placed_at)) AS firstplacedat,
               MAX(COALESCE(em.received_at, jps.placed_at)) AS lastplacedat
        FROM job_company jc
        JOIN job_placed_students jps ON jps.job_id = jc.id
        LEFT JOIN emails em ON em.id = jps.offer_email_id
        GROUP BY jc.ckey
    ),
    company_role_counts AS (
        SELECT p.ckey,
               -- grouped on the CANONICAL role: raw strings like
               -- "(L1, L2, L3)" vs "(L1, L2)" used to render as two
               -- identical-looking rows (45 / 26 for Infosys)
               COALESCE(fn_norm_role_v1(p.role), 'Not specified') AS role,
               COUNT(*) AS students,
               MAX(p.ctctotal) AS ctcmax
        FROM (
            -- one role per (company, student) - the earliest offer row wins
            SELECT DISTINCT ON (jc.ckey, jps.student_roll_no)
                   jc.ckey,
                   jps.student_roll_no,
                   COALESCE(NULLIF(trim(os.role), ''), NULLIF(trim(o.role), '')) AS role,
                   o.ctc_total AS ctctotal
            FROM job_placed_students jps
            JOIN job_company jc ON jc.id = jps.job_id
            JOIN offer_students os ON os.roll_no IS NOT NULL
                                  AND trim(os.roll_no) = jps.student_roll_no
            JOIN offers o ON o.id = os.offer_id
            JOIN companies c ON c.id = o.company_id
                             AND fn_norm_company_v1(c.name) = jc.ckey
            ORDER BY jc.ckey, jps.student_roll_no, o.created_at, o.id
        ) p
        GROUP BY p.ckey, 2
    ),
    company_role_families AS (
        -- A role bucket reduced to its first two significant words, so that
        -- "Specialist Programmer - L1" and a packageinfo label saying
        -- "Specialist Programmer L3" can be seen as one family.
        SELECT ckey, role, students, ctcmax,
               regexp_replace(
                   btrim(regexp_replace(lower(role), '[^a-z0-9]+', ' ', 'g')),
                   '^([^ ]+ [^ ]+).*$', '\1') AS fam
        FROM company_role_counts
    ),
    company_role_catalog AS (
        -- The card must also show what the job ADVERTISES but nobody has
        -- landed yet, otherwise "Specialist Programmer - L3" is invisible
        -- even though the seat exists and holds zero students.  packageinfo
        -- is hand-written HTML, so a label qualifies only when it normalises
        -- to a role of a family that really does carry students: that one
        -- guard rejects all 41 labels elsewhere that are actually "Stipend
        -- during Internship", "Total CTC", "Duration of Internship", ...
        -- ``[^<]*`` keeps nested markup (which is always prose, never a
        -- role) out of the capture instead of tagging it back in.
        SELECT DISTINCT x.ck AS ckey, x.role
        FROM (
            SELECT jc.ckey AS ck,
                   fn_norm_role_v1(btrim(split_part(
                       replace(replace(m.mm[1], '&nbsp;', ' '), '&amp;', '&'),
                       ':', 1))) AS role
            FROM job_company jc
            CROSS JOIN LATERAL regexp_matches(
                       coalesce(jc.packageinfo, ''),
                       '<li[^>]*>([^<]*)</li>', 'gi') AS m(mm)
        ) x
        WHERE x.role IS NOT NULL AND length(x.role) <= 70
    ),
    company_roles AS (
        SELECT ckey,
               json_agg(json_build_object('role', role, 'students', students, 'ctcmax', ctcmax)
                        ORDER BY students DESC, role) AS roles
        FROM (
            SELECT ckey, role, students, ctcmax FROM company_role_families
            UNION ALL
            -- an advertised seat nobody has filled yet, shown as 0
            SELECT k.ckey, k.role, 0, NULL
            FROM company_role_catalog k
            WHERE NOT EXISTS (
                      SELECT 1 FROM company_role_families a
                      WHERE a.ckey = k.ckey AND a.role = k.role)
              AND EXISTS (
                      SELECT 1 FROM company_role_families b
                      WHERE b.ckey = k.ckey
                        AND b.fam = regexp_replace(
                                btrim(regexp_replace(lower(k.role),
                                                     '[^a-z0-9]+', ' ', 'g')),
                                '^([^ ]+ [^ ]+).*$', '\1'))
        ) u
        GROUP BY ckey
    ),
    -- One row per (company, student); branch / campus come from the roll
    -- rule, so these three arrays always sum to `placedstudents`.
    company_student AS (
        SELECT DISTINCT ON (jc.ckey, jps.student_roll_no)
               jc.ckey, jps.student_roll_no
        FROM job_placed_students jps
        JOIN job_company jc ON jc.id = jps.job_id
    ),
    company_branch_counts AS (
        -- The roll rule is canonical (CSE / ECE / IT / MTech …) and wins
        -- whenever it lands on a real branch.  "Other" and "JUIT" both mean
        -- "our ranges did not resolve this roll" (the 22803xxx series, and
        -- every alpha roll such as 231B007), so the branch the email itself
        -- named is what fills those holes.
        SELECT cs.ckey,
               CASE
                   WHEN fn_branch_from_roll_v1(cs.student_roll_no)
                        NOT IN ('Other', 'JUIT')
                       THEN fn_branch_from_roll_v1(cs.student_roll_no)
                   ELSE COALESCE(NULLIF(sbc.branch_extracted, ''),
                                 fn_branch_from_roll_v1(cs.student_roll_no))
               END AS branch,
               COUNT(*) AS students
        FROM company_student cs
        LEFT JOIN student_branch_campus sbc ON sbc.roll_no = cs.student_roll_no
        GROUP BY 1, 2
    ),
    company_campus_counts AS (
        -- Resolved campus: the roll's '99' prefix splits Sector 62 / 128,
        -- the ``University`` cell only overrides for a different institution
        -- (JUET Guna).  Falls back to the raw roll rule if the table has not
        -- been refreshed yet.
        SELECT cs.ckey,
               COALESCE(sbc.campus,
                        fn_campus_from_roll_v1(cs.student_roll_no)) AS campus,
               COUNT(*) AS students
        FROM company_student cs
        LEFT JOIN student_branch_campus sbc ON sbc.roll_no = cs.student_roll_no
        GROUP BY 1, 2
    ),
    company_branches AS (
        SELECT ckey,
               json_agg(json_build_object('branch', branch, 'students', students)
                        ORDER BY students DESC, branch) AS branches
        FROM company_branch_counts
        GROUP BY ckey
    ),
    company_campuses AS (
        SELECT ckey,
               json_agg(json_build_object('campus', campus, 'students', students)
                        ORDER BY students DESC, campus) AS campuses
        FROM company_campus_counts
        GROUP BY ckey
    )
    SELECT json_agg(row_to_json(t) ORDER BY t.placedstudents DESC, t.company) INTO _result
    FROM (
        SELECT cj.company,
               cj.jobcount,
               cj.activejobs,
               COALESCE(cp.placedstudents, 0) AS placedstudents,
               cp.firstplacedat,
               cp.lastplacedat,
               cj.jobs,
               COALESCE(cr.roles, '[]'::json) AS roles,
               COALESCE(cbr.branches, '[]'::json) AS branches,
               COALESCE(ccm.campuses, '[]'::json) AS campuses
        FROM company_jobs cj
        LEFT JOIN company_placed cp ON cp.ckey = cj.ckey
        LEFT JOIN company_roles cr ON cr.ckey = cj.ckey
        LEFT JOIN company_branches cbr ON cbr.ckey = cj.ckey
        LEFT JOIN company_campuses ccm ON ccm.ckey = cj.ckey
        WHERE _search = '' OR cj.company ILIKE '%' || _search || '%'
        ORDER BY COALESCE(cp.placedstudents, 0) DESC, cj.company ASC
        LIMIT _pagesize OFFSET _offset
    ) t;

    RETURN json_build_object(
        'Items', COALESCE(_result, '[]'::json),
        'TotalCount', _total,
        'Page', _page,
        'PageSize', _pagesize,
        'TotalPages', CEIL(_total::numeric / _pagesize))::text;
END;
$_$;


--
-- Name: fn_api_select_dashboard_v1(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_dashboard_v1() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _result json;
BEGIN
    SELECT json_build_object(
        'totalJobs', (SELECT COUNT(*) FROM jobs WHERE status = 'Active'),
        'totalNotices', (SELECT COUNT(*) FROM notices WHERE status = 'Active'),
        'totalGmailMessages', (SELECT COUNT(*) FROM gmailmessages),
        'gmailProcessed', (SELECT COUNT(*) FROM gmailmessages WHERE processingstatus = 'PROCESSED'),
        'gmailReviewRequired', (SELECT COUNT(*) FROM emailextractions WHERE processingstatus = 'REVIEW_REQUIRED'),
        'totalExtractions', (SELECT COUNT(*) FROM emailextractions),
        'placementOffers', (SELECT COUNT(*) FROM emailextractions WHERE category = 'placement_offer' AND isrelevant = true),
        'jobPostings', (SELECT COUNT(*) FROM emailextractions WHERE category = 'job_posting' AND isrelevant = true)
    ) INTO _result;

    RETURN _result;
END;
$$;


--
-- Name: fn_api_select_email_notice_detail_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_email_notice_detail_v1(_emailid text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _e record;
    _body text;
    _bodylength integer;
    _students json;
    _rounds json;
    _attachments json;
BEGIN
    SELECT e.id,
           e.gmail_message_id AS gmailmessageid,
           e.subject,
           LEFT(COALESCE(e.snippet, e.body_clean, e.body_text, ''), 300) AS snippet,
           e.sender,
           e.sender_email AS senderemail,
           e.recipient,
           e.cc,
           e.received_at AS receivedat,
           COALESCE(e.classification, 'UNKNOWN') AS classification,
           e.classification_confidence AS confidence,
           e.classification_method AS method,
           e.has_attachments AS hasattachments,
           e.revision_of IS NOT NULL AS isrevision,
           CASE COALESCE(e.classification, 'UNKNOWN')
               WHEN 'SHORTLIST' THEN 'Shortlist'
               WHEN 'SELECTION_PROCESS_NOTICE' THEN 'Selection process'
               WHEN 'HACKATHON' THEN 'Hackathon'
               WHEN 'EVENT' THEN 'Event'
               WHEN 'REGISTRATION' THEN 'Registration'
               WHEN 'WEBINAR' THEN 'Webinar'
               WHEN 'WORKSHOP' THEN 'Workshop'
               WHEN 'INTERNSHIP_OPPORTUNITY' THEN 'Internship'
               WHEN 'JOB_OPPORTUNITY' THEN 'Job opportunity'
               WHEN 'GENERAL_PLACEMENT_NOTICE' THEN 'Placement notice'
               ELSE 'Unclassified'
           END AS classificationlabel,
           co.name AS company,
           CASE
               WHEN COALESCE(e.classification, 'UNKNOWN') = 'SHORTLIST' AND se.stage IS NOT NULL
                   THEN INITCAP(LOWER(REPLACE(se.stage, '_', ' ')))
               ELSE NULLIF(op.event_name, '')
           END AS headline,
           COALESCE(se.deadline, op.deadline) AS deadline,
           NULLIF(op.registration_link, '') AS link,
           se.stage AS stage,
           se.stage_raw AS stageraw,
           COALESCE(se.interview_dates, '[]'::json) AS interviewdates,
           NULLIF(se.evidence, '') AS evidence,
           NULLIF(op.career_note, '') AS careernote,
           COALESCE(op.stages, '[]'::json) AS opstages,
           COALESCE(op.eligibility, '[]'::json) AS eligibility,
           se.id AS eventid,
           COALESCE(e.body_clean, e.body_text, '') AS rawbody
    INTO _e
    FROM emails e
    LEFT JOIN shortlist_events se ON se.email_id = e.id
    LEFT JOIN opportunities op ON op.email_id = e.id
    LEFT JOIN companies co ON co.id = COALESCE(se.company_id, op.company_id)
    WHERE e.id = _emailid
      AND e.is_canonical = TRUE
      AND e.dedup_of IS NULL;

    IF NOT FOUND THEN
        RETURN json_build_object('found', FALSE)::text;
    END IF;

    -- Body ships whole but capped (live max: 139,129 chars); the untouched
    -- length travels along so the UI can disclose the truncation honestly.
    _body := LEFT(_e.rawbody, 60000);
    _bodylength := LENGTH(_e.rawbody);

    SELECT COALESCE(json_agg(json_build_object(
               'rollno', ss.roll_no, 'name', ss.name, 'branch', ss.branch,
               'program', ss.program, 'college', ss.college,
               'status', ss.status_raw)
               ORDER BY ss.roll_no NULLS LAST, ss.name), '[]'::json)
    INTO _students
    FROM shortlist_students ss
    WHERE ss.shortlist_event_id = _e.eventid;

    SELECT COALESCE(json_agg(json_build_object(
               'round', fc.round_name, 'count', fc.count,
               'evidence', fc.evidence)
               ORDER BY fc.round_order), '[]'::json)
    INTO _rounds
    FROM funnel_counts fc
    WHERE fc.email_id = _e.id;

    SELECT COALESCE(json_agg(json_build_object(
               'filename', a.filename, 'mimetype', a.mime_type,
               'filesize', a.file_size)
               ORDER BY a.file_size DESC NULLS LAST, a.filename), '[]'::json)
    INTO _attachments
    FROM email_attachments a
    WHERE a.email_id = _e.id;

    RETURN json_build_object(
        'found', TRUE,
        'id', _e.id,
        'gmailmessageid', _e.gmailmessageid,
        'subject', _e.subject,
        'snippet', _e.snippet,
        'sender', _e.sender,
        'senderemail', _e.senderemail,
        'recipient', _e.recipient,
        'cc', _e.cc,
        'receivedat', _e.receivedat,
        'classification', _e.classification,
        'classificationlabel', _e.classificationlabel,
        'confidence', _e.confidence,
        'method', _e.method,
        'hasattachments', _e.hasattachments,
        'isrevision', _e.isrevision,
        'company', _e.company,
        'headline', _e.headline,
        'deadline', _e.deadline,
        'link', _e.link,
        'stage', _e.stage,
        'stageraw', _e.stageraw,
        'interviewdates', _e.interviewdates,
        'evidence', _e.evidence,
        'careernote', _e.careernote,
        'stages', _e.opstages,
        'eligibility', _e.eligibility,
        'body', _body,
        'bodylength', _bodylength,
        'studentcount', json_array_length(_students),
        'students', _students,
        'rounds', _rounds,
        'attachments', _attachments)::text;
END;
$$;


--
-- Name: fn_api_select_email_notices_v1(integer, integer, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_email_notices_v1(_page integer, _pagesize integer, _search text, _type text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _total integer;
    _offset integer;
    _result json;
    _facets json;
BEGIN
    _offset := (_page - 1) * _pagesize;

    -- Count by classification (search applies, the type filter does not)
    SELECT COALESCE(json_agg(row_to_json(f) ORDER BY f.count DESC, f.classification), '[]'::json)
    INTO _facets
    FROM (
        SELECT COALESCE(e.classification, 'UNKNOWN') AS classification, COUNT(*) AS count
        FROM emails e
        WHERE e.is_canonical = TRUE
          AND e.dedup_of IS NULL
          AND COALESCE(e.classification, 'UNKNOWN') NOT IN ('FINAL_SELECTION', 'IRRELEVANT')
          AND (_search = '' OR e.subject ILIKE '%' || _search || '%'
               OR COALESCE(e.body_clean, e.body_text, '') ILIKE '%' || _search || '%'
               OR COALESCE(e.sender, '') ILIKE '%' || _search || '%')
        GROUP BY 1
    ) f;

    SELECT COUNT(*) INTO _total
    FROM emails e
    WHERE e.is_canonical = TRUE
      AND e.dedup_of IS NULL
      AND COALESCE(e.classification, 'UNKNOWN') NOT IN ('FINAL_SELECTION', 'IRRELEVANT')
      AND (_search = '' OR e.subject ILIKE '%' || _search || '%'
           OR COALESCE(e.body_clean, e.body_text, '') ILIKE '%' || _search || '%'
           OR COALESCE(e.sender, '') ILIKE '%' || _search || '%')
      AND (_type = '' OR COALESCE(e.classification, 'UNKNOWN') = _type);

    SELECT json_agg(row_to_json(n)) INTO _result
    FROM (
        SELECT e.id,
               e.gmail_message_id AS gmailmessageid,
               e.subject,
               LEFT(COALESCE(e.snippet, e.body_clean, e.body_text, ''), 300) AS snippet,
               e.sender,
               e.sender_email AS senderemail,
               e.received_at AS receivedat,
               COALESCE(e.classification, 'UNKNOWN') AS classification,
               e.classification_confidence AS confidence,
               e.classification_method AS method,
               e.has_attachments AS hasattachments,
               e.revision_of IS NOT NULL AS isrevision,
               CASE COALESCE(e.classification, 'UNKNOWN')
                   WHEN 'SHORTLIST' THEN 'Shortlist'
                   WHEN 'SELECTION_PROCESS_NOTICE' THEN 'Selection process'
                   WHEN 'HACKATHON' THEN 'Hackathon'
                   WHEN 'EVENT' THEN 'Event'
                   WHEN 'REGISTRATION' THEN 'Registration'
                   WHEN 'WEBINAR' THEN 'Webinar'
                   WHEN 'WORKSHOP' THEN 'Workshop'
                   WHEN 'INTERNSHIP_OPPORTUNITY' THEN 'Internship'
                   WHEN 'JOB_OPPORTUNITY' THEN 'Job opportunity'
                   WHEN 'GENERAL_PLACEMENT_NOTICE' THEN 'Placement notice'
                   ELSE 'Unclassified'
               END AS classificationlabel,
               co.name AS company,
               CASE
                   WHEN COALESCE(e.classification, 'UNKNOWN') = 'SHORTLIST' AND se.stage IS NOT NULL
                       THEN INITCAP(LOWER(REPLACE(se.stage, '_', ' ')))
                   ELSE NULLIF(op.event_name, '')
               END AS headline,
               COALESCE(se.deadline, op.deadline) AS deadline,
               NULLIF(op.registration_link, '') AS link,
               ssc.studentcount,
               fcg.rounds
        FROM emails e
        LEFT JOIN shortlist_events se ON se.email_id = e.id
        LEFT JOIN opportunities op ON op.email_id = e.id
        LEFT JOIN companies co ON co.id = COALESCE(se.company_id, op.company_id)
        LEFT JOIN LATERAL (
            SELECT CASE WHEN se.id IS NULL THEN NULL
                        ELSE (SELECT COUNT(*)
                              FROM shortlist_students ss
                              WHERE ss.shortlist_event_id = se.id) END AS studentcount
        ) ssc ON TRUE
        LEFT JOIN LATERAL (
            SELECT json_agg(json_build_object('round', fc.round_name, 'count', fc.count)
                            ORDER BY fc.round_order) AS rounds
            FROM funnel_counts fc
            WHERE fc.email_id = e.id
        ) fcg ON TRUE
        WHERE e.is_canonical = TRUE
          AND e.dedup_of IS NULL
          AND COALESCE(e.classification, 'UNKNOWN') NOT IN ('FINAL_SELECTION', 'IRRELEVANT')
          AND (_search = '' OR e.subject ILIKE '%' || _search || '%'
               OR COALESCE(e.body_clean, e.body_text, '') ILIKE '%' || _search || '%'
               OR COALESCE(e.sender, '') ILIKE '%' || _search || '%')
          AND (_type = '' OR COALESCE(e.classification, 'UNKNOWN') = _type)
        ORDER BY e.received_at DESC NULLS LAST, e.created_at DESC
        LIMIT _pagesize OFFSET _offset
    ) n;

    RETURN json_build_object(
        'Items', COALESCE(_result, '[]'::json),
        'TotalCount', _total,
        'Page', _page,
        'PageSize', _pagesize,
        'TotalPages', CEIL(_total::numeric / _pagesize),
        'Facets', COALESCE(_facets, '[]'::json))::text;
END;
$$;


--
-- Name: fn_api_select_emailextraction_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_emailextraction_v1(_messageid text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _extraction json;
BEGIN
    SELECT row_to_json(e) INTO _extraction FROM (
        SELECT e2.* FROM emailextractions e2
        WHERE e2.sysgmailmessageuuid = _messageid
        ORDER BY e2.createdat DESC LIMIT 1
    ) e;

    IF _extraction IS NULL THEN
        RETURN json_build_object('status','ERROR','message','Extraction not found');
    END IF;

    RETURN json_build_object('status','SUCCESS','data', _extraction);
END;
$$;


--
-- Name: fn_api_select_gmailmessage_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_gmailmessage_v1(_messageid text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _msg json; _attachments json; _extraction json; _uuid text;
BEGIN
    SELECT row_to_json(m), m.id INTO _msg, _uuid FROM (
        SELECT * FROM gmailmessages WHERE id = _messageid OR gmailmessageid = _messageid LIMIT 1
    ) m;

    IF _msg IS NULL THEN
        RETURN json_build_object('status','ERROR','message','Gmail message not found');
    END IF;

    SELECT json_agg(row_to_json(a)) INTO _attachments FROM (
        SELECT * FROM gmailattachments WHERE sysgmailmessageuuid = _uuid
    ) a;

    SELECT row_to_json(e) INTO _extraction FROM (
        SELECT * FROM emailextractions WHERE sysgmailmessageuuid = _uuid
        ORDER BY createdat DESC LIMIT 1
    ) e;

    RETURN json_build_object(
        'status', 'SUCCESS',
        'data', _msg,
        'attachments', COALESCE(_attachments, '[]'::json),
        'extraction', _extraction
    );
END;
$$;


--
-- Name: fn_api_select_gmailmessages_v1(integer, integer, text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_gmailmessages_v1(_page integer DEFAULT 1, _pagesize integer DEFAULT 20, _sourcegroup text DEFAULT ''::text, _processingstatus text DEFAULT ''::text, _search text DEFAULT ''::text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _total integer; _offset integer; _result json;
BEGIN
    _offset := (_page - 1) * _pagesize;
    SELECT COUNT(*) INTO _total FROM gmailmessages
    WHERE (_sourcegroup = '' OR sourcegroup ILIKE '%' || _sourcegroup || '%')
      AND (_processingstatus = '' OR processingstatus = _processingstatus)
      AND (_search = '' OR subject ILIKE '%' || _search || '%' OR sender ILIKE '%' || _search || '%');

    SELECT json_agg(row_to_json(m)) INTO _result FROM (
        SELECT id, gmailmessageid, gmailthreadid, sourcegroup, sourcegroupemail,
            sender, subject, receivedat, snippet, hasattachments, processingstatus,
            createdat, updatedat
        FROM gmailmessages
        WHERE (_sourcegroup = '' OR sourcegroup ILIKE '%' || _sourcegroup || '%')
          AND (_processingstatus = '' OR processingstatus = _processingstatus)
          AND (_search = '' OR subject ILIKE '%' || _search || '%' OR sender ILIKE '%' || _search || '%')
        ORDER BY createdat DESC NULLS LAST
        LIMIT _pagesize OFFSET _offset
    ) m;

    RETURN json_build_object('Items', COALESCE(_result, '[]'::json),
        'TotalCount', _total, 'Page', _page, 'PageSize', _pagesize);
END;
$$;


--
-- Name: fn_api_select_jobdetail_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_jobdetail_v1(_jobid text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _job json;
BEGIN
    SELECT row_to_json(j) INTO _job FROM (
        SELECT j2.id, j2.supersetjobidentifier, j2.company, j2.jobprofile,
            j2.placementcategory, j2.placementcategorycode, j2.content,
            j2.createdat, j2.deadline, j2.location, j2.package,
            j2.packageinfo, j2.jobdescription, j2.placementtype,
            j2.status, j2.posteddatetime, j2.updateddatetime,
            (SELECT json_agg(row_to_json(e)) FROM jobeligibilities e WHERE e.sysjobuuid = j2.id) AS eligiblitymarks,
            (SELECT json_agg(row_to_json(c)) FROM jobeligibilitycourses c WHERE c.sysjobuuid = j2.id) AS eligiblitycourses,
            (SELECT json_agg(row_to_json(g)) FROM jobgenders g WHERE g.sysjobuuid = j2.id) AS allowedgenders,
            (SELECT json_agg(row_to_json(s)) FROM jobskills s WHERE s.sysjobuuid = j2.id) AS requiredskills,
            (SELECT json_agg(row_to_json(h) ORDER BY h.sequence::int) FROM jobhiringflows h WHERE h.sysjobuuid = j2.id) AS hiringflow,
            (SELECT json_agg(row_to_json(d)) FROM jobdocuments d WHERE d.sysjobuuid = j2.id) AS documents
        FROM jobs j2
        WHERE j2.id = _jobid OR j2.supersetjobidentifier = _jobid
        LIMIT 1
    ) j;

    IF _job IS NULL THEN
        RETURN json_build_object('status','ERROR','message','Job not found');
    END IF;
    RETURN json_build_object('status','SUCCESS','data', _job);
END;
$$;


--
-- Name: fn_api_select_jobs_v1(integer, integer, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_jobs_v1(_page integer DEFAULT 1, _pagesize integer DEFAULT 20, _company text DEFAULT ''::text, _search text DEFAULT ''::text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _total integer; _offset integer; _result json;
BEGIN
    _offset := (_page - 1) * _pagesize;
    SELECT COUNT(*) INTO _total FROM jobs
    WHERE (_company = '' OR company ILIKE '%' || _company || '%')
      AND (_search = '' OR jobprofile ILIKE '%' || _search || '%' OR company ILIKE '%' || _search || '%');

    SELECT json_agg(row_to_json(j)) INTO _result FROM (
        SELECT j2.id, j2.supersetjobidentifier, j2.company, j2.jobprofile,
            j2.placementcategory, j2.placementcategorycode, j2.content,
            j2.createdat, j2.deadline, j2.location, j2.package,
            j2.packageinfo, j2.jobdescription, j2.placementtype,
            j2.status, j2.posteddatetime, j2.updateddatetime,
            (SELECT json_agg(row_to_json(e)) FROM jobeligibilities e WHERE e.sysjobuuid = j2.id) AS eligiblitymarks,
            (SELECT json_agg(row_to_json(d)) FROM jobdocuments d WHERE d.sysjobuuid = j2.id) AS documents
        FROM jobs j2
        WHERE (_company = '' OR j2.company ILIKE '%' || _company || '%')
          AND (_search = '' OR j2.jobprofile ILIKE '%' || _search || '%' OR j2.company ILIKE '%' || _search || '%')
        ORDER BY j2.createdat DESC NULLS LAST
        LIMIT _pagesize OFFSET _offset
    ) j;

    RETURN json_build_object('Items', COALESCE(_result, '[]'::json),
        'TotalCount', _total, 'Page', _page, 'PageSize', _pagesize,
        'TotalPages', CEIL(_total::numeric / _pagesize));
END;
$$;


--
-- Name: fn_api_select_notices_v1(integer, integer, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_notices_v1(_page integer DEFAULT 1, _pagesize integer DEFAULT 20, _search text DEFAULT ''::text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _total integer; _offset integer; _result json;
BEGIN
    _offset := (_page - 1) * _pagesize;
    SELECT COUNT(*) INTO _total FROM notices
    WHERE (_search = '' OR title ILIKE '%' || _search || '%' OR content ILIKE '%' || _search || '%');

    SELECT json_agg(row_to_json(n)) INTO _result FROM (
        SELECT id, supersetidentifier, title, content, author, createdat, updatedat, status, posteddatetime, updateddatetime
        FROM notices
        WHERE (_search = '' OR title ILIKE '%' || _search || '%' OR content ILIKE '%' || _search || '%')
        ORDER BY createdat DESC NULLS LAST
        LIMIT _pagesize OFFSET _offset
    ) n;

    RETURN json_build_object('Items', COALESCE(_result, '[]'::json),
        'TotalCount', _total, 'Page', _page, 'PageSize', _pagesize,
        'TotalPages', CEIL(_total::numeric / _pagesize));
END;
$$;


--
-- Name: fn_api_select_placed_students_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_placed_students_v1(_jobid text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _job json;
    _result json;
    _jobkey text;
BEGIN
    SELECT row_to_json(j) INTO _job
    FROM (SELECT id, supersetjobidentifier, company, jobprofile, package, packageinfo,
                 location, deadline, status, posteddatetime
          FROM jobs
          WHERE id = _jobid OR supersetjobidentifier = _jobid
          LIMIT 1) j;

    IF _job IS NULL THEN
        RETURN json_build_object('status', 'ERROR', 'message', 'Job not found');
    END IF;

    _jobkey := _job->>'id';

    SELECT json_build_object(
        'status', 'SUCCESS',
        'message', 'Placed students fetched successfully',
        'job', _job,
        'placedCount', (SELECT COUNT(DISTINCT student_roll_no)
                        FROM job_placed_students WHERE job_id = _jobkey),
        'students', COALESCE((
            SELECT json_agg(row_to_json(s) ORDER BY lower(COALESCE(s.studentname, '')), s.rollno)
            FROM (
                SELECT jps.id,
                       jps.student_roll_no AS rollno,
                       jps.student_name AS studentname,
                       jps.company_name AS companyname,
                       -- When the offer mail landed, not when the sync wrote
                       -- the row (`placed_at` is one bulk backfill stamp).
                       -- `em` is joined further down in this same FROM.
                       COALESCE(em.received_at, jps.placed_at) AS placedat,
                       jps.offer_email_id AS offeremailid,
                       off.branch,
                       off.program,
                       off.email,
                       off.role,
                       off.ctcraw,
                       off.ctctotal,
                       off.ctcbasis,
                       off.stipend,
                       off.employmenttype,
                       em.subject AS offersubject,
                       em.received_at AS offerreceivedat,
                       fn_branch_from_roll_v1(jps.student_roll_no) AS branchfromroll,
                       fn_batch_year_from_roll_v1(jps.student_roll_no) AS batchyear,
                       -- roll rule -> campus (Sector 62 / Sector 128 / JUIT)
                       fn_campus_from_roll_v1(jps.student_roll_no) AS campusfromroll,
                       -- the ``University`` cell the offer table actually
                       -- carried; blank until the LLM path stopped dropping it
                       off.campusextracted,
                       -- what the UI shows: rule, overridden only when the
                       -- cell names a different institution (JUET Guna)
                       fn_campus_resolved_v1(jps.student_roll_no,
                                             off.campusextracted) AS campus,
                       -- canonical grouping key for the raw off.role above
                       fn_norm_role_v1(off.role) AS rolelevel
                FROM job_placed_students jps
                LEFT JOIN LATERAL (
                    SELECT os2.branch, os2.program, os2.email,
                           os2.college AS campusextracted,
                           COALESCE(NULLIF(trim(os2.role), ''), NULLIF(trim(o2.role), '')) AS role,
                           o2.ctc_raw AS ctcraw, o2.ctc_total AS ctctotal, o2.ctc_basis AS ctcbasis,
                           o2.stipend AS stipend, o2.employment_type AS employmenttype
                    FROM offer_students os2
                    JOIN offers o2 ON o2.id = os2.offer_id
                    JOIN companies c2 ON c2.id = o2.company_id
                    WHERE trim(os2.roll_no) = jps.student_roll_no
                      AND fn_norm_company_v1(c2.name) = fn_norm_company_v1(jps.company_name)
                    -- WHICH offer represents this student on this job.
                    --
                    -- Ascending (the original) meant the FIRST row ever
                    -- ingested won forever, so a later mail never corrected
                    -- an earlier one. It also meant a student whose
                    -- per-student role was blank on that first row fell back
                    -- to the email-wide guess — which is how Arjun Gupta
                    -- (23103022) could be congratulated on Specialist
                    -- Programmer L1 while his row still read Digital
                    -- Specialist Engineer. 26 of the 420 placed rows were
                    -- wrong this way.
                    --
                    -- Descending: a later mail is a later decision, so a
                    -- corrected, upgraded or converted role supersedes the
                    -- original. On top of that, a role read off THIS
                    -- student's own row outranks recency — an email-level
                    -- role is one inference shared by everyone on that
                    -- message, and the extractor is fallible enough (14
                    -- blank roles, 16 blank rolls) that a newer row should
                    -- not be able to mask a known one.
                    --
                    -- Third, a row that actually names a package outranks
                    -- one that does not. This is not a trade of accuracy for
                    -- a number: the two Josh Technology rows for 9923103225
                    -- are the SAME forwarded mail extracted four seconds
                    -- apart, one capturing the package and the other the
                    -- fuller role title. Preferring the stated package keeps
                    -- ₹15,88,000 on screen instead of blanking it, and the
                    -- role it shows ("Software Developer") is exactly what
                    -- that message said.
                    --
                    -- Measured across all 420 placed rows: 26 roles change,
                    -- 6 blank roles become 0, 195 blank packages become
                    -- 186, and no row regresses.
                    ORDER BY (NULLIF(trim(os2.role), '') IS NULL),
                             (o2.ctc_total IS NULL
                              AND NULLIF(trim(o2.ctc_raw), '') IS NULL),
                             o2.created_at DESC,
                             o2.id DESC
                    LIMIT 1
                ) off ON TRUE
                LEFT JOIN emails em ON em.id = jps.offer_email_id
                WHERE jps.job_id = _jobkey
            ) s
        ), '[]'::json)
    ) INTO _result;

    RETURN _result::text;
END;
$$;


--
-- Name: fn_api_select_placementstats_v001(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_placementstats_v001() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _result jsonb;
BEGIN
    SELECT json_build_object(
        'totalMessages', (SELECT count(*) FROM gmailmessages),
        'processedMessages', (SELECT count(*) FROM gmailmessages WHERE processingstatus = 'PROCESSED'),
        'totalPlacements', (SELECT count(*) FROM studentplacements),
        'uniqueStudents', (SELECT count(DISTINCT LOWER(TRIM(studentname))) FROM studentplacements WHERE studentname IS NOT NULL AND studentname != ''),
        'uniqueCompanies', (SELECT count(DISTINCT companyname) FROM studentplacements WHERE companyname IS NOT NULL AND companyname != ''),
        'bySourceGroup', (SELECT COALESCE(json_agg(row_to_json(gs)), '[]'::json) FROM (
            SELECT sourcegroup, count(*) as count FROM studentplacements GROUP BY sourcegroup
        ) gs),
        'byStatus', (SELECT COALESCE(json_agg(row_to_json(ss)), '[]'::json) FROM (
            SELECT status, count(*) as count FROM studentplacements GROUP BY status
        ) ss),
        'topCompanies', (SELECT COALESCE(json_agg(row_to_json(tc)), '[]'::json) FROM (
            SELECT companyname, count(DISTINCT studentname) as students 
            FROM studentplacements 
            WHERE companyname IS NOT NULL AND companyname != ''
            GROUP BY companyname ORDER BY students DESC LIMIT 10
        ) tc)
    ) INTO _result;

    RETURN _result::text;
END;
$$;


--
-- Name: fn_api_select_placementsummary_v001(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_placementsummary_v001() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _result jsonb;
BEGIN
    SELECT json_build_object(
        'items', COALESCE(json_agg(row_to_json(t)), '[]'::json),
        'totalCompanies', (SELECT count(DISTINCT companyname) FROM studentplacements WHERE companyname IS NOT NULL),
        'totalStudents', (SELECT count(DISTINCT studentname) FROM studentplacements WHERE studentname IS NOT NULL),
        'totalPlacements', (SELECT count(*) FROM studentplacements)
    ) INTO _result
    FROM (
        SELECT 
            sp.companyname,
            count(DISTINCT sp.studentname) as student_count,
            count(*) as total_records,
            sp.jobprofile,
            sp.package,
            sp.sourcegroup
        FROM studentplacements sp
        WHERE sp.companyname IS NOT NULL AND sp.companyname != ''
        GROUP BY sp.companyname, sp.jobprofile, sp.package, sp.sourcegroup
        ORDER BY student_count DESC
    ) t;

    RETURN _result::text;
END;
$$;


--
-- Name: fn_api_select_reviewqueue_v1(integer, integer); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_reviewqueue_v1(_page integer DEFAULT 1, _pagesize integer DEFAULT 20) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _total integer; _offset integer; _result json;
BEGIN
    _offset := (_page - 1) * _pagesize;
    SELECT COUNT(*) INTO _total FROM emailextractions WHERE processingstatus = 'REVIEW_REQUIRED';

    SELECT json_agg(row_to_json(r)) INTO _result FROM (
        SELECT e.id, e.sysgmailmessageuuid, e.category, e.title, e.company, e.role,
            e.packagelpa, e.processingstatus, e.validationmessage, e.createdat,
            m.sender, m.subject, m.receivedat, m.sourcegroup
        FROM emailextractions e
        INNER JOIN gmailmessages m ON m.id = e.sysgmailmessageuuid
        WHERE e.processingstatus = 'REVIEW_REQUIRED'
        ORDER BY e.createdat DESC NULLS LAST
        LIMIT _pagesize OFFSET _offset
    ) r;

    RETURN json_build_object('Items', COALESCE(_result, '[]'::json),
        'TotalCount', _total, 'Page', _page, 'PageSize', _pagesize);
END;
$$;


--
-- Name: fn_api_select_script_runs_v1(integer, integer, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_script_runs_v1(_page integer, _pagesize integer, _script text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _total integer; _offset integer; _result json;
BEGIN
    _offset := (_page - 1) * _pagesize;

    SELECT COUNT(*) INTO _total
    FROM admin_script_runs
    WHERE _script = '' OR script = _script;

    SELECT json_agg(row_to_json(r)) INTO _result
    FROM (
        SELECT id, script, status, username, message, counters, output, error,
               durationms, run_trigger, startedat, finishedat
        FROM admin_script_runs
        WHERE _script = '' OR script = _script
        ORDER BY startedat DESC, id DESC
        LIMIT _pagesize OFFSET _offset
    ) r;

    RETURN json_build_object(
        'Items', COALESCE(_result, '[]'::json),
        'TotalCount', _total,
        'Page', _page,
        'PageSize', _pagesize,
        'TotalPages', CEIL(_total::numeric / _pagesize))::text;
END;
$$;


--
-- Name: fn_api_select_student_search_v1(integer, integer, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_student_search_v1(_page integer, _pagesize integer, _search text) RETURNS text
    LANGUAGE plpgsql
    AS $$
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
$$;


--
-- Name: FUNCTION fn_api_select_student_search_v1(_page integer, _pagesize integer, _search text); Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON FUNCTION public.fn_api_select_student_search_v1(_page integer, _pagesize integer, _search text) IS 'Read-side student directory: one row per student, their offers as a JSON array. Matches on name / roll no / email / company.';


--
-- Name: fn_api_select_studentplacements_v001(integer, integer, text, text, text, text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_select_studentplacements_v001(_page integer DEFAULT 1, _pagesize integer DEFAULT 50, _companyname text DEFAULT ''::text, _studentname text DEFAULT ''::text, _sourcegroup text DEFAULT ''::text, _batch text DEFAULT ''::text, _status text DEFAULT ''::text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _result jsonb;
BEGIN
    SELECT json_build_object(
        'items', COALESCE(json_agg(row_to_json(t)), '[]'::json),
        'total', (SELECT count(*) FROM studentplacements sp
                  WHERE (_companyname = '' OR LOWER(sp.companyname) LIKE '%' || LOWER(_companyname) || '%')
                  AND (_studentname = '' OR LOWER(sp.studentname) LIKE '%' || LOWER(_studentname) || '%')
                  AND (_sourcegroup = '' OR sp.sourcegroup = _sourcegroup)
                  AND (_batch = '' OR sp.batch = _batch)
                  AND (_status = '' OR sp.status = _status)),
        'page', _page,
        'pageSize', _pagesize
    ) INTO _result
    FROM (
        SELECT sp.*,
            j.company as job_company, j.jobprofile as job_profile, j.package as job_package
        FROM studentplacements sp
        LEFT JOIN jobs j ON j.id = sp.jobuuid
        WHERE (_companyname = '' OR LOWER(sp.companyname) LIKE '%' || LOWER(_companyname) || '%')
        AND (_studentname = '' OR LOWER(sp.studentname) LIKE '%' || LOWER(_studentname) || '%')
        AND (_sourcegroup = '' OR sp.sourcegroup = _sourcegroup)
        AND (_batch = '' OR sp.batch = _batch)
        AND (_status = '' OR sp.status = _status)
        ORDER BY sp.createdat DESC
        LIMIT _pagesize OFFSET (_page - 1) * _pagesize
    ) t;

    RETURN _result::text;
END;
$$;


--
-- Name: fn_api_sync_offer_students_v1(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_sync_offer_students_v1() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _jobs_total integer;
    _students_considered integer;
    _companies_total integer;
    _companies_matched integer;
    _companies_skipped integer;
    _candidates integer := 0;
    _inserted integer := 0;
    _duplicates integer := 0;
    _jobs_matched integer := 0;
    _students_mapped integer := 0;
    _total_mappings integer := 0;
    _result json;
BEGIN
    SELECT COUNT(*) INTO _jobs_total FROM jobs;

    -- Distinct students we could even consider (blank roll numbers are unusable)
    SELECT COUNT(DISTINCT trim(os.roll_no)) INTO _students_considered
    FROM offer_students os
    WHERE os.roll_no IS NOT NULL AND trim(os.roll_no) <> '';

    -- Offer companies that exist / do not exist in the Jobs table
    SELECT COUNT(*),
           COUNT(*) FILTER (WHERE EXISTS (
               SELECT 1 FROM jobs j WHERE fn_norm_company_v1(j.company) = oc.ckey))
    INTO _companies_total, _companies_matched
    FROM (SELECT DISTINCT fn_norm_company_v1(c.name) AS ckey
          FROM offer_students os
          JOIN offers o ON o.id = os.offer_id
          JOIN companies c ON c.id = o.company_id
          WHERE os.roll_no IS NOT NULL AND trim(os.roll_no) <> '') oc;

    _companies_skipped := _companies_total - _companies_matched;

    -- Candidate (job, student) pairs - identical select is run again for the
    -- insert below so the two can never drift apart.
    SELECT COUNT(*) INTO _candidates
    FROM (
        SELECT j.id AS job_id, o_row.roll_no
        FROM (SELECT id, fn_norm_company_v1(company) AS ckey FROM jobs) j
        JOIN (
            SELECT DISTINCT ON (fn_norm_company_v1(c.name), trim(os.roll_no))
                   fn_norm_company_v1(c.name) AS ckey,
                   trim(os.roll_no) AS roll_no
            FROM offer_students os
            JOIN offers o ON o.id = os.offer_id
            JOIN companies c ON c.id = o.company_id
            WHERE os.roll_no IS NOT NULL AND trim(os.roll_no) <> ''
              AND o.email_id IS NOT NULL
              AND EXISTS (SELECT 1 FROM emails e WHERE e.id = o.email_id)
            ORDER BY fn_norm_company_v1(c.name), trim(os.roll_no), o.created_at, o.id
        ) o_row ON o_row.ckey = j.ckey
    ) c;

    -- Insert (idempotent - the UNIQUE (job_id, student_roll_no) is the guard)
    INSERT INTO job_placed_students (job_id, student_roll_no, student_name, offer_email_id, company_name, placed_at)
    SELECT picked.job_id,
           picked.roll_no,
           picked.student_name,
           picked.offer_email_id,
           picked.company_name,
           NOW()
    FROM (
        SELECT j.id AS job_id,
               o_row.roll_no,
               o_row.student_name,
               o_row.offer_email_id,
               o_row.company_name
        FROM (SELECT id, fn_norm_company_v1(company) AS ckey FROM jobs) j
        JOIN (
            SELECT DISTINCT ON (fn_norm_company_v1(c.name), trim(os.roll_no))
                   fn_norm_company_v1(c.name) AS ckey,
                   trim(os.roll_no) AS roll_no,
                   NULLIF(trim(os.name), '') AS student_name,
                   o.email_id AS offer_email_id,
                   c.name AS company_name
            FROM offer_students os
            JOIN offers o ON o.id = os.offer_id
            JOIN companies c ON c.id = o.company_id
            WHERE os.roll_no IS NOT NULL AND trim(os.roll_no) <> ''
              AND o.email_id IS NOT NULL
              AND EXISTS (SELECT 1 FROM emails e WHERE e.id = o.email_id)
            ORDER BY fn_norm_company_v1(c.name), trim(os.roll_no), o.created_at, o.id
        ) o_row ON o_row.ckey = j.ckey
    ) picked
    ON CONFLICT (job_id, student_roll_no) DO NOTHING;

    GET DIAGNOSTICS _inserted = ROW_COUNT;
    _duplicates := GREATEST(_candidates - _inserted, 0);

    SELECT COUNT(DISTINCT job_id), COUNT(DISTINCT student_roll_no), COUNT(*)
    INTO _jobs_matched, _students_mapped, _total_mappings
    FROM job_placed_students;

    SELECT json_build_object(
        'status', 'SUCCESS',
        'message', 'Offer-student sync completed',
        'jobsTotal', _jobs_total,
        'jobsMatched', _jobs_matched,
        'jobsWithoutPlacements', GREATEST(_jobs_total - _jobs_matched, 0),
        'studentsConsidered', _students_considered,
        'studentsMapped', _students_mapped,
        'mappingsInserted', _inserted,
        'duplicatesSkipped', _duplicates,
        'companiesMatched', _companies_matched,
        'companiesSkipped', _companies_skipped,
        'totalMappings', _total_mappings,
        'lastRunAt', NOW()
    ) INTO _result;

    RETURN _result::text;
END;
$$;


--
-- Name: fn_api_sync_offer_students_v2(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_sync_offer_students_v2() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _jobs_total              integer;
    _students_considered     integer;
    _companies_total         integer;
    _companies_matched       integer;
    _companies_skipped       integer;
    _candidates              integer := 0;
    _removed                 integer := 0;
    _inserted                integer := 0;
    _jobs_matched            integer := 0;
    _students_mapped         integer := 0;
    _total_mappings          integer := 0;
    _result                  json;
BEGIN
    SELECT COUNT(*) INTO _jobs_total FROM jobs;

    SELECT COUNT(DISTINCT trim(os.roll_no)) INTO _students_considered
    FROM offer_students os
    WHERE os.roll_no IS NOT NULL AND trim(os.roll_no) <> '';

    SELECT COUNT(*),
           COUNT(*) FILTER (WHERE EXISTS (
               SELECT 1 FROM jobs j WHERE fn_norm_company_v1(j.company) = oc.ckey))
    INTO _companies_total, _companies_matched
    FROM (SELECT DISTINCT fn_norm_company_v1(c.name) AS ckey
          FROM offer_students os
          JOIN offers o ON o.id = os.offer_id
          JOIN companies c ON c.id = o.company_id
          WHERE os.roll_no IS NOT NULL AND trim(os.roll_no) <> '') oc;

    _companies_skipped := _companies_total - _companies_matched;

    -- One statement, so `del` / `ins` / `keep` all read the SAME snapshot:
    -- `keep` can therefore still see the pre-delete placed_at, which is what
    -- preserves the earliest date when a student's job changes.
    WITH best AS (
        -- earliest offer per (company, student) -> exactly one winning job
        SELECT o_row.ckey,
               o_row.roll_no,
               o_row.student_name,
               o_row.offer_email_id,
               o_row.company_name,
               o_row.offer_role,
               picked.job_id,
               picked.score
        FROM (
            SELECT DISTINCT ON (fn_norm_company_v1(c.name), trim(os.roll_no))
                   fn_norm_company_v1(c.name) AS ckey,
                   trim(os.roll_no)           AS roll_no,
                   NULLIF(trim(os.name), '')  AS student_name,
                   o.email_id                 AS offer_email_id,
                   c.name                     AS company_name,
                   COALESCE(NULLIF(trim(os.role), ''),
                            NULLIF(trim(o.role), '')) AS offer_role
            FROM offer_students os
            JOIN offers o ON o.id = os.offer_id
            JOIN companies c ON c.id = o.company_id
            WHERE os.roll_no IS NOT NULL AND trim(os.roll_no) <> ''
              AND o.email_id IS NOT NULL
              AND EXISTS (SELECT 1 FROM emails e WHERE e.id = o.email_id)
            ORDER BY fn_norm_company_v1(c.name), trim(os.roll_no),
                     o.created_at, o.id
        ) o_row
        CROSS JOIN LATERAL (
            SELECT j.id AS job_id,
                   fn_role_job_score_v1(o_row.offer_role, j.jobprofile) AS score
            FROM jobs j
            WHERE fn_norm_company_v1(j.company) = o_row.ckey
            ORDER BY 2 DESC,
                     (j.status = 'Active') DESC,
                     j.posteddatetime DESC NULLS LAST,
                     j.id
            LIMIT 1
        ) picked
    ),
    keep AS (
        -- earliest placed_at per (company, student), read pre-delete
        SELECT DISTINCT ON (jps.student_roll_no,
                            fn_norm_company_v1(jps.company_name))
               jps.student_roll_no AS roll_no,
               fn_norm_company_v1(jps.company_name) AS ckey,
               jps.placed_at
        FROM job_placed_students jps
        ORDER BY jps.student_roll_no,
                 fn_norm_company_v1(jps.company_name),
                 jps.placed_at, jps.id
    ),
    del AS (
        -- any row that is not the chosen job for that student: the fan-out
        DELETE FROM job_placed_students jps
        WHERE NOT EXISTS (
            SELECT 1 FROM best b
            WHERE b.roll_no = jps.student_roll_no
              AND b.job_id  = jps.job_id
        )
        RETURNING jps.id
    ),
    ins AS (
        INSERT INTO job_placed_students
               (job_id, student_roll_no, student_name, offer_email_id,
                company_name, placed_at)
        SELECT b.job_id, b.roll_no, b.student_name, b.offer_email_id,
               b.company_name,
               COALESCE((SELECT k.placed_at FROM keep k
                         WHERE k.roll_no = b.roll_no AND k.ckey = b.ckey),
                        NOW())
        FROM best b
        WHERE NOT EXISTS (
            SELECT 1 FROM job_placed_students j
            WHERE j.job_id = b.job_id
              AND j.student_roll_no = b.roll_no
        )
        ON CONFLICT (job_id, student_roll_no) DO NOTHING
        RETURNING job_placed_students.id
    )
    SELECT (SELECT COUNT(*) FROM best),
           (SELECT COUNT(*) FROM del),
           (SELECT COUNT(*) FROM ins)
    INTO _candidates, _removed, _inserted;

    SELECT COUNT(DISTINCT job_id), COUNT(DISTINCT student_roll_no), COUNT(*)
    INTO _jobs_matched, _students_mapped, _total_mappings
    FROM job_placed_students;

    SELECT json_build_object(
        'status', 'SUCCESS',
        'message', 'Offer-student sync completed',
        'syncVersion', 'v2',
        'jobsTotal', _jobs_total,
        'jobsMatched', _jobs_matched,
        'jobsWithoutPlacements', GREATEST(_jobs_total - _jobs_matched, 0),
        'studentsConsidered', _students_considered,
        'studentsMapped', _students_mapped,
        'mappingsInserted', _inserted,
        'mappingsRemoved', _removed,
        'duplicatesSkipped', GREATEST(_candidates - _inserted, 0),
        'candidatesScored', _candidates,
        'companiesMatched', _companies_matched,
        'companiesSkipped', _companies_skipped,
        'totalMappings', _total_mappings,
        'lastRunAt', NOW()
    ) INTO _result;

    RETURN _result::text;
END;
$$;


--
-- Name: fn_api_update_gmailmessage_status_v001(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_update_gmailmessage_status_v001(_messageuuid text, _status text) RETURNS text
    LANGUAGE plpgsql
    AS $$
BEGIN
    UPDATE gmailmessages
    SET processingstatus = _status,
        updatedat = NOW()
    WHERE id = _messageuuid;

    IF FOUND THEN
        RETURN json_build_object('status','SUCCESS','message','Status updated');
    ELSE
        RETURN json_build_object('status','ERROR','message','Message not found');
    END IF;
END;
$$;


--
-- Name: fn_api_worker_heartbeat_v1(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_worker_heartbeat_v1(_worker text, _metrics text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _updated integer;
BEGIN
    UPDATE admin_workers
    SET heartbeat_at = NOW(),
        updated_at = NOW(),
        metrics = metrics || COALESCE(NULLIF(TRIM(COALESCE(_metrics,'')),'')::jsonb, '{}'::jsonb)
    WHERE worker = _worker;

    GET DIAGNOSTICS _updated = ROW_COUNT;

    RETURN json_build_object(
        'status', CASE WHEN _updated = 1 THEN 'SUCCESS' ELSE 'ERROR' END,
        'worker', _worker)::text;
END;
$$;


--
-- Name: fn_api_worker_log_prune_v1(text, integer); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_worker_log_prune_v1(_worker text, _keep integer) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _keepid bigint; _deleted integer;
BEGIN
    _keep := GREATEST(COALESCE(_keep, 5000), 100);

    SELECT id INTO _keepid FROM admin_worker_logs
    WHERE worker = _worker
    ORDER BY id DESC
    OFFSET _keep LIMIT 1;

    IF _keepid IS NULL THEN
        RETURN json_build_object('status','SUCCESS','deleted',0)::text;
    END IF;

    DELETE FROM admin_worker_logs WHERE worker = _worker AND id <= _keepid;
    GET DIAGNOSTICS _deleted = ROW_COUNT;

    RETURN json_build_object('status','SUCCESS','deleted',_deleted)::text;
END;
$$;


--
-- Name: fn_api_worker_log_v1(text, text, text, text, text, timestamp with time zone); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_worker_log_v1(_worker text, _run_id text, _severity text, _event text, _message text, _ts timestamp with time zone) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _newid bigint;
BEGIN
    INSERT INTO admin_worker_logs (worker, run_id, severity, event, message, ts)
    VALUES (
        _worker,
        NULLIF(TRIM(COALESCE(_run_id, '')), ''),
        COALESCE(NULLIF(TRIM(COALESCE(_severity, '')), ''), 'INFO'),
        COALESCE(NULLIF(TRIM(COALESCE(_event, '')), ''), 'log'),
        COALESCE(_message, ''),
        COALESCE(_ts, NOW()))
    RETURNING id INTO _newid;

    RETURN json_build_object('status', 'SUCCESS', 'id', _newid)::text;
END;
$$;


--
-- Name: fn_api_worker_logs_since_v1(text, bigint, integer); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_worker_logs_since_v1(_worker text, _after_id bigint, _limit integer) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _result json; _bound bigint;
BEGIN
    _limit := LEAST(GREATEST(COALESCE(_limit, 200), 1), 1000);

    IF COALESCE(_after_id, 0) > 0 THEN
        -- live tail: everything newer than the client's cursor
        SELECT json_agg(row_to_json(r) ORDER BY r.id) INTO _result
        FROM (
            SELECT id, worker, run_id, ts, severity, event, message
            FROM admin_worker_logs
            WHERE worker = _worker AND id > _after_id
            ORDER BY id ASC
            LIMIT _limit
        ) r;
    ELSE
        -- recent window: the newest _limit lines, oldest first
        SELECT MAX(id) INTO _bound FROM (
            SELECT id FROM admin_worker_logs
            WHERE worker = _worker ORDER BY id DESC LIMIT _limit
        ) recent;

        SELECT json_agg(row_to_json(r) ORDER BY r.id) INTO _result
        FROM (
            SELECT id, worker, run_id, ts, severity, event, message
            FROM admin_worker_logs
            WHERE worker = _worker AND COALESCE(_bound, 0) > 0 AND id <= _bound
            ORDER BY id ASC
        ) r;
    END IF;

    RETURN json_build_object(
        'Items', COALESCE(_result, '[]'::json),
        'Count', COALESCE(json_array_length(COALESCE(_result, '[]'::json)), 0),
        'Cursor', CASE WHEN COALESCE(_after_id, 0) > 0 THEN _after_id
                       ELSE COALESCE(_bound, 0) END)::text;
END;
$$;


--
-- Name: fn_api_worker_set_desired_v1(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_worker_set_desired_v1(_worker text, _desired text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _updated integer;
BEGIN
    IF _worker NOT IN ('imap','superset','matching') THEN
        RETURN json_build_object('status','ERROR','message','unknown worker')::text;
    END IF;
    IF _desired NOT IN ('running','stopped') THEN
        RETURN json_build_object('status','ERROR','message','invalid desired state')::text;
    END IF;

    UPDATE admin_workers
    SET desired_state = _desired, updated_at = NOW()
    WHERE worker = _worker AND desired_state IS DISTINCT FROM _desired;

    GET DIAGNOSTICS _updated = ROW_COUNT;

    RETURN json_build_object(
        'status', 'SUCCESS',
        'changed', _updated = 1,
        'worker', _worker,
        'desired', _desired)::text;
END;
$$;


--
-- Name: fn_api_worker_set_state_v1(text, text, text, boolean, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_worker_set_state_v1(_worker text, _state text, _error text, _restart boolean, _host_id text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _old text; _updated integer;
BEGIN
    IF _worker NOT IN ('imap','superset','matching') THEN
        RETURN json_build_object('status','ERROR','message','unknown worker')::text;
    END IF;
    IF _state NOT IN ('STOPPED','STARTING','RECONCILING','RUNNING','STOPPING','FAILED','DEGRADED') THEN
        RETURN json_build_object('status','ERROR','message','invalid state')::text;
    END IF;

    SELECT state INTO _old FROM admin_workers WHERE worker = _worker;

    UPDATE admin_workers
    SET state = _state,
        state_since = CASE WHEN state IS DISTINCT FROM _state THEN NOW() ELSE state_since END,
        last_error = CASE WHEN COALESCE(NULLIF(TRIM(COALESCE(_error,'')),''), '') = ''
                          THEN NULL
                          ELSE NULLIF(TRIM(_error), '') END,
        restart_count = restart_count + CASE WHEN COALESCE(_restart, false) THEN 1 ELSE 0 END,
        host_id = COALESCE(NULLIF(TRIM(COALESCE(_host_id, '')), ''), host_id),
        updated_at = NOW()
    WHERE worker = _worker;

    GET DIAGNOSTICS _updated = ROW_COUNT;

    RETURN json_build_object(
        'status', CASE WHEN _updated = 1 THEN 'SUCCESS' ELSE 'ERROR' END,
        'worker', _worker,
        'previous', _old,
        'state', _state)::text;
END;
$$;


--
-- Name: fn_api_worker_success_v1(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_worker_success_v1(_worker text, _metrics text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _updated integer;
BEGIN
    UPDATE admin_workers
    SET last_success_at = NOW(),
        heartbeat_at = NOW(),
        updated_at = NOW(),
        metrics = metrics || COALESCE(NULLIF(TRIM(COALESCE(_metrics,'')),'')::jsonb, '{}'::jsonb)
    WHERE worker = _worker;

    GET DIAGNOSTICS _updated = ROW_COUNT;

    RETURN json_build_object(
        'status', CASE WHEN _updated = 1 THEN 'SUCCESS' ELSE 'ERROR' END,
        'worker', _worker)::text;
END;
$$;


--
-- Name: fn_api_workers_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_api_workers_v1(_worker text) RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE _result json;
BEGIN
    SELECT json_agg(row_to_json(r) ORDER BY r.worker) INTO _result
    FROM (
        SELECT w.worker, w.desired_state, w.state, w.state_since, w.heartbeat_at,
               w.last_success_at, w.last_error, w.restart_count, w.host_id,
               w.metrics, w.updated_at,
               COALESCE((SELECT MAX(l.id) FROM admin_worker_logs l
                         WHERE l.worker = w.worker), 0) AS log_cursor,
               w.metrics->>'currentActivity' AS current_activity
        FROM admin_workers w
        WHERE COALESCE(_worker, '') = '' OR w.worker = _worker
    ) r;

    RETURN json_build_object('Items', COALESCE(_result, '[]'::json))::text;
END;
$$;


--
-- Name: fn_batch_year_from_roll_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_batch_year_from_roll_v1(_roll text) RETURNS integer
    LANGUAGE plpgsql IMMUTABLE
    AS $$
DECLARE
    _digits text;
    _core   text;
    _year   integer;
BEGIN
    IF _roll IS NULL OR btrim(_roll) = '' THEN
        RETURN NULL;
    END IF;

    IF _roll ~ '[[:alpha:]]' THEN
        RETURN NULL;
    END IF;

    _digits := regexp_replace(_roll, '\D', '', 'g');

    -- Same precedence as fn_branch_from_roll_v1: the hardcoded MTech prefix
    -- wins over the 9-digit JUIT rule, so an MTech roll still gets a year.
    IF _digits LIKE '24%' THEN
        _core := _digits;
    ELSIF length(_digits) = 9 OR _digits = '' THEN
        RETURN NULL;
    ELSIF length(_digits) >= 10 AND _digits LIKE '99%' THEN
        -- '99' + 8 digits, or '99' + 10 digits: strip only when a real roll
        -- remains (>= 10 digits total), so '99999999' keeps its prefix.
        _core := substr(_digits, 3);
    ELSE
        _core := _digits;
    END IF;

    IF length(_core) < 2 THEN
        RETURN NULL;
    END IF;

    _year := 2000 + substring(_core FROM 1 FOR 2)::integer;

    IF _year < 2015 OR _year > 2035 THEN
        RETURN NULL;
    END IF;

    RETURN _year;
END;
$$;


--
-- Name: fn_branch_from_roll_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_branch_from_roll_v1(_roll text) RETURNS text
    LANGUAGE plpgsql IMMUTABLE
    AS $$
DECLARE
    _digits text;
    _num    bigint;
BEGIN
    IF _roll IS NULL OR btrim(_roll) = '' THEN
        RETURN 'Other';
    END IF;

    IF _roll ~ '[[:alpha:]]' THEN
        RETURN 'JUIT';
    END IF;

    _digits := regexp_replace(_roll, '\D', '', 'g');

    IF _digits LIKE '24%' THEN
        RETURN 'MTech';
    END IF;

    IF length(_digits) = 9 THEN
        RETURN 'JUIT';
    END IF;

    IF _digits = '' THEN
        RETURN 'Other';
    END IF;

    BEGIN
        _num := _digits::bigint;
    EXCEPTION WHEN others THEN
        RETURN 'Other';
    END;

    RETURN COALESCE((
        SELECT r.branch
        FROM (
            VALUES ('CSE',         22103000::bigint,    22104000::bigint),
                   ('CSE',         9922103000::bigint,  9922104000::bigint),
                   ('ECE',         22102000::bigint,    22103000::bigint),
                   ('ECE',         9922102000::bigint,  9922103000::bigint),
                   ('IT',          22104000::bigint,    22105000::bigint),
                   ('BT',          22101000::bigint,    22102000::bigint),
                   ('Intg. MTech', 21803000::bigint,    21804000::bigint),
                   ('Intg. MTech', 21802000::bigint,    21803000::bigint),
                   ('Intg. MTech', 21801000::bigint,    21802000::bigint),
                   ('CSE',         23103000::bigint,    23104000::bigint),
                   ('CSE',         9923103000::bigint,  9923104000::bigint),
                   ('ECE',         23102000::bigint,    23103000::bigint),
                   ('ECE',         9923102000::bigint,  9923103000::bigint),
                   ('EC-ACT',      23119000::bigint,    23120000::bigint),
                   ('EE-VLSI',     23118000::bigint,    23119000::bigint),
                   ('IT',          23104000::bigint,    23105000::bigint),
                   ('BT',          23101000::bigint,    23102000::bigint),
                   ('Intg. MTech', 22903000::bigint,    22904000::bigint),
                   ('Intg. MTech', 22802000::bigint,    22803000::bigint),
                   ('Intg. MTech', 22801000::bigint,    22802000::bigint),
                   -- OUR ADDITION - mirrors CSE-22803 in
                   -- placement_pipeline/app/domain/enrollment_ranges.py.  The
                   -- reference's 22903xxx CSE series above matches zero live
                   -- rolls; the real 2022 Intg. MTech CSE series is
                   -- 22803001..22803031.  docs/roll_to_branch_mapping.md
                   -- open item 1.
                   ('Intg. MTech', 22803000::bigint,    22804000::bigint)
        ) AS r(branch, start_no, end_no)
        WHERE r.start_no <= _num AND _num < r.end_no
        LIMIT 1
    ), 'Other');
END;
$$;


--
-- Name: fn_campus_from_roll_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_campus_from_roll_v1(_roll text) RETURNS text
    LANGUAGE plpgsql IMMUTABLE
    AS $$
DECLARE
    _digits text;
BEGIN
    IF _roll IS NULL OR btrim(_roll) = '' THEN
        RETURN 'Other';
    END IF;

    IF _roll ~ '[[:alpha:]]' THEN
        RETURN 'JUIT';
    END IF;

    _digits := regexp_replace(_roll, '\D', '', 'g');

    IF _digits = '' THEN
        RETURN 'Other';
    END IF;

    -- The '99' two-digit campus prefix -> Sector 128 (Wish Town).
    IF length(_digits) >= 10 AND _digits LIKE '99%' THEN
        RETURN 'Sector 128';
    END IF;

    -- Same precedence as fn_branch_from_roll_v1: the MTech '24' prefix beats
    -- the 9-digit rule, so an MTech roll keeps its JIIT campus instead of
    -- being filed under JUIT Solan.
    IF length(_digits) = 9 AND _digits NOT LIKE '24%' THEN
        RETURN 'JUIT';
    END IF;

    -- Everything else - plain 8-digit JIIT rolls, the '24' MTech prefix and
    -- out-of-range years - is JIIT Noida.
    RETURN 'Sector 62';
END;
$$;


--
-- Name: fn_campus_resolved_v1(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_campus_resolved_v1(_roll text, _cell text) RETURNS text
    LANGUAGE plpgsql IMMUTABLE
    AS $$
DECLARE
    _c text;
BEGIN
    _c := upper(replace(COALESCE(_cell, ''), chr(160), ' '));
    _c := btrim(regexp_replace(_c, '\s+', ' ', 'g'));

    IF _c LIKE '%JUET%' THEN
        RETURN 'JUET Guna';
    END IF;
    -- "JIIT" is deliberately NOT matched here: J-I-I-T is never J-U-I-T.
    IF _c LIKE '%JUIT%' THEN
        RETURN 'JUIT';
    END IF;

    RETURN fn_campus_from_roll_v1(_roll);
END;
$$;


--
-- Name: fn_norm_company_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_norm_company_v1(_name text) RETURNS text
    LANGUAGE plpgsql IMMUTABLE
    AS $_$
DECLARE
    _key text;
BEGIN
    -- Fold case FIRST: the suffix pass below is written in lower case, so
    -- "Deloitte USI" would otherwise never match the literal 'usi'.
    _key := trim(regexp_replace(lower(COALESCE(_name, '')), '\s+', ' ', 'g'));

    -- Drop ONE trailing parenthetical: "Josh Technology Group (JTG)" -> base.
    _key := regexp_replace(_key, '\s*\([^()]*\)$', '');

    -- SuperSet brand alias (see the header comment of this file).
    IF _key = 'ltm' THEN
        _key := 'ltimindtree';
    END IF;

    -- Trailing corporate suffixes, several at once
    -- ("Technum Opus Private Limited", "Convexicon India Pvt. Ltd").
    _key := regexp_replace(_key,
        '(\s+(private limited|pvt limited|pvt\.?|ltd\.?|limited|inc\.?|llc|corp\.?|corporation|usi|co|technologies|technology|ai))+$',
        '');

    -- Punctuation left behind ("Coforge.", "ZopSmart Technology.").
    _key := regexp_replace(_key, '[.\s]+$', '');

    -- One more suffix pass for "Pvt. Ltd" style leftovers.
    _key := regexp_replace(_key,
        '(\s+(private limited|pvt limited|pvt\.?|ltd\.?|limited|inc\.?|llc|corp\.?|corporation|usi|co|technologies|technology|ai))+$',
        '');

    -- Canonical brand aliases.  One side of a SuperSet pair spells the brand
    -- and the other spells the descriptive name - or carries something the
    -- passes above deliberately do not strip (".io", or a hyphenated
    -- campaign name).  Without this the offer company never equals the job
    -- company, the sync skips the whole company and its students show up as
    -- "zero mapping" on the dashboard.  Pick ONE key per real company.
    IF _key IN ('cisco-code with cisco', 'code with cisco') THEN
        _key := 'cisco';
    ELSIF _key IN ('convexicon india', 'convexicon india pvt ltd') THEN
        _key := 'convexicon';
    ELSIF _key IN ('prosperr.io', 'prosperr io') THEN
        _key := 'prosperr';
    ELSIF _key IN ('indus valley partners', 'indus valley partners india') THEN
        _key := 'ivp';
    END IF;

    RETURN trim(_key);
END;
$_$;


--
-- Name: fn_norm_role_v1(text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_norm_role_v1(_role text) RETURNS text
    LANGUAGE plpgsql IMMUTABLE
    AS $$
DECLARE
    _r text;
BEGIN
    IF _role IS NULL OR btrim(_role) = '' THEN
        RETURN NULL;
    END IF;

    -- A non-breaking space survives every other strip (UTF-8, not regex \s).
    _r := replace(_role, chr(160), ' ');
    _r := btrim(regexp_replace(_r, '\s+', ' ', 'g'));

    -- "(Trainee)" names the contract PHASE, not a different seat.  The mail
    -- emits "Specialist Programmer - L1 (Trainee)" (8 Sep list) and
    -- "Specialist Programmer - L1" (21 Sep list) for the same offer, which
    -- rendered as two rows on the card.  Scoped to that one word - a bare
    -- "Systems Engineer Trainee" keeps its suffix, and "(L1, L2, L3)" is
    -- untouched because it is matched here first, before the tier split.
    _r := regexp_replace(_r, '\s*\(\s*[Tt][Rr][Aa][Ii][Nn][Ee][Ee]\s*\)', '', 'g');

    -- "(L1, L2, L3)" -> "(L1/L2/L3)".  Lookahead scope keeps an ordinary
    -- comma ("Engineer, Senior") out of the substitution.
    _r := regexp_replace(_r, '\s*,\s*(?=[Ll][0-9]+)', '/', 'g');

    -- l1 -> L1 wherever a lower-case level token survived the split.
    _r := regexp_replace(_r, '(^|[^A-Za-z0-9])[lL]([0-9]+)', '\1L\2', 'g');

    -- Wrapped cells leave " - " / " / " runs behind; canonicalise each.
    _r := regexp_replace(_r, '\s*/\s*', ' / ', 'g');
    _r := regexp_replace(_r, '\s*-\s*', ' - ', 'g');
    _r := btrim(regexp_replace(_r, '\s+', ' ', 'g'));

    -- "Specialist Programmer L3" (the job's own packageinfo) and "Specialist
    -- Programmer - L3" (the offer cell) are the same seat: pick the dashed
    -- form so both sides of the rollup land in one bucket.  "-" and "/" are
    -- excluded, so an already-dashed "- L1" is left alone and "L1 / L2" does
    -- not grow a second dash.
    _r := regexp_replace(_r, '(^|[^-/\s]) +L([0-9]+)', '\1 - L\2', 'g');
    _r := btrim(regexp_replace(_r, '\s+', ' ', 'g'));

    -- Trailing separator a wrapped first cell can leave ("DSE Engineer /").
    _r := btrim(_r, ' /-');

    IF _r = '' THEN
        RETURN NULL;
    END IF;
    RETURN _r;
END;
$$;


--
-- Name: fn_refresh_student_branch_campus_v1(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_refresh_student_branch_campus_v1() RETURNS text
    LANGUAGE plpgsql
    AS $$
DECLARE
    _changed integer := 0;
BEGIN
    INSERT INTO student_branch_campus (
        roll_no, student_name, branch, branch_extracted,
        campus, campus_extracted, batch_year, updated_at
    )
    SELECT DISTINCT ON (s.roll_no)
           s.roll_no, s.student_name, s.branch, s.branch_extracted,
           s.campus, s.campus_extracted, s.batch_year, NOW()
    FROM (
        SELECT btrim(os.roll_no)                 AS roll_no,
               NULLIF(trim(os.name), '')         AS student_name,
               fn_branch_from_roll_v1(btrim(os.roll_no))  AS branch,
               NULLIF(trim(os.branch), '')       AS branch_extracted,
               fn_campus_resolved_v1(btrim(os.roll_no), os.college)  AS campus,
               NULLIF(trim(os.college), '')      AS campus_extracted,
               fn_batch_year_from_roll_v1(btrim(os.roll_no)) AS batch_year,
               0 AS prio
        FROM offer_students os
        WHERE os.roll_no IS NOT NULL AND btrim(os.roll_no) <> ''

        UNION ALL
        SELECT btrim(ss.roll_no), NULLIF(trim(ss.name), ''),
               fn_branch_from_roll_v1(btrim(ss.roll_no)), NULLIF(trim(ss.branch), ''),
               fn_campus_resolved_v1(btrim(ss.roll_no), ss.college), NULLIF(trim(ss.college), ''),
               fn_batch_year_from_roll_v1(btrim(ss.roll_no)), 1
        FROM shortlist_students ss
        WHERE ss.roll_no IS NOT NULL AND btrim(ss.roll_no) <> ''

        UNION ALL
        SELECT btrim(jps.student_roll_no), NULLIF(trim(jps.student_name), ''),
               fn_branch_from_roll_v1(btrim(jps.student_roll_no)), NULL,
               fn_campus_from_roll_v1(btrim(jps.student_roll_no)), NULL,
               fn_batch_year_from_roll_v1(btrim(jps.student_roll_no)), 2
        FROM job_placed_students jps
        WHERE jps.student_roll_no IS NOT NULL AND btrim(jps.student_roll_no) <> ''
    ) s
    ORDER BY s.roll_no, s.prio
    ON CONFLICT (roll_no) DO UPDATE
        SET student_name     = COALESCE(EXCLUDED.student_name,
                                        student_branch_campus.student_name),
            branch           = EXCLUDED.branch,
            branch_extracted = COALESCE(EXCLUDED.branch_extracted,
                                        student_branch_campus.branch_extracted),
            campus           = EXCLUDED.campus,
            campus_extracted = COALESCE(EXCLUDED.campus_extracted,
                                        student_branch_campus.campus_extracted),
            batch_year       = EXCLUDED.batch_year,
            updated_at       = NOW()
    WHERE student_branch_campus.branch          IS DISTINCT FROM EXCLUDED.branch
       OR student_branch_campus.campus          IS DISTINCT FROM EXCLUDED.campus
       OR student_branch_campus.batch_year      IS DISTINCT FROM EXCLUDED.batch_year
       OR student_branch_campus.student_name    IS DISTINCT FROM EXCLUDED.student_name
       OR student_branch_campus.branch_extracted IS DISTINCT FROM EXCLUDED.branch_extracted
       OR student_branch_campus.campus_extracted IS DISTINCT FROM EXCLUDED.campus_extracted;

    GET DIAGNOSTICS _changed = ROW_COUNT;

    RETURN json_build_object(
        'status', 'SUCCESS',
        'message', 'student_branch_campus refreshed',
        'rowsChanged', _changed,
        'rowsTotal', (SELECT COUNT(*) FROM student_branch_campus),
        'lastRunAt', NOW()
    )::text;
END;
$$;


--
-- Name: fn_role_job_score_v1(text, text); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_role_job_score_v1(_role text, _profile text) RETURNS integer
    LANGUAGE plpgsql IMMUTABLE
    AS $$
DECLARE
    _prof text[];
BEGIN
    _prof := regexp_split_to_array(lower(COALESCE(fn_norm_role_v1(_profile), '')),
                                   '[^a-z0-9]+');

    RETURN (
        SELECT COUNT(DISTINCT u.t)
        FROM unnest(regexp_split_to_array(lower(COALESCE(fn_norm_role_v1(_role), '')),
                                          '[^a-z0-9]+')) AS u(t)
        WHERE length(u.t) >= 3
          AND u.t NOT IN ('the', 'and', 'for', 'with', 'any', 'our', 'job',
                          'role', 'post', 'opening', 'hire', 'hiring',
                          'position', 'vacancy')
          AND u.t = ANY(_prof)
    );
END;
$$;


--
-- Name: t_jsonparam(json); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.t_jsonparam(x json) RETURNS text
    LANGUAGE sql
    AS $$SELECT x::text$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: companies; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.companies (
    id character varying(32) NOT NULL,
    name character varying(255) NOT NULL,
    raw_name text,
    aliases json NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: email_attachments; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.email_attachments (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    gmail_attachment_id character varying(512),
    filename text,
    mime_type character varying(255),
    file_size integer,
    extracted_text text,
    method character varying(32),
    created_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE email_attachments; Type: COMMENT; Schema: app_test; Owner: -
--

COMMENT ON TABLE app_test.email_attachments IS 'one row per (email, gmail attachment id)';


--
-- Name: emails; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.emails (
    id character varying(32) NOT NULL,
    gmail_message_id character varying(64) NOT NULL,
    thread_id character varying(64),
    message_id_header character varying(512),
    in_reply_to character varying(512),
    source_group character varying(255),
    source_group_email character varying(255),
    sender text,
    sender_email character varying(320),
    recipient text,
    cc text,
    subject text NOT NULL,
    received_raw text,
    received_at timestamp with time zone,
    body_text text NOT NULL,
    body_html text,
    body_clean text,
    snippet text,
    has_attachments boolean NOT NULL,
    label_ids json NOT NULL,
    cluster_key character varying(600),
    is_canonical boolean NOT NULL,
    dedup_of character varying(32),
    revision_of character varying(32),
    classification character varying(64),
    classification_confidence double precision,
    classification_signals json NOT NULL,
    classification_method character varying(32),
    processing_status character varying(16) NOT NULL,
    error_message text,
    retry_count integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: funnel_counts; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.funnel_counts (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    company_id character varying(32),
    round_name text NOT NULL,
    round_order integer NOT NULL,
    count integer NOT NULL,
    evidence text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: offer_students; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.offer_students (
    id character varying(32) NOT NULL,
    offer_id character varying(32) NOT NULL,
    roll_no character varying(64),
    name text,
    branch text,
    program text,
    college text,
    email character varying(320),
    role text,
    status_raw text,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: offers; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.offers (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    company_id character varying(32),
    role text,
    employment_type character varying(64),
    duration text,
    stipend numeric(16,2),
    ctc_total numeric(16,2),
    ctc_raw text,
    ctc_basis character varying(16),
    location text,
    deadline date,
    evidence text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: opportunities; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.opportunities (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    company_id character varying(32),
    organization_name text,
    event_name text,
    event_type character varying(64),
    stages json NOT NULL,
    eligibility json NOT NULL,
    team_rules json NOT NULL,
    links json NOT NULL,
    registration_link text,
    deadline date,
    career_note text,
    is_revision_of character varying(32),
    evidence text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: shortlist_events; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.shortlist_events (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    company_id character varying(32),
    stage character varying(64) NOT NULL,
    stage_raw text,
    venue text,
    reporting_at timestamp with time zone,
    selection_process json NOT NULL,
    interview_dates json NOT NULL,
    deadline date,
    evidence text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: shortlist_students; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.shortlist_students (
    id character varying(32) NOT NULL,
    shortlist_event_id character varying(32) NOT NULL,
    roll_no character varying(64),
    name text,
    branch text,
    program text,
    college text,
    status_raw text,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: student_placement_events; Type: TABLE; Schema: app_test; Owner: -
--

CREATE TABLE app_test.student_placement_events (
    id character varying(32) NOT NULL,
    roll_no character varying(64),
    name text,
    company_id character varying(32),
    email_id character varying(32) NOT NULL,
    event_type character varying(32) NOT NULL,
    stage text,
    normalized_status character varying(32) NOT NULL,
    event_date date,
    source_text text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: __EFMigrationsHistory; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public."__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL
);


--
-- Name: admin_script_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_script_runs (
    id text DEFAULT (gen_random_uuid())::text NOT NULL,
    script text NOT NULL,
    status text NOT NULL,
    username text,
    message text,
    counters jsonb,
    output jsonb,
    error text,
    durationms integer,
    startedat timestamp with time zone DEFAULT now() NOT NULL,
    finishedat timestamp with time zone,
    run_trigger text
);


--
-- Name: admin_worker_logs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_worker_logs (
    id bigint NOT NULL,
    worker text NOT NULL,
    run_id text,
    ts timestamp with time zone DEFAULT now() NOT NULL,
    severity text DEFAULT 'INFO'::text NOT NULL,
    event text DEFAULT 'log'::text NOT NULL,
    message text DEFAULT ''::text NOT NULL,
    CONSTRAINT ck_admin_worker_logs_severity CHECK ((severity = ANY (ARRAY['DEBUG'::text, 'INFO'::text, 'WARN'::text, 'ERROR'::text])))
);


--
-- Name: admin_worker_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.admin_worker_logs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: admin_worker_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.admin_worker_logs_id_seq OWNED BY public.admin_worker_logs.id;


--
-- Name: admin_workers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.admin_workers (
    worker text NOT NULL,
    desired_state text DEFAULT 'stopped'::text NOT NULL,
    state text DEFAULT 'STOPPED'::text NOT NULL,
    state_since timestamp with time zone DEFAULT now() NOT NULL,
    heartbeat_at timestamp with time zone,
    last_success_at timestamp with time zone,
    last_error text,
    restart_count integer DEFAULT 0 NOT NULL,
    host_id text DEFAULT ''::text NOT NULL,
    metrics jsonb DEFAULT '{}'::jsonb NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_admin_workers_desired CHECK ((desired_state = ANY (ARRAY['running'::text, 'stopped'::text]))),
    CONSTRAINT ck_admin_workers_state CHECK ((state = ANY (ARRAY['STOPPED'::text, 'STARTING'::text, 'RECONCILING'::text, 'RUNNING'::text, 'STOPPING'::text, 'FAILED'::text, 'DEGRADED'::text])))
);


--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


--
-- Name: companies; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.companies (
    id character varying(32) NOT NULL,
    name character varying(255) NOT NULL,
    raw_name text,
    aliases json NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: email_attachments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.email_attachments (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    gmail_attachment_id character varying(512),
    filename text,
    mime_type character varying(255),
    file_size integer,
    extracted_text text,
    method character varying(32),
    created_at timestamp with time zone NOT NULL
);


--
-- Name: TABLE email_attachments; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON TABLE public.email_attachments IS 'one row per (email, gmail attachment id)';


--
-- Name: emailextractions; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.emailextractions (
    id text NOT NULL,
    sysgmailmessageuuid text NOT NULL,
    category text DEFAULT 'irrelevant'::text NOT NULL,
    isrelevant boolean DEFAULT false NOT NULL,
    rejectionreason text,
    title text,
    content text,
    source text,
    company text,
    role text,
    packagelpa numeric,
    packagedetails text,
    jobtype text,
    location text,
    joiningdate text,
    deadline text,
    interviewdate text,
    round text,
    venue text,
    eventname text,
    topic text,
    speaker text,
    startdate text,
    enddate text,
    registrationdeadline text,
    registrationlink text,
    prizepool text,
    teamsize text,
    organizer text,
    eligibilitycriteria text,
    hiringflow text,
    students text,
    totalstudents integer DEFAULT 0 NOT NULL,
    links text,
    additionalinfo text,
    processingstatus text DEFAULT 'RECEIVED'::text NOT NULL,
    validationmessage text,
    createdat timestamp with time zone DEFAULT now() NOT NULL,
    updatedat timestamp with time zone
);


--
-- Name: emails; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.emails (
    id character varying(32) NOT NULL,
    gmail_message_id character varying(64) NOT NULL,
    thread_id character varying(64),
    message_id_header character varying(512),
    in_reply_to character varying(512),
    source_group character varying(255),
    source_group_email character varying(255),
    sender text,
    sender_email character varying(320),
    recipient text,
    cc text,
    subject text NOT NULL,
    received_raw text,
    received_at timestamp with time zone,
    body_text text NOT NULL,
    body_html text,
    body_clean text,
    snippet text,
    has_attachments boolean NOT NULL,
    label_ids json NOT NULL,
    cluster_key character varying(600),
    is_canonical boolean NOT NULL,
    dedup_of character varying(32),
    revision_of character varying(32),
    classification character varying(64),
    classification_confidence double precision,
    classification_signals json NOT NULL,
    classification_method character varying(32),
    processing_status character varying(16) NOT NULL,
    error_message text,
    retry_count integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


--
-- Name: funnel_counts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.funnel_counts (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    company_id character varying(32),
    round_name text NOT NULL,
    round_order integer NOT NULL,
    count integer NOT NULL,
    evidence text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: gmailattachments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gmailattachments (
    id text NOT NULL,
    sysgmailmessageuuid text NOT NULL,
    gmailattachmentid text NOT NULL,
    filename text NOT NULL,
    mimetype text DEFAULT 'application/octet-stream'::text NOT NULL,
    filesize bigint DEFAULT 0 NOT NULL,
    filepath text,
    extractedtext text,
    status text DEFAULT 'Active'::text NOT NULL,
    createdat timestamp with time zone DEFAULT now() NOT NULL,
    updatedat timestamp with time zone
);


--
-- Name: gmailmessages; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gmailmessages (
    id text NOT NULL,
    gmailmessageid text NOT NULL,
    gmailthreadid text DEFAULT ''::text NOT NULL,
    sourcegroup text,
    sourcegroupemail text,
    sender text,
    recipient text,
    cc text,
    bcc text,
    replyto text,
    subject text,
    receivedat text,
    bodytext text,
    bodyhtml text,
    snippet text,
    hasattachments boolean DEFAULT false NOT NULL,
    labelids text,
    rawpayload text,
    processingstatus text DEFAULT 'RECEIVED'::text NOT NULL,
    createdat timestamp with time zone DEFAULT now() NOT NULL,
    updatedat timestamp with time zone
);


--
-- Name: job_placed_students; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.job_placed_students (
    id text DEFAULT (gen_random_uuid())::text NOT NULL,
    job_id text NOT NULL,
    student_roll_no text NOT NULL,
    student_name text,
    offer_email_id text NOT NULL,
    company_name text,
    placed_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: job_placed_students_phase0_backup; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.job_placed_students_phase0_backup (
    id text,
    job_id text,
    student_roll_no text,
    student_name text,
    offer_email_id text,
    company_name text,
    placed_at timestamp with time zone
);


--
-- Name: jobdocuments; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.jobdocuments (
    id text CONSTRAINT "JobDocuments_Id_not_null" NOT NULL,
    sysjobuuid text CONSTRAINT "JobDocuments_SysJobUuid_not_null" NOT NULL,
    documentidentifier text CONSTRAINT "JobDocuments_DocumentIdentifier_not_null" NOT NULL,
    documentname text CONSTRAINT "JobDocuments_DocumentName_not_null" NOT NULL,
    status text CONSTRAINT "JobDocuments_Status_not_null" NOT NULL,
    posteddatetime timestamp with time zone CONSTRAINT "JobDocuments_posteddatetime_not_null" NOT NULL,
    updateddatetime timestamp with time zone,
    documentpath text DEFAULT ''::text NOT NULL,
    contenttype text DEFAULT 'application/octet-stream'::text NOT NULL,
    filesize bigint DEFAULT 0 NOT NULL
);


--
-- Name: jobeligibilities; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.jobeligibilities (
    id text CONSTRAINT "JobEligibilities_Id_not_null" NOT NULL,
    sysjobuuid text CONSTRAINT "JobEligibilities_SysJobUuid_not_null" NOT NULL,
    level text CONSTRAINT "JobEligibilities_Level_not_null" NOT NULL,
    criteria text CONSTRAINT "JobEligibilities_Criteria_not_null" NOT NULL,
    status text CONSTRAINT "JobEligibilities_Status_not_null" NOT NULL,
    posteddatetime timestamp with time zone CONSTRAINT "JobEligibilities_posteddatetime_not_null" NOT NULL,
    updateddatetime timestamp with time zone
);


--
-- Name: jobeligibilitycourses; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.jobeligibilitycourses (
    id text CONSTRAINT "JobEligibilityCourses_Id_not_null" NOT NULL,
    sysjobuuid text CONSTRAINT "JobEligibilityCourses_SysJobUuid_not_null" NOT NULL,
    coursename text CONSTRAINT "JobEligibilityCourses_CourseName_not_null" NOT NULL,
    status text CONSTRAINT "JobEligibilityCourses_Status_not_null" NOT NULL,
    posteddatetime timestamp with time zone CONSTRAINT "JobEligibilityCourses_posteddatetime_not_null" NOT NULL,
    updateddatetime timestamp with time zone
);


--
-- Name: jobgenders; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.jobgenders (
    id text CONSTRAINT "JobGenders_Id_not_null" NOT NULL,
    sysjobuuid text CONSTRAINT "JobGenders_SysJobUuid_not_null" NOT NULL,
    gender text CONSTRAINT "JobGenders_Gender_not_null" NOT NULL,
    status text CONSTRAINT "JobGenders_Status_not_null" NOT NULL,
    posteddatetime timestamp with time zone CONSTRAINT "JobGenders_posteddatetime_not_null" NOT NULL,
    updateddatetime timestamp with time zone
);


--
-- Name: jobhiringflows; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.jobhiringflows (
    id text CONSTRAINT "JobHiringFlows_Id_not_null" NOT NULL,
    sysjobuuid text CONSTRAINT "JobHiringFlows_SysJobUuid_not_null" NOT NULL,
    sequence text CONSTRAINT "JobHiringFlows_Sequence_not_null" NOT NULL,
    stagename text CONSTRAINT "JobHiringFlows_StageName_not_null" NOT NULL,
    status text CONSTRAINT "JobHiringFlows_Status_not_null" NOT NULL,
    posteddatetime timestamp with time zone CONSTRAINT "JobHiringFlows_posteddatetime_not_null" NOT NULL,
    updateddatetime timestamp with time zone
);


--
-- Name: jobs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.jobs (
    id text CONSTRAINT "Jobs_Id_not_null" NOT NULL,
    supersetjobidentifier text CONSTRAINT "Jobs_SuperSetJobIdentifier_not_null" NOT NULL,
    company text CONSTRAINT "Jobs_Company_not_null" NOT NULL,
    jobprofile text CONSTRAINT "Jobs_JobProfile_not_null" NOT NULL,
    placementcategory text CONSTRAINT "Jobs_PlacementCategory_not_null" NOT NULL,
    placementcategorycode text CONSTRAINT "Jobs_PlacementCategoryCode_not_null" NOT NULL,
    content text CONSTRAINT "Jobs_Content_not_null" NOT NULL,
    createdat timestamp with time zone,
    deadline timestamp with time zone,
    location text CONSTRAINT "Jobs_Location_not_null" NOT NULL,
    package real CONSTRAINT "Jobs_Package_not_null" NOT NULL,
    packageinfo text CONSTRAINT "Jobs_PackageInfo_not_null" NOT NULL,
    jobdescription text CONSTRAINT "Jobs_JobDescription_not_null" NOT NULL,
    placementtype text CONSTRAINT "Jobs_PlacementType_not_null" NOT NULL,
    status text CONSTRAINT "Jobs_Status_not_null" NOT NULL,
    posteddatetime timestamp with time zone CONSTRAINT "Jobs_posteddatetime_not_null" NOT NULL,
    updateddatetime timestamp with time zone
);


--
-- Name: jobskills; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.jobskills (
    id text CONSTRAINT "JobSkills_Id_not_null" NOT NULL,
    sysjobuuid text CONSTRAINT "JobSkills_SysJobUuid_not_null" NOT NULL,
    skillname text CONSTRAINT "JobSkills_SkillName_not_null" NOT NULL,
    status text CONSTRAINT "JobSkills_Status_not_null" NOT NULL,
    posteddatetime timestamp with time zone CONSTRAINT "JobSkills_posteddatetime_not_null" NOT NULL,
    updateddatetime timestamp with time zone
);


--
-- Name: notices; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notices (
    id text CONSTRAINT "Notices_Id_not_null" NOT NULL,
    supersetidentifier text CONSTRAINT "Notices_SuperSetIdentifier_not_null" NOT NULL,
    title text CONSTRAINT "Notices_Title_not_null" NOT NULL,
    content text CONSTRAINT "Notices_Content_not_null" NOT NULL,
    author text CONSTRAINT "Notices_Author_not_null" NOT NULL,
    createdat timestamp with time zone,
    updatedat timestamp with time zone,
    status text CONSTRAINT "Notices_Status_not_null" NOT NULL,
    posteddatetime timestamp with time zone CONSTRAINT "Notices_posteddatetime_not_null" NOT NULL,
    updateddatetime timestamp with time zone
);


--
-- Name: offer_students; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.offer_students (
    id character varying(32) NOT NULL,
    offer_id character varying(32) NOT NULL,
    roll_no character varying(64),
    name text,
    branch text,
    program text,
    college text,
    email character varying(320),
    role text,
    status_raw text,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: offers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.offers (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    company_id character varying(32),
    role text,
    employment_type character varying(64),
    duration text,
    stipend numeric(16,2),
    ctc_total numeric(16,2),
    ctc_raw text,
    ctc_basis character varying(16),
    location text,
    deadline date,
    evidence text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: opportunities; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.opportunities (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    company_id character varying(32),
    organization_name text,
    event_name text,
    event_type character varying(64),
    stages json NOT NULL,
    eligibility json NOT NULL,
    team_rules json NOT NULL,
    links json NOT NULL,
    registration_link text,
    deadline date,
    career_note text,
    is_revision_of character varying(32),
    evidence text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: shortlist_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.shortlist_events (
    id character varying(32) NOT NULL,
    email_id character varying(32) NOT NULL,
    company_id character varying(32),
    stage character varying(64) NOT NULL,
    stage_raw text,
    venue text,
    reporting_at timestamp with time zone,
    selection_process json NOT NULL,
    interview_dates json NOT NULL,
    deadline date,
    evidence text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: shortlist_students; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.shortlist_students (
    id character varying(32) NOT NULL,
    shortlist_event_id character varying(32) NOT NULL,
    roll_no character varying(64),
    name text,
    branch text,
    program text,
    college text,
    status_raw text,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: student_branch_campus; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.student_branch_campus (
    roll_no text NOT NULL,
    student_name text,
    branch text NOT NULL,
    branch_extracted text,
    campus text NOT NULL,
    campus_extracted text,
    batch_year integer,
    updated_at timestamp with time zone DEFAULT now() NOT NULL
);


--
-- Name: student_placement_events; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.student_placement_events (
    id character varying(32) NOT NULL,
    roll_no character varying(64),
    name text,
    company_id character varying(32),
    email_id character varying(32) NOT NULL,
    event_type character varying(32) NOT NULL,
    stage text,
    normalized_status character varying(32) NOT NULL,
    event_date date,
    source_text text,
    confidence double precision NOT NULL,
    method character varying(32) NOT NULL,
    created_at timestamp with time zone NOT NULL
);


--
-- Name: studentplacements; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.studentplacements (
    id text DEFAULT (gen_random_uuid())::text NOT NULL,
    gmailmessageid text,
    gmailmessageuuid text,
    sourcegroup text,
    sourcegroupemail text,
    studentname text,
    studentemail text,
    companyname text,
    jobprofile text,
    package text,
    location text,
    batch text,
    placementtype text,
    status text DEFAULT 'EXTRACTED'::text,
    notes text,
    createdat timestamp with time zone DEFAULT now(),
    updatedat timestamp with time zone,
    jobuuid text
);


--
-- Name: admin_worker_logs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_worker_logs ALTER COLUMN id SET DEFAULT nextval('public.admin_worker_logs_id_seq'::regclass);


--
-- Name: companies pk_companies; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.companies
    ADD CONSTRAINT pk_companies PRIMARY KEY (id);


--
-- Name: email_attachments pk_email_attachments; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.email_attachments
    ADD CONSTRAINT pk_email_attachments PRIMARY KEY (id);


--
-- Name: emails pk_emails; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.emails
    ADD CONSTRAINT pk_emails PRIMARY KEY (id);


--
-- Name: funnel_counts pk_funnel_counts; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.funnel_counts
    ADD CONSTRAINT pk_funnel_counts PRIMARY KEY (id);


--
-- Name: offer_students pk_offer_students; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.offer_students
    ADD CONSTRAINT pk_offer_students PRIMARY KEY (id);


--
-- Name: offers pk_offers; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.offers
    ADD CONSTRAINT pk_offers PRIMARY KEY (id);


--
-- Name: opportunities pk_opportunities; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.opportunities
    ADD CONSTRAINT pk_opportunities PRIMARY KEY (id);


--
-- Name: shortlist_events pk_shortlist_events; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.shortlist_events
    ADD CONSTRAINT pk_shortlist_events PRIMARY KEY (id);


--
-- Name: shortlist_students pk_shortlist_students; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.shortlist_students
    ADD CONSTRAINT pk_shortlist_students PRIMARY KEY (id);


--
-- Name: student_placement_events pk_student_placement_events; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.student_placement_events
    ADD CONSTRAINT pk_student_placement_events PRIMARY KEY (id);


--
-- Name: student_placement_events uq_student_placement_events_email; Type: CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.student_placement_events
    ADD CONSTRAINT uq_student_placement_events_email UNIQUE (email_id, roll_no, event_type);


--
-- Name: jobdocuments PK_JobDocuments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.jobdocuments
    ADD CONSTRAINT "PK_JobDocuments" PRIMARY KEY (id);


--
-- Name: jobeligibilities PK_JobEligibilities; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.jobeligibilities
    ADD CONSTRAINT "PK_JobEligibilities" PRIMARY KEY (id);


--
-- Name: jobeligibilitycourses PK_JobEligibilityCourses; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.jobeligibilitycourses
    ADD CONSTRAINT "PK_JobEligibilityCourses" PRIMARY KEY (id);


--
-- Name: jobgenders PK_JobGenders; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.jobgenders
    ADD CONSTRAINT "PK_JobGenders" PRIMARY KEY (id);


--
-- Name: jobhiringflows PK_JobHiringFlows; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.jobhiringflows
    ADD CONSTRAINT "PK_JobHiringFlows" PRIMARY KEY (id);


--
-- Name: jobskills PK_JobSkills; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.jobskills
    ADD CONSTRAINT "PK_JobSkills" PRIMARY KEY (id);


--
-- Name: jobs PK_Jobs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.jobs
    ADD CONSTRAINT "PK_Jobs" PRIMARY KEY (id);


--
-- Name: notices PK_Notices; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notices
    ADD CONSTRAINT "PK_Notices" PRIMARY KEY (id);


--
-- Name: __EFMigrationsHistory PK___EFMigrationsHistory; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public."__EFMigrationsHistory"
    ADD CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId");


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: admin_script_runs pk_admin_script_runs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_script_runs
    ADD CONSTRAINT pk_admin_script_runs PRIMARY KEY (id);


--
-- Name: admin_worker_logs pk_admin_worker_logs; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_worker_logs
    ADD CONSTRAINT pk_admin_worker_logs PRIMARY KEY (id);


--
-- Name: admin_workers pk_admin_workers; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.admin_workers
    ADD CONSTRAINT pk_admin_workers PRIMARY KEY (worker);


--
-- Name: companies pk_companies; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.companies
    ADD CONSTRAINT pk_companies PRIMARY KEY (id);


--
-- Name: email_attachments pk_email_attachments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_attachments
    ADD CONSTRAINT pk_email_attachments PRIMARY KEY (id);


--
-- Name: emailextractions pk_emailextractions; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emailextractions
    ADD CONSTRAINT pk_emailextractions PRIMARY KEY (id);


--
-- Name: emails pk_emails; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT pk_emails PRIMARY KEY (id);


--
-- Name: funnel_counts pk_funnel_counts; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.funnel_counts
    ADD CONSTRAINT pk_funnel_counts PRIMARY KEY (id);


--
-- Name: gmailattachments pk_gmailattachments; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gmailattachments
    ADD CONSTRAINT pk_gmailattachments PRIMARY KEY (id);


--
-- Name: gmailmessages pk_gmailmessages; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gmailmessages
    ADD CONSTRAINT pk_gmailmessages PRIMARY KEY (id);


--
-- Name: job_placed_students pk_job_placed_students; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.job_placed_students
    ADD CONSTRAINT pk_job_placed_students PRIMARY KEY (id);


--
-- Name: offer_students pk_offer_students; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.offer_students
    ADD CONSTRAINT pk_offer_students PRIMARY KEY (id);


--
-- Name: offers pk_offers; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.offers
    ADD CONSTRAINT pk_offers PRIMARY KEY (id);


--
-- Name: opportunities pk_opportunities; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunities
    ADD CONSTRAINT pk_opportunities PRIMARY KEY (id);


--
-- Name: shortlist_events pk_shortlist_events; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.shortlist_events
    ADD CONSTRAINT pk_shortlist_events PRIMARY KEY (id);


--
-- Name: shortlist_students pk_shortlist_students; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.shortlist_students
    ADD CONSTRAINT pk_shortlist_students PRIMARY KEY (id);


--
-- Name: student_branch_campus pk_student_branch_campus; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_branch_campus
    ADD CONSTRAINT pk_student_branch_campus PRIMARY KEY (roll_no);


--
-- Name: student_placement_events pk_student_placement_events; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_placement_events
    ADD CONSTRAINT pk_student_placement_events PRIMARY KEY (id);


--
-- Name: studentplacements studentplacements_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.studentplacements
    ADD CONSTRAINT studentplacements_pkey PRIMARY KEY (id);


--
-- Name: job_placed_students uq_job_placed_students; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.job_placed_students
    ADD CONSTRAINT uq_job_placed_students UNIQUE (job_id, student_roll_no);


--
-- Name: student_placement_events uq_student_placement_events_email; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_placement_events
    ADD CONSTRAINT uq_student_placement_events_email UNIQUE (email_id, roll_no, event_type);


--
-- Name: ix_companies_created_at; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_companies_created_at ON app_test.companies USING btree (created_at);


--
-- Name: ix_companies_name; Type: INDEX; Schema: app_test; Owner: -
--

CREATE UNIQUE INDEX ix_companies_name ON app_test.companies USING btree (name);


--
-- Name: ix_email_attachments_email_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_email_attachments_email_id ON app_test.email_attachments USING btree (email_id);


--
-- Name: ix_emails_classification; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_emails_classification ON app_test.emails USING btree (classification);


--
-- Name: ix_emails_cluster_key; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_emails_cluster_key ON app_test.emails USING btree (cluster_key);


--
-- Name: ix_emails_created_at; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_emails_created_at ON app_test.emails USING btree (created_at);


--
-- Name: ix_emails_gmail_message_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE UNIQUE INDEX ix_emails_gmail_message_id ON app_test.emails USING btree (gmail_message_id);


--
-- Name: ix_emails_processing_status; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_emails_processing_status ON app_test.emails USING btree (processing_status);


--
-- Name: ix_emails_received_at; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_emails_received_at ON app_test.emails USING btree (received_at);


--
-- Name: ix_emails_thread_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_emails_thread_id ON app_test.emails USING btree (thread_id);


--
-- Name: ix_funnel_counts_company_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_funnel_counts_company_id ON app_test.funnel_counts USING btree (company_id);


--
-- Name: ix_funnel_counts_created_at; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_funnel_counts_created_at ON app_test.funnel_counts USING btree (created_at);


--
-- Name: ix_funnel_counts_email_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_funnel_counts_email_id ON app_test.funnel_counts USING btree (email_id);


--
-- Name: ix_offer_students_offer_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_offer_students_offer_id ON app_test.offer_students USING btree (offer_id);


--
-- Name: ix_offer_students_roll_no; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_offer_students_roll_no ON app_test.offer_students USING btree (roll_no);


--
-- Name: ix_offers_company_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_offers_company_id ON app_test.offers USING btree (company_id);


--
-- Name: ix_offers_created_at; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_offers_created_at ON app_test.offers USING btree (created_at);


--
-- Name: ix_offers_email_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_offers_email_id ON app_test.offers USING btree (email_id);


--
-- Name: ix_opportunities_company_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_opportunities_company_id ON app_test.opportunities USING btree (company_id);


--
-- Name: ix_opportunities_created_at; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_opportunities_created_at ON app_test.opportunities USING btree (created_at);


--
-- Name: ix_opportunities_deadline; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_opportunities_deadline ON app_test.opportunities USING btree (deadline);


--
-- Name: ix_opportunities_email_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_opportunities_email_id ON app_test.opportunities USING btree (email_id);


--
-- Name: ix_opportunities_event_type; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_opportunities_event_type ON app_test.opportunities USING btree (event_type);


--
-- Name: ix_shortlist_events_company_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_shortlist_events_company_id ON app_test.shortlist_events USING btree (company_id);


--
-- Name: ix_shortlist_events_created_at; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_shortlist_events_created_at ON app_test.shortlist_events USING btree (created_at);


--
-- Name: ix_shortlist_events_email_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_shortlist_events_email_id ON app_test.shortlist_events USING btree (email_id);


--
-- Name: ix_shortlist_students_roll_no; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_shortlist_students_roll_no ON app_test.shortlist_students USING btree (roll_no);


--
-- Name: ix_shortlist_students_shortlist_event_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_shortlist_students_shortlist_event_id ON app_test.shortlist_students USING btree (shortlist_event_id);


--
-- Name: ix_student_placement_events_company_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_student_placement_events_company_id ON app_test.student_placement_events USING btree (company_id);


--
-- Name: ix_student_placement_events_created_at; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_student_placement_events_created_at ON app_test.student_placement_events USING btree (created_at);


--
-- Name: ix_student_placement_events_email_id; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_student_placement_events_email_id ON app_test.student_placement_events USING btree (email_id);


--
-- Name: ix_student_placement_events_event_type; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_student_placement_events_event_type ON app_test.student_placement_events USING btree (event_type);


--
-- Name: ix_student_placement_events_normalized_status; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_student_placement_events_normalized_status ON app_test.student_placement_events USING btree (normalized_status);


--
-- Name: ix_student_placement_events_roll_no; Type: INDEX; Schema: app_test; Owner: -
--

CREATE INDEX ix_student_placement_events_roll_no ON app_test.student_placement_events USING btree (roll_no);


--
-- Name: IX_JobDocuments_DocumentIdentifier; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX "IX_JobDocuments_DocumentIdentifier" ON public.jobdocuments USING btree (documentidentifier);


--
-- Name: IX_JobDocuments_SysJobUuid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX "IX_JobDocuments_SysJobUuid" ON public.jobdocuments USING btree (sysjobuuid);


--
-- Name: IX_JobEligibilities_SysJobUuid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX "IX_JobEligibilities_SysJobUuid" ON public.jobeligibilities USING btree (sysjobuuid);


--
-- Name: IX_JobEligibilityCourses_SysJobUuid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX "IX_JobEligibilityCourses_SysJobUuid" ON public.jobeligibilitycourses USING btree (sysjobuuid);


--
-- Name: IX_JobGenders_SysJobUuid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX "IX_JobGenders_SysJobUuid" ON public.jobgenders USING btree (sysjobuuid);


--
-- Name: IX_JobHiringFlows_SysJobUuid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX "IX_JobHiringFlows_SysJobUuid" ON public.jobhiringflows USING btree (sysjobuuid);


--
-- Name: IX_JobSkills_SysJobUuid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX "IX_JobSkills_SysJobUuid" ON public.jobskills USING btree (sysjobuuid);


--
-- Name: IX_Jobs_SuperSetJobIdentifier; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX "IX_Jobs_SuperSetJobIdentifier" ON public.jobs USING btree (supersetjobidentifier);


--
-- Name: IX_Notices_SuperSetIdentifier; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX "IX_Notices_SuperSetIdentifier" ON public.notices USING btree (supersetidentifier);


--
-- Name: idx_studentplacements_company; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_studentplacements_company ON public.studentplacements USING btree (companyname);


--
-- Name: idx_studentplacements_jobuuid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_studentplacements_jobuuid ON public.studentplacements USING btree (jobuuid);


--
-- Name: idx_studentplacements_messageid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_studentplacements_messageid ON public.studentplacements USING btree (gmailmessageid);


--
-- Name: idx_studentplacements_student; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_studentplacements_student ON public.studentplacements USING btree (studentname);


--
-- Name: ix_admin_script_runs_script; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_script_runs_script ON public.admin_script_runs USING btree (script, startedat DESC);


--
-- Name: ix_admin_script_runs_startedat; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_script_runs_startedat ON public.admin_script_runs USING btree (startedat DESC);


--
-- Name: ix_admin_worker_logs_run; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_worker_logs_run ON public.admin_worker_logs USING btree (run_id, id);


--
-- Name: ix_admin_worker_logs_ts; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_worker_logs_ts ON public.admin_worker_logs USING btree (ts DESC);


--
-- Name: ix_admin_worker_logs_worker; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_admin_worker_logs_worker ON public.admin_worker_logs USING btree (worker, id DESC);


--
-- Name: ix_companies_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_companies_created_at ON public.companies USING btree (created_at);


--
-- Name: ix_companies_name; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_companies_name ON public.companies USING btree (name);


--
-- Name: ix_email_attachments_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_email_attachments_email_id ON public.email_attachments USING btree (email_id);


--
-- Name: ix_emailextractions_category; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_emailextractions_category ON public.emailextractions USING btree (category);


--
-- Name: ix_emailextractions_processingstatus; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_emailextractions_processingstatus ON public.emailextractions USING btree (processingstatus);


--
-- Name: ix_emailextractions_sysgmailmessageuuid; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_emailextractions_sysgmailmessageuuid ON public.emailextractions USING btree (sysgmailmessageuuid);


--
-- Name: ix_emails_classification; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_emails_classification ON public.emails USING btree (classification);


--
-- Name: ix_emails_cluster_key; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_emails_cluster_key ON public.emails USING btree (cluster_key);


--
-- Name: ix_emails_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_emails_created_at ON public.emails USING btree (created_at);


--
-- Name: ix_emails_gmail_message_id; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_emails_gmail_message_id ON public.emails USING btree (gmail_message_id);


--
-- Name: ix_emails_processing_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_emails_processing_status ON public.emails USING btree (processing_status);


--
-- Name: ix_emails_received_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_emails_received_at ON public.emails USING btree (received_at);


--
-- Name: ix_emails_thread_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_emails_thread_id ON public.emails USING btree (thread_id);


--
-- Name: ix_funnel_counts_company_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_funnel_counts_company_id ON public.funnel_counts USING btree (company_id);


--
-- Name: ix_funnel_counts_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_funnel_counts_created_at ON public.funnel_counts USING btree (created_at);


--
-- Name: ix_funnel_counts_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_funnel_counts_email_id ON public.funnel_counts USING btree (email_id);


--
-- Name: ix_gmailattachments_gmailattachmentid; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_gmailattachments_gmailattachmentid ON public.gmailattachments USING btree (gmailattachmentid);


--
-- Name: ix_gmailattachments_sysgmailmessageuuid; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gmailattachments_sysgmailmessageuuid ON public.gmailattachments USING btree (sysgmailmessageuuid);


--
-- Name: ix_gmailmessages_gmailmessageid; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX ix_gmailmessages_gmailmessageid ON public.gmailmessages USING btree (gmailmessageid);


--
-- Name: ix_gmailmessages_processingstatus; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gmailmessages_processingstatus ON public.gmailmessages USING btree (processingstatus);


--
-- Name: ix_gmailmessages_sourcegroup; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_gmailmessages_sourcegroup ON public.gmailmessages USING btree (sourcegroup);


--
-- Name: ix_job_placed_students_company_name; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_job_placed_students_company_name ON public.job_placed_students USING btree (company_name);


--
-- Name: ix_job_placed_students_job_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_job_placed_students_job_id ON public.job_placed_students USING btree (job_id);


--
-- Name: ix_job_placed_students_offer_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_job_placed_students_offer_email_id ON public.job_placed_students USING btree (offer_email_id);


--
-- Name: ix_job_placed_students_placed_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_job_placed_students_placed_at ON public.job_placed_students USING btree (placed_at);


--
-- Name: ix_job_placed_students_roll_no; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_job_placed_students_roll_no ON public.job_placed_students USING btree (student_roll_no);


--
-- Name: ix_offer_students_offer_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_offer_students_offer_id ON public.offer_students USING btree (offer_id);


--
-- Name: ix_offer_students_roll_no; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_offer_students_roll_no ON public.offer_students USING btree (roll_no);


--
-- Name: ix_offers_company_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_offers_company_id ON public.offers USING btree (company_id);


--
-- Name: ix_offers_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_offers_created_at ON public.offers USING btree (created_at);


--
-- Name: ix_offers_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_offers_email_id ON public.offers USING btree (email_id);


--
-- Name: ix_opportunities_company_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_opportunities_company_id ON public.opportunities USING btree (company_id);


--
-- Name: ix_opportunities_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_opportunities_created_at ON public.opportunities USING btree (created_at);


--
-- Name: ix_opportunities_deadline; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_opportunities_deadline ON public.opportunities USING btree (deadline);


--
-- Name: ix_opportunities_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_opportunities_email_id ON public.opportunities USING btree (email_id);


--
-- Name: ix_opportunities_event_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_opportunities_event_type ON public.opportunities USING btree (event_type);


--
-- Name: ix_shortlist_events_company_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_shortlist_events_company_id ON public.shortlist_events USING btree (company_id);


--
-- Name: ix_shortlist_events_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_shortlist_events_created_at ON public.shortlist_events USING btree (created_at);


--
-- Name: ix_shortlist_events_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_shortlist_events_email_id ON public.shortlist_events USING btree (email_id);


--
-- Name: ix_shortlist_students_roll_no; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_shortlist_students_roll_no ON public.shortlist_students USING btree (roll_no);


--
-- Name: ix_shortlist_students_shortlist_event_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_shortlist_students_shortlist_event_id ON public.shortlist_students USING btree (shortlist_event_id);


--
-- Name: ix_student_branch_campus_batch; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_branch_campus_batch ON public.student_branch_campus USING btree (batch_year);


--
-- Name: ix_student_branch_campus_branch; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_branch_campus_branch ON public.student_branch_campus USING btree (branch);


--
-- Name: ix_student_branch_campus_campus; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_branch_campus_campus ON public.student_branch_campus USING btree (campus);


--
-- Name: ix_student_placement_events_company_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_placement_events_company_id ON public.student_placement_events USING btree (company_id);


--
-- Name: ix_student_placement_events_created_at; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_placement_events_created_at ON public.student_placement_events USING btree (created_at);


--
-- Name: ix_student_placement_events_email_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_placement_events_email_id ON public.student_placement_events USING btree (email_id);


--
-- Name: ix_student_placement_events_event_type; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_placement_events_event_type ON public.student_placement_events USING btree (event_type);


--
-- Name: ix_student_placement_events_normalized_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_placement_events_normalized_status ON public.student_placement_events USING btree (normalized_status);


--
-- Name: ix_student_placement_events_roll_no; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_student_placement_events_roll_no ON public.student_placement_events USING btree (roll_no);


--
-- Name: email_attachments fk_email_attachments_email_id_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.email_attachments
    ADD CONSTRAINT fk_email_attachments_email_id_emails FOREIGN KEY (email_id) REFERENCES app_test.emails(id) ON DELETE CASCADE;


--
-- Name: emails fk_emails_dedup_of_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.emails
    ADD CONSTRAINT fk_emails_dedup_of_emails FOREIGN KEY (dedup_of) REFERENCES app_test.emails(id) ON DELETE SET NULL;


--
-- Name: emails fk_emails_revision_of_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.emails
    ADD CONSTRAINT fk_emails_revision_of_emails FOREIGN KEY (revision_of) REFERENCES app_test.emails(id) ON DELETE SET NULL;


--
-- Name: funnel_counts fk_funnel_counts_company_id_companies; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.funnel_counts
    ADD CONSTRAINT fk_funnel_counts_company_id_companies FOREIGN KEY (company_id) REFERENCES app_test.companies(id) ON DELETE SET NULL;


--
-- Name: funnel_counts fk_funnel_counts_email_id_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.funnel_counts
    ADD CONSTRAINT fk_funnel_counts_email_id_emails FOREIGN KEY (email_id) REFERENCES app_test.emails(id) ON DELETE CASCADE;


--
-- Name: offer_students fk_offer_students_offer_id_offers; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.offer_students
    ADD CONSTRAINT fk_offer_students_offer_id_offers FOREIGN KEY (offer_id) REFERENCES app_test.offers(id) ON DELETE CASCADE;


--
-- Name: offers fk_offers_company_id_companies; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.offers
    ADD CONSTRAINT fk_offers_company_id_companies FOREIGN KEY (company_id) REFERENCES app_test.companies(id) ON DELETE SET NULL;


--
-- Name: offers fk_offers_email_id_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.offers
    ADD CONSTRAINT fk_offers_email_id_emails FOREIGN KEY (email_id) REFERENCES app_test.emails(id) ON DELETE CASCADE;


--
-- Name: opportunities fk_opportunities_company_id_companies; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.opportunities
    ADD CONSTRAINT fk_opportunities_company_id_companies FOREIGN KEY (company_id) REFERENCES app_test.companies(id) ON DELETE SET NULL;


--
-- Name: opportunities fk_opportunities_email_id_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.opportunities
    ADD CONSTRAINT fk_opportunities_email_id_emails FOREIGN KEY (email_id) REFERENCES app_test.emails(id) ON DELETE CASCADE;


--
-- Name: opportunities fk_opportunities_is_revision_of_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.opportunities
    ADD CONSTRAINT fk_opportunities_is_revision_of_emails FOREIGN KEY (is_revision_of) REFERENCES app_test.emails(id) ON DELETE SET NULL;


--
-- Name: shortlist_events fk_shortlist_events_company_id_companies; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.shortlist_events
    ADD CONSTRAINT fk_shortlist_events_company_id_companies FOREIGN KEY (company_id) REFERENCES app_test.companies(id) ON DELETE SET NULL;


--
-- Name: shortlist_events fk_shortlist_events_email_id_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.shortlist_events
    ADD CONSTRAINT fk_shortlist_events_email_id_emails FOREIGN KEY (email_id) REFERENCES app_test.emails(id) ON DELETE CASCADE;


--
-- Name: shortlist_students fk_shortlist_students_shortlist_event_id_shortlist_events; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.shortlist_students
    ADD CONSTRAINT fk_shortlist_students_shortlist_event_id_shortlist_events FOREIGN KEY (shortlist_event_id) REFERENCES app_test.shortlist_events(id) ON DELETE CASCADE;


--
-- Name: student_placement_events fk_student_placement_events_company_id_companies; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.student_placement_events
    ADD CONSTRAINT fk_student_placement_events_company_id_companies FOREIGN KEY (company_id) REFERENCES app_test.companies(id) ON DELETE SET NULL;


--
-- Name: student_placement_events fk_student_placement_events_email_id_emails; Type: FK CONSTRAINT; Schema: app_test; Owner: -
--

ALTER TABLE ONLY app_test.student_placement_events
    ADD CONSTRAINT fk_student_placement_events_email_id_emails FOREIGN KEY (email_id) REFERENCES app_test.emails(id) ON DELETE CASCADE;


--
-- Name: email_attachments fk_email_attachments_email_id_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.email_attachments
    ADD CONSTRAINT fk_email_attachments_email_id_emails FOREIGN KEY (email_id) REFERENCES public.emails(id) ON DELETE CASCADE;


--
-- Name: emails fk_emails_dedup_of_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT fk_emails_dedup_of_emails FOREIGN KEY (dedup_of) REFERENCES public.emails(id) ON DELETE SET NULL;


--
-- Name: emails fk_emails_revision_of_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.emails
    ADD CONSTRAINT fk_emails_revision_of_emails FOREIGN KEY (revision_of) REFERENCES public.emails(id) ON DELETE SET NULL;


--
-- Name: funnel_counts fk_funnel_counts_company_id_companies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.funnel_counts
    ADD CONSTRAINT fk_funnel_counts_company_id_companies FOREIGN KEY (company_id) REFERENCES public.companies(id) ON DELETE SET NULL;


--
-- Name: funnel_counts fk_funnel_counts_email_id_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.funnel_counts
    ADD CONSTRAINT fk_funnel_counts_email_id_emails FOREIGN KEY (email_id) REFERENCES public.emails(id) ON DELETE CASCADE;


--
-- Name: job_placed_students fk_job_placed_students_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.job_placed_students
    ADD CONSTRAINT fk_job_placed_students_emails FOREIGN KEY (offer_email_id) REFERENCES public.emails(id) ON DELETE CASCADE;


--
-- Name: job_placed_students fk_job_placed_students_jobs; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.job_placed_students
    ADD CONSTRAINT fk_job_placed_students_jobs FOREIGN KEY (job_id) REFERENCES public.jobs(id) ON DELETE CASCADE;


--
-- Name: offer_students fk_offer_students_offer_id_offers; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.offer_students
    ADD CONSTRAINT fk_offer_students_offer_id_offers FOREIGN KEY (offer_id) REFERENCES public.offers(id) ON DELETE CASCADE;


--
-- Name: offers fk_offers_company_id_companies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.offers
    ADD CONSTRAINT fk_offers_company_id_companies FOREIGN KEY (company_id) REFERENCES public.companies(id) ON DELETE SET NULL;


--
-- Name: offers fk_offers_email_id_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.offers
    ADD CONSTRAINT fk_offers_email_id_emails FOREIGN KEY (email_id) REFERENCES public.emails(id) ON DELETE CASCADE;


--
-- Name: opportunities fk_opportunities_company_id_companies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunities
    ADD CONSTRAINT fk_opportunities_company_id_companies FOREIGN KEY (company_id) REFERENCES public.companies(id) ON DELETE SET NULL;


--
-- Name: opportunities fk_opportunities_email_id_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunities
    ADD CONSTRAINT fk_opportunities_email_id_emails FOREIGN KEY (email_id) REFERENCES public.emails(id) ON DELETE CASCADE;


--
-- Name: opportunities fk_opportunities_is_revision_of_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.opportunities
    ADD CONSTRAINT fk_opportunities_is_revision_of_emails FOREIGN KEY (is_revision_of) REFERENCES public.emails(id) ON DELETE SET NULL;


--
-- Name: shortlist_events fk_shortlist_events_company_id_companies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.shortlist_events
    ADD CONSTRAINT fk_shortlist_events_company_id_companies FOREIGN KEY (company_id) REFERENCES public.companies(id) ON DELETE SET NULL;


--
-- Name: shortlist_events fk_shortlist_events_email_id_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.shortlist_events
    ADD CONSTRAINT fk_shortlist_events_email_id_emails FOREIGN KEY (email_id) REFERENCES public.emails(id) ON DELETE CASCADE;


--
-- Name: shortlist_students fk_shortlist_students_shortlist_event_id_shortlist_events; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.shortlist_students
    ADD CONSTRAINT fk_shortlist_students_shortlist_event_id_shortlist_events FOREIGN KEY (shortlist_event_id) REFERENCES public.shortlist_events(id) ON DELETE CASCADE;


--
-- Name: student_placement_events fk_student_placement_events_company_id_companies; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_placement_events
    ADD CONSTRAINT fk_student_placement_events_company_id_companies FOREIGN KEY (company_id) REFERENCES public.companies(id) ON DELETE SET NULL;


--
-- Name: student_placement_events fk_student_placement_events_email_id_emails; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_placement_events
    ADD CONSTRAINT fk_student_placement_events_email_id_emails FOREIGN KEY (email_id) REFERENCES public.emails(id) ON DELETE CASCADE;


--
-- PostgreSQL database dump complete
--

\unrestrict QxbPrsfPMO6pUTO37ncCfWnhPLkt4Qr09Vydo3w24BE4lM389f5TstXU0TqweeU

