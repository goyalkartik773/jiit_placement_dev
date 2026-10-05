import type { MouseEvent } from 'react';
import { Icon } from '../../common/Icon/Icon';
import { IconBadge } from '../../ui/IconBadge/IconBadge';
import type { EmailNotice } from '../../../types/dashboard.types';
import { deadlineInfo, formatDate, formatDateTime } from '../../../utils/format';
import { stripEmphasis, stripQuotedHistory } from '../../../utils/highlight';
import {
  classificationCueOf,
  classificationLabelOf,
  type NoticeMarks,
} from '../NoticeRow/NoticeRow';
import './EmailNoticeCard.scss';

interface EmailNoticeCardProps {
  notice: EmailNotice;
  marks: NoticeMarks;
  /** Opens the reading overlay; passes the button so focus returns to it. */
  onOpen: (id: string, trigger: HTMLElement) => void;
}

/**
 * One parsed placement email as a CARD, built to the same shape as the
 * Superset notice card so the two notice screens read as one product:
 *
 *   head    classification tile + label + company + deadline, with the
 *           triage marks (unread dot, star, archive, paperclip, revised)
 *           pushed to the right where flags belong
 *   title   the subject, at the size a title earns — 19px/800, not the
 *           14px a skimming row would give it
 *   body    two lines of what the email actually said, which is the whole
 *           reason a card beats a subject-only list
 *   meta    received date · sender · how many students it names, then the
 *           one control that matters: READ MORE
 *
 * The overlay — not an inline disclosure — is where the full email opens,
 * because a shortlist mail with 1,200 students cannot be expanded inside a
 * list you are still trying to skim.
 *
 * `onOpen` receives the button so the dialog can hand focus back to it on
 * close; without that the reader lands at the top of the document after
 * every notice.
 */
export function EmailNoticeCard({ notice, marks, onOpen }: EmailNoticeCardProps) {
  const cue = classificationCueOf(notice.classification);
  const label = (notice.classificationlabel ?? '').trim() || classificationLabelOf(notice.classification);
  const deadline = deadlineInfo(notice.deadline);
  // The teaser is one line, so it gets the same tidying the reading pane
  // gives the body: emphasis markers are unwrapped, and a snippet that is
  // mostly somebody quoted at length is cut back to whatever this notice
  // actually said. Renders as nothing when nothing is left.
  const lead = stripQuotedHistory(stripEmphasis(notice.headline || notice.snippet || ''));

  const open = (event: MouseEvent<HTMLButtonElement>) => onOpen(notice.id, event.currentTarget);

  return (
    <article className="encard">
      <div className="encard__head">
        <IconBadge icon={cue.icon} tone={cue.tone} size={34} iconSize={16} className="encard__badge" />

        <span className="encard__class">{label}</span>

        {notice.company ? <span className="encard__company">{notice.company}</span> : null}

        {deadline ? (
          <span className={`encard__deadline${deadline.urgent ? ' is-urgent' : ''}`} title={notice.deadline ?? undefined}>
            <Icon name="calendar" size={12} />
            {deadline.text}
          </span>
        ) : null}

        <span className="encard__flags">
          {marks.unread ? <span className="encard__dot" title="Unread" /> : null}
          {marks.starred ? <Icon name="star" size={13} className="encard__flag encard__flag--star" /> : null}
          {marks.archived ? <Icon name="archive" size={13} className="encard__flag" /> : null}
          {notice.hasattachments ? <Icon name="paperclip" size={13} className="encard__flag" /> : null}
          {notice.isrevision ? <span className="encard__revised" title="Revised">R</span> : null}
        </span>
      </div>

      {/* Content, not a control: the disclosure is the "Read more" button
          in the meta line, exactly as the Superset card has it. */}
      <h3 className="encard__subject">
        {marks.unread ? <span className="sr-only">Unread. </span> : null}
        {notice.subject}
      </h3>

      {lead ? <p className="encard__snippet">{lead}</p> : null}

      <div className="encard__meta">
        <span className="encard__when" title={`Received ${formatDateTime(notice.receivedat)}`}>
          Received {formatDate(notice.receivedat)}
        </span>

        {notice.sender || notice.senderemail ? (
          <>
            <span className="encard__sep" aria-hidden="true">·</span>
            <span className="encard__sender">{notice.sender || notice.senderemail}</span>
          </>
        ) : null}

        {notice.studentcount && notice.studentcount > 0 ? (
          <span className="encard__students">
            <Icon name="users" size={12} />
            {notice.studentcount.toLocaleString('en-IN')} students
          </span>
        ) : null}

        <button type="button" className="encard__read" onClick={open}>
          Read more
        </button>
      </div>
    </article>
  );
}
