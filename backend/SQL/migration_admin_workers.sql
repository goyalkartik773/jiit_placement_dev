-- ================================================================
-- Migration: admin workers (control + observability backbone)
--
-- Turns the three long-running background processes into first-class,
-- controllable services behind ONE consistent API:
--
--   imap      -> placement mailbox watcher   (Python child process)
--   superset  -> job/notice/document sync    (in-process hosted loop)
--   matching  -> offer <-> student matching  (in-process hosted loop)
--
-- What this adds
--   * admin_workers      desired state (Automatic ON/OFF) kept SEPARATE from
--                        observed state (STARTING/RUNNING/FAILED/...), plus a
--                        heartbeat that is written only by the process that
--                        actually owns the worker. A stale file is never
--                        treated as proof of life.
--   * admin_worker_logs  append-only, monotonically increasing id so Server-
--                        Sent Events can resume with Last-Event-ID without
--                        replaying or duplicating lines.
--   * admin_script_runs  REUSED as-is for execution history (runs, counters,
--                        error summary) - only gains a nullable run_trigger
--                        (STARTUP | SCHEDULED | MANUAL | RECOVERY | DEPENDENCY).
--
-- Every number written here is counted from a real observation; nothing is
-- estimated or back-filled.
-- ================================================================

-- 1. Worker registry: desired state vs observed state + liveness proof -----
CREATE TABLE IF NOT EXISTS admin_workers (
    worker text NOT NULL,
    -- 'running' = Automatic ON (allowed to run on its schedule)
    -- 'stopped' = Automatic OFF
    desired_state text NOT NULL DEFAULT 'stopped',
    -- observed state, written only by the owning process
    state text NOT NULL DEFAULT 'STOPPED',
    state_since timestamptz NOT NULL DEFAULT NOW(),
    -- proof of liveness: refreshed on every real heartbeat / cycle
    heartbeat_at timestamptz,
    -- end of the last run or cycle that fully succeeded
    last_success_at timestamptz,
    last_error text,
    restart_count integer NOT NULL DEFAULT 0,
    -- GUID of the API process that last owned this worker
    host_id text NOT NULL DEFAULT '',
    -- per-worker counters (last check, processed, pending, ...) as observed
    metrics jsonb NOT NULL DEFAULT '{}'::jsonb,
    updated_at timestamptz NOT NULL DEFAULT NOW(),
    CONSTRAINT PK_admin_workers PRIMARY KEY (worker),
    CONSTRAINT CK_admin_workers_desired CHECK (desired_state IN ('running','stopped')),
    CONSTRAINT CK_admin_workers_state CHECK (
        state IN ('STOPPED','STARTING','RECONCILING','RUNNING','STOPPING','FAILED','DEGRADED'))
);

INSERT INTO admin_workers (worker) VALUES ('imap'), ('superset'), ('matching')
ON CONFLICT (worker) DO NOTHING;

-- 2. Append-only worker log stream ----------------------------------------
--    `id` is a global bigserial so an SSE client can resume with
--    Last-Event-ID and receive exactly the lines it has not seen.
CREATE TABLE IF NOT EXISTS admin_worker_logs (
    id bigserial NOT NULL,
    worker text NOT NULL,
    -- admin_script_runs.id of the run that produced the line (nullable:
    -- heartbeats / scheduler notices belong to no run)
    run_id text,
    ts timestamptz NOT NULL DEFAULT NOW(),
    severity text NOT NULL DEFAULT 'INFO',
    -- machine-readable event name (started, reconciling, cycle, error, ...)
    event text NOT NULL DEFAULT 'log',
    message text NOT NULL DEFAULT '',
    CONSTRAINT PK_admin_worker_logs PRIMARY KEY (id),
    CONSTRAINT CK_admin_worker_logs_severity CHECK (severity IN ('DEBUG','INFO','WARN','ERROR'))
);

CREATE INDEX IF NOT EXISTS IX_admin_worker_logs_worker ON admin_worker_logs (worker, id DESC);
CREATE INDEX IF NOT EXISTS IX_admin_worker_logs_run ON admin_worker_logs (run_id, id);
CREATE INDEX IF NOT EXISTS IX_admin_worker_logs_ts ON admin_worker_logs (ts DESC);

-- 3. Execution history: record what triggered the run ---------------------
ALTER TABLE admin_script_runs ADD COLUMN IF NOT EXISTS run_trigger text;

-- 3b. Open a run: now records WHY it happened ---------------------------
--     Supersedes the definition in migration_admin_scripts.sql (identical
--     body plus run_trigger); CREATE OR REPLACE keeps both files applicable.
CREATE OR REPLACE FUNCTION fn_api_script_run_begin_v1(
    _script text, _username text, _message text, _run_trigger text) RETURNS text AS $function$
DECLARE _newid text;
BEGIN
    INSERT INTO admin_script_runs (id, script, status, username, message, run_trigger, startedat)
    VALUES (gen_random_uuid()::text, _script, 'running',
            NULLIF(TRIM(COALESCE(_username, '')), ''), _message,
            NULLIF(TRIM(COALESCE(_run_trigger, '')), ''), NOW())
    RETURNING id INTO _newid;

    RETURN json_build_object('status', 'SUCCESS', 'id', _newid)::text;
END;
$function$ LANGUAGE plpgsql;

-- 3c. History feed now returns the trigger too (same signature as before).
CREATE OR REPLACE FUNCTION fn_api_select_script_runs_v1(
    _page integer, _pagesize integer, _script text) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;

-- 4. Automatic mode: set desired state (does NOT start anything itself) ----
CREATE OR REPLACE FUNCTION fn_api_worker_set_desired_v1(
    _worker text, _desired text) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;

-- 5. Observed state transition --------------------------------------------
--    _error   : NULL/'' clears it, otherwise records the real reason
--    _restart : true counts a recovery attempt (FAILED/DEGRADED -> retry)
--    _host_id : GUID of the API process making the transition, so a row
--               written by an incarnation that has since died is detectable
--               as stale rather than trusted as current.
CREATE OR REPLACE FUNCTION fn_api_worker_set_state_v1(
    _worker text, _state text, _error text, _restart boolean,
    _host_id text) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;

-- 6. Heartbeat: written ONLY by the process that owns the worker -----------
--    _metrics is a shallow-merged jsonb object (keys supplied here win).
CREATE OR REPLACE FUNCTION fn_api_worker_heartbeat_v1(
    _worker text, _metrics text) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;

-- 7. Mark a run/cycle as fully successful ---------------------------------
CREATE OR REPLACE FUNCTION fn_api_worker_success_v1(
    _worker text, _metrics text) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;

-- 8. Append one real log line; returns the id SSE clients resume from ------
--    _ts is the event's own timestamp when the caller knows it (a line read
--    off a worker's stdout can be queued briefly before it is written, and
--    the console must show when it actually happened, not when we stored it).
CREATE OR REPLACE FUNCTION fn_api_worker_log_v1(
    _worker text, _run_id text, _severity text, _event text, _message text,
    _ts timestamp with time zone) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;

-- 9. Read the log stream after a given id (SSE catch-up + history panel) ---
--    _after_id = 0 returns the most recent _limit lines.
CREATE OR REPLACE FUNCTION fn_api_worker_logs_since_v1(
    _worker text, _after_id bigint, _limit integer) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;

-- 10. Bound the log table: keep the newest _keep lines per worker ---------
CREATE OR REPLACE FUNCTION fn_api_worker_log_prune_v1(
    _worker text, _keep integer) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;

-- 11. Worker roster (all workers, or exactly one) -------------------------
--     log_cursor / current_activity are derived from what the worker really
--     wrote, so one call is enough to render a card.
CREATE OR REPLACE FUNCTION fn_api_workers_v1(_worker text) RETURNS text AS $function$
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
$function$ LANGUAGE plpgsql;
