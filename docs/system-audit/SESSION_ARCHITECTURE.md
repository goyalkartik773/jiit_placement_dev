# Session Architecture

**Verified 2026-11-12** from `Program.cs`, `AdminTokenService`, `AdminTokenRevocationStore`, the worker supervisor and the chatbot controller.

---

## 1. The short version

There are **no end-user accounts and no student sessions**. Every public page and the chatbot are anonymous. The only authenticated identity in the system is a **single shared admin login** that issues a signed JWT. All other "session-like" state is either a background-worker state machine in the database or an in-memory rate-limit bucket.

| Actor | Identity | State store | Lifetime |
|-------|----------|-------------|----------|
| Public visitor | none | none | — |
| Chatbot user | none | in-memory per-IP sliding window | 60 s window |
| Admin | shared username/password → JWT | client holds token; server holds revocation set | 8 h default |
| IMAP watcher | none (process) | `admin_workers` + status file | process lifetime |
| Matching / Superset workers | none (process) | `admin_workers` | process lifetime |
| Gmail API | OAuth refresh token | token volume | until revoked |
| Superset API | service credentials | in-memory access token | per run |
| GA4 | service-account key file | file on disk; access token in memory | token lifetime |

---

## 2. Admin authentication flow

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser (admin UI)
    participant A as AdminController
    participant T as AdminTokenService
    participant R as RevocationStore
    participant M as JWT middleware

    B->>A: POST /api/admin/login {Username, Password}
    A->>A: constant-time compare vs Admin:Username/Password
    alt invalid
        A->>A: log failed attempt to admin_script_runs
        A-->>B: 401
    else valid
        A->>T: Issue(username)
        T-->>A: JWT + expiresAt
        A-->>B: { success, message, token, username, expiresAt }
    end
    B->>M: Authorization: Bearer <token>
    M->>M: validate signature, issuer, audience, lifetime
    M->>R: IsRevoked(jti)?
    alt revoked
        M-->>B: 401
    else valid
        M->>A: action executes as User.Identity.Name = username
    end
    B->>A: POST /api/admin/logout
    A->>R: Revoke(jti, exp)
```

### Token properties

| Property | Value |
|----------|-------|
| Algorithm | HS256 (`HmacSha256`) |
| Secret | `Jwt:Secret`, **must be ≥ 32 bytes** or issuance throws |
| Issuer / audience | `JIITPlacement` / `JIITPlacement` |
| Claims | `username`, `role = "Admin"`, `jti` (32-hex GUID) |
| Lifetime | `Admin:TokenExpirationHours` (default **8 h**, minimum 1) |
| Clock skew | 1 minute |
| Validation | signature, issuer, audience, lifetime — all on |
| Claim mapping | `MapInboundClaims=false`; `NameClaimType="username"`, `RoleClaimType="role"` |
| Transport | `Authorization: Bearer` header (no cookie) |
| Storage | client-side, by the SPA (storage mechanism not verified in this audit) |

### Revocation semantics — read carefully

`AdminTokenRevocationStore` is a `ConcurrentDictionary<jti, expiresAt>` **in process memory**.

* Logout revokes only the presented token's `jti`; any other token issued to the same admin remains valid. There is **no "log out all devices"**.
* A **process restart wipes the revocation set**, so a token that was logged out becomes valid again until its natural expiry. This is the single most important session caveat.
* Expired entries are pruned opportunistically on each revoke/lookup.
* There is no refresh token, no sliding expiry, no rotation.
* There is no per-user account, role model (beyond the single `Admin` role), lockout counter, or MFA. The credential is shared.

### What the admin can do with a token

Everything under `/api/admin/*`, `/api/admin/workers/*`, `/api/admin/analytics/*`, `/api/admin/hist/*`, and `GET /api/dashboard`. That includes destructive deletes and worker control. There is no narrower scope.

---

## 3. Public surface (no session)

These endpoints never read a session, cookie or token:

* `/api/jobs*`, `/api/placements/*`, `/api/notices*`, `/api/eligibility`;
* `/api/chat`, `/api/chat/capabilities`;
* `/api/gmail/auth`, `/api/gmail/auth/callback` (explicitly anonymous because Google's redirect carries no session).

Because there is no cookie-based auth, classic CSRF does not apply to the API. CORS is restricted by the named `AllowReactApp` policy, but a Bearer token in a header is not automatically attached by a browser, so cross-site request forgery of admin actions requires the attacker to already possess the token.

---

## 4. Chatbot "session" — none, only a rate bucket (**not deployed**)

> The chatbot is working-tree only at inspection; this section describes its implemented design.

`ChatController` holds a **static** `ConcurrentDictionary<string, List<long>>` keyed by client IP:

* sliding window of `Chatbot:RateLimitPerMinute` (default **30**; `0` disables);
* oldest timestamps pruned on each request (and a global prune pass);
* the bucket lives in process memory, so it resets on restart and is **not shared** across replicas (there is one backend replica);
* key is `HttpContext.Connection.RemoteIpAddress` — behind Caddy this is the proxy-observed address unless forwarded headers are honoured. **Not verified** whether `ForwardedHeaders` middleware is configured; if it is not, all users may share the proxy's IP and therefore one bucket. This is recorded as a gap.

Chatbot answers are stateless: no conversation history is stored server-side. `POST /api/chat` carries the whole question and optional profile each time.

---

## 5. Worker state machine (persistent, not a session)

`admin_workers` is the durable control record. It survives restarts and is the coordination point between the supervisor and the UI.

```mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> STARTING: desired=running
    STARTING --> RUNNING: process healthy
    STARTING --> FAILED: start error
    RUNNING --> RECONCILING: reconcile requested
    RECONCILING --> RUNNING: ack + completion
    RECONCILING --> DEGRADED: ack/timeout
    RUNNING --> STOPPING: desired=stopped
    STOPPING --> STOPPED: exited
    RUNNING --> FAILED: crash
    FAILED --> STARTING: supervisor restart + backoff
    DEGRADED --> RUNNING: next successful cycle
```

* `desired_state` is `running` or `stopped` (CHECK constrained).
* `state` is one of `STOPPED`, `STARTING`, `RECONCILING`, `RUNNING`, `STOPPING`, `FAILED`, `DEGRADED` (CHECK constrained).
* `restart_count`, `last_error`, `state_since`, `last_heartbeat_at`, `metrics` are persisted.
* The supervisor is the only writer of state transitions; the UI only sets `desired_state`.
* Heartbeat 15 s; stale threshold 180 s.
* `run-now` sets a request flag; it does not create a second process.

The worker "session" is therefore **the row**, not a cookie. A backend restart re-reads the rows and resumes the desired state, which is why workers come back automatically.

---

## 6. SSE log stream

`GET /api/admin/workers/{worker}/logs/stream` is a long-lived HTTP response:

* `text/event-stream`, heartbeat comment every 15 s;
* catch-up from `lastEventId` in pages of 500 (max 10 pages), then live tail via keyset (`id > cursor`);
* closing the connection has **no server-side effect** — it is not a worker session and does not stop anything;
* requires the admin JWT (browsers cannot set headers on `EventSource`, so the SPA must use a fetch-based stream or a query token — **implementation not verified**; recorded as a gap).

---

## 7. Outbound credential lifecycles

| Credential | Where it lives | Refresh | Revocation |
|------------|----------------|---------|-----------|
| Gmail OAuth refresh token | `gmail_tokens` volume | Google refresh flow per call | delete file / revoke at Google |
| Gmail access token | process memory | on expiry | process restart |
| Superset session | process memory | re-login per sync run | restart |
| GA4 service account | key file path on disk | JWT assertion per token | rotate key file |
| LLM API key | configuration/env | — | rotate env + restart |
| JWT signing secret | `Jwt:Secret` env | — | rotate ⇒ all admin tokens invalid immediately |
| DB password | `ConnectionStrings__DefaultConnection` env | — | rotate + restart |

No credential is ever written to the database or returned by an endpoint.

---

## 8. Security consequences (summary — details in the security doc)

1. One shared admin identity; no attribution beyond the username string in logs.
2. Logout is process-local and reversible by a restart.
3. Any admin token grants full destructive power (delete all jobs / mail / mappings).
4. No refresh/rotation; an 8-hour bearer token is the whole session.
5. Public endpoints expose student names, rolls and (via student search) emails by design.
6. The chatbot is anonymous and rate-limited only by IP.
