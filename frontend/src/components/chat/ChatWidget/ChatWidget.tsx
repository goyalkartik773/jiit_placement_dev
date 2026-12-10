import { useEffect, useRef, useState, type FormEvent } from 'react';
import { askChat, fetchChatCapabilities } from '../../../services/chatService';
import type { ChatAnswer, ChatCapabilities, ChatUiMessage } from '../../../types/chat.types';
import { ApiError, isAbortError } from '../../../services/apiClient';
import { useSeason } from '../../../season/SeasonProvider';
import { Icon, type IconName } from '../../common/Icon/Icon';
import { BrandMark } from '../../common/BrandMark/BrandMark';
import chatbotHeroMascot from '../../../assets/chatbot-hero-mascot.webp';
import './ChatWidget.scss';

function uid(): string {
  return Math.random().toString(36).slice(2) + Date.now().toString(36);
}

function newConversationId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function toErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Something went wrong. Please try again.';
}

function makeAssistant(answer: ChatAnswer): ChatUiMessage {
  return { id: uid(), role: 'assistant', text: answer.Text, answer };
}

interface QuickActionCard {
  label: string;
  subtitle: string;
  prompt: string;
  icon: IconName;
  tone: 'blue' | 'purple' | 'green' | 'amber';
}

const QUICK_ACTIONS: QuickActionCard[] = [
  {
    label: 'Check Placement Statistics',
    subtitle: 'Get latest placement data',
    prompt: 'Branch-wise placement percentage in 2025-26',
    icon: 'chart',
    tone: 'blue',
  },
  {
    label: 'Explore Companies',
    subtitle: 'View company details and offers',
    prompt: 'Which companies are hiring?',
    icon: 'briefcase',
    tone: 'purple',
  },
  {
    label: 'Know Eligibility',
    subtitle: 'Check CGPA & criteria',
    prompt: 'What CGPA is required for Amazon?',
    icon: 'shield-check',
    tone: 'green',
  },
  {
    label: 'Placement Policies',
    subtitle: 'Learn about policies and process',
    prompt: 'How is CGPA vs percentage stored in eligibility criteria?',
    icon: 'file',
    tone: 'amber',
  },
];

export function ChatWidget() {
  const { season } = useSeason();
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<ChatUiMessage[]>([]);
  const [capabilities, setCapabilities] = useState<ChatCapabilities | null>(null);
  const [capsError, setCapsError] = useState<string | null>(null);
  const [lastFailed, setLastFailed] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const conversationIdRef = useRef<string>(newConversationId());

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  useEffect(() => {
    if (!open || capabilities) return;
    let cancelled = false;
    let timer: number | undefined;
    let controller: AbortController | null = null;
    const delays = [2000, 5000, 10000, 30000];
    let attempt = 0;

    const check = () => {
      if (cancelled) return;
      controller = new AbortController();
      fetchChatCapabilities(controller.signal)
        .then((caps) => {
          if (cancelled) return;
          setCapabilities(caps);
          setCapsError(null);
        })
        .catch((e) => {
          if (cancelled || isAbortError(e)) return;
          setCapsError(toErrorMessage(e));
          const delay = delays[Math.min(attempt, delays.length - 1)];
          attempt += 1;
          timer = window.setTimeout(check, delay);
        });
    };

    check();
    return () => {
      cancelled = true;
      controller?.abort();
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [open, capabilities]);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, sending]);

  const send = async (text: string, options?: { retry?: boolean }) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setLastFailed(null);
    // A retry reuses the existing user turn. Re-appending it duplicated the
    // question in the conversation and in the History sent to the backend,
    // and the failed assistant message ("Could not reach the server") was
    // being replayed as if it were an answer.
    const baseMessages = options?.retry
      ? messages.filter((m, index) => !(index === messages.length - 1 && m.error))
      : [...messages, { id: uid(), role: 'user' as const, text: trimmed }];
    setMessages(baseMessages);
    setInput('');
    setSending(true);
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      // On a retry the question being resent is already the last user turn;
      // exclude it from History so it is not sent twice (Message + History).
      const historySource = options?.retry
        && baseMessages.length > 0
        && baseMessages[baseMessages.length - 1].role === 'user'
        && baseMessages[baseMessages.length - 1].text === trimmed
        ? baseMessages.slice(0, -1)
        : baseMessages;
      const history = historySource
        .filter((m) => !m.error)
        .slice(-6)
        .map((m) => ({ role: m.role, text: m.text }));
      const answer = await askChat(
        { Message: trimmed, History: history, Session: season },
        controller.signal,
        conversationIdRef.current,
      );
      setCapsError(null);
      setMessages((prev) => [...prev, makeAssistant(answer)]);
    } catch (error) {
      if (isAbortError(error)) return;
      const msg = toErrorMessage(error);
      setLastFailed(trimmed);
      setMessages((prev) => [...prev, { id: uid(), role: 'assistant', text: msg, error: msg }]);
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setSending(false);
    }
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await send(input);
  };

  const clearChat = () => {
    abortRef.current?.abort();
    conversationIdRef.current = newConversationId();
    setMessages([]);
    setLastFailed(null);
    setInput('');
    setSending(false);
  };

  const isOnline = !capsError;

  return (
    <div className="chat-widget">
      {open && (
        <div className="chat-widget__drawer-wrap">
          <div className="chat-widget__panel" role="dialog" aria-modal="false" aria-labelledby="chat-widget-title">
              <div className="chat-widget__head">
                <BrandMark size="lg" />
                <span className="chat-widget__head-divider" aria-hidden="true" />
                <div className="chat-widget__head-meta">
                  <span className="chat-widget__head-title" id="chat-widget-title">JIIT Placement Assistant</span>
                  <span className={`chat-widget__badge ${isOnline ? 'chat-widget__badge--online' : 'chat-widget__badge--offline'}`}>
                    <span className="chat-widget__badge-dot" aria-hidden="true" />
                    {isOnline ? 'Online' : 'Offline'}
                  </span>
                  <span className="chat-widget__head-sub">Your placement query partner</span>
                </div>
                <div className="chat-widget__head-actions">
                  {messages.length > 0 && (
                    <button type="button" className="chat-widget__close chat-widget__close--circle" aria-label="Clear chat" onClick={clearChat} title="Clear chat">
                      <Icon name="refresh" size={15} />
                    </button>
                  )}
                  <span className="chat-widget__head-action-sep" aria-hidden="true" />
                  <button type="button" className="chat-widget__close chat-widget__close--circle" aria-label="Close" onClick={() => setOpen(false)}>
                    <Icon name="x" size={16} />
                  </button>
                </div>
              </div>

              <div className="chat-widget__body chat-widget__body--live">
                <div className="chat-widget__messages" ref={listRef} aria-live="polite">
                  {messages.length === 0 && (
                    <div className="chat-widget__empty">
                      <div className="chat-widget__hero-card">
                        <img
                          src={chatbotHeroMascot}
                          alt=""
                          aria-hidden="true"
                          width={720}
                          height={402}
                          loading="eager"
                          decoding="async"
                          className="chat-widget__hero-bg"
                        />
                        <div className="chat-widget__hero-copy">
                          <h2 className="chat-widget__hero-title">
                            Hi! I&apos;m JIIT Placement Bot <span aria-hidden="true">👋</span>
                          </h2>
                          <p className="chat-widget__hero-sub">
                            I can help you with placement-related queries using verified JIIT data.
                          </p>
                          <div className="chat-widget__hero-pill">
                            <svg
                              width="15"
                              height="15"
                              viewBox="0 0 24 24"
                              fill="none"
                              className="chat-widget__hero-pill-icon"
                              aria-hidden="true"
                            >
                              <path
                                d="M12 2.5L4.5 5.8v5.7c0 5.1 3.2 9.7 7.5 11 4.3-1.3 7.5-5.9 7.5-11V5.8L12 2.5z"
                                fill="#1d4ed8"
                              />
                              <path
                                d="M9.2 12.2l1.9 1.9 3.9-3.9"
                                stroke="#ffffff"
                                strokeWidth="2.2"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                              />
                            </svg>
                            <span>Trusted &bull; Accurate &bull; Up-to-date</span>
                          </div>
                        </div>
                      </div>

                      <div className="chat-widget__suggestions chat-widget__suggestions--grid">
                        {QUICK_ACTIONS.map((item) => (
                          <button
                            key={item.label}
                            type="button"
                            className={`chat-widget__suggestion chat-widget__action-card chat-widget__action-card--${item.tone}`}
                            onClick={() => void send(item.prompt)}
                            disabled={sending}
                          >
                            <span className={`chat-widget__action-icon chat-widget__action-icon--${item.tone}`}>
                              <Icon name={item.icon} size={18} />
                            </span>
                            <span className="chat-widget__action-text">
                              <span className="chat-widget__action-label">{item.label}</span>
                              <span className="chat-widget__action-sub">{item.subtitle}</span>
                            </span>
                            <span className="chat-widget__action-chevron" aria-hidden="true">
                              <Icon name="chevron-right" size={14} />
                            </span>
                          </button>
                        ))}
                      </div>
                      {capsError && <p className="chat-widget__inline-error">Capabilities unavailable: {capsError}</p>}
                    </div>
                  )}

                  {messages.map((m) => (
                    <div key={m.id} className={`chat-widget__msg chat-widget__msg--${m.role}`}>
                      <div className="chat-widget__msg-bubble">
                        <div className="chat-widget__msg-text">{m.text}</div>
                        {m.answer && (
                          <div className="chat-widget__meta">
                            <span className={`chat-widget__kind chat-widget__kind--${m.answer.Kind.toLowerCase()}`}>{m.answer.Kind}</span>
                            {m.answer.Session && <span className="chat-widget__pill">Session: {m.answer.Session}</span>}
                            {m.answer.AnswerSource && <span className="chat-widget__pill">Source: {m.answer.AnswerSource}</span>}
                          </div>
                        )}
                        {m.answer?.Table && m.answer.Table.Columns.length > 0 && (
                          <div className="chat-widget__table-wrap">
                            <table className="chat-widget__table">
                              <thead><tr>{m.answer.Table.Columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
                              <tbody>
                                {m.answer.Table.Rows.map((row, i) => (
                                  <tr key={i}>{m.answer!.Table!.Columns.map((c) => <td key={c}>{String(row[c] ?? '')}</td>)}</tr>
                                ))}
                              </tbody>
                            </table>
                            {m.answer.Table.Truncated && <div className="chat-widget__table-note">Results truncated.</div>}
                          </div>
                        )}
                        {m.answer?.Sources && m.answer.Sources.length > 0 && (
                          <details className="chat-widget__details"><summary>Sources</summary>
                            <ul>{m.answer.Sources.map((s, i) => <li key={i}>{s.Label || s.Type}{s.Url ? ` (${s.Url})` : ''}</li>)}</ul>
                          </details>
                        )}
                        {m.answer?.Notes && m.answer.Notes.length > 0 && (
                          <details className="chat-widget__details"><summary>Notes</summary>
                            <ul>{m.answer.Notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
                          </details>
                        )}
                        {m.answer?.Clarifications && m.answer.Clarifications.length > 0 && (
                          <div className="chat-widget__clarify">
                            <div className="chat-widget__clarify-title">Clarification needed</div>
                            <div className="chat-widget__suggestions">
                              {m.answer.Clarifications.map((c, i) => (
                                <button key={i} type="button" className="chat-widget__suggestion chat-widget__suggestion--pill" onClick={() => void send(c)} disabled={sending}>{c}</button>
                              ))}
                            </div>
                          </div>
                        )}
                        {m.answer?.SuggestedPrompts && m.answer.SuggestedPrompts.length > 0 && (
                          <div className="chat-widget__clarify">
                            <div className="chat-widget__clarify-title">Try asking</div>
                            <div className="chat-widget__suggestions">
                              {m.answer.SuggestedPrompts.map((s, i) => (
                                <button key={i} type="button" className="chat-widget__suggestion chat-widget__suggestion--pill" onClick={() => void send(s)} disabled={sending}>{s}</button>
                              ))}
                            </div>
                          </div>
                        )}
                        {m.error && lastFailed && (
                          <button type="button" className="chat-widget__retry" onClick={() => void send(lastFailed, { retry: true })} disabled={sending}>Retry</button>
                        )}
                      </div>
                    </div>
                  ))}

                  {sending && <div className="chat-widget__msg chat-widget__msg--assistant"><div className="chat-widget__msg-bubble">Thinking...</div></div>}
                </div>

                <div className="chat-widget__footer">
                  <form className="chat-widget__composer" onSubmit={onSubmit}>
                    <span className="chat-widget__composer-lead" aria-hidden="true">
                      <Icon name="paperclip" size={18} />
                    </span>
                    <textarea
                      className="chat-widget__input"
                      value={input}
                      onChange={(e) => setInput(e.target.value)}
                      placeholder="Ask anything about placements..."
                      rows={1}
                      disabled={sending}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && !e.shiftKey) {
                          e.preventDefault();
                          void send(input);
                        }
                      }}
                    />
                    <button type="submit" className="chat-widget__send" disabled={sending || !input.trim()} aria-label="Send">
                      <Icon name="send" size={16} />
                    </button>
                  </form>
                  <div className="chat-widget__trust-note">
                    <Icon name="shield-check" size={14} />
                    <span>Answers are based on official JIIT placement records</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
      )}

      <button
        id="chat-launcher"
        type="button"
        className={['chat-widget__launcher', open ? 'is-open' : ''].filter(Boolean).join(' ')}
        aria-label={open ? 'Close Placement Assistant' : 'Open Placement Assistant'}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? <Icon name="x" size={20} /> : <Icon name="message" size={20} />}
      </button>
    </div>
  );
}
