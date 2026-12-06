import { useCallback, useEffect, useMemo, useState } from 'react';
import { AdminLogin } from '../../components/admin/AdminLogin/AdminLogin';
import { clearAdminToken, getAdminToken } from '../../services/adminService';
import { ApiError, isAbortError } from '../../services/apiClient';
import {
  getChatLogHistory,
  getChatLogIpGroups,
  getChatLogsSummary,
} from '../../services/chatLogsService';
import type {
  ChatLogDailyTrend,
  ChatLogHistoryItem,
  ChatLogIpGroup,
  ChatLogResponseTypeCount,
  ChatLogsSummaryResponse,
} from '../../types/chatLogs.types';
import { useDocumentTitle } from '../../hooks/useDocumentTitle';
import './AdminChatLogs.scss';

type ActiveTab = 'overview' | 'conversations' | 'insights' | 'performance';

const RESPONSE_TYPE_COLORS: Record<string, string> = {
  Answered: '#2563eb',
  Clarification: '#10b981',
  Unsupported: '#8b5cf6',
  Degraded: '#f59e0b',
  Error: '#ef4444',
};

function formatTimeShort(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  } catch {
    return iso;
  }
}

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function formatDayLabel(yyyyMmDd: string): string {
  try {
    const [y, m, d] = yyyyMmDd.split('-').map(Number);
    return new Date(y, (m || 1) - 1, d || 1).toLocaleDateString([], { month: 'short', day: 'numeric' });
  } catch {
    return yyyyMmDd;
  }
}

function responseTypeFor(item: ChatLogHistoryItem): string {
  if (item.outcome === 'server_error' || item.outcome === 'rate_limited' || item.outcome === 'client_error') {
    return 'Error';
  }
  if (item.kind === 'Ambiguous') return 'Clarification';
  if (item.kind === 'Unsupported') return 'Unsupported';
  if (item.outcome === 'degraded' || item.kind === 'Unavailable' || item.kind === 'Partial') {
    return 'Degraded';
  }
  return 'Answered';
}

function statusMeta(item: ChatLogHistoryItem): { label: string; tone: 'success' | 'warn' | 'error' } {
  if (item.outcome === 'answered') return { label: 'Success', tone: 'success' };
  if (item.outcome === 'degraded') return { label: 'Degraded', tone: 'warn' };
  return { label: item.outcome.replace('_', ' '), tone: 'error' };
}

function buildCsv(items: ChatLogHistoryItem[]): string {
  const esc = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  const header = [
    'created_at',
    'client_ip',
    'conversation_id',
    'request_id',
    'http_status',
    'outcome',
    'kind',
    'intent',
    'answer_source',
    'latency_ms',
    'user_message',
    'assistant_message',
  ].join(',');
  const rows = items.map((r) =>
    [
      r.createdAt,
      r.clientIp,
      r.conversationId,
      r.requestId,
      r.httpStatus,
      r.outcome,
      r.kind ?? '',
      r.intent ?? '',
      r.answerSource ?? '',
      r.latencyMs ?? '',
      r.userMessage ?? '',
      r.assistantMessage ?? '',
    ]
      .map(esc)
      .join(','),
  );
  return [header, ...rows].join('\n');
}

function TrendChart({ points }: { points: ChatLogDailyTrend[] }) {
  if (points.length === 0) {
    return <div className="cl-empty-chart">No trend data in this period yet.</div>;
  }

  const width = 460;
  const height = 190;
  const padL = 36;
  const padR = 14;
  const padT = 16;
  const padB = 28;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const maxVal = Math.max(1, ...points.map((p) => p.total));

  const xAt = (i: number) =>
    points.length === 1 ? padL + plotW / 2 : padL + (i / (points.length - 1)) * plotW;
  const yAt = (val: number) => padT + plotH - (val / maxVal) * plotH;

  const totalPath = points
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i).toFixed(1)} ${yAt(p.total).toFixed(1)}`)
    .join(' ');
  const successPath = points
    .map((p, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i).toFixed(1)} ${yAt(p.successful).toFixed(1)}`)
    .join(' ');
  const areaPath = `${totalPath} L ${xAt(points.length - 1).toFixed(1)} ${(padT + plotH).toFixed(1)} L ${xAt(0).toFixed(1)} ${(padT + plotH).toFixed(1)} Z`;

  return (
    <svg className="cl-trend-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Conversation trends">
      <defs>
        <linearGradient id="clAreaGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#2563eb" stopOpacity="0.22" />
          <stop offset="100%" stopColor="#2563eb" stopOpacity="0.01" />
        </linearGradient>
      </defs>
      {[0, 0.5, 1].map((frac) => {
        const y = padT + plotH - frac * plotH;
        const label = Math.round(frac * maxVal);
        return (
          <g key={frac}>
            <line x1={padL} y1={y} x2={width - padR} y2={y} stroke="#e2e8f0" strokeDasharray="3 3" />
            <text x={padL - 8} y={y + 4} textAnchor="end" className="cl-axis-text">
              {label}
            </text>
          </g>
        );
      })}
      <path d={areaPath} fill="url(#clAreaGrad)" />
      <path d={successPath} fill="none" stroke="#93c5fd" strokeWidth="2.2" strokeLinecap="round" />
      <path d={totalPath} fill="none" stroke="#2563eb" strokeWidth="2.6" strokeLinecap="round" />
      {points.map((p, i) => (
        <g key={p.date}>
          <circle cx={xAt(i)} cy={yAt(p.total)} r="3.5" fill="#2563eb" stroke="#fff" strokeWidth="1.5" />
          {(points.length <= 7 || i === 0 || i === points.length - 1 || i % Math.ceil(points.length / 5) === 0) && (
            <text x={xAt(i)} y={height - 6} textAnchor="middle" className="cl-axis-text">
              {formatDayLabel(p.date)}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}

function DonutChart({ items, total }: { items: ChatLogResponseTypeCount[]; total: number }) {
  if (total === 0 || items.length === 0) {
    return <div className="cl-empty-chart">No response data yet.</div>;
  }

  const radius = 48;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="cl-donut-wrap">
      <svg className="cl-donut-svg" viewBox="0 0 130 130" role="img" aria-label="Response types breakdown">
        <circle cx="65" cy="65" r={radius} fill="none" stroke="#f1f5f9" strokeWidth="18" />
        {items.map((item) => {
          const frac = item.count / total;
          const dash = frac * circumference;
          const strokeDasharray = `${dash.toFixed(2)} ${(circumference - dash).toFixed(2)}`;
          const strokeDashoffset = (-offset).toFixed(2);
          offset += dash;
          return (
            <circle
              key={item.type}
              cx="65"
              cy="65"
              r={radius}
              fill="none"
              stroke={RESPONSE_TYPE_COLORS[item.type] ?? '#94a3b8'}
              strokeWidth="18"
              strokeDasharray={strokeDasharray}
              strokeDashoffset={strokeDashoffset}
              transform="rotate(-90 65 65)"
            />
          );
        })}
        <text x="65" y="61" textAnchor="middle" className="cl-donut-total">
          {total}
        </text>
        <text x="65" y="77" textAnchor="middle" className="cl-donut-sub">
          Total
        </text>
      </svg>

      <ul className="cl-donut-legend">
        {items.map((item) => {
          const pct = ((item.count / total) * 100).toFixed(1);
          return (
            <li key={item.type}>
              <span
                className="cl-legend-dot"
                style={{ backgroundColor: RESPONSE_TYPE_COLORS[item.type] ?? '#94a3b8' }}
              />
              <span className="cl-legend-name">{item.type}</span>
              <strong className="cl-legend-pct">{pct}%</strong>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function AdminChatLogs() {
  useDocumentTitle('Chatbot Logs & Analytics');
  const [token, setToken] = useState<string | null>(() => getAdminToken());
  const [tab, setTab] = useState<ActiveTab>('overview');
  const [days, setDays] = useState<number>(30);
  const [selectedIp, setSelectedIp] = useState<string>('');
  const [outcomeFilter, setOutcomeFilter] = useState<string>('');
  const [searchInput, setSearchInput] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [page, setPage] = useState<number>(0);

  const [summary, setSummary] = useState<ChatLogsSummaryResponse | null>(null);
  const [ipGroups, setIpGroups] = useState<ChatLogIpGroup[]>([]);
  const [history, setHistory] = useState<ChatLogHistoryItem[]>([]);
  const [historyTotal, setHistoryTotal] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [inspected, setInspected] = useState<ChatLogHistoryItem | null>(null);

  const pageSize = 25;

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSearchQuery(searchInput.trim());
      setPage(0);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const loadData = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setLoading(true);
      setError(null);
      try {
        const [sumRes, ipRes, histRes] = await Promise.all([
          getChatLogsSummary(days, signal),
          getChatLogIpGroups({ days, limit: 100 }, signal),
          getChatLogHistory(
            {
              days,
              ip: selectedIp || undefined,
              outcome: outcomeFilter || undefined,
              search: searchQuery || undefined,
              limit: pageSize,
              offset: page * pageSize,
            },
            signal,
          ),
        ]);
        setSummary(sumRes);
        setIpGroups(ipRes.items);
        setHistory(histRes.items);
        setHistoryTotal(histRes.total);
      } catch (err) {
        if (isAbortError(err)) return;
        if (err instanceof ApiError && err.httpStatus === 401) {
          clearAdminToken();
          setToken(null);
          return;
        }
        setError(err instanceof Error ? err.message : 'Failed to load chat logs.');
      } finally {
        setLoading(false);
      }
    },
    [token, days, selectedIp, outcomeFilter, searchQuery, page],
  );

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    loadData(controller.signal);
    return () => controller.abort();
  }, [token, loadData]);

  const successRate = useMemo(() => {
    if (!summary || summary.totalRequests === 0) return null;
    const answered = summary.outcomes.find((o) => o.outcome === 'answered')?.count ?? 0;
    return ((answered / summary.totalRequests) * 100).toFixed(1);
  }, [summary]);

  const handleExport = () => {
    const csv = buildCsv(history);
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `chatbot-logs-${days}d.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  if (!token) {
    return (
      <div className="cl-login-wrap">
        <AdminLogin onLogin={setToken} />
      </div>
    );
  }

  const totalPages = Math.max(1, Math.ceil(historyTotal / pageSize));

  return (
    <div className="cl-page">
      {/* Header */}
      <header className="cl-header">
        <div className="cl-header__title-wrap">
          <div className="cl-header__icon" aria-hidden="true">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
            </svg>
          </div>
          <div>
            <h1 className="cl-header__title">Chatbot Logs &amp; Analytics</h1>
            <p className="cl-header__sub">Conversation history, performance metrics, and detailed logs</p>
          </div>
        </div>

        <div className="cl-header__actions">
          <select
            className="cl-select"
            aria-label="Time range"
            value={days}
            onChange={(e) => {
              setDays(Number(e.target.value));
              setPage(0);
            }}
          >
            <option value={1}>Last 24 Hours</option>
            <option value={7}>Last 7 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
          </select>
          <button
            type="button"
            className="cl-btn cl-btn--outline"
            onClick={() => loadData()}
            disabled={loading}
          >
            {loading ? 'Syncing…' : 'Refresh'}
          </button>
        </div>
      </header>

      {/* Sub-navigation + Search + Export */}
      <div className="cl-toolbar">
        <div className="cl-tabs" role="tablist" aria-label="Chat log sections">
          {(
            [
              ['overview', 'Overview'],
              ['conversations', 'Conversations (IP-Wise)'],
              ['insights', 'Query Insights'],
              ['performance', 'Performance'],
            ] as [ActiveTab, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              className={`cl-tab${tab === id ? ' is-active' : ''}`}
              onClick={() => setTab(id)}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="cl-toolbar__right">
          <input
            type="search"
            className="cl-search"
            placeholder="Search queries, intents, IP..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />
          <button
            type="button"
            className="cl-btn cl-btn--outline"
            onClick={handleExport}
            disabled={history.length === 0}
          >
            Export CSV
          </button>
        </div>
      </div>

      {error && (
        <div className="cl-error" role="alert">
          {error}
        </div>
      )}

      {/* OVERVIEW TAB */}
      {tab === 'overview' && (
        <>
          <section className="cl-kpis" aria-label="Key metrics">
            <div className="cl-kpi">
              <div className="cl-kpi__top">
                <span className="cl-kpi__icon cl-kpi__icon--blue" aria-hidden="true">💬</span>
                <div>
                  <div className="cl-kpi__value">{summary ? summary.totalRequests : '—'}</div>
                  <div className="cl-kpi__label">Total Queries</div>
                </div>
              </div>
              <div className="cl-kpi__foot">
                <span className="cl-kpi__meta">{summary?.uniqueConversations ?? 0} conversations</span>
                <svg className="cl-spark cl-spark--blue" viewBox="0 0 80 24">
                  <path d="M2 20 Q 18 10, 32 14 T 60 8 T 78 4" fill="none" strokeWidth="2.2" />
                </svg>
              </div>
            </div>

            <div className="cl-kpi">
              <div className="cl-kpi__top">
                <span className="cl-kpi__icon cl-kpi__icon--green" aria-hidden="true">✓</span>
                <div>
                  <div className="cl-kpi__value">{successRate !== null ? `${successRate}%` : '—'}</div>
                  <div className="cl-kpi__label">Answer Success Rate</div>
                </div>
              </div>
              <div className="cl-kpi__foot">
                <span className="cl-kpi__meta">Verified / answered</span>
                <svg className="cl-spark cl-spark--green" viewBox="0 0 80 24">
                  <path d="M2 18 Q 22 16, 40 10 T 78 6" fill="none" strokeWidth="2.2" />
                </svg>
              </div>
            </div>

            <div className="cl-kpi">
              <div className="cl-kpi__top">
                <span className="cl-kpi__icon cl-kpi__icon--purple" aria-hidden="true">⚡</span>
                <div>
                  <div className="cl-kpi__value">
                    {summary?.avgLatencyMs != null ? `${Math.round(summary.avgLatencyMs)}ms` : '—'}
                  </div>
                  <div className="cl-kpi__label">Avg Response Time</div>
                </div>
              </div>
              <div className="cl-kpi__foot">
                <span className="cl-kpi__meta">End-to-end latency</span>
                <svg className="cl-spark cl-spark--purple" viewBox="0 0 80 24">
                  <path d="M2 12 Q 20 18, 42 12 T 78 14" fill="none" strokeWidth="2.2" />
                </svg>
              </div>
            </div>

            <div className="cl-kpi">
              <div className="cl-kpi__top">
                <span className="cl-kpi__icon cl-kpi__icon--amber" aria-hidden="true">🌐</span>
                <div>
                  <div className="cl-kpi__value">{summary ? summary.uniqueIps : '—'}</div>
                  <div className="cl-kpi__label">Unique Client IPs</div>
                </div>
              </div>
              <div className="cl-kpi__foot">
                <span className="cl-kpi__meta">{summary?.sqlExecutedCount ?? 0} SQL executed</span>
                <svg className="cl-spark cl-spark--amber" viewBox="0 0 80 24">
                  <path d="M2 19 Q 25 14, 48 11 T 78 7" fill="none" strokeWidth="2.2" />
                </svg>
              </div>
            </div>
          </section>

          {/* 3-card charts row */}
          <section className="cl-charts-row">
            <div className="cl-card">
              <div className="cl-card__head">
                <h2>Conversation Trends</h2>
                <div className="cl-chart-legend">
                  <span><i className="dot dot--blue" /> Total</span>
                  <span><i className="dot dot--light" /> Successful</span>
                </div>
              </div>
              <TrendChart points={summary?.dailyTrends ?? []} />
            </div>

            <div className="cl-card">
              <div className="cl-card__head">
                <h2>Response Types</h2>
              </div>
              <DonutChart items={summary?.responseTypes ?? []} total={summary?.totalRequests ?? 0} />
            </div>

            <div className="cl-card">
              <div className="cl-card__head">
                <h2>Top Intents</h2>
              </div>
              {summary && summary.topIntents.length > 0 ? (
                <ol className="cl-intent-list">
                  {summary.topIntents.slice(0, 5).map((item, idx) => {
                    const pct = summary.totalRequests
                      ? ((item.count / summary.totalRequests) * 100).toFixed(1)
                      : '0.0';
                    return (
                      <li key={item.intent}>
                        <span className="cl-intent-rank">{idx + 1}</span>
                        <span className="cl-intent-name">{item.intent}</span>
                        <strong className="cl-intent-count">{item.count}</strong>
                        <span className="cl-intent-pct">{pct}%</span>
                      </li>
                    );
                  })}
                </ol>
              ) : (
                <div className="cl-empty-chart">No intents recorded yet.</div>
              )}
            </div>
          </section>

          {/* Recent Conversations Table */}
          <section className="cl-card cl-table-card">
            <div className="cl-card__head">
              <h2>Recent Conversations</h2>
              <button
                type="button"
                className="cl-link-btn"
                onClick={() => setTab('conversations')}
              >
                View All (IP-Wise) →
              </button>
            </div>

            {history.length === 0 ? (
              <p className="cl-empty-table">No logged chatbot conversations in this window yet.</p>
            ) : (
              <div className="cl-table-scroll">
                <table className="cl-table">
                  <thead>
                    <tr>
                      <th>Time</th>
                      <th>Client IP / Conv ID</th>
                      <th>User Query</th>
                      <th>Response Type</th>
                      <th>Intent</th>
                      <th>Latency</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.slice(0, 10).map((item) => {
                      const rType = responseTypeFor(item);
                      const status = statusMeta(item);
                      return (
                        <tr key={item.id}>
                          <td className="cl-nowrap">{formatTimeShort(item.createdAt)}</td>
                          <td className="cl-mono">
                            <div>{item.clientIp}</div>
                            <small>{item.conversationId.slice(0, 12)}…</small>
                          </td>
                          <td className="cl-query-cell">{item.userMessage ?? '—'}</td>
                          <td>
                            <span className={`cl-pill cl-pill--${rType.toLowerCase()}`}>{rType}</span>
                          </td>
                          <td>{item.intent ?? '—'}</td>
                          <td className="cl-nowrap">
                            {item.latencyMs != null ? `${Math.round(item.latencyMs)}ms` : '—'}
                          </td>
                          <td className="cl-nowrap">
                            <span className={`cl-status cl-status--${status.tone}`}>
                              <i /> {status.label}
                            </span>
                          </td>
                          <td>
                            <button
                              type="button"
                              className="cl-view-btn"
                              onClick={() => setInspected(item)}
                            >
                              View
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      {/* CONVERSATIONS (IP-WISE) TAB */}
      {tab === 'conversations' && (
        <div className="cl-conv-layout">
          <aside className="cl-card cl-ip-sidebar" aria-label="Users by IP">
            <div className="cl-card__head">
              <h2>Users by IP ({ipGroups.length})</h2>
              {selectedIp && (
                <button
                  type="button"
                  className="cl-link-btn"
                  onClick={() => {
                    setSelectedIp('');
                    setPage(0);
                  }}
                >
                  Clear
                </button>
              )}
            </div>

            {ipGroups.length === 0 ? (
              <p className="cl-empty-table">No IPs logged yet.</p>
            ) : (
              <ul className="cl-ip-list">
                {ipGroups.map((g) => {
                  const active = selectedIp === g.clientIp;
                  return (
                    <li key={g.clientIp}>
                      <button
                        type="button"
                        className={`cl-ip-item${active ? ' is-active' : ''}`}
                        onClick={() => {
                          setSelectedIp(active ? '' : g.clientIp);
                          setPage(0);
                        }}
                      >
                        <div className="cl-ip-item__addr">{g.clientIp}</div>
                        <div className="cl-ip-item__meta">
                          {g.totalRequests} queries · {g.conversationCount} chats
                        </div>
                        <div className="cl-ip-item__time">{formatDateTime(g.lastSeenAt)}</div>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </aside>

          <section className="cl-card cl-thread-list">
            <div className="cl-card__head">
              <h2>Chat History {selectedIp ? `— ${selectedIp}` : '— All IPs'}</h2>
              <div className="cl-thread-filters">
                <select
                  className="cl-select"
                  aria-label="Filter by outcome"
                  value={outcomeFilter}
                  onChange={(e) => {
                    setOutcomeFilter(e.target.value);
                    setPage(0);
                  }}
                >
                  <option value="">All outcomes</option>
                  <option value="answered">answered</option>
                  <option value="degraded">degraded</option>
                  <option value="rate_limited">rate_limited</option>
                  <option value="client_error">client_error</option>
                  <option value="server_error">server_error</option>
                </select>
                <span className="cl-total-badge">{historyTotal} records</span>
              </div>
            </div>

            {history.length === 0 ? (
              <p className="cl-empty-table">No matching chat turns found.</p>
            ) : (
              <div className="cl-threads">
                {history.map((item) => {
                  const rType = responseTypeFor(item);
                  return (
                    <article key={item.id} className="cl-thread-card">
                      <div className="cl-thread-card__meta">
                        <span className={`cl-pill cl-pill--${rType.toLowerCase()}`}>{rType}</span>
                        <span className="cl-mono">IP: {item.clientIp}</span>
                        {item.intent && <span>Intent: {item.intent}</span>}
                        {item.answerSource && <span>Source: {item.answerSource}</span>}
                        {item.latencyMs != null && <span>{Math.round(item.latencyMs)}ms</span>}
                        <span className="cl-thread-card__time">{formatDateTime(item.createdAt)}</span>
                      </div>

                      <div className="cl-bubble cl-bubble--user">
                        <strong>User</strong>
                        <p>{item.userMessage ?? '— (no message body)'}</p>
                      </div>

                      <div className="cl-bubble cl-bubble--bot">
                        <strong>Assistant</strong>
                        <p>{item.assistantMessage ?? (item.errorDetail ? `Error: ${item.errorDetail}` : '—')}</p>
                      </div>

                      <div className="cl-thread-card__foot">
                        <span>Conv: {item.conversationId}</span>
                        <span>Req: {item.requestId}</span>
                        <button type="button" className="cl-view-btn" onClick={() => setInspected(item)}>
                          Inspect
                        </button>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}

            {historyTotal > pageSize && (
              <div className="cl-pager">
                <button
                  type="button"
                  disabled={page === 0 || loading}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                >
                  Previous
                </button>
                <span>
                  Page {page + 1} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page + 1 >= totalPages || loading}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </button>
              </div>
            )}
          </section>
        </div>
      )}

      {/* QUERY INSIGHTS TAB */}
      {tab === 'insights' && (
        <div className="cl-two-col">
          <section className="cl-card">
            <div className="cl-card__head">
              <h2>All Top Intents</h2>
            </div>
            {summary && summary.topIntents.length > 0 ? (
              <ol className="cl-intent-list">
                {summary.topIntents.map((item, idx) => {
                  const pct = summary.totalRequests
                    ? ((item.count / summary.totalRequests) * 100).toFixed(1)
                    : '0.0';
                  return (
                    <li key={item.intent}>
                      <span className="cl-intent-rank">{idx + 1}</span>
                      <span className="cl-intent-name">{item.intent}</span>
                      <strong className="cl-intent-count">{item.count}</strong>
                      <span className="cl-intent-pct">{pct}%</span>
                    </li>
                  );
                })}
              </ol>
            ) : (
              <p className="cl-empty-table">No intents recorded yet.</p>
            )}
          </section>

          <section className="cl-card">
            <div className="cl-card__head">
              <h2>Answer Sources</h2>
            </div>
            {summary && summary.answerSources.length > 0 ? (
              <ol className="cl-intent-list">
                {summary.answerSources.map((src, idx) => {
                  const pct = summary.totalRequests
                    ? ((src.count / summary.totalRequests) * 100).toFixed(1)
                    : '0.0';
                  return (
                    <li key={src.answerSource}>
                      <span className="cl-intent-rank">{idx + 1}</span>
                      <span className="cl-intent-name">{src.answerSource}</span>
                      <strong className="cl-intent-count">{src.count}</strong>
                      <span className="cl-intent-pct">{pct}%</span>
                    </li>
                  );
                })}
              </ol>
            ) : (
              <p className="cl-empty-table">No source metrics yet.</p>
            )}
          </section>
        </div>
      )}

      {/* PERFORMANCE TAB */}
      {tab === 'performance' && (
        <div className="cl-two-col">
          <section className="cl-card">
            <div className="cl-card__head">
              <h2>Outcome Breakdown</h2>
            </div>
            {summary && summary.outcomes.length > 0 ? (
              <ol className="cl-intent-list">
                {summary.outcomes.map((o, idx) => {
                  const pct = summary.totalRequests
                    ? ((o.count / summary.totalRequests) * 100).toFixed(1)
                    : '0.0';
                  return (
                    <li key={o.outcome}>
                      <span className="cl-intent-rank">{idx + 1}</span>
                      <span className="cl-intent-name">{o.outcome}</span>
                      <strong className="cl-intent-count">{o.count}</strong>
                      <span className="cl-intent-pct">{pct}%</span>
                    </li>
                  );
                })}
              </ol>
            ) : (
              <p className="cl-empty-table">No outcome metrics yet.</p>
            )}
          </section>

          <section className="cl-card">
            <div className="cl-card__head">
              <h2>Execution Summary</h2>
            </div>
            <dl className="cl-dl">
              <div>
                <dt>Average End-to-End Latency</dt>
                <dd>{summary?.avgLatencyMs != null ? `${summary.avgLatencyMs} ms` : '—'}</dd>
              </div>
              <div>
                <dt>SQL Queries Executed</dt>
                <dd>{summary?.sqlExecutedCount ?? 0}</dd>
              </div>
              <div>
                <dt>Unique Conversations</dt>
                <dd>{summary?.uniqueConversations ?? 0}</dd>
              </div>
              <div>
                <dt>Unique Client IPs</dt>
                <dd>{summary?.uniqueIps ?? 0}</dd>
              </div>
            </dl>
          </section>
        </div>
      )}

      {/* VIEW MODAL */}
      {inspected && (
        <div className="cl-modal-backdrop" role="dialog" aria-modal="true" aria-label="Conversation details">
          <div className="cl-modal">
            <div className="cl-modal__head">
              <h3>Conversation Turn #{inspected.id}</h3>
              <button type="button" className="cl-btn cl-btn--outline" onClick={() => setInspected(null)}>
                Close
              </button>
            </div>
            <div className="cl-modal__grid">
              <span><strong>Client IP:</strong> {inspected.clientIp}</span>
              <span><strong>Status:</strong> {inspected.outcome} ({inspected.httpStatus})</span>
              <span><strong>Intent:</strong> {inspected.intent ?? '—'}</span>
              <span><strong>Source:</strong> {inspected.answerSource ?? '—'}</span>
              <span><strong>Session:</strong> {inspected.session ?? '—'}</span>
              <span><strong>Latency:</strong> {inspected.latencyMs != null ? `${Math.round(inspected.latencyMs)} ms` : '—'}</span>
              <span><strong>Conversation ID:</strong> {inspected.conversationId}</span>
              <span><strong>Request ID:</strong> {inspected.requestId}</span>
            </div>
            {inspected.sqlTables && inspected.sqlTables.length > 0 && (
              <p className="cl-modal__tables">
                <strong>SQL Tables:</strong> {inspected.sqlTables.join(', ')}
              </p>
            )}
            <div className="cl-bubble cl-bubble--user">
              <strong>User Question</strong>
              <p>{inspected.userMessage ?? '—'}</p>
            </div>
            <div className="cl-bubble cl-bubble--bot">
              <strong>Assistant Response</strong>
              <p>{inspected.assistantMessage ?? (inspected.errorDetail ? `Error: ${inspected.errorDetail}` : '—')}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
