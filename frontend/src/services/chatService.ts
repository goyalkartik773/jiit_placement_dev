import { getJson, postJson } from './apiClient';
import type { ApiEnvelope } from '../types/job.types';
import type { ChatAnswer, ChatCapabilities, ChatRequest } from '../types/chat.types';

const CHAT_BASE_URL = (import.meta.env.VITE_CHATBOT_API_BASE_URL ?? '').replace(/\/+$/, '');
const chatPath = (path: string) => (CHAT_BASE_URL ? `${CHAT_BASE_URL}${path}` : path);

// Answer generation can need more than one LLM round trip (SQL draft, then a
// corrective retry, then answer phrasing) and each call allows up to 45s, so
// 30s was aborting real questions that the backend was still working on.
// Configurable per environment; validated because a non-numeric value would
// make setTimeout fire immediately and abort every request.
const RAW_CHAT_TIMEOUT = Number(import.meta.env.VITE_CHATBOT_TIMEOUT_MS);
const CHAT_TIMEOUT_MS =
  Number.isFinite(RAW_CHAT_TIMEOUT) && RAW_CHAT_TIMEOUT >= 1_000 ? RAW_CHAT_TIMEOUT : 90_000;

export async function askChat(
  request: ChatRequest,
  signal?: AbortSignal,
  conversationId?: string,
): Promise<ChatAnswer> {
  const headers: Record<string, string> = {};
  if (conversationId) {
    headers['X-Conversation-ID'] = conversationId;
  }
  const envelope = await postJson<ApiEnvelope<ChatAnswer>>(chatPath('/api/chat'), request, {
    signal,
    timeoutMs: CHAT_TIMEOUT_MS,
    headers,
  });

  const data = envelope.Data;
  if (!data || typeof data !== 'object' || typeof data.Text !== 'string') {
    throw new Error('The chatbot returned an unexpected response shape.');
  }

  return {
    ...data,
    Sources: Array.isArray(data.Sources) ? data.Sources : [],
    Notes: Array.isArray(data.Notes) ? data.Notes : [],
    Clarifications: Array.isArray(data.Clarifications) ? data.Clarifications : [],
    SuggestedPrompts: Array.isArray(data.SuggestedPrompts) ? data.SuggestedPrompts : [],
  };
}

export async function fetchChatCapabilities(signal?: AbortSignal): Promise<ChatCapabilities> {
  const envelope = await getJson<ApiEnvelope<ChatCapabilities>>(chatPath('/api/chat/capabilities'), { signal });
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
