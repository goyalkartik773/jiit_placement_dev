import { ApiError, getAuthJson } from './apiClient';
import { getAdminToken } from './adminService';
import type {
  ChatLogHistoryResponse,
  ChatLogIpGroupsResponse,
  ChatLogsSummaryResponse,
} from '../types/chatLogs.types';

async function readAuth<T extends { success: boolean }>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await getAuthJson<T>(path, { token: getAdminToken(), signal });
  if (!response.success) {
    throw new ApiError('Failed to load chatbot logs.');
  }
  return response;
}

export function getChatLogsSummary(days: number, signal?: AbortSignal): Promise<ChatLogsSummaryResponse> {
  return readAuth<ChatLogsSummaryResponse>(`/api/admin/chat-logs/summary?days=${days}`, signal);
}

export function getChatLogIpGroups(
  params: { days: number; search?: string; limit?: number; offset?: number },
  signal?: AbortSignal,
): Promise<ChatLogIpGroupsResponse> {
  const qs = new URLSearchParams({ days: String(params.days) });
  if (params.search) qs.set('search', params.search);
  if (params.limit) qs.set('limit', String(params.limit));
  if (params.offset) qs.set('offset', String(params.offset));
  return readAuth<ChatLogIpGroupsResponse>(`/api/admin/chat-logs/ips?${qs.toString()}`, signal);
}

export function getChatLogHistory(
  params: {
    days: number;
    ip?: string;
    conversationId?: string;
    outcome?: string;
    search?: string;
    limit?: number;
    offset?: number;
  },
  signal?: AbortSignal,
): Promise<ChatLogHistoryResponse> {
  const qs = new URLSearchParams({ days: String(params.days) });
  if (params.ip) qs.set('ip', params.ip);
  if (params.conversationId) qs.set('conversationId', params.conversationId);
  if (params.outcome) qs.set('outcome', params.outcome);
  if (params.search) qs.set('search', params.search);
  if (params.limit) qs.set('limit', String(params.limit));
  if (params.offset) qs.set('offset', String(params.offset));
  return readAuth<ChatLogHistoryResponse>(`/api/admin/chat-logs/history?${qs.toString()}`, signal);
}
