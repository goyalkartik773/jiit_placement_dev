"""API contracts for the JIIT placement chatbot backend.

Mirrors the documented previous contract (frontend/src/types/chat.types.ts)
so a rebuilt widget can call the same shape: an ASP.NET-style envelope
``{status, Message, Data}`` with PascalCase fields.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ChatStudentProfile(BaseModel):
    Cgpa: Optional[float] = None
    UgPercent: Optional[float] = None
    ClassXPercent: Optional[float] = None
    ClassXiiPercent: Optional[float] = None
    Course: Optional[str] = None
    Gender: Optional[str] = None


class ChatHistoryTurn(BaseModel):
    role: str
    text: str


class ChatRequest(BaseModel):
    Message: str
    Profile: Optional[ChatStudentProfile] = None
    IncludeEvidence: Optional[bool] = False
    History: Optional[List[ChatHistoryTurn]] = None
    # Active placement session chosen in the UI ("2026-27" | "2025-26", or the
    # frontend season id "202627" | "202526").  Optional and backward
    # compatible: when absent the session is inferred from the question.
    Session: Optional[str] = None


class ChatSource(BaseModel):
    Type: str
    Label: str
    Url: Optional[str] = None
    AsOf: Optional[str] = None


class ChatFreshness(BaseModel):
    FetchedAt: str
    JobsPostedThrough: Optional[str] = None
    JobsUpdatedThrough: Optional[str] = None
    PlacementDataRange: Optional[str] = None
    StatsGeneratedAt: Optional[str] = None


class ChatEvaluationSummary(BaseModel):
    Metric: str
    EligibleJobs: int = 0
    EligibleCompanies: int = 0
    IneligibleJobs: int = 0
    IneligibleCompanies: int = 0
    UnresolvedJobs: int = 0
    UnresolvedCompanies: int = 0
    JobsConsidered: int = 0
    CompaniesConsidered: int = 0
    Partial: bool = False


class ChatJobEvidence(BaseModel):
    Id: str
    Company: str
    JobProfile: Optional[str] = None
    Verdict: str
    Reasons: List[str] = Field(default_factory=list)


class ChatEvidence(BaseModel):
    ParsedQuestion: Optional[str] = None
    Filters: List[str] = Field(default_factory=list)
    Jobs: List[ChatJobEvidence] = Field(default_factory=list)
    Companies: List[str] = Field(default_factory=list)
    SelectionCounts: Optional[str] = None
    StatsSnapshot: Optional[str] = None


class ChatTable(BaseModel):
    Columns: List[str] = Field(default_factory=list)
    Rows: List[Dict[str, Any]] = Field(default_factory=list)
    RowCount: int = 0
    Truncated: bool = False


class ChatAnswer(BaseModel):
    Kind: str  # Verified | Partial | Unavailable | Ambiguous | Unsupported
    Intent: str
    Text: str
    Sources: List[ChatSource] = Field(default_factory=list)
    Notes: List[str] = Field(default_factory=list)
    Freshness: Optional[ChatFreshness] = None
    Evaluation: Optional[ChatEvaluationSummary] = None
    Clarifications: List[str] = Field(default_factory=list)
    SuggestedPrompts: List[str] = Field(default_factory=list)
    Evidence: Optional[ChatEvidence] = None
    # Extended metadata for the rebuild (SQL execution transparency).
    Session: Optional[str] = None
    Schema: Optional[str] = None
    AnswerSource: Optional[str] = None  # sql | rag | hybrid | none
    SqlMetadata: Optional[Dict[str, Any]] = None
    Table: Optional[ChatTable] = None
    RequestId: Optional[str] = None
    # Internal-only audit diagnostics; excluded from public JSON responses.
    Diagnostics: Optional[Dict[str, Any]] = Field(default=None, exclude=True)


class ChatCapabilityCategory(BaseModel):
    Intent: str
    Description: str
    Examples: List[str] = Field(default_factory=list)


class ChatCapabilities(BaseModel):
    Categories: List[ChatCapabilityCategory] = Field(default_factory=list)
    DataSources: List[str] = Field(default_factory=list)
    Limitations: List[str] = Field(default_factory=list)
    Policy: List[str] = Field(default_factory=list)
    LlmProvider: str = ""
    GeneratedAt: str = ""
    RagAvailable: bool = False
    TextToSqlAvailable: bool = False
    SqlExecutionEnabled: bool = False
    DatabaseConnected: bool = False
    ProviderAvailable: bool = False


class ApiEnvelope(BaseModel):
    status: str = "success"
    Message: Optional[str] = None
    Data: Any = None
