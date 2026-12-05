/**
 * Frontend chatbot contract aligned to the Python FastAPI backend.
 * Backend uses PascalCase in the {status, Message, Data} envelope.
 */

export interface ChatHistoryTurn {
  role: 'user' | 'assistant';
  text: string;
}

export interface ChatRequest {
  Message: string;
  Profile?: ChatStudentProfile;
  IncludeEvidence?: boolean;
  History?: ChatHistoryTurn[];
  /** Active UI season; the backend maps '202627'/'202526' to 2026-27/2025-26. */
  Session?: '202627' | '202526' | '2026-27' | '2025-26';
}

export interface ChatStudentProfile {
  Cgpa?: number;
  UgPercent?: number;
  ClassXPercent?: number;
  ClassXiiPercent?: number;
  Course?: string;
  Gender?: string;
}

export type ChatAnswerKind = 'Verified' | 'Partial' | 'Unavailable' | 'Ambiguous' | 'Unsupported';

export interface ChatSource {
  Type: string;
  Label: string;
  Url?: string;
  AsOf?: string;
}

export interface ChatFreshness {
  FetchedAt: string;
  JobsPostedThrough?: string;
  JobsUpdatedThrough?: string;
  PlacementDataRange?: string;
  StatsGeneratedAt?: string;
}

export interface ChatEvaluationSummary {
  Metric: string;
  EligibleJobs: number;
  EligibleCompanies: number;
  IneligibleJobs: number;
  IneligibleCompanies: number;
  UnresolvedJobs: number;
  UnresolvedCompanies: number;
  JobsConsidered: number;
  CompaniesConsidered: number;
  Partial: boolean;
}

export interface ChatJobEvidence {
  Id: string;
  Company: string;
  JobProfile?: string;
  Verdict: string;
  Reasons: string[];
}

export interface ChatEvidence {
  ParsedQuestion?: string;
  Filters: string[];
  Jobs: ChatJobEvidence[];
  Companies: string[];
  SelectionCounts?: string;
  StatsSnapshot?: string;
}

export interface ChatTable {
  Columns: string[];
  Rows: Record<string, unknown>[];
  RowCount: number;
  Truncated: boolean;
}

export interface ChatSqlMetadata {
  generated?: boolean;
  validated?: boolean;
  executed?: boolean;
  tables_used?: string[];
  columns_used?: string[];
  execution_time_ms?: number | null;
  validation_errors?: string[];
  execution_blocked?: string[];
}

export interface ChatAnswer {
  Kind: ChatAnswerKind;
  Intent: string;
  Text: string;
  Sources: ChatSource[];
  Notes: string[];
  Freshness?: ChatFreshness;
  Evaluation?: ChatEvaluationSummary;
  Clarifications: string[];
  SuggestedPrompts: string[];
  Evidence?: ChatEvidence;
  Session?: string | null;
  Schema?: string | null;
  AnswerSource?: 'sql' | 'rag' | 'hybrid' | 'none' | null;
  SqlMetadata?: ChatSqlMetadata | null;
  Table?: ChatTable | null;
  RequestId?: string | null;
}

export interface ChatCapabilities {
  Categories: ChatCapabilityCategory[];
  DataSources: string[];
  Limitations: string[];
  Policy: string[];
  LlmProvider: string;
  GeneratedAt: string;
  RagAvailable?: boolean;
  TextToSqlAvailable?: boolean;
  SqlExecutionEnabled?: boolean;
  DatabaseConnected?: boolean;
  ProviderAvailable?: boolean;
}

export interface ChatCapabilityCategory {
  Intent: string;
  Description: string;
  Examples: string[];
}

export interface ChatUiMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  answer?: ChatAnswer;
  error?: string;
  pending?: boolean;
}
