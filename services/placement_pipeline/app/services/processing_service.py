"""Step 2 - ``POST /api/gmail/process-pending`` (and single-email retry).

Pipeline per email (hybrid: deterministic rules + LLM for offer candidates):

    PENDING -> PROCESSING -> MIME/text handoff -> placement_pipeline
    classify+extract -> spec taxonomy mapping -> Pydantic-validated rows
    -> delete-this-email's-old-rows -> insert -> PROCESSED | FAILED

Hybrid rule (see ``app.llm``):

* **not** a final-selection candidate -> deterministic extraction only,
  ``method='rule_based'`` - this path is untouched.
* candidate + LLM answered -> the LLM's schema-validated JSON is the source
  of truth; the deterministic output for the same email is still computed and
  stored as audit signals (``det:*`` vs ``llm:*``) but never blocks the write.
  ``NOT_FINAL_SELECTION`` / ``UNCERTAIN`` produce **no** offer row and **no**
  ``FINAL_SELECTED``/``OFFERED`` event. ``method='llm'``.
* candidate + every provider/account failed -> the deterministic result is
  written and clearly marked ``method='rule_based_fallback'``; the email goes
  back to ``PENDING`` so a later run can retry the LLM. That retry is
  **bounded and backed off**: at most ``LLM_RETRY_MAX`` attempts, never more
  often than ``LLM_RETRY_BACKOFF_SECONDS`` apart, and when the budget runs out
  the row is published as ``PROCESSED`` with the reason kept in
  ``error_message`` - the deterministic data is never discarded, and no email
  can stay in an LLM retry loop forever.

Retry policy (one policy, enforced in one place)
-------------------------------------------------
``pending_ids`` excludes requeued rows still inside their backoff window;
``process_one`` owns the budget transition. The poison valve in the watcher
keeps its own, separate ``IMAP_MAX_RETRIES`` budget for genuinely bad
messages and continues to exempt the LLM requeue state.

Guarantees:

* **Idempotent** - derived rows are deleted and rebuilt per email, so
  reprocessing converges to identical row counts (never duplicates).
* **Error isolation** - one broken email becomes FAILED (+error_message,
  retry_count) and the batch continues.
* **Honest counters** - ``by_category`` counts only successfully processed
  emails; ``rows_written`` only counts rows committed.
* Stale ``PROCESSING`` rows (interrupted runs) are reset to ``PENDING`` at
  run start - only one processing run can exist at a time (JobRunner lock).
"""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session

from placement_pipeline.dedup import deduplicate
from placement_pipeline.ingest import extract_email
from placement_pipeline.models import Category, FunnelCount

from app.classifiers.llm_fallback import extract_funnel_counts
from app.classifiers.taxonomy import classify_taxonomy, is_final_selection_candidate
from app.config import Settings
from app.extractors.events import build_events
from app.extractors.llm_offers import (
    METHOD_RULE_FALLBACK,
    audit_signals,
    build_llm_events,
    build_llm_offer,
    deterministic_statuses,
    resolve_company_id,
)
from app.extractors.offers import build_offer
from app.extractors.opportunities import build_opportunity
from app.extractors.shortlists import build_shortlist
from app.llm import LLMUnavailable, get_service, providers_health, stats_snapshot
from app.models import (
    LLM_BUDGET_EXHAUSTED_PREFIX,
    LLM_REQUEUE_MESSAGE,
    LLM_REQUEUE_PREFIX,
    Email,
    EmailAttachment,
    EmailStatus,
    FunnelCountRow,
    Offer,
    OfferStudent,
    Opportunity,
    ShortlistEvent,
    StudentPlacementEvent,
)
from app.parsers import email_adapter
from app.repositories import email_repo
from app.utils.logging import log_event

log = logging.getLogger("app.process")

# --------------------------------------------------------------------------- #
# LLM retry observability state (module level on purpose: it must survive
# across process_one calls inside one watcher process, and must NOT fire a
# line on every cycle for an unchanged condition).
# --------------------------------------------------------------------------- #

#: ``event -> last emitted (monotonic, seconds)`` for provider-health lines.
_PROVIDER_LOG: dict = {"key": None, "at": 0.0}
#: How often the same provider-health state may be repeated (5 minutes).
_PROVIDER_LOG_INTERVAL = 300.0
#: email ids already reported by ``llm.pending_alert`` in this process.
_ALERTED_EMAILS: set[str] = set()


def reset_retry_observability() -> None:
    """Forget emitted alerts (tests / a fresh watcher process)."""
    _PROVIDER_LOG["key"] = None
    _PROVIDER_LOG["at"] = 0.0
    _ALERTED_EMAILS.clear()


def _provider_note(settings: Settings) -> str:
    """Compact provider availability string for per-email retry events."""
    health = providers_health(settings.hybrid)
    if not health.get("known"):
        return "unknown"
    if health.get("eligible"):
        return "eligible:" + ",".join(health["eligible"])
    if health.get("enabled"):
        return "cooling:" + ",".join(health.get("cooling") or [])
    return "disabled"


def _log_providers_unavailable(
    settings: Settings, health: dict, pending_count: int
) -> None:
    """One aggregated event per provider-health state, not one per email."""
    key = (
        tuple(health.get("cooling") or ()),
        tuple(health.get("eligible") or ()),
    )
    now = time.monotonic()
    if _PROVIDER_LOG["key"] == key and (now - _PROVIDER_LOG["at"]) < _PROVIDER_LOG_INTERVAL:
        return
    _PROVIDER_LOG["key"] = key
    _PROVIDER_LOG["at"] = now
    next_in = health.get("next_retry_in") or 0.0
    next_retry_at = (
        (datetime.now(timezone.utc) + timedelta(seconds=float(next_in))).isoformat()
        if next_in
        else None
    )
    log_event(
        log,
        "llm.providers_unavailable",
        level=logging.WARNING,
        providers=",".join(health.get("cooling") or ()) or "none",
        eligible=health.get("eligible") or [],
        next_retry_at=next_retry_at,
        next_retry_in=next_in,
        pending_count=pending_count,
        retry_backoff_seconds=settings.llm_retry_backoff_seconds,
    )


def _alert_long_pending(session: Session, settings: Settings) -> int:
    """Surface emails stuck in PENDING + LLM-unavailable past the threshold.

    Fires once per email per process: the threshold is an age, so re-emitting
    it every cycle would turn one long outage into thousands of identical
    lines. Returns how many new alerts were written.
    """
    threshold_minutes = settings.llm_pending_alert_minutes
    if threshold_minutes <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=threshold_minutes)
    rows = session.execute(
        select(Email.id, Email.retry_count, Email.created_at, Email.error_message)
        .where(
            Email.processing_status == EmailStatus.PENDING,
            Email.error_message.like(f"{LLM_REQUEUE_PREFIX}%"),
            Email.created_at <= cutoff,
        )
        .order_by(Email.created_at.asc())
    ).all()
    fresh = [r for r in rows if r[0] not in _ALERTED_EMAILS]
    if not fresh:
        return 0
    for email_id, *_ in fresh:
        _ALERTED_EMAILS.add(email_id)
    oldest = fresh[0]
    age_minutes = int(
        (datetime.now(timezone.utc) - oldest[2]).total_seconds() // 60
    ) if oldest[2] is not None else None
    log_event(
        log,
        "llm.pending_alert",
        level=logging.WARNING,
        stuck=len(fresh),
        total_stuck=len(rows),
        oldest_email_id=oldest[0],
        oldest_age_minutes=age_minutes,
        oldest_retry_count=int(oldest[1] or 0),
        reason=(oldest[3] or "")[:160],
        retry_max=settings.llm_retry_max,
        alert_after_minutes=threshold_minutes,
        email_ids=[r[0] for r in fresh[:10]],
    )
    return len(fresh)


_EMPTY_ROWS = {
    "offers": 0,
    "offer_students": 0,
    "shortlist_events": 0,
    "shortlist_students": 0,
    "funnel_counts": 0,
    "opportunities": 0,
    "student_placement_events": 0,
}

#: ``classification_method`` for a mail whose canonical already told the story.
#: Kept distinct from ``rule_based``/``llm`` so "no rows" is explainable from a
#: report instead of looking like an email the extractor failed to read.
METHOD_DEDUP_COPY = "dedup_copy"


def _delete_derived(session: Session, email_id: str) -> None:
    """Remove this email's previous extracted rows (children cascade in DB)."""
    session.execute(
        delete(StudentPlacementEvent).where(StudentPlacementEvent.email_id == email_id)
    )
    session.execute(delete(FunnelCountRow).where(FunnelCountRow.email_id == email_id))
    session.execute(delete(Opportunity).where(Opportunity.email_id == email_id))
    session.execute(delete(ShortlistEvent).where(ShortlistEvent.email_id == email_id))
    session.execute(delete(Offer).where(Offer.email_id == email_id))
    session.commit()


def _link_cluster(session: Session, row: Email) -> None:
    """Refresh canonical/dedup/revision links for this subject+sender cluster.

    Runs cross-run (the canonical may have been processed in an earlier
    batch): revisions are linked via ``is_revision_of`` instead of being
    double-counted, while distinct events never share a cluster key.
    """
    if not row.cluster_key:
        return
    members = list(
        session.scalars(
            select(Email).where(
                Email.cluster_key == row.cluster_key, Email.id != row.id
            )
        )
    )
    if not members:
        return
    members.append(row)
    decisions = deduplicate([email_adapter.member_for_dedup(m) for m in members])
    for member in members:
        decision = decisions.get(member.id)
        if decision is None:
            continue
        member.is_canonical = decision.is_canonical
        member.dedup_of = decision.dedup_of
        member.revision_of = decision.revision_of
    session.commit()


def _attachment_texts(session: Session, email_id: str) -> list[str]:
    rows = session.scalars(
        select(EmailAttachment.extracted_text).where(
            EmailAttachment.email_id == email_id,
            EmailAttachment.extracted_text.is_not(None),
        )
    )
    return [text for text in rows if text]


def _drop_repeated_students(
    session: Session,
    row: Email,
    company_id: Optional[str],
    offer_role: Optional[str],
    students: list[OfferStudent],
) -> list[OfferStudent]:
    """Drop students this company + role already holds from another mail.

    The placement cell does not send one list, it sends a series: an initial
    list, a new one, then another that folds the previous ones in.  The same
    student therefore legitimately reappears under the same company and the
    same role, and storing the repeat would put that student on the card
    twice.  The row already in the database is kept - never rewritten - so an
    already-correct row is untouched and the distinct-student count cannot
    drift upwards as more lists arrive.  Ownership follows each mail's own
    ``received_at`` (ties broken by id), so the outcome depends on the corpus
    and not on which mail this run happened to process first.

    An offer with no role at all cannot be compared, so it is kept as is
    rather than dropped on a guess.  Identity is the enrollment roll; a
    student's name is only consulted when the row carries no roll, because
    two distinct students in one list can legitimately share a name.
    """
    if not students or not company_id:
        return students

    raw_by_id = {
        id(s): (s.role or "").strip() or (offer_role or "").strip() for s in students
    }
    raws = {r for r in raw_by_id.values() if r}
    if not raws:
        return students

    norm = dict(
        session.execute(
            text(
                # qualified: the test suite runs with search_path=app_test
                "SELECT x.raw, public.fn_norm_role_v1(x.raw) "
                "FROM unnest(CAST(:raws AS text[])) AS x(raw)"
            ),
            {"raws": sorted(raws)},
        ).fetchall()
    )

    # existing identities per (company, role), from every EARLIER mail
    known: dict[Optional[str], tuple[set[str], set[str]]] = {}
    for raw in sorted(raws):
        role = norm.get(raw)
        if role is None:
            continue
        rows = session.execute(
            text(
                "SELECT DISTINCT btrim(os.roll_no), "
                "btrim(lower(coalesce(os.name, ''))) "
                "FROM offer_students os JOIN offers o ON o.id = os.offer_id "
                "JOIN emails oe ON oe.id = o.email_id "
                "WHERE o.company_id = CAST(:cid AS varchar) "
                # Only a mail that arrived EARLIER owns the row, so the drop
                # is a property of the corpus and not of the order this run
                # happened to process the mails in - otherwise reprocessing a
                # single older mail would hand the student back to it and the
                # row count would oscillate between two states.
                "  AND (oe.received_at < CAST(:mrecv AS timestamptz) "
                "       OR (oe.received_at = CAST(:mrecv AS timestamptz) "
                "           AND oe.id < :eid)) "
                "  AND public.fn_norm_role_v1(nullif(btrim(coalesce(os.role, o.role)), '')) "
                "      IS NOT DISTINCT FROM CAST(:role AS text) "
                "  AND (btrim(coalesce(os.roll_no, '')) <> '' "
                "       OR btrim(coalesce(os.name, '')) <> '')"
            ),
            {
                "cid": company_id,
                "eid": row.id,
                "mrecv": row.received_at,
                "role": role,
            },
        ).fetchall()
        known[role] = (
            {r for r, _ in rows if r},
            {n for _, n in rows if n},
        )

    keep: list[OfferStudent] = []
    seen_rolls: dict[Optional[str], set[str]] = {}
    seen_names: dict[Optional[str], set[str]] = {}
    for s in students:
        raw = raw_by_id[id(s)]
        role = norm.get(raw)
        roll = (s.roll_no or "").strip().lower()
        name = re.sub(r"\s+", " ", s.name or "").strip().lower()

        if role is not None:
            have_rolls, have_names = known[role]
            my_rolls = seen_rolls.setdefault(role, set())
            my_names = seen_names.setdefault(role, set())
            # A roll identifies the student; a name does not - two different
            # students legitimately share one (Yash Chaudhary 23103042 and
            # 23102113 both sit in the same Infosys list).  Name is only the
            # identity when there is no roll to compare, which is the same
            # fallback the reporting gate uses.
            if roll:
                repeated = roll in have_rolls or roll in my_rolls
            else:
                repeated = bool(name) and (
                    name in have_names or name in my_names
                )
            if repeated:
                log_event(
                    log,
                    "offer.student.repeat",
                    email_id=row.id,
                    company_id=company_id,
                    role=role,
                    roll=roll or None,
                    name=name or None,
                )
                continue
            if roll:
                my_rolls.add(roll)
            if name:
                my_names.add(name)
        keep.append(s)

    return keep


def _extract_and_store(session: Session, row: Email, settings: Settings) -> dict:
    _link_cluster(session, row)  # first: row.revision_of feeds opportunities

    pipeline_email = email_adapter.to_pipeline_email(row)
    result = extract_email(pipeline_email, _attachment_texts(session, row.id))
    ext = result.extraction

    # Optional LLM fallback - only genuinely ambiguous free-prose funnels.
    funnel_method = "rule_based"
    if (
        settings.llm_enabled
        and ext.category == Category.SHORTLIST
        and not ext.students
        and not ext.funnel_counts
    ):
        llm_rows = extract_funnel_counts(settings, row.subject, row.body_text)
        if llm_rows:
            ext.funnel_counts = [
                FunnelCount(
                    stage=item["round_name"],
                    count=item["count"],
                    sentence=item.get("evidence", ""),
                )
                for item in llm_rows
            ]
            funnel_method = "llm"

    taxonomy = classify_taxonomy(ext, subject=row.subject, body=row.body_text)

    # ------------------------------------------------------------------ #
    # A dedup copy reports the SAME message its canonical already owns.
    # _link_cluster above has just re-decided which member of the subject +
    # sender cluster is canonical, and that decision is honoured here rather
    # than re-derived: letting every copy write its own offer re-counted all
    # nine duplicate mails (126 inflated offer_students), and for
    # "Fwd: Infosys Niche Roles" the copy's 53 students were a strict subset
    # of the canonical's 73.  Lossless by construction - every roll of every
    # copy already exists under its canonical - so the copy contributes its
    # classification and nothing else.  The delete still runs because an
    # earlier run may have written rows before this rule existed.
    # ------------------------------------------------------------------ #
    if row.dedup_of:
        _delete_derived(session, row.id)
        signals = list(taxonomy.signals)
        row.classification = taxonomy.category
        row.classification_confidence = taxonomy.confidence
        row.classification_signals = signals[:40]
        row.classification_method = METHOD_DEDUP_COPY
        return {
            "category": taxonomy.category,
            "rows": dict(_EMPTY_ROWS),
            "signals": signals,
            "method": METHOD_DEDUP_COPY,
            "llm_unavailable": False,
        }

    # ------------------------------------------------------------------ #
    # Hybrid layer: the LLM is authoritative ONLY for final-selection
    # candidates.  Everything else keeps the deterministic-only path.
    # ------------------------------------------------------------------ #
    candidate = is_final_selection_candidate(
        ext, taxonomy.category, subject=row.subject, body=row.body_text
    )
    llm_call = None
    llm_error: Optional[str] = None
    if candidate and settings.hybrid.enabled:
        try:
            llm_call = get_service(settings.hybrid).extract(
                subject=row.subject, body=row.body_text
            )
        except LLMUnavailable as exc:
            llm_error = exc.reason
            log_event(
                log,
                "process.llm_unavailable",
                level=logging.WARNING,
                email_id=row.id,
                reason=exc.reason[:200],
            )

    llm_final = llm_call is not None and llm_call.extraction.is_final()
    llm_suppress = llm_call is not None and not llm_final

    if not candidate:
        method = "rule_based"
    elif llm_call is not None:
        method = "llm"
    elif llm_error is not None:
        method = METHOD_RULE_FALLBACK
    else:
        # candidate, but the hybrid layer is switched off -> rules only
        method = "rule_based"

    det_statuses = deterministic_statuses(ext, row.subject)
    llm_company = llm_call.extraction.company if llm_call else None

    _delete_derived(session, row.id)  # idempotent: rebuild from scratch

    company_id = resolve_company_id(session, ext, llm_company)
    counts = dict(_EMPTY_ROWS)
    shortlist: Optional[ShortlistEvent] = None

    if llm_final:
        # LLM authoritative: the model's student list IS the offer list.
        offer, offer_students = build_llm_offer(
            llm_call.extraction,
            email_id=row.id,
            company_id=company_id,
            subject=row.subject,
            body=row.body_text,
            ext=ext,
            method=method,
        )
        offer_students = _drop_repeated_students(
            session, row, company_id, offer.role, offer_students
        )
        session.add(offer)
        session.flush()
        for student in offer_students:
            student.offer_id = offer.id
            session.add(student)
        counts["offers"] = 1
        counts["offer_students"] = len(offer_students)

    elif ext.category == Category.OFFER and llm_suppress:
        # LLM said NOT_FINAL_SELECTION / UNCERTAIN: no offer row at all, so
        # no FINAL_SELECTED/OFFERED record can be produced from this email.
        pass

    elif ext.category == Category.OFFER:
        # Deterministic offer kept: hybrid disabled, or every LLM account
        # failed (method already marks it ``rule_based_fallback``).
        offer, offer_students = build_offer(
            ext,
            email_id=row.id,
            company_id=company_id,
            subject=row.subject,
            body=row.body_text,
        )
        offer_students = _drop_repeated_students(
            session, row, company_id, offer.role, offer_students
        )
        session.add(offer)
        session.flush()
        for student in offer_students:
            student.offer_id = offer.id
            session.add(student)
        counts["offers"] = 1
        counts["offer_students"] = len(offer_students)

    elif ext.category == Category.SHORTLIST:
        shortlist, shortlist_students, funnels = build_shortlist(
            ext,
            email_id=row.id,
            company_id=company_id,
            subject=row.subject,
            body=row.body_text,
            funnel_method=funnel_method,
        )
        session.add(shortlist)
        session.flush()
        for student in shortlist_students:
            student.shortlist_event_id = shortlist.id
            session.add(student)
        for funnel in funnels:
            session.add(funnel)
        counts["shortlist_events"] = 1
        counts["shortlist_students"] = len(shortlist_students)
        counts["funnel_counts"] = len(funnels)

    elif ext.category == Category.OPPORTUNITY:
        opportunity = build_opportunity(
            ext,
            email_id=row.id,
            company_id=company_id,
            subject=row.subject,
            body=row.body_text,
            event_type=taxonomy.category,
            is_revision_of=row.revision_of,
        )
        session.add(opportunity)
        counts["opportunities"] = 1

    if llm_final:
        events = build_llm_events(
            llm_call.extraction,
            email_id=row.id,
            company_id=company_id,
            subject=row.subject,
            received_at=row.received_at,
            method=method,
        )
    elif ext.category == Category.OFFER and llm_suppress:
        events = []  # the fix: suppressed rows never reach the timeline
    else:
        events = build_events(
            ext,
            email_id=row.id,
            company_id=company_id,
            subject=row.subject,
            received_at=row.received_at,
            shortlist=shortlist,
        )
    for event in events:
        session.add(event)
    counts["student_placement_events"] = len(events)

    # ------------------------------------------------------------------ #
    # Classification: the LLM verdict wins for candidates; the deterministic
    # label survives as an audit signal either way.
    # ------------------------------------------------------------------ #
    category = taxonomy.category
    confidence = taxonomy.confidence
    if llm_final:
        category = "FINAL_SELECTION"
        confidence = llm_call.extraction.confidence
    elif llm_suppress and taxonomy.category == "FINAL_SELECTION":
        if llm_call.extraction.email_type == "NOT_FINAL_SELECTION":
            # Explicit verdict: this is not a final-selection email.
            category = "UNKNOWN"
            confidence = llm_call.extraction.confidence
        # UNCERTAIN keeps the deterministic label (no records either way).

    signals = list(taxonomy.signals)
    if candidate:
        # Audit trail only exists for emails the LLM was asked about - the
        # deterministic-only path keeps its signals byte-for-byte unchanged.
        signals += audit_signals(
            det_category=taxonomy.category,
            det_offer_rows=len(ext.students) if ext.category == Category.OFFER else 0,
            det_statuses=det_statuses,
            call=llm_call,
            error=llm_error,
            method=method,
            low_confidence=bool(
                llm_call is not None
                and llm_call.extraction.confidence < settings.hybrid.low_confidence
            ),
            written_offers=counts["offers"],
            written_events=counts["student_placement_events"],
        )

    row.classification = category
    row.classification_confidence = confidence
    row.classification_signals = signals[:40]
    row.classification_method = method

    return {
        "category": category,
        "rows": counts,
        "signals": signals,
        "method": method,
        "llm_unavailable": llm_error is not None,
    }


def process_one(session: Session, email_id: str, settings: Settings) -> dict:
    """Process a single email with full error isolation (never raises for
    extraction failures; raises :class:`LookupError` only when missing)."""
    row = session.get(Email, email_id)
    if row is None:
        raise LookupError(f"email {email_id} not found")

    row.processing_status = EmailStatus.PROCESSING
    row.error_message = None
    session.commit()

    try:
        outcome = _extract_and_store(session, row, settings)
        if outcome.get("llm_unavailable"):
            # Deterministic rows were kept (method=rule_based_fallback). The
            # email may go back to PENDING - but only while its bounded LLM
            # retry budget lasts, and never more often than the backoff says.
            attempts = (row.retry_count or 0) + 1
            row.retry_count = attempts
            retry_max = int(settings.llm_retry_max)
            backoff = int(settings.llm_retry_backoff_seconds)
            # ``<= 0`` is documented as "do not retry", so it must publish at
            # once. Written out explicitly: the tempting ``retry_max > 0 and
            # attempts >= retry_max`` reads like a guard but silently turns an
            # opt-out into an unbounded retry loop - the exact thing this
            # budget exists to make impossible.
            exhausted = retry_max <= 0 or attempts >= retry_max
            next_retry_at: Optional[datetime] = None

            if exhausted:
                # Budget spent. The deterministic result is already written and
                # published, so failing the row would destroy valid data and
                # leaving it PENDING would retry forever. Publish it and keep
                # the explicit reason LLM enrichment never completed.
                row.processing_status = EmailStatus.PROCESSED
                row.error_message = (
                    f"{LLM_BUDGET_EXHAUSTED_PREFIX} after {attempts} attempts "
                    f"(LLM_RETRY_MAX={retry_max}) - deterministic rule-based "
                    "result published"
                )[:2000]
            else:
                row.processing_status = EmailStatus.PENDING
                row.error_message = LLM_REQUEUE_MESSAGE[:2000]
                if backoff > 0:
                    next_retry_at = datetime.now(timezone.utc) + timedelta(
                        seconds=backoff
                    )
            session.commit()

            log_event(
                log,
                "llm.retry_exhausted" if exhausted else "llm.retry_scheduled",
                level=logging.WARNING if exhausted else logging.INFO,
                email_id=row.id,
                retry_count=attempts,
                retry_max=retry_max,
                next_retry_at=next_retry_at.isoformat() if next_retry_at else None,
                providers=_provider_note(settings),
                final_action=(
                    "published_rule_based" if exhausted else "retry_pending"
                ),
            )
            requeued = not exhausted
        else:
            row.processing_status = EmailStatus.PROCESSED
            row.error_message = None
            requeued = False
        session.commit()
        log_event(
            log,
            "process.email",
            email_id=row.id,
            category=outcome["category"],
            rows=sum(outcome["rows"].values()),
            method=outcome.get("method"),
            requeued=requeued,
        )
        return {
            "email_id": row.id,
            "gmail_message_id": row.gmail_message_id,
            "status": row.processing_status,
            "category": outcome["category"],
            "error": None,
            "rows_written": outcome["rows"],
            "method": outcome.get("method"),
            "requeued": requeued,
            "llm_retry_exhausted": bool(
                outcome.get("llm_unavailable") and not requeued
            ),
        }
    except Exception as exc:
        session.rollback()
        fresh = session.get(Email, email_id)
        if fresh is not None:
            fresh.processing_status = EmailStatus.FAILED
            fresh.error_message = f"{type(exc).__name__}: {exc}"[:2000]
            fresh.retry_count = (fresh.retry_count or 0) + 1
            session.commit()
        log_event(
            log,
            "process.email_failed",
            level=logging.WARNING,
            email_id=email_id,
            subject=(row.subject or "")[:120],
            error=type(exc).__name__,
            detail=str(exc)[:400],
        )
        return {
            "email_id": email_id,
            "gmail_message_id": row.gmail_message_id,
            "status": EmailStatus.FAILED,
            "category": None,
            "error": f"{type(exc).__name__}: {exc}"[:400],
            "rows_written": {},
        }


def run_processing(
    *, session_factory, handle, payload, settings: Settings
) -> dict:
    """Process the PENDING queue (oldest first, optional ``limit``)."""
    started = time.perf_counter()
    session = session_factory()
    stats: dict = {
        "total_pending": 0,
        "processed": 0,
        "succeeded": 0,
        "failed": 0,
        "requeued_for_llm_retry": 0,
        "llm_retry_exhausted": 0,
        "llm_pending_in_backoff": 0,
        "llm_providers_skipped": 0,
        "recovered_stale": 0,
        "by_category": {},
        "rows_written": dict(_EMPTY_ROWS),
    }
    try:
        # Crash recovery: nothing can legitimately be PROCESSING right now
        # (JobRunner allows only one processing run at a time).
        recovered = session.execute(
            update(Email)
            .where(Email.processing_status == EmailStatus.PROCESSING)
            .values(processing_status=EmailStatus.PENDING)
        )
        session.commit()
        recovered_rows = int(recovered.rowcount or 0)
        if recovered_rows:
            # A previous run died mid-email; make that visible rather than
            # silently resurrecting rows on every cycle.
            stats["recovered_stale"] = recovered_rows
            log_event(
                log,
                "watcher.recovered",
                rows=recovered_rows,
                detail="stale PROCESSING rows reset to PENDING",
            )

        # ---- eligibility gate: backoff, then provider health --------------
        health = providers_health(settings.hybrid)
        hybrid_on = bool(settings.hybrid.enabled)
        backoff = int(settings.llm_retry_backoff_seconds) if hybrid_on else 0
        requeue_total = 0
        retryable = 0
        if hybrid_on:
            requeue_total = email_repo.count_llm_requeue_pending(session)
            retryable = email_repo.count_llm_requeue_retryable(session, backoff)
            stats["llm_pending_in_backoff"] = max(0, requeue_total - retryable)

        # Every account cooling down -> the outcome of another attempt is
        # already known, so do not walk each PENDING email through extraction
        # again. Fresh mail still runs (it has to, to get its deterministic
        # rows written); only rows already waiting on the LLM are held back.
        skip_requeue = bool(
            hybrid_on
            and health.get("known")
            and health.get("enabled")
            and not health.get("eligible")
        )
        if skip_requeue and retryable:
            stats["llm_providers_skipped"] = retryable
            _log_providers_unavailable(settings, health, retryable)

        ids = email_repo.pending_ids(
            session,
            payload.limit,
            llm_retry_backoff_seconds=backoff,
            skip_llm_requeue=skip_requeue,
        )
        stats["total_pending"] = len(ids)
        log_event(
            log,
            "process.started",
            total_pending=len(ids),
            llm_requeue=requeue_total,
            llm_in_backoff=stats["llm_pending_in_backoff"],
            llm_providers_skipped=stats["llm_providers_skipped"],
            providers_known=bool(health.get("known")),
            providers_eligible=health.get("eligible") or [],
        )
        if hybrid_on:
            _alert_long_pending(session, settings)
        handle.update(message="processing queued", total_pending=len(ids))

        for index, email_id in enumerate(ids, 1):
            outcome = process_one(session, email_id, settings)
            stats["processed"] += 1
            if outcome.get("llm_retry_exhausted"):
                stats["llm_retry_exhausted"] += 1
            if outcome.get("requeued"):
                # Deterministic fallback written; retried next run.
                stats["succeeded"] += 1
                stats["requeued_for_llm_retry"] += 1
                category = outcome["category"] or "UNKNOWN"
                stats["by_category"][category] = (
                    stats["by_category"].get(category, 0) + 1
                )
                for key, value in outcome["rows_written"].items():
                    stats["rows_written"][key] = (
                        stats["rows_written"].get(key, 0) + value
                    )
            elif outcome["status"] == EmailStatus.PROCESSED:
                stats["succeeded"] += 1
                category = outcome["category"] or "UNKNOWN"
                stats["by_category"][category] = (
                    stats["by_category"].get(category, 0) + 1
                )
                for key, value in outcome["rows_written"].items():
                    stats["rows_written"][key] = (
                        stats["rows_written"].get(key, 0) + value
                    )
            else:
                stats["failed"] += 1
            handle.update(
                message=f"processing {index}/{len(ids)}",
                processed=stats["processed"],
                succeeded=stats["succeeded"],
                failed=stats["failed"],
            )
    finally:
        session.close()

    stats["seconds"] = round(time.perf_counter() - started, 3)
    stats["finished_at"] = datetime.now(timezone.utc)
    # Router counters (calls, failovers, tokens) for the run's own report.
    if settings.hybrid.enabled:
        stats["llm"] = stats_snapshot()
    log_event(
        log,
        "process.completed",
        seconds=stats["seconds"],
        total_pending=stats["total_pending"],
        processed=stats["processed"],
        succeeded=stats["succeeded"],
        failed=stats["failed"],
        requeued=stats["requeued_for_llm_retry"],
        llm_retry_exhausted=stats["llm_retry_exhausted"],
        llm_in_backoff=stats["llm_pending_in_backoff"],
        llm_providers_skipped=stats["llm_providers_skipped"],
        recovered_stale=stats["recovered_stale"],
        by_category=stats["by_category"],
        rows_written=stats["rows_written"],
        llm=stats.get("llm"),
    )
    return stats
