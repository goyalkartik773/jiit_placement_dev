import { getJson, postJson } from './apiClient';
import type { ApiEnvelope } from '../types/job.types';
import type { ChatAnswer, ChatCapabilities, ChatRequest } from '../types/chat.types';

/**
 * Chat service — the ONLY place that knows the chatbot endpoint paths.
 *
 *   POST /api/chat             -> one grounded answer per message
 *   GET  /api/chat/capabilities -> the machine-readable scope contract
 *
 * Both are anonymous public endpoints. The message is sent as data (the
 * server never builds SQL/prompts from it), and the answer always carries
 * its kind (Verified / Partial / Unavailable / Ambiguous / Unsupported),
 * sources and freshness so the UI can show provenance, not just prose.
 */

/** Chat answers can take a while (several DB reads); allow a generous timeout. */
const CHAT_TIMEOUT_MS = 30_000;

/**
 * Asks one question. Throws ApiError on network/timeout/HTTP/envelope
 * failures (including the per-IP rate limit and a disabled chatbot).
 */
export async function askChat(request: ChatRequest, signal?: AbortSignal): Promise<ChatAnswer> {
  const envelope = await postJson<ApiEnvelope<ChatAnswer>>('/api/chat', request, {
    signal,
    timeoutMs: CHAT_TIMEOUT_MS,
  });

  const data = envelope.Data;
  if (!data || typeof data !== 'object' || typeof data.Text !== 'string') {
    throw new Error('The chatbot returned an unexpected response shape.');
  }

  // Every list is normalized so the UI never has to guard against null.
  return {
    ...data,
    Sources: Array.isArray(data.Sources) ? data.Sources : [],
    Notes: Array.isArray(data.Notes) ? data.Notes : [],
    Clarifications: Array.isArray(data.Clarifications) ? data.Clarifications : [],
    SuggestedPrompts: Array.isArray(data.SuggestedPrompts) ? data.SuggestedPrompts : [],
  };
}

/** Fetches the scope contract (categories, data sources, limitations, policy). */
export async function fetchChatCapabilities(signal?: AbortSignal): Promise<ChatCapabilities> {
  const envelope = await getJson<ApiEnvelope<ChatCapabilities>>('/api/chat/capabilities', { signal });
  const data = envelope.Data;
  if (!data || typeof data !== 'object') {
    throw new Error('The chatbot capabilities response was empty.');
  }

  return {
    ...data,
    Categories: Array.isArray(data.Categories) ? data.Categories : [],
    DataSources: Array.isArray(data.DataSources) ? data.DataSources : [],
    Limitations: Array.isArray(data.Limitations) ? data.Limitations : [],
    Policy: Array.isArray(data.Policy) ? data.Policy : [],
  };
}
