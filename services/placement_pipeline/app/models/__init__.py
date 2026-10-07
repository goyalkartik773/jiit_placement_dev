"""SQLAlchemy models for the backend's normalized placement tables."""

from app.models.base import Base, new_id, utcnow
from app.models.company import Company
from app.models.email import (
    LLM_BUDGET_EXHAUSTED_PREFIX,
    LLM_REQUEUE_MESSAGE,
    LLM_REQUEUE_PREFIX,
    Email,
    EmailAttachment,
    EmailStatus,
)
from app.models.event import StudentPlacementEvent, StudentStatus
from app.models.offer import Offer, OfferStudent
from app.models.opportunity import Opportunity
from app.models.shortlist import FunnelCountRow, ShortlistEvent, ShortlistStudent

__all__ = [
    "Base",
    "Company",
    "Email",
    "EmailAttachment",
    "EmailStatus",
    "FunnelCountRow",
    "LLM_BUDGET_EXHAUSTED_PREFIX",
    "LLM_REQUEUE_MESSAGE",
    "LLM_REQUEUE_PREFIX",
    "Offer",
    "OfferStudent",
    "Opportunity",
    "ShortlistEvent",
    "ShortlistStudent",
    "StudentPlacementEvent",
    "StudentStatus",
    "new_id",
    "utcnow",
]
