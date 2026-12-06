export interface ChatLogOutcomeCount {
  outcome: string;
  count: number;
}

export interface ChatLogSourceCount {
  answerSource: string;
  count: number;
}

export interface ChatLogIntentCount {
  intent: string;
  count: number;
}

export interface ChatLogDailyTrend {
  date: string;
  total: number;
  successful: number;
}

export interface ChatLogResponseTypeCount {
  type: string;
  count: number;
}

export interface ChatLogsSummaryResponse {
  success: boolean;
  days: number;
  totalRequests: number;
  uniqueIps: number;
  uniqueConversations: number;
  avgLatencyMs: number | null;
  sqlExecutedCount: number;
  outcomes: ChatLogOutcomeCount[];
  answerSources: ChatLogSourceCount[];
  topIntents: ChatLogIntentCount[];
  dailyTrends: ChatLogDailyTrend[];
  responseTypes: ChatLogResponseTypeCount[];
}

export interface ChatLogIpGroup {
  clientIp: string;
  totalRequests: number;
  conversationCount: number;
  answeredCount: number;
  degradedCount: number;
  errorCount: number;
  lastSeenAt: string;
}

export interface ChatLogIpGroupsResponse {
  success: boolean;
  items: ChatLogIpGroup[];
}

export interface ChatLogHistoryItem {
  id: number;
  requestId: string;
  conversationId: string;
  clientIp: string;
  httpStatus: number;
  outcome: string;
  kind: string | null;
  intent: string | null;
  answerSource: string | null;
  session: string | null;
  schema: string | null;
  sqlExecuted: boolean | null;
  sqlExecutionTimeMs: number | null;
  sqlTables: string[] | null;
  modelProvider: string | null;
  modelName: string | null;
  latencyMs: number | null;
  errorCode: string | null;
  errorDetail: string | null;
  createdAt: string;
  userMessage: string | null;
  assistantMessage: string | null;
}

export interface ChatLogHistoryResponse {
  success: boolean;
  total: number;
  items: ChatLogHistoryItem[];
}
