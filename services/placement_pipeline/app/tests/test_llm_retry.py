"""Bounded LLM retry: budget, backoff, provider-health skip, long-pending alert.

These tests pin the retry policy that replaced the unbounded loop observed in
production (one email at ``retry_count=1392``, reprocessed every ~66s cycle
while every provider pool was in quota cooldown).

The policy, in one place each:

* ``process_one``   owns the BUDGET: ``LLM_RETRY_MAX`` attempts, after which
                    the deterministic result is published and the row leaves
                    ``PENDING``.
* ``pending_ids``   owns the BACKOFF: a requeued row is not selected until
                    ``LLM_RETRY_BACKOFF_SECONDS`` has passed since its last
                    attempt.
* ``run_processing`` owns the PROVIDER GATE: when the router already knows no
                    account is eligible, requeued rows are not selected at all.

``IMAP_MAX_RETRIES`` (the poison valve for genuinely bad mail) is untouched and
covered in ``test_imap_watcher.py``.
"""

from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select, update

import app.services.processing_service as processing
from app.config import load_settings
from app.db import get_session_factory
from app.llm import LLMUnavailable
from app.models import (
    LLM_BUDGET_EXHAUSTED_PREFIX,
    LLM_REQUEUE_MESSAGE,
    LLM_REQUEUE_PREFIX,
    Email,
    EmailStatus,
    Offer,
    OfferStudent,
)
from app.repositories import email_repo
from app.schemas.processing import ProcessPendingRequest

OFFER_SUBJECT = "Acme Corporation - Final Offers - 2027 Batch"
OFFER_BODY = (
    "Dear All,\n\n"
    "Congratulations! The following students of B.Tech 2027 batch have "
    "been selected for full time roles at Acme Corporation.\n\n"
    "S.No. | Roll No | Name | CTC (per annum)\n"
    "1 | 21103001 | Kartik Goel | 650000\n"
    "2 | 21103002 | Aarav Sharma | 650000\n\n"
    "All selected students are required to submit their documents on or "
    "before 15 Oct 2026.\n\nRegards,\nTraining & Placement Cell\n"
)


class _AlwaysDown:
    """Router stand-in: every provider/account is unavailable."""

    def extract(self, *, subject: str, body: str):
        raise LLMUnavailable("gemini: quota; groq: auth; deepseek: auth")


class _Handle:
    def update(self, message=None, **counters):
        pass


@pytest.fixture(autouse=True)
def _clean_observability():
    processing.reset_retry_observability()
    yield
    processing.reset_retry_observability()


def _settings(**overrides):
    return dataclasses.replace(load_settings(), **overrides)


def _run(settings):
    return processing.run_processing(
        session_factory=get_session_factory(),
        handle=_Handle(),
        payload=ProcessPendingRequest(),
        settings=settings,
    )


def _expire(session, row):
    session.expire_all()
    return session.get(Email, row.id)


def _age(session, row, *, minutes: float) -> None:
    """Backdate ``created_at`` (and ``updated_at``) by ``minutes``."""
    past = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    session.execute(update(Email).where(Email.id == row.id).values(created_at=past, updated_at=past))
    session.commit()


# --------------------------------------------------------------- the budget


def test_llm_unavailable_increments_retry_count_and_requeues(
    session, insert_email, hybrid_enabled, monkeypatch
):
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    outcome = processing.process_one(session, row.id, load_settings())

    assert outcome["requeued"] is True
    assert outcome["status"] == EmailStatus.PENDING
    row = _expire(session, row)
    assert row.retry_count == 1
    assert row.error_message.startswith(LLM_REQUEUE_PREFIX)


def test_retry_below_the_budget_stays_possible(
    session, insert_email, hybrid_enabled, monkeypatch
):
    """``retry_count < LLM_RETRY_MAX`` must never be silently dropped."""
    settings = _settings(llm_retry_max=5, llm_retry_backoff_seconds=0)
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    processing.process_one(session, row.id, settings)
    row = _expire(session, row)
    assert row.processing_status == EmailStatus.PENDING
    assert (row.retry_count or 0) < settings.llm_retry_max

    assert email_repo.pending_ids(session, llm_retry_backoff_seconds=0) == [row.id]


def test_retry_budget_publishes_the_deterministic_result_and_stops(
    session, insert_email, hybrid_enabled, monkeypatch
):
    """``retry_count >= LLM_RETRY_MAX`` -> leave PENDING, keep the data."""
    settings = _settings(llm_retry_max=2, llm_retry_backoff_seconds=0)
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    first = _run(settings)
    assert first["llm_retry_exhausted"] == 0

    second = _run(settings)
    assert second["llm_retry_exhausted"] == 1

    row = _expire(session, row)
    assert row.processing_status == EmailStatus.PROCESSED
    assert row.retry_count == 2  # exactly the budget, never more
    assert row.error_message.startswith(LLM_BUDGET_EXHAUSTED_PREFIX)
    assert LLM_REQUEUE_PREFIX in (row.error_message or "") or "deterministic" in row.error_message

    # the queue is now empty: nothing left to retry, ever
    third = _run(settings)
    assert third["total_pending"] == 0
    assert third["processed"] == 0


def test_no_email_can_remain_in_an_llm_retry_loop(
    session, insert_email, hybrid_enabled, monkeypatch
):
    """Five cycles with a budget of three must converge to PROCESSED."""
    settings = _settings(llm_retry_max=3, llm_retry_backoff_seconds=0)
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    for cycle in range(1, 6):
        stats = _run(settings)
        current = _expire(session, row)
        if cycle < 3:
            assert current.processing_status == EmailStatus.PENDING, cycle
            assert stats["total_pending"] == 1  # still legitimately queued
        else:
            assert current.processing_status == EmailStatus.PROCESSED, cycle
            if cycle > 3:
                assert stats["total_pending"] == 0, cycle
        # the budget is never overshot, so retry_count cannot grow forever
        assert (current.retry_count or 0) <= 3


def test_rule_based_rows_survive_budget_exhaustion(
    session, insert_email, hybrid_enabled, monkeypatch
):
    settings = _settings(llm_retry_max=1, llm_retry_backoff_seconds=0)
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    _run(settings)

    row = _expire(session, row)
    assert row.processing_status == EmailStatus.PROCESSED
    assert row.classification_method == "rule_based_fallback"
    assert session.scalar(select(func.count()).select_from(Offer)) == 1
    assert session.scalar(select(func.count()).select_from(OfferStudent)) == 2


@pytest.mark.parametrize("budget", [0, -1])
def test_a_non_positive_retry_budget_publishes_and_never_loops(
    session, insert_email, hybrid_enabled, monkeypatch, budget
):
    """``LLM_RETRY_MAX<=0`` must mean "do not retry", not "retry forever".

    This is the one value an operator reaches for to switch LLM retries off;
    if it were read as "no budget" it would re-enable the unbounded loop this
    whole policy exists to close.
    """
    settings = _settings(llm_retry_max=budget, llm_retry_backoff_seconds=0)
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    first = _run(settings)
    assert first["total_pending"] == 1  # selected exactly once
    assert first["llm_retry_exhausted"] == 1

    row = _expire(session, row)
    assert row.processing_status == EmailStatus.PROCESSED
    assert row.retry_count == 1  # one attempt, then stop
    assert row.error_message.startswith(LLM_BUDGET_EXHAUSTED_PREFIX)
    # the deterministic data written by that one attempt is kept
    assert row.classification_method == "rule_based_fallback"
    assert session.scalar(select(func.count()).select_from(Offer)) == 1

    # ...and the row can never be picked up again
    second = _run(settings)
    assert second["total_pending"] == 0
    assert second["processed"] == 0


# --------------------------------------------------------------- the backoff


def test_backoff_keeps_a_requeued_email_out_of_the_next_cycle(
    session, insert_email, hybrid_enabled, monkeypatch
):
    settings = _settings(llm_retry_max=50, llm_retry_backoff_seconds=900)
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    first = _run(settings)
    assert first["total_pending"] == 1  # fresh mail is never delayed

    row = _expire(session, row)
    assert row.processing_status == EmailStatus.PENDING

    second = _run(settings)
    assert second["total_pending"] == 0
    assert second["processed"] == 0
    assert second["llm_pending_in_backoff"] == 1

    row = _expire(session, row)
    assert row.retry_count == 1  # no wasted attempt in the backoff window


def test_backoff_expiry_makes_the_email_eligible_again(
    session, insert_email, hybrid_enabled, monkeypatch
):
    settings = _settings(llm_retry_max=50, llm_retry_backoff_seconds=900)
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    _run(settings)
    assert _expire(session, row).retry_count == 1

    _age(session, row, minutes=16)  # 16 min > 15 min backoff
    stats = _run(settings)

    assert stats["total_pending"] == 1
    assert stats["llm_pending_in_backoff"] == 0
    assert _expire(session, row).retry_count == 2


def test_fresh_mail_is_never_held_back_by_the_llm_backoff(session, insert_email):
    """Ingestion latency must stay at one polling interval + processing."""
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    assert email_repo.pending_ids(session, llm_retry_backoff_seconds=900) == [row.id]


def test_a_row_already_over_the_budget_is_still_selected_once(session, insert_email):
    """Defence in depth: skipping it forever would strand it in PENDING."""
    row = insert_email(
        subject=OFFER_SUBJECT,
        body_text=OFFER_BODY,
        error_message=f"{LLM_REQUEUE_PREFIX} - deterministic result kept",
        retry_count=1392,
    )
    # inside the backoff window it is held back (that is the point - no
    # wasted attempt), but the count stays visible to the operator
    assert email_repo.pending_ids(session, llm_retry_backoff_seconds=900) == []
    assert email_repo.count_llm_requeue_pending(session) == 1
    assert email_repo.count_llm_requeue_retryable(session, 900) == 0

    # once the window elapses it MUST be selected, otherwise the budget
    # transition in process_one could never run and the row would be stuck
    _age(session, row, minutes=16)
    assert email_repo.pending_ids(session, llm_retry_backoff_seconds=900) == [row.id]
    assert email_repo.count_llm_requeue_retryable(session, 900) == 1


def test_a_null_updated_at_is_treated_as_backoff_elapsed():
    """A row written before the column existed must never be stranded."""
    from sqlalchemy.dialects import postgresql

    sql = str(
        email_repo._backoff_elapsed(900).compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
    ).upper()
    assert "IS NULL" in sql
    assert "UPDATED_AT <=" in sql


# ----------------------------------------------------- provider-health gate


def test_all_providers_cooling_skips_the_requeued_emails(
    session, insert_email, hybrid_enabled, monkeypatch
):
    """When nothing is eligible the extraction path is not re-entered."""
    settings = _settings(llm_retry_max=50, llm_retry_backoff_seconds=0)
    row = insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    calls = {"n": 0}

    def exploding(cfg):
        calls["n"] += 1
        return _AlwaysDown()

    monkeypatch.setattr(processing, "get_service", exploding)
    monkeypatch.setattr(
        processing,
        "providers_health",
        lambda cfg: {
            "known": True,
            "enabled": True,
            "eligible": [],
            "cooling": ["gemini", "groq", "deepseek"],
            "next_retry_in": 600.0,
        },
    )

    # first cycle: health is known-but-empty, but the row is still FRESH, so
    # it must be ingested (deterministic rows have to be written).
    first = _run(settings)
    assert first["total_pending"] == 1
    row = _expire(session, row)
    assert row.processing_status == EmailStatus.PENDING

    # second cycle: it is now LLM-requeued and nobody is eligible.
    second = _run(settings)
    assert second["llm_providers_skipped"] == 1
    assert second["processed"] == 0
    assert calls["n"] == 1  # the router was never asked to extract again
    assert _expire(session, row).retry_count == 1


def test_provider_health_events_are_aggregated_not_per_email(
    session, insert_email, hybrid_enabled, monkeypatch
):
    """One line per health state per window, not one per cycle."""
    settings = _settings(llm_retry_max=50, llm_retry_backoff_seconds=0)
    insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    events: list[tuple] = []
    real_log = processing.log_event
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())
    monkeypatch.setattr(
        processing,
        "providers_health",
        lambda cfg: {
            "known": True,
            "enabled": True,
            "eligible": [],
            "cooling": ["gemini", "groq", "deepseek"],
            "next_retry_in": 600.0,
        },
    )
    monkeypatch.setattr(
        processing,
        "log_event",
        lambda logger, event, **kw: (
            events.append((event, kw)) if event == "llm.providers_unavailable" else None
        ) or real_log(logger, event, **kw),
    )

    for _ in range(4):
        _run(settings)

    assert len(events) == 1
    assert events[0][1]["providers"] == "gemini,groq,deepseek"
    assert events[0][1]["pending_count"] == 1


# ------------------------------------------------------- long-pending alert


def test_long_pending_alert_fires_once_per_email(
    session, insert_email, hybrid_enabled, monkeypatch
):
    settings = _settings(llm_pending_alert_minutes=30, llm_retry_max=50)
    row = insert_email(
        subject=OFFER_SUBJECT,
        body_text=OFFER_BODY,
        error_message=f"{LLM_REQUEUE_MESSAGE[:2000]}",
        retry_count=7,
    )
    _age(session, row, minutes=45)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    alerts: list[dict] = []
    real_log = processing.log_event
    monkeypatch.setattr(
        processing,
        "log_event",
        lambda logger, event, **kw: (
            alerts.append(kw) if event == "llm.pending_alert" else None
        ) or real_log(logger, event, **kw),
    )

    _run(settings)
    _run(settings)
    _run(settings)

    assert len(alerts) == 1  # once per email, not once per cycle
    assert alerts[0]["oldest_retry_count"] == 7
    assert alerts[0]["oldest_age_minutes"] >= 45
    assert alerts[0]["retry_max"] == settings.llm_retry_max
    assert row.id in alerts[0]["email_ids"]


def test_long_pending_alert_is_disabled_at_zero(
    session, insert_email, hybrid_enabled, monkeypatch
):
    settings = _settings(llm_pending_alert_minutes=0)
    row = insert_email(
        subject=OFFER_SUBJECT,
        body_text=OFFER_BODY,
        error_message=f"{LLM_REQUEUE_MESSAGE[:2000]}",
    )
    _age(session, row, minutes=45)
    monkeypatch.setattr(processing, "get_service", lambda cfg: _AlwaysDown())

    alerts: list[dict] = []
    real_log = processing.log_event
    monkeypatch.setattr(
        processing,
        "log_event",
        lambda logger, event, **kw: (
            alerts.append(kw) if event == "llm.pending_alert" else None
        ) or real_log(logger, event, **kw),
    )

    _run(settings)
    assert alerts == []


# ------------------------------------------- no bypass / no schema surprises


def test_only_the_llm_state_is_subject_to_the_backoff(session, insert_email):
    """A genuine (non-LLM) failure keeps its original cadence."""
    row = insert_email(
        subject=OFFER_SUBJECT,
        body_text=OFFER_BODY,
        error_message="KeyError: 'ctc'",
        retry_count=3,
    )
    assert email_repo.pending_ids(session, llm_retry_backoff_seconds=900) == [row.id]


def test_status_counts_are_unchanged_by_the_new_policy(session, insert_email):
    insert_email(subject=OFFER_SUBJECT, body_text=OFFER_BODY)
    counts = email_repo.status_counts(session)
    assert counts[EmailStatus.PENDING] == 1
    assert counts["TOTAL"] == 1
