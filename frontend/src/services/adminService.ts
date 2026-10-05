import { API_BASE_URL, ApiError, getAuthJson, isAbortError, postJson } from './apiClient';
import type {
  AdminActivityPage,
  AdminActivityQuery,
  AdminLoginResponse,
  AdminLogoutResponse,
  AdminOverview,
  AdminOverviewResponse,
  AdminActivityResponse,
  AdminWorkerCommandResult,
  AdminWorkerId,
  AdminWorkerLogLine,
  AdminWorkerResponse,
  AdminWorkerRunPage,
  AdminWorkerRunsResponse,
  AdminWorkersOverview,
  AdminWorkersResponse,
} from '../types/admin.types';

/**
 * Admin API service — the ONLY place that knows admin endpoint paths.
 *
 * POST   /api/admin/login | /api/admin/logout
 * GET    /api/admin/overview | /api/admin/activity
 * GET    /api/admin/workers (+ /{id}/status|runs|logs|logs/stream)
 * POST   /api/admin/workers/{id}/start|stop|run-now|automatic
 *
 * The session token lives in sessionStorage (per-tab) and is attached as an
 * `Authorization: Bearer` header. It is never logged or rendered — including
 * on the log stream, which reads it from here instead of the URL.
 */
const TOKEN_STORAGE_KEY = 'jiit-admin-token';
const USERNAME_STORAGE_KEY = 'jiit-admin-username';

export function getAdminToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

function setAdminToken(token: string): void {
  try {
    window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    /* storage unavailable (private mode) — session simply won't persist */
  }
}

export function clearAdminToken(): void {
  try {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    window.sessionStorage.removeItem(USERNAME_STORAGE_KEY);
  } catch {
    /* ignore */
  }
}

/** Username reported by the login response (session strip). Never a guess. */
export function getAdminUsername(): string | null {
  try {
    return window.sessionStorage.getItem(USERNAME_STORAGE_KEY);
  } catch {
    return null;
  }
}

function setAdminUsername(username: string | undefined): void {
  try {
    if (username) window.sessionStorage.setItem(USERNAME_STORAGE_KEY, username);
  } catch {
    /* storage unavailable — the strip simply omits the account */
  }
}

/** Exchanges credentials for a session token and stores it. Throws ApiError. */
export async function adminLogin(username: string, password: string, signal?: AbortSignal): Promise<string> {
  const response = await postJson<AdminLoginResponse>('/api/admin/login', { username, password }, { signal });

  if (!response.success || !response.token) {
    throw new ApiError(response.message || 'Sign-in failed. Please try again.');
  }

  setAdminToken(response.token);
  setAdminUsername(response.username);
  return response.token;
}

/** Revokes the session server-side, then clears it locally (best effort). */
export async function adminLogout(signal?: AbortSignal): Promise<void> {
  const token = getAdminToken();
  try {
    if (token) {
      await postJson<AdminLogoutResponse>('/api/admin/logout', undefined, { token, signal });
    }
  } finally {
    clearAdminToken();
  }
}

// ------------------------------------------------------------------ reads --

/** Inventory + session facts of the whole console (payload is wrapped in `data`). */
export async function getOverview(signal?: AbortSignal): Promise<AdminOverview> {
  const response = await getAuthJson<AdminOverviewResponse>('/api/admin/overview', {
    token: getAdminToken(),
    signal,
  });

  if (!response.success || !response.data) {
    throw new ApiError(response.message || 'Could not read the console overview.');
  }

  return response.data;
}

/** Paged run history (newest first, pageSize max 100). */
export async function getActivity(query: AdminActivityQuery = {}, signal?: AbortSignal): Promise<AdminActivityPage> {
  const params = new URLSearchParams();
  if (typeof query.page === 'number') params.set('page', String(query.page));
  if (typeof query.pageSize === 'number') params.set('pageSize', String(query.pageSize));
  if (query.script) params.set('script', query.script);
  const search = params.toString();

  const response = await getAuthJson<AdminActivityResponse>(`/api/admin/activity${search ? `?${search}` : ''}`, {
    token: getAdminToken(),
    signal,
  });

  if (!response.success || !response.data) {
    throw new ApiError(response.message || 'Could not read the activity log.');
  }

  return response.data;
}

// ---------------------------------------------------------------- workers --

/**
 * Worker control verbs. The set is closed on purpose: the console can only
 * ever ask the server for one of these four, never for an arbitrary action.
 */
type WorkerVerb = 'start' | 'stop' | 'run-now' | 'automatic';

/** Start/stop are quick; Run Now waits for a real pass (Superset ~90s+). */
const WORKER_COMMAND_TIMEOUT_MS = 600_000;

async function workerCommand(
  worker: AdminWorkerId,
  verb: WorkerVerb,
  body?: unknown,
  signal?: AbortSignal,
): Promise<AdminWorkerCommandResult> {
  const response = await postJson<AdminWorkerResponse>(`/api/admin/workers/${worker}/${verb}`, body, {
    token: getAdminToken(),
    signal,
    timeoutMs: WORKER_COMMAND_TIMEOUT_MS,
  });

  // HTTP 200 with success:false is a refusal ("already running"), not a fault.
  return {
    accepted: response.success === true,
    message: response.message ?? '',
    status: response.data ?? null,
  };
}

/** GET /api/admin/workers — the health banner and the three cards. */
export async function getWorkers(signal?: AbortSignal): Promise<AdminWorkersOverview> {
  const response = await getAuthJson<AdminWorkersResponse>('/api/admin/workers', {
    token: getAdminToken(),
    signal,
  });

  if (!response.success || !response.data) {
    throw new ApiError(response.message || 'Could not read the worker roster.');
  }

  return response.data;
}

/** POST …/start — idempotent server-side; a repeat answers "already running". */
export function startWorker(worker: AdminWorkerId, signal?: AbortSignal): Promise<AdminWorkerCommandResult> {
  return workerCommand(worker, 'start', undefined, signal);
}

/** POST …/stop — graceful: the worker finishes what it is doing first. */
export function stopWorker(worker: AdminWorkerId, signal?: AbortSignal): Promise<AdminWorkerCommandResult> {
  return workerCommand(worker, 'stop', undefined, signal);
}

/** POST …/run-now — reconcile first; never starts a worker that was stopped. */
export function runWorkerNow(worker: AdminWorkerId, signal?: AbortSignal): Promise<AdminWorkerCommandResult> {
  return workerCommand(worker, 'run-now', undefined, signal);
}

/** POST …/automatic — the ON/OFF intent, reported separately from health. */
export function setWorkerAutomatic(
  worker: AdminWorkerId,
  automatic: boolean,
  signal?: AbortSignal,
): Promise<AdminWorkerCommandResult> {
  return workerCommand(worker, 'automatic', { automatic }, signal);
}

/** GET …/runs — execution history, served by the existing admin_script_runs. */
export async function getWorkerRuns(
  worker: AdminWorkerId,
  page = 1,
  pageSize = 10,
  signal?: AbortSignal,
): Promise<AdminWorkerRunPage> {
  const response = await getAuthJson<AdminWorkerRunsResponse>(
    `/api/admin/workers/${worker}/runs?page=${page}&pageSize=${pageSize}`,
    { token: getAdminToken(), signal },
  );

  if (!response.success || !response.data) {
    throw new ApiError(response.message || 'Could not read the execution history.');
  }

  return response.data;
}

// ------------------------------------------------------------- log stream --

/** Connection of the SSE console — about the *stream*, never about the worker. */
export type WorkerStreamPhase = 'connecting' | 'live' | 'reconnecting' | 'offline';

export interface WorkerStreamCallbacks {
  onPhase: (phase: WorkerStreamPhase, detail?: string) => void;
  onLine: (line: AdminWorkerLogLine) => void;
}

const STREAM_RETRY_MIN_MS = 1_000;
const STREAM_RETRY_MAX_MS = 15_000;

function wait(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = window.setTimeout(resolve, ms);
    signal.addEventListener('abort', () => {
      window.clearTimeout(timer);
      resolve();
    }, { once: true });
  });
}

/** One SSE frame → its event id and payload. Comments (": keep-alive") are ignored. */
function readFrame(frame: string): { id: number | null; data: string } {
  let id: number | null = null;
  let data = '';

  for (const raw of frame.split('\n')) {
    const line = raw.endsWith('\r') ? raw.slice(0, -1) : raw;
    if (!line || line.startsWith(':')) continue;
    if (line.startsWith('id:')) {
      const parsed = Number(line.slice(3).trim());
      if (Number.isFinite(parsed)) id = parsed;
    } else if (line.startsWith('data:')) {
      data += line.slice(5).trimStart();
    }
  }

  return { id, data };
}

/**
 * GET /api/admin/workers/{worker}/logs/stream — Server-Sent Events over fetch.
 *
 * fetch rather than EventSource because EventSource cannot send the bearer
 * token, and the token must not be put in the URL. Reconnection is explicit:
 * the cursor only ever moves forward, so a reconnect resumes from the last
 * id seen and the server replays from there — no duplicate, no gap.
 *
 * Runs until `signal` aborts; the caller aborts on unmount/worker change.
 */
export function streamWorkerLogs(
  worker: AdminWorkerId,
  startAfterId: number,
  callbacks: WorkerStreamCallbacks,
  signal: AbortSignal,
): void {
  let cursor = startAfterId;
  let attempts = 0;
  let everConnected = false;
  let notice: string | undefined;

  const run = async (): Promise<void> => {
    while (!signal.aborted) {
      callbacks.onPhase(everConnected ? 'reconnecting' : 'connecting', notice);
      notice = undefined;

      const token = getAdminToken();
      if (!token) {
        callbacks.onPhase('offline', 'Signed out');
        return;
      }

      try {
        const res = await fetch(
          `${API_BASE_URL}/api/admin/workers/${worker}/logs/stream?lastEventId=${cursor}`,
          {
            headers: { Accept: 'text/event-stream', Authorization: `Bearer ${token}` },
            signal,
          },
        );

        if (res.status === 401 || res.status === 403) {
          // Retrying cannot fix an expired session — report it and stop.
          callbacks.onPhase('offline', 'Session expired');
          return;
        }
        if (!res.ok || !res.body) {
          throw new ApiError(`Log stream failed (${res.status} ${res.statusText}).`, { httpStatus: res.status });
        }

        everConnected = true;
        attempts = 0;
        callbacks.onPhase('live');

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        for (;;) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          let boundary = buffer.indexOf('\n\n');
          while (boundary !== -1) {
            const frame = buffer.slice(0, boundary);
            buffer = buffer.slice(boundary + 2);

            const { id, data } = readFrame(frame);
            if (id !== null) cursor = id;
            if (data) {
              try {
                const line = JSON.parse(data) as AdminWorkerLogLine;
                if (typeof line.id === 'number') cursor = line.id;
                callbacks.onLine(line);
              } catch {
                /* a malformed frame must never tear down the stream */
              }
            }

            boundary = buffer.indexOf('\n\n');
          }
        }

        if (signal.aborted) return;
        notice = 'Connection closed by the server';
      } catch (error) {
        if (isAbortError(error) || signal.aborted) return;
        notice = error instanceof Error ? error.message : 'Connection lost';
      }

      attempts += 1;
      await wait(Math.min(STREAM_RETRY_MAX_MS, STREAM_RETRY_MIN_MS * 2 ** Math.min(attempts, 4)), signal);
    }
  };

  void run();
}
