"""Academic-session and schema resolution.

The placement data is split across two schemas that must never be merged:

* ``public`` — live 2026-27 session
* ``hist``   — archived 2025-26 session

A cross-session question is a *comparison* (``multi``): two separate result
sets, never a SQL union. A question whose session cannot be established is
reported as ``unresolved`` rather than silently defaulting to the live schema.
The frontend supplies the active session; an explicit session in the question
wins over it.
"""

from __future__ import annotations

import re
from typing import List, Optional, Set

from . import kb_grounding as kbg
from .models import EntityType, ExtractedEntity, SessionContext

_NUMERIC_SESSION_RE = re.compile(r"\b(20\d{2})\s*[-/ ]?\s*(\d{2}|20\d{2})\b")

_HISTORICAL_CUES = re.compile(
    r"\b(?:last\s+(?:year|season|session)|previous\s+(?:season|session|year)|"
    r"past\s+(?:season|session)|archive|archived|historical|history|older\s+season)\b",
    re.IGNORECASE,
)
_LIVE_CUES = re.compile(
    r"\b(?:this\s+(?:year|season|session)|current\s+(?:season|session|year)|"
    r"current\s+placement\s+session|live|right\s+now|ongoing)\b",
    re.IGNORECASE,
)
_FUTURE_CUES = re.compile(
    r"\b(?:2027[-/ ]?28|202728|next\s+(?:year|season|session))\b",
    re.IGNORECASE,
)

_COMPARISON_CUES = re.compile(
    r"\b(?:compare|comparison|compared|versus|vs\.?|difference|differ|"
    r"change[ds]?|improve[ds]?|decline[ds]?|higher|lower|more|fewer|"
    r"greater|between\s+the\s+two\s+seasons|which\s+session|"
    r"across\s+(?:the\s+)?sessions)\b",
    re.IGNORECASE,
)
_BOTH_SESSIONS_CUES = re.compile(
    r"\b(?:two\s+seasons|both\s+seasons|both\s+years|across\s+sessions|"
    r"each\s+season|the\s+two\s+sessions)\b",
    re.IGNORECASE,
)
_REQUIRED_SESSION_CUES = re.compile(
    r"\b(?:placed|placement|package|salary|ctc|job|jobs|hiring|companies|"
    r"company|branch|students?|offers?|notices?|emails?|roster|selected|"
    r"recruited|statistics|stats|percentage|median|average)\b",
    re.IGNORECASE,
)

_NEXT_SESSION = {"2025-26": "2026-27", "2026-27": "2027-28", "2027-28": "2028-29"}
_PREVIOUS_SESSION = {"2026-27": "2025-26", "2025-26": "2024-25", "2027-28": "2026-27"}


def _labels_in_text(query: str) -> Set[str]:
    labels: Set[str] = set()
    for match in _NUMERIC_SESSION_RE.finditer(query):
        label = kbg.normalize_session_label(match.group(0))
        if label:
            labels.add(label)
    return labels


def _relative_label(cue: str, anchor: Optional[str]) -> Optional[str]:
    if not anchor:
        return None
    if kbg.SESSION_SCHEMA.get(anchor) != "public" and kbg.SESSION_SCHEMA.get(anchor) != "hist":
        return None
    if cue == "historical":
        labels = [s for s, schema in kbg.SESSION_SCHEMA.items() if schema == "hist"]
        return labels[0] if labels else None
    if cue == "live":
        return anchor
    return None


def _order_sessions(labels: Set[str]) -> List[str]:
    order = {"2025-26": 0, "2026-27": 1, "2027-28": 2, "2028-29": 3}
    return sorted(labels, key=lambda label: order.get(label, 99))


class SessionResolver:
    """Resolves the academic session and the schema boundary to read."""

    def resolve_session(
        self,
        query: str,
        entities: List[ExtractedEntity],
        frontend_session: Optional[str] = None,
    ) -> SessionContext:
        frontend_label = kbg.normalize_session_label(frontend_session)
        anchor = frontend_label or "2026-27"

        labels: Set[str] = _labels_in_text(query)
        labels.update(
            e.normalized_value
            for e in entities
            if e.type == EntityType.SESSION and kbg.normalize_session_label(e.normalized_value)
        )

        # Relative language. The archive only contains 2025-26, so "archive" /
        # "historical" is resolvable even without a frontend anchor.
        if _HISTORICAL_CUES.search(query):
            archived = [s for s, schema in kbg.SESSION_SCHEMA.items() if schema == "hist"]
            if archived:
                labels.add(archived[0])
        if _LIVE_CUES.search(query):
            labels.add(_relative_label("live", anchor) or "2026-27")
        if _FUTURE_CUES.search(query):
            labels.add("2027-28")

        compare_language = bool(_COMPARISON_CUES.search(query))
        two_seasons = bool(_BOTH_SESSIONS_CUES.search(query))
        relative_compare = bool(
            re.search(
                r"\b(?:this\s+(?:year|season|session)|live)\b.*\b(?:last|previous|"
                r"archive|historical|past)\b|"
                r"\b(?:last|previous|archive|historical|past)\b.*\b(?:this\s+"
                r"(?:year|season|session)|live)\b",
                query,
                re.IGNORECASE,
            )
        )
        # "Did placements improve this year?" has one explicit session but an
        # inherently comparative verb; compare the two known sessions.
        implicit_compare = bool(
            _LIVE_CUES.search(query)
            and re.search(
                r"\b(?:improve[ds]?|increase[ds]?|decrease[ds]?|decline[ds]?|"
                r"change[ds]?|compared|difference|differ|higher|lower|better|worse)\b",
                query,
                re.IGNORECASE,
            )
        )

        # 1. A future/unsupported session cannot be answered even if compared.
        unsupported = {label for label in labels if kbg.SESSION_SCHEMA.get(label) == "unsupported"}
        if unsupported:
            return SessionContext(
                requested_sessions=_order_sessions(labels),
                is_comparison=False,
                is_resolved=True,
                target_schema="unsupported",
                source="explicit_query" if _NUMERIC_SESSION_RE.search(query) or _FUTURE_CUES.search(query) else "frontend_context",
            )

        # 2. Cross-session comparison. Requires two sessions plus comparative
        #    language, or explicit comparative language and two-session cues.
        known_labels = {label for label in labels if label in kbg.SESSION_SCHEMA}
        if len(known_labels) >= 2 and (compare_language or two_seasons or relative_compare):
            return SessionContext(
                requested_sessions=_order_sessions(known_labels),
                is_comparison=True,
                is_resolved=True,
                target_schema="multi",
                source="explicit_query",
            )

        if compare_language and (two_seasons or relative_compare or implicit_compare or "which session" in query.lower()):
            # "Which session had the higher average package?" / "Did placements
            # improve this year?" without both labels: compare the two known
            # sessions instead of guessing one.
            return SessionContext(
                requested_sessions=["2025-26", "2026-27"],
                is_comparison=True,
                is_resolved=True,
                target_schema="multi",
                source="explicit_query",
            )

        # 3. Single explicit session.
        if "2025-26" in known_labels:
            return SessionContext(
                requested_sessions=["2025-26"],
                is_comparison=False,
                is_resolved=True,
                target_schema="hist",
                source="explicit_query",
            )
        if "2026-27" in known_labels:
            return SessionContext(
                requested_sessions=["2026-27"],
                is_comparison=False,
                is_resolved=True,
                target_schema="public",
                source="explicit_query",
            )

        # 4. Frontend-provided session (the production default).
        if frontend_label and kbg.SESSION_SCHEMA.get(frontend_label) in {"public", "hist"}:
            return SessionContext(
                requested_sessions=[frontend_label],
                is_comparison=False,
                is_resolved=True,
                target_schema=kbg.SESSION_SCHEMA[frontend_label],
                source="frontend_context",
            )

        # 5. Nothing resolved: represent the gap explicitly. Never guess a schema.
        return SessionContext(
            requested_sessions=[],
            is_comparison=False,
            is_resolved=False,
            target_schema="unresolved",
            source="default",
        )
