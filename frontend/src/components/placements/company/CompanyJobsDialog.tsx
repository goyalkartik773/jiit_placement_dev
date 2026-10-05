import { useRef } from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { Badge, statusTone } from '../../common/Badge/Badge';
import { Icon } from '../../common/Icon/Icon';
import { CtcChip } from '../../common/CtcChip/CtcChip';
import { useDialogFocus } from '../../common/Dialog/useDialogFocus';
import type { CompanyJob } from '../../../types/dashboard.types';
import { formatDate } from '../../../utils/format';
import './CompanyJobsDialog.scss';

interface CompanyJobsDialogProps {
  company: string;
  jobs: CompanyJob[];
  trigger: HTMLElement | null;
  onClose: () => void;
}

/**
 * The secondary route out of the company page: what this company actually
 * posted, and a link to each posting.
 *
 * It is a DIALOG rather than a section because job listings are explicitly
 * not part of this page's information architecture — the overview answers
 * "how is this company hiring", and each job's own detail page already owns
 * the description, criteria, documents and process. Keeping the list behind
 * one secondary button preserves job-detail navigation without putting a
 * second, worse copy of it on the analytics screen.
 *
 * Focus, Escape and the Tab trap come from the shared `useDialogFocus`.
 */
export function CompanyJobsDialog({ company, jobs, trigger, onClose }: CompanyJobsDialogProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  useDialogFocus({ panelRef, onClose, trigger });

  return createPortal(
    <div className="co-jobs">
      <button type="button" className="co-jobs__scrim" aria-label="Close" onClick={onClose} />

      <div
        className="co-jobs__panel"
        role="dialog"
        aria-modal="true"
        aria-label={`Job listings at ${company}`}
        ref={panelRef}
        tabIndex={-1}
      >
        <header className="co-jobs__head">
          <div>
            <p className="co-jobs__eyebrow">Job listings</p>
            <h2 className="co-jobs__title">{company}</h2>
            <p className="co-jobs__meta">
              {jobs.length} posting{jobs.length === 1 ? '' : 's'} on record
            </p>
          </div>
          <button type="button" className="co-jobs__close" aria-label="Close" onClick={onClose}>
            <Icon name="x" size={17} />
          </button>
        </header>

        {jobs.length === 0 ? (
          <p className="co-jobs__empty">No job listings are attached to this company.</p>
        ) : (
          <ul className="co-jobs__list">
            {jobs.map((job) => (
              <li className="co-jobs__row" key={job.id}>
                <div className="co-jobs__main">
                  <Link className="co-jobs__title-link" to={`/jobs/${job.id}`}>
                    {job.jobprofile}
                  </Link>
                  <span className="co-jobs__facts">
                    <CtcChip package={job.package} packageinfo={job.packageinfo} />
                    <Badge tone={statusTone(job.status)}>{job.status}</Badge>
                    {job.location ? (
                      <span className="co-jobs__fact">
                        <Icon name="pin" size={13} />
                        {job.location}
                      </span>
                    ) : null}
                    <span className="co-jobs__fact">
                      <Icon name="calendar" size={13} />
                      {job.deadline ? `Closes ${formatDate(job.deadline)}` : 'No deadline listed'}
                    </span>
                  </span>
                </div>

                <Link className="co-jobs__open" to={`/jobs/${job.id}`} aria-label={`Open ${job.jobprofile}`}>
                  <Icon name="chevron-right" size={16} />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>,
    document.body,
  );
}
