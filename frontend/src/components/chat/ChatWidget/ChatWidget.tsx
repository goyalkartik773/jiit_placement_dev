import { useCallback, useEffect, useRef, useState } from 'react';
import type { KeyboardEvent as ReactKeyboardEvent } from 'react';
import { Link } from 'react-router-dom';
import { Icon } from '../../common/Icon/Icon';
import { Badge, type BadgeTone } from '../../common/Badge/Badge';
import { askChat } from '../../../services/chatService';
import { ApiError } from '../../../services/apiClient';
import { downloadChatDocument, openChatDocument, parseChatDocumentUrl } from '../../../services/documentService';
import type { ChatAnswer, ChatSource } from '../../../types/chat.types';
import './ChatWidget.scss';

/**
 * Floating chat widget for the grounded placement chatbot.
 *
 * Grounding rules the UI enforces (the backend already guarantees them; the
 * widget must not weaken them):
 *   - every bot answer is rendered WITH its kind badge (Verified / Partial /
 *     Unavailable / Ambiguous / Unsupported), so a non-verified answer can
 *     never masquerade as a fact;
 *   - sources are shown as real links into the site (never rewritten text) and
 *     document links only ever OPEN/DOWNLOAD the existing endpoint — the chat
 *     never claims to know a document's contents;
 *   - freshness is surfaced when the backend reports it, so an answer is never
 *     presented as newer than the records behind it.
 *
 * The widget is mounted once in the public `MainLayout`; it is a fixed
 * overlay and does not affect page layout.
 */

const MAX_MESSAGE_LENGTH = 2000; // mirrors Chatbot:MaxMessageLength default

/** Answer kind -> badge tone. Colour carries the honesty contract. */
const KIND_TONES: Record<string, BadgeTone> = {
  Verified: 'success',
  Partial: 'warning',
  Unavailable: 'danger',
  Ambiguous: 'info',
  Unsupported: 'neutral',
};

interface ThreadEntry {
  id: number;
  role: 'user' | 'bot' | 'error';
  text: string;
  answer?: ChatAnswer;
}

/** Formats a backend timestamp for the freshness line; empty when unusable. */
function formatStamp(value: string | undefined): string {
  if (!value) return '';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : date.toLocaleString();
}

/** One-truth freshness line built only from fields the backend actually sent. */
function freshnessLine(freshness: ChatAnswer['Freshness']): string {
  if (!freshness) return '';
  const parts: string[] = [];
  const fetched = formatStamp(freshness.FetchedAt);
  if (fetched) parts.push(`Fetched ${fetched}`);
  const posted = formatStamp(freshness.JobsPostedThrough);
  if (posted) parts.push(`jobs posted through ${posted}`);
  const updated = formatStamp(freshness.JobsUpdatedThrough);
  if (updated) parts.push(`updated through ${updated}`);
  const range = freshness.PlacementDataRange;
  if (range) parts.push(`placement data ${range}`);
  const generated = formatStamp(freshness.StatsGeneratedAt);
  if (generated) parts.push(`stats generated ${generated}`);
  return parts.join(' · ');
}

/** A source link: internal routes navigate in-app, documents open/download. */
function SourceRow({ source, onError }: { source: ChatSource; onError: (message: string) => void }) {
  const url = source.Url ?? '';
  const isDocument = source.Type === 'document' && parseChatDocumentUrl(url) !== null;
  const isInternal = url.startsWith('/') && !isDocument;

  async function act(kind: 'open' | 'download') {
    try {
      if (kind === 'open') await openChatDocument(url);
      else await downloadChatDocument(url, source.Label);
    } catch (error) {
      onError(error instanceof ApiError ? error.message : 'The document could not be retrieved.');
    }
  }

  return (
    <div className="chat-widget__source">
      <Icon name={isDocument ? 'file' : 'external-link'} size={14} />
      {isInternal ? (
        <Link className="chat-widget__source-label" to={url} title={source.Label}>
          {source.Label}
        </Link>
      ) : isDocument ? (
        <span className="chat-widget__source-label" title={source.Label}>
          {source.Label}
        </span>
      ) : (
        <a className="chat-widget__source-label" href={url || undefined} title={source.Label}>
          {source.Label}
        </a>
      )}
      {isDocument ? (
        <span className="chat-widget__source-actions">
          <button type="button" className="chat-widget__source-action" onClick={() => void act('open')}>
            Open
          </button>
          <button type="button" className="chat-widget__source-action" onClick={() => void act('download')}>
            Download
          </button>
        </span>
      ) : null}
      {source.AsOf ? <span className="chat-widget__source-meta">{source.AsOf.slice(0, 10)}</span> : null}
    </div>
  );
}

/** One bot card: kind badge, answer text, notes, sources, freshness. */

type DetailBlock = { bullet: boolean; lines: string[] };

/** Groups detail lines into bullet lists and plain paragraphs. */
function groupDetails(lines: string[]): DetailBlock[] {
  const blocks: DetailBlock[] = [];
  for (const line of lines) {
    const isBullet = /^\s*[-•]\s+/.test(line);
    const text = line.replace(/^\s*[-•]\s+/, '').trim();
    const last = blocks[blocks.length - 1];
    if (last && last.bullet === isBullet) last.lines.push(text);
    else blocks.push({ bullet: isBullet, lines: [text] });
  }
  return blocks;
}

/** Detail lines shown before a "Show more" toggle takes over. */
const COLLAPSE_AFTER = 8;

/**
 * Structured answer rendering: the lead summary (everything before the first
 * bullet) is always visible; the record-by-record detail below it collapses
 * behind a toggle once it gets long, so the card stays scannable without
 * hiding the evidence. No fake streaming — the text renders exactly once,
 * fully, as the backend computed it.
 */
function AnswerBody({ text }: { text: string }) {
  const [expanded, setExpanded] = useState(false);
  const lines = text.split(/\r?\n/);
  const firstBullet = lines.findIndex((line) => /^\s*[-•]\s+/.test(line));
  const summary = (firstBullet >= 0 ? lines.slice(0, firstBullet).join('\n') : text).trim();
  const detailLines =
    firstBullet >= 0
      ? lines
          .slice(firstBullet)
          .map((line) => line.trim())
          .filter((line) => line.length > 0)
      : [];
  // Without a lead paragraph there is nothing to collapse "to" — show inline.
  const collapsible = summary.length > 0 && detailLines.length > COLLAPSE_AFTER;
  const shown = collapsible && !expanded ? [] : detailLines;

  return (
    <div className="chat-widget__answer">
      {summary.length > 0 ? <p className="chat-widget__bot-text">{summary}</p> : null}
      {shown.length > 0
        ? groupDetails(shown).map((block, index) =>
            block.bullet ? (
              <ul key={index} className="chat-widget__detail-list">
                {block.lines.map((line, lineIndex) => (
                  <li key={`${lineIndex}-${line}`}>{line}</li>
                ))}
              </ul>
            ) : (
              <div key={index} className="chat-widget__detail-text">
                {block.lines.join(' ')}
              </div>
            ),
          )
        : null}
      {collapsible ? (
        <button
          type="button"
          className="chat-widget__toggle"
          aria-expanded={expanded}
          onClick={() => setExpanded((value) => !value)}
        >
          {expanded ? 'Show less' : `Show ${detailLines.length} more lines`}
        </button>
      ) : null}
    </div>
  );
}

/** Follow-up chips only where a next question actually helps. */
function followUpsOf(answer: ChatAnswer): string[] {
  if (answer.Kind !== 'Ambiguous' && answer.Kind !== 'Unavailable') return [];
  return [...new Set(answer.SuggestedPrompts)].slice(0, 4);
}

function BotCard({
  answer,
  onError,
  onPickPrompt,
}: {
  answer: ChatAnswer;
  onError: (message: string) => void;
  onPickPrompt: (prompt: string) => void;
}) {
  const freshness = freshnessLine(answer.Freshness);
  const [copied, setCopied] = useState(false);
  const followUps = followUpsOf(answer);

  async function copyAnswer() {
    try {
      await navigator.clipboard.writeText(answer.Text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard permissions unavailable — degrade silently; the text stays
      // selectable in the bubble.
    }
  }

  return (
    <div className="chat-widget__bot">
      <div className="chat-widget__bot-top">
        <Badge tone={KIND_TONES[answer.Kind] ?? 'neutral'}>{answer.Kind}</Badge>
        <button
          type="button"
          className="chat-widget__tool"
          aria-label={copied ? 'Answer copied to clipboard' : 'Copy this answer'}
          onClick={() => void copyAnswer()}
        >
          <Icon name={copied ? 'check-circle' : 'copy'} size={13} />
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>

      <AnswerBody text={answer.Text} />

      {answer.Notes.length > 0 ? (
        <div>
          <div className="chat-widget__section-label">Notes</div>
          <ul className="chat-widget__notes">
            {answer.Notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {answer.Clarifications.length > 0 ? (
        <div>
          <div className="chat-widget__section-label">Needs clarification</div>
          <ul className="chat-widget__clarifications">
            {answer.Clarifications.map((question) => (
              <li key={question}>{question}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {answer.Sources.length > 0 ? (
        <div>
          <div className="chat-widget__section-label">Sources</div>
          <div className="chat-widget__sources">
            {answer.Sources.map((source, index) => (
              <SourceRow key={`${source.Type}-${source.Label}-${index}`} source={source} onError={onError} />
            ))}
          </div>
        </div>
      ) : null}

      {freshness ? <div className="chat-widget__freshness">{freshness}</div> : null}

      {followUps.length > 0 ? (
        <div>
          <div className="chat-widget__section-label">Try instead</div>
          <div className="chat-widget__prompts">
            {followUps.map((prompt) => (
              <button
                key={prompt}
                type="button"
                className="chat-widget__prompt"
                onClick={() => onPickPrompt(prompt)}
              >
                {prompt}
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

/** Seed prompts shown before the first question (what the bot can answer). */
const SEED_PROMPTS = [
  'Which companies are currently hiring?',
  'Am I eligible for Amazon?',
  'How many students did Amazon select?',
  'What is the package and deadline for Infosys?',
  'Show jobs with a package above 10 LPA.',
];

export function ChatWidget() {
  const [open, setOpen] = useState(false);
  const [entries, setEntries] = useState<ThreadEntry[]>([]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const nextId = useRef(1);
  const threadRef = useRef<HTMLDivElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  // Aborting an in-flight ask when the panel closes would drop the answer;
  // the request is left to finish so a re-open still shows it.
  const abortRef = useRef<AbortController | null>(null);

  // Keep the newest entry in view.
  useEffect(() => {
    const thread = threadRef.current;
    if (thread) thread.scrollTop = thread.scrollHeight;
  }, [entries, busy, open]);

  // Focus follows the panel: composer when it opens, launcher when it closes.
  const wasOpen = useRef(false);
  useEffect(() => {
    if (open) {
      wasOpen.current = true;
      inputRef.current?.focus();
      return;
    }
    if (!wasOpen.current) return;
    wasOpen.current = false;
    launcherRef.current?.focus();
  }, [open]);

  // Do not leak an in-flight request on unmount.
  useEffect(() => () => abortRef.current?.abort(), []);

  const pushError = useCallback((message: string) => {
    setEntries((prev) => [...prev, { id: nextId.current++, role: 'error', text: message }]);
  }, []);

  // The last question actually asked — what "Try again" re-sends after a
  // transport failure (the server's honest error bubble stays in the thread
  // until the retry replaces it).
  const lastUserRef = useRef<string | null>(null);

  const send = useCallback(
    async (raw: string, options?: { retry?: boolean }) => {
      const message = raw.trim();
      if (!message || busy) return;

      if (options?.retry) {
        // Keep the original user bubble; only the failed attempt is dropped.
        setEntries((prev) => {
          const next = [...prev];
          while (next.length > 0 && next[next.length - 1].role === 'error') next.pop();
          return next;
        });
      } else {
        setDraft('');
        setEntries((prev) => [...prev, { id: nextId.current++, role: 'user', text: message }]);
      }
      lastUserRef.current = message;

      setBusy(true);
      const controller = new AbortController();
      abortRef.current = controller;
      try {
        const answer = await askChat({ Message: message }, controller.signal);
        setEntries((prev) => [...prev, { id: nextId.current++, role: 'bot', text: answer.Text, answer }]);
      } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') return;
        // ApiError already carries the server's honest message (rate limit,
        // disabled bot, timeout); anything else is a transport failure.
        pushError(error instanceof ApiError ? error.message : 'Could not reach the chatbot. Please try again.');
      } finally {
        abortRef.current = null;
        setBusy(false);
      }
    },
    [busy, pushError],
  );

  const retryLast = useCallback(() => {
    const message = lastUserRef.current;
    if (message) void send(message, { retry: true });
  }, [send]);

  function onComposerKeyDown(event: ReactKeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      void send(draft);
    }
    if (event.key === 'Escape') setOpen(false);
  }

  return (
    <div className="chat-widget">
      {open ? (
        <div className="chat-widget__panel" role="dialog" aria-label="Placement chatbot">
          <div className="chat-widget__head">
            <Icon name="message" size={20} />
            <div className="chat-widget__head-title">
              <strong>Placement assistant</strong>
              <span>Answers come from this site&rsquo;s placement records only.</span>
            </div>
            <button type="button" className="chat-widget__close" aria-label="Close chat" onClick={() => setOpen(false)}>
              <Icon name="x" size={16} />
            </button>
          </div>

          <div className="chat-widget__thread" ref={threadRef} aria-live="polite" aria-busy={busy}>
            {entries.length === 0 ? (
              <div className="chat-widget__bot">
                <p className="chat-widget__bot-text">
                  Ask about jobs, eligibility, packages, deadlines, selection counts, notices or placed students.
                  Every answer is checked against the site&rsquo;s records — if something cannot be verified, the
                  bot says so instead of guessing.
                </p>
                <div className="chat-widget__prompts">
                  {SEED_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      className="chat-widget__prompt"
                      onClick={() => void send(prompt)}
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}

            {entries.map((entry) =>
              entry.role === 'user' ? (
                <div key={entry.id} className="chat-widget__user">
                  {entry.text}
                </div>
              ) : entry.role === 'bot' && entry.answer ? (
                <BotCard
                  key={entry.id}
                  answer={entry.answer}
                  onError={pushError}
                  onPickPrompt={(prompt) => void send(prompt)}
                />
              ) : (
                <div key={entry.id} className="chat-widget__error" role="alert">
                  <span className="chat-widget__error-text">{entry.text}</span>
                  <button
                    type="button"
                    className="chat-widget__retry"
                    aria-label="Try the last question again"
                    disabled={busy}
                    onClick={retryLast}
                  >
                    <Icon name="refresh" size={13} />
                    Try again
                  </button>
                </div>
              ),
            )}

            {busy ? (
              <div className="chat-widget__pending" role="status" aria-label="Checking the records">
                <i />
                <i />
                <i />
              </div>
            ) : null}
          </div>

          <div className="chat-widget__composer">
            <textarea
              ref={inputRef}
              className="chat-widget__input"
              rows={1}
              value={draft}
              maxLength={MAX_MESSAGE_LENGTH}
              placeholder="Ask a placement question…"
              aria-label="Your question"
              disabled={busy}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={onComposerKeyDown}
            />
            <button
              type="button"
              className="chat-widget__send"
              aria-label="Send question"
              disabled={busy || draft.trim().length === 0}
              onClick={() => void send(draft)}
            >
              <Icon name="send" size={16} />
            </button>
          </div>
        </div>
      ) : null}

      {!open ? (
        <button
          type="button"
          className="chat-widget__launcher"
          aria-label="Open placement chatbot"
          aria-expanded={open}
          onClick={() => setOpen(true)}
        >
          <Icon name="message" size={22} />
        </button>
      ) : null}
    </div>
  );
}
