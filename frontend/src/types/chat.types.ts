/**
 * ============================================================================
 * EXACT backend chatbot contract — DO NOT invent fields.
 * ============================================================================
 *
 * Source of truth:
 *   Backend -> JIITPlacement/Models/Chatbot/ChatbotModels.cs
 *   Surface -> POST /api/chat            (one grounded answer per message)
 *              GET  /api/chat/capabilities (the machine-readable scope contract)
 *
 * The serializer runs with PropertyNamingPolicy = null, so every property
 * arrives PascalCase inside the usual { status, Message, Data } envelope,
 * and null-valued properties are omitted from the wire entirely
 * (JsonIgnoreCondition.WhenWritingNull) — hence every nullable field below
 * must be optional in TypeScript.
 */

/** POST /api/chat -> request body. */
export interface ChatRequest {
  /** Natural-language question, capped server-side (default 500 chars). */
  Message: string;
  /** Optional profile; only fields the student actually stated are sent. */
  Profile?: ChatStudentProfile;
  /** Opt-in to the machine-readable evidence snapshot (parity testing). */
  IncludeEvidence?: boolean;
}

/** Optional student profile used by the deterministic eligibility rules. */
export interface ChatStudentProfile {
  Cgpa?: number;
  UgPercent?: number;
  ClassXPercent?: number;
  ClassXiiPercent?: number;
  /** Degree course/branch, e.g. "B.Tech CSE" or "CSE". */
  Course?: string;
  Gender?: string;
}

/** Answer classification — the honesty contract of the chatbot. */
export type ChatAnswerKind = 'Verified' | 'Partial' | 'Unavailable' | 'Ambiguous' | 'Unsupported';

/** Traceable reference for the facts actually used in the answer. */
export interface ChatSource {
  /** job | document | notice | email_notice | company | stats | api | page */
  Type: string;
  Label: string;
  /** Site-relative path (e.g. /jobs/{id}) — never an invented absolute URL. */
  Url?: string;
  /** Record timestamp / reporting period when the source carries one. */
  AsOf?: string;
}

/** Freshness of the data behind the answer. */
export interface ChatFreshness {
  FetchedAt: string;
  /** Newest posteddatetime across the job records used. */
  JobsPostedThrough?: string;
  /** Newest updateddatetime across the job records used. */
  JobsUpdatedThrough?: string;
  /** Earliest/latest offer-mail arrival date behind placement counts. */
  PlacementDataRange?: string;
  /** generatedat reported by the branch-stats function. */
  StatsGeneratedAt?: string;
}

/** Aggregate counts for an eligibility answer (jobs and companies kept distinct). */
export interface ChatEvaluationSummary {
  /** Which metric the counts belong to — never mix the labels. */
  Metric: string;
  EligibleJobs: number;
  EligibleCompanies: number;
  IneligibleJobs: number;
  IneligibleCompanies: number;
  UnresolvedJobs: number;
  UnresolvedCompanies: number;
  JobsConsidered: number;
  CompaniesConsidered: number;
  /** True when some criteria could not be evaluated from the given inputs. */
  Partial: boolean;
}

/** Per-job eligibility verdict inside the evidence snapshot. */
export interface ChatJobEvidence {
  Id: string;
  Company: string;
  JobProfile?: string;
  Verdict: string;
  Reasons: string[];
}

/** Machine-readable evidence snapshot (only when IncludeEvidence was set). */
export interface ChatEvidence {
  ParsedQuestion?: string;
  Filters: string[];
  Jobs: ChatJobEvidence[];
  Companies: string[];
  SelectionCounts?: string;
  StatsSnapshot?: string;
}

/** POST /api/chat -> Data. */
export interface ChatAnswer {
  Kind: ChatAnswerKind;
  Intent: string;
  /** Human-readable answer text built from retrieved records only. */
  Text: string;
  Sources: ChatSource[];
  /** Honest caveats (scope, unresolved criteria, interpretation notes). */
  Notes: string[];
  Freshness?: ChatFreshness;
  Evaluation?: ChatEvaluationSummary;
  /** Follow-up questions the parser could not resolve on its own. */
  Clarifications: string[];
  SuggestedPrompts: string[];
  Evidence?: ChatEvidence;
}

/** GET /api/chat/capabilities -> Data. */
export interface ChatCapabilities {
  Categories: ChatCapabilityCategory[];
  DataSources: string[];
  Limitations: string[];
  Policy: string[];
  LlmProvider: string;
  GeneratedAt: string;
}

export interface ChatCapabilityCategory {
  Intent: string;
  Description: string;
  Examples: string[];
}
