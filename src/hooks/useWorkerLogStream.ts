import { useCallback, useEffect, useRef, useState } from 'react';
import { streamWorkerLogs } from '../services/adminService';
import type { WorkerStreamPhase } from '../services/adminService';
import type { AdminWorkerId, AdminWorkerLogLine } from '../types/admin.types';

/**
 * Hard cap on rows held for the console. The DOM is bounded by construction:
 * the buffer trims from the front, so a worker that logs for a week still
 * renders the same number of nodes.
 */
const MAX_LINES = 500;

export interface WorkerLogStream {
  /** Visible rows (a snapshot of the buffer; frozen while paused). */
  lines: AdminWorkerLogLine[];
  phase: WorkerStreamPhase;
  /** Server/transport reason for the current phase — omitted when healthy. */
  detail?: string;
  paused: boolean;
  /** Rows buffered while paused, so Resume catches up instead of dropping. */
  pending: number;
  /** Clears the *view* only. The durable log and the stream are untouched. */
  clearView: () => void;
  togglePause: () => void;
}

/**
 * Live console feed for one worker.
 *
 * The browser only ever observes: this hook opens the SSE stream for the
 * selected worker and stores what arrives. Nothing here can start, stop or
 * keep a worker alive — closing the tab aborts the fetch and nothing else.
 *
 * Pause freezes what is *rendered* while the stream keeps running, so
 * resuming shows the lines that arrived meanwhile rather than a hole.
 */
export function useWorkerLogStream(worker: AdminWorkerId | null, enabled: boolean): WorkerLogStream {
  const [lines, setLines] = useState<AdminWorkerLogLine[]>([]);
  const [phase, setPhase] = useState<WorkerStreamPhase>('connecting');
  const [detail, setDetail] = useState<string | undefined>(undefined);
  const [paused, setPaused] = useState(false);
  const [pending, setPending] = useState(0);

  const bufferRef = useRef<AdminWorkerLogLine[]>([]);
  const frozenRef = useRef(0);
  const pausedRef = useRef(false);

  const push = useCallback((line: AdminWorkerLogLine) => {
    const buffer = bufferRef.current;
    buffer.push(line);
    if (buffer.length > MAX_LINES) buffer.splice(0, buffer.length - MAX_LINES);

    if (pausedRef.current) {
      setPending(Math.max(0, buffer.length - frozenRef.current));
    } else {
      setLines(buffer.slice());
    }
  }, []);

  const togglePause = useCallback(() => {
    if (pausedRef.current) {
      pausedRef.current = false;
      setPaused(false);
      setPending(0);
      setLines(bufferRef.current.slice());
      return;
    }
    frozenRef.current = bufferRef.current.length;
    pausedRef.current = true;
    setPaused(true);
  }, []);

  const clearView = useCallback(() => {
    bufferRef.current = [];
    frozenRef.current = 0;
    setLines([]);
    setPending(0);
  }, []);

  // Re-arm on worker change or sign-in/sign-out: a fresh view, a fresh stream.
  useEffect(() => {
    bufferRef.current = [];
    frozenRef.current = 0;
    pausedRef.current = false;
    setLines([]);
    setPaused(false);
    setPending(0);

    if (!worker || !enabled) {
      setPhase('offline');
      setDetail(enabled ? 'No worker selected' : 'Not connected');
      return;
    }

    const controller = new AbortController();
    setPhase('connecting');
    setDetail(undefined);

    streamWorkerLogs(
      worker,
      0,
      {
        onPhase: (next, why) => {
          setPhase(next);
          setDetail(why);
        },
        onLine: push,
      },
      controller.signal,
    );

    return () => controller.abort();
  }, [worker, enabled, push]);

  return { lines, phase, detail, paused, pending, clearView, togglePause };
}
