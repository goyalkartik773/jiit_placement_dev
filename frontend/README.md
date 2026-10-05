# JIIT Placement — Frontend

React + Vite + TypeScript frontend for the JIIT Placement Management System.
**It consumes the existing `backend/` API as-is — no backend APIs, tables or logic were changed or duplicated.**

---

## Run it

```bash
cd frontend
npm install
npm run dev
```

- App: <http://localhost:5173>
- Backend must be running: `cd ../backend && dotnet run --launch-profile http` → <http://localhost:5104>
- Swagger (backend): <http://localhost:5104/swagger>

Other scripts: `npm run build` (type-check + production build), `npm run preview`.

## Routes

The sidebar is `components/layout/ClientSidebar/ClientSidebar.tsx` — grouped
into Overview / Opportunities / People / Signals, `NavLink` with
`aria-current="page"` on the active item, an icon-only rail between 640–859 px
and a labelled drawer below that.

| Group | Route | Page | Reads from |
|---|---|---|---|
| Overview | `/` | `pages/Dashboard` | `hooks/usePlacementSummary` |
| Overview | `/analytics` | `pages/Analytics` | `placementService` + `usePlacementSummary` |
| Opportunities | `/jobs` (+ `/jobs/:jobId`) | `pages/Jobs`, `pages/JobDetails` | `GET /api/jobs`, `GET /api/jobs/{id}` |
| Opportunities | `/placements` (+ `/placements/:company`) | `pages/Placements`, `pages/CompanyPlacement` | `GET /api/placements/company-wise`, `GET /api/placements/branch-stats`, `GET /api/placements/jobs/{jobId}/placed-students` |
| People | `/students` | `pages/StudentSearch` | `hooks/useStudentSearch` |
| Signals | `/email-notices` | `pages/EmailNotices` | `GET /api/notices/email` (congratulation / final-offer mails are excluded on purpose) |
| Signals | `/superset-notices` | `pages/SupersetNotices` | `GET /api/notices` |
| — | `/admin` | `pages/Admin`, own shell (`components/layout/AdminShell/`) | sign-in gate, `GET /api/admin/overview`, the workers and `GET /api/admin/activity` |
| — | `*` | `pages/NotFound` | — |

## Configuration

```env
# frontend/.env.development   (committed; Vite loads it in development mode)
VITE_API_BASE_URL=http://localhost:5104
```

The dev server is pinned to port **5173** because that is the origin the
backend allows when `Cors:AllowedOrigins` is unset (`backend/Program.cs`
falls back to `localhost:3000` / `localhost:5173`).

A **production** build leaves `VITE_API_BASE_URL` empty, so the browser issues
same-origin `/api/...` requests and the reverse proxy is the only thing that
knows where the backend lives — no CORS, no absolute URL in the bundle. See
`docs/DEPLOYMENT.md`.

---

## Backend API contract (traced, not assumed)

Flow verified end-to-end:

```
PostgreSQL tables → fn_api_select_jobs_v1 / fn_api_select_jobdetail_v1
                 → JobController.cs  →  GET /api/…  →  JSON  →  React service layer
```

Sources: `backend/Controllers/JobController.cs`, the function definitions read from the
`jiit_placement` database, and live responses from the running backend.

### 1. `GET /api/jobs?page&pageSize&company&search`

Server-side pagination + search ( `search` matches **jobprofile OR company**, `ILIKE` ).
`pageSize` is capped at **100** by the backend; ordering is `createdat DESC`.

```jsonc
{
  "status": true,
  "Message": "Jobs fetched successfully",
  "Data": {
    "Items": [
      {
        "id": "0f713fd5-…",
        "supersetjobidentifier": "f048a4a2-…",
        "company": "GreyB Services",
        "jobprofile": "Software Developer",
        "placementcategory": "Other than Mass recruitment drives",
        "placementcategorycode": "1",
        "content": "",                     // currently empty for all jobs
        "createdat": "2026-09-19T09:55:50+05:30",
        "deadline": "2026-09-21T08:00:20+05:30",   // null for some jobs
        "location": "Mohali (Chandigarh Region)",
        "package": 1e+06,                  // annual CTC in INR (8 LPA = 800000)
        "packageinfo": "",                 // extra CTC text (present for 26 jobs)
        "jobdescription": "<p>…</p>",      // full description as HTML
        "placementtype": "",               // currently empty for all jobs
        "status": "Active",
        "posteddatetime": "2026-09-20T12:55:02+05:30",
        "updateddatetime": "2026-09-20T15:56:29+05:30",
        "eligiblitymarks": [ { "id": "…", "sysjobuuid": "…", "level": "UG",
                               "criteria": "6", "status": "Active",
                               "posteddatetime": "…", "updateddatetime": null } ],
        "documents": [ { "id": "…", "sysjobuuid": "…", "documentidentifier": "…",
                         "documentname": "JD.pdf", "documentpath": "Jobs\\…",
                         "contenttype": "application/pdf", "filesize": 75756,
                         "status": "Active", "posteddatetime": "…", "updateddatetime": "…" } ]
      }
    ],
    "TotalCount": 87, "Page": 1, "PageSize": 100, "TotalPages": 1
  }
}
```

> Note: array fields are `null` (not `[]`) when a job has no child rows.
> The backend spellings `eligiblitymarks` / `eligiblitycourses` are kept **exactly** as returned.

### 2. `GET /api/jobs/{id}`

`{id}` = job UUID **or** `supersetjobidentifier` (the SQL function matches either).
Same job fields **plus** every child table:

```jsonc
{
  "status": true,
  "Message": "Job fetched successfully",
  "Data": {
    "status": "SUCCESS",
    "data": {
      /* …all job fields… */
      "eligiblitymarks":  [ … ],   // jobeligibilities   (level, criteria)
      "eligiblitycourses": [ … ],  // jobeligibilitycourses (coursename) — up to 400 rows/job
      "allowedgenders":   [ … ],   // jobgenders         (gender)
      "requiredskills":   [ … ],   // jobskills          (skillname) — currently null for all jobs
      "hiringflow":       [ … ],   // jobhiringflows (sequence, stagename), sorted by sequence
      "documents":        [ … ]    // jobdocuments
    }
  }
}
```

404 when the job does not exist.

### 3. `GET /api/jobs/{jobId}/documents/{documentId}`

Returns the **actual file bytes** with the file's `content-type` and
`Content-Disposition: attachment; filename=…`. Supports PDF, DOCX, XLSX, PNG, ZIP, etc.
404 when the job/document is unknown or the file is not stored locally yet.

### Auth

No `[Authorize]` attributes on the public jobs API — all GET endpoints are open.

### Admin API (used by `/admin`)

The admin console talks to the backend's admin API (full contract in
`backend/README.md`). Every endpoint requires `Authorization: Bearer <token>`:

| Endpoint | Purpose |
|---|---|
| `POST /api/admin/login` | `{username, password}` → `{success, message, token, username, expiresAt}`; 401 `Invalid credentials`. Rejected attempts are audited too. |
| `POST /api/admin/logout` | Revokes the session token server-side and records the sign-out; 401 `Unauthorized` without one |
| `GET /api/admin/overview` | `{success, data}` — the whole inventory strip: `counts` (jobs, gmailMessages, emails, mappings, shortlist…), `mailbox` (`finishedRate` / `reviewRate`, null when the denominator is 0), `classification`, `matching`, `integrity` (orphans / duplicates / blank rolls), `session` (`lastLogin`, `previousLogin`, `lastLogout`, `logins`) and `lastRuns[]` |
| `GET /api/admin/activity?page&pageSize&script` | `{success, data:{Items, TotalCount, Page, PageSize, TotalPages}}` — paged run history (newest first, `pageSize` ≤ 100). Each row carries `script`, `status`, `username`, `message`, `counters`, `output[]`, `durationms`, `startedat`, `finishedat` |
| `GET /api/admin/workers` | `{success, data}` — one entry per supervised worker (`imap`, `superset`, `matching`): state, schedule, health, last run and counters |
| `POST /api/admin/workers/{worker}/start\|stop\|run-now\|automatic` | Transitions a worker. `run-now` sweeps once immediately; `automatic` makes `WorkerSupervisor` resume it after every API restart — the flag lives in the database, so it survives a redeploy |
| `GET /api/admin/workers/{worker}/runs?page` | Paged execution history for one worker (the `admin_script_runs` rows behind `/activity`, filtered by worker) |
| `GET /api/admin/workers/{worker}/logs/stream?lastEventId` | `text/event-stream` log tail. The token is read from `sessionStorage` and never placed in the URL; `lastEventId` resumes with no gap and no duplicate |
| `GET /api/admin/jobs/{jobId}/placed-students` | Students placed for one job with role + CTC from the offer mail; 404 `Job not found` for an unknown id |

**Retained but not called by this frontend.** The three polled sync endpoints
and their status twins (`POST /api/admin/jobs/sync`, `POST
/api/admin/gmail/sync`, `POST /api/admin/jobs/sync-offer-students` and the
matching `GET …/status`), the three synchronous deletes (`DELETE
/api/admin/gmail`, `DELETE /api/admin/jobs/placed-students`, `DELETE
/api/admin/jobs`) and `GET /api/admin/jobs/count` have no caller in the SPA —
every one of those jobs is driven through a worker now. They stay on the
server as an auth-protected operational API, and are documented in
`backend/README.md`.

### Dashboard read APIs (public)

Same `{status, Message, Data}` envelope as the jobs API, `pageSize` capped at 100:

| Endpoint | Purpose |
|---|---|
| `GET /api/placements/company-wise?page&pageSize&search` | One row per company that has a job: `jobcount`, `activejobs`, `placedstudents`, `firstplacedat/lastplacedat`, `jobs[]` (id, jobprofile, package, status, deadline, …) and `roles[]` (`{role, students, ctcmax}` — one role per student, earliest offer wins). Sorted by `placedstudents` DESC then company ASC; `TotalCount` = 83 companies. |
| `GET /api/placements/branch-stats` | One payload for the whole graduating batch: `{batch, graduatingbatch, generatedat, currency, branches[7], totals, timeline[], branchtimeline[]}`. Each branch carries `totalstudents` (hardcoded head-count denominator), `placedstudents`, `placementpercentage`, `totaloffers`, `companies`, `studentswithpackage`, `average/median/highestpackage` (LPA, `null` = nobody disclosed one) and a 4-band `distribution` (Upto 5.99 L / 6.00–12.99 L / 13.00 L and above / Not disclosed). `timeline` is offers bucketed by `emails.received_at` (`YYYY-MM`); `branchtimeline` is the same per branch. |
| `GET /api/placements/jobs/{jobId}/placed-students` | `{job, placedCount, students[]}` — `rollno`, `studentname`, `branch`, `program`, `role`, `ctcraw/ctctotal/stipend`, `offersubject`, `placedat`. 404 when the job is unknown. |
| `GET /api/notices/email?page&pageSize&search&type` | Canonical Gmail notices minus the congratulation/final-offer ones. Returns `Facets` (`{classification, count}` for the chips) and accepts an UPPERCASE `type` filter. Fields: `classificationlabel`, `company`, `headline`, `deadline`, `link`, `studentcount`, `rounds[]`. |

Wiring lives in `services/placementService.ts` + `services/noticeService.ts` (the only files
that know these paths), consumed through `hooks/useCompanyPlacements.ts`,
`hooks/useEmailNotices.ts`, `hooks/useSupersetNotices.ts`. The branch-statistics block is a
self-contained `components/placements/BranchStats/` section mounted on `/placements` (no extra
route) — it fetches on mount and renders its own loading / error / retry states, so a failure
there never takes the company list down with it.

The token lives in `sessionStorage` (per tab — never logged or rendered) and is
attached by `services/adminService.ts`, the only file that knows these paths. The frontend
treats it as an opaque bearer string (the backend issues a signed JWT — no frontend change
needed). Live status is polled from the matching status endpoint every **1.5s** while a run
is active — the UI never invents percentages: `progress` is rendered only when the server
sends it.

### Admin console layout (`/admin`)

| Region | Component | Data |
|---|---|---|
| Sign-in gate | `components/admin/AdminLogin/` | `POST /api/admin/login` |
| Session strip | `pages/Admin/Admin.tsx` (`sessionLine`) | `username` (login response) + `session.lastLogin` / `session.logins` from `/overview` |
| Accuracy tiles | `components/admin/InventoryStrip/` | `/overview` → `counts`, `mailbox`, `classification`, `matching`, `integrity`; unknown values render `—`, never a guess |
| Workers | `components/admin/WorkersPanel/` | one card per worker: state, health, schedule, counters, next-pass hint, **Start / Stop / Run now / Automatic**, detail metrics and the live log console |
| Activity | `components/admin/ActivityFeed/` | `/activity` pages: script label, status, duration, headline counters and the stored `output[]` rows rendered verbatim |

State lives in `hooks/useAdminOverview.ts` (inventory), `hooks/useActivity.ts`
(paged history) and `hooks/useWorkers.ts` + `hooks/useWorkerRuns.ts` +
`hooks/useWorkerLogStream.ts` (worker list, per-worker runs, SSE log tail);
`utils/adminScripts.ts` turns server keys into labels, durations and counter
chips.

### Worker log console

`WorkersPanel` renders the stream as terminal output: timestamped,
tone-coloured rows (error / warn / info / dim) inside a dark window with
`role="log"` + `aria-live`, auto-scroll, copy and file export. Every row comes
from a server log line — nothing is synthesised client-side — and a dropped
connection reconnects with `lastEventId`, so rows are neither lost nor
duplicated. Severities the server does not name render as `info`.

---

## How data maps into the UI

| UI element | Backend field(s) |
|---|---|
| Role line (`job-card__role`) | `jobprofile` |
| Company (+ avatar initials) | `company` |
| Location | `location` (single string, shown as-is) |
| Status badge | `status` (e.g. `Active`) |
| Category chip / “type” | `placementcategory` (+ `placementcategorycode`) |
| Salary | `package` (INR → `₹10,00,000`, `10 LPA`), `packageinfo` |
| Posted date | `posteddatetime` (fallback `createdat`) |
| Deadline | `deadline` (+ factual “deadline passed” when the date is past) |
| Description | `jobdescription` (HTML, rendered as rich text) |
| Document count / list | `documents[]` (correlated by `sysjobuuid` = job `id` server-side) |
| Eligibility | `eligiblitymarks[]`, `eligiblitycourses[]` |
| Skills / genders | `requiredskills[]`, `allowedgenders[]` |
| Selection process | `hiringflow[]` (ordered by `sequence`) |

Relationships are **never** matched by array index — documents always travel inside their own
job's response (`sysjobuuid`), and downloads use the job's `id` + the document's `id`.

### Deliberately not invented

- **Experience / job-type / department fields do not exist in the API** → not shown.
- `placementtype` and `content` exist but are empty for every current job → shown as
  “Not specified” / omitted.
- Filters the backend cannot evaluate (location/status/category) run **client-side only when the
  complete result set is loaded** (`items.length === TotalCount`), so displayed counts never lie.
  Search + pagination are always server-side.

## Feature checklist

**Functionality (unchanged from the original integration)**

- ✅ Job listing from `GET /api/jobs` with server pagination + server search (debounced)
- ✅ Refine filters (location / status / category) + sorting over the complete result set
- ✅ Job details route `/jobs/:jobId` with every field the API returns
- ✅ Admin console route `/admin`: sign-in, inventory tiles, and the three
  supervised workers (`imap`, `superset`, `matching`) with **Start / Stop /
  Run now / Automatic**, per-worker run history, counters and a live SSE log
  console — all through `GET /api/admin/workers*`
- ✅ Documents with **working View** (PDF/images opened via blob URLs) and
  **Download** (real bytes from `GET /api/jobs/{jobId}/documents/{documentId}`)
- ✅ Loading skeletons, empty states, error states with retry, failure toasts
- ✅ Null/missing/empty-array safe rendering everywhere
- ✅ Env-based API base URL, centralized service layer, no hardcoded endpoints
- ✅ No mock/demo data — every byte on screen comes from the backend

**Dashboard sections (new)**

- ✅ Header navigation across the app with `aria-current` active state
  (`components/layout/ClientSidebar/`, grouped and responsive)
- ✅ **Company-Wise Placement** `/placements` — summary tiles (companies / placement records /
  companies with placements), debounced search, "placed only" toggle, sort by placed count or
  name, expandable company cards with role chips + CTC and per-job student detail
  (roll no, branch, role, CTC, offer date) fetched on demand
- ✅ **Email Notices** `/email-notices` — classification facet chips with real counts, notice cards
  (badge, subject, company, headline, deadline, snippet, shortlist/funnel counts, source link,
  attachment + revised indicators), `pageSize` 100 so the summary totals are global
- ✅ **Superset Notices** `/superset-notices` — portal announcements with author/posted/updated,
  status badge and an accessible expandable full text (`white-space: pre-wrap`, no injected HTML)
- ✅ Honest labelling: placement records are counted per company and said so, the "N students
  shortlisted" line only renders for a positive count

**Engineering & UI (refactored to production standards)**

- ✅ SCSS design system: `styles/_variables.scss` (all colors/spacing/type/radius/shadows/breakpoints),
  `_mixins.scss`, `_reset.scss`, `_typography.scss`, `_utilities.scss`, `_animations.scss`, `main.scss`
- ✅ Component-per-folder with colocated styles: `JobCard/JobCard.tsx` + `JobCard.scss` — zero inline styles,
  zero hardcoded hex values outside `_variables.scss`
- ✅ BEM class naming (`job-card`, `job-card__role`, `job-card--skeleton`)
- ✅ Data flow separated: `Component → hook → service → apiClient` (pages contain no raw fetch logic;
  filter/sort logic lives in `utils/jobList.ts`)
- ✅ Reusable primitives: Button/ButtonLink, Badge, Chip, Icon, IconLabel, Skeleton,
  Loader, StateShell → EmptyState/ErrorState/NotFoundState, Toast
- ✅ Detail page split into JobHeader / JobOverview / JobDescription / JobRequirements /
  JobSelectionProcess / JobDocuments + DocumentItem
- ✅ Responsive at 5 breakpoints (480/640/860/1080/1280) — cards stack, details rail unsticks,
  metadata wraps, buttons stay touchable
- ✅ Accessibility: semantic landmarks, skip-to-content link, real `<button>`/`<link>` elements,
  visible focus rings, labelled selects, `aria-live` counts, `prefers-reduced-motion` support
- ✅ Performance: memoized `JobCard`, memoized derived options/filtered lists, aborted stale requests
- ✅ Typography: Inter (UI) + JetBrains Mono (IDs & labels) with system fallbacks

## Architecture & styling

```
Component (.tsx)  →  className only
      ↓ import './Component.scss'
Component.scss    →  @use '../../../styles/variables' as *   (design tokens)
                     @use '../../../styles/mixins' as *      (up/down/card/truncate/…)
```

- **No value is typed twice**: change a color/space/radius once in `_variables.scss`.
- **No inline `style={{}}`** anywhere; dynamic skeleton sizes use token-backed modifier
  classes (`skeleton--w-lg`, `skeleton--h-md`).
- Page-level composition lives in `pages/`; presentational pieces live in `components/`;
  endpoint paths live only in `services/`.

### Color coding system (fixed semantics)

The rules live **once** in `src/utils/tiers.ts` (pure functions) with the palettes in
`_variables.scss`; components only render the returned `key`:

| Channel | Scale | Palette |
|---|---|---|
| **CTC tier** (card PACKAGE pill + `CtcChip`) | Entry &lt; ₹4L · Standard 4–8 · Advanced 8–12 · High 12–20 · Premium 20+ | slate → blue → violet → gold → emerald |
| **Min. criteria** (`CriteriaChip`) | relaxed ≤ 6 CGPA / ≤ 60 % · moderate ≤ 7.5 / ≤ 75 % · strict above | success green · warning amber · danger red |
| **Company avatar** | `company` column → initials on the fixed brand-gradient tile | blue-700 → blue-600 → indigo-800 + white sheen |

`TierLegend` sits above the job grid so first-time users learn the scale instantly;
the same palette repeats in the card's PACKAGE pill, the detail hero stat and the overview card.
Color never carries meaning alone — the chip text (`₹8 LPA`, `UG · 7`) always states
the value, and tier words (Entry…Premium) appear on detail views.

## Structure

```
frontend/
├── src/
│   ├── assets/images|icons/
│   ├── components/
│   │   ├── common/      Button Badge Chip Icon IconLabel Skeleton Loader Toast
│   │   │                CtcChip StateShell EmptyState ErrorState NotFoundState
│   │   │                BrandMark Dialog Panel Prose SearchField ListSkeleton
│   │   ├── layout/      AdminShell ClientSidebar Footer MainLayout
│   │   ├── admin/       AdminLogin InventoryStrip WorkersPanel ActivityFeed
│   │   ├── jobs/        JobCard JobList JobsToolbar Pagination JobHeader
│   │   │                JobOverview JobDescription JobRequirements
│   │   │                JobSelectionProcess JobDocuments DocumentItem
│   │   │                JobMetrics CriteriaChip TierLegend
│   │   ├── placements/  BranchStats CompanyCard PlacedStudents company/
│   │   ├── notices/     EmailNoticeCard EmailNoticeDetail EmailNoticeDialog
│   │   │                NoticeRow SupersetNoticeCard
│   │   └── ui/          Avatar CalloutBanner Card DonutChart HeroStat IconBadge
│   │                    MetricStrip PageHeader Pill ProgressBar StatCard TabBar
│   ├── pages/           Dashboard Analytics Jobs JobDetails Placements
│   │                    CompanyPlacement StudentSearch EmailNotices
│   │                    SupersetNotices Admin NotFound
│   ├── services/        apiClient adminService jobService noticeService
│   │                    placementService documentService
│   ├── hooks/           useJobs useJobDetails useDebounce useAdminOverview
│   │                    useActivity useWorkers useWorkerRuns useWorkerLogStream
│   │                    usePlacementSummary useCompanyPlacements …
│   ├── utils/           format html collections jobList highlight tiers
│   │                    adminScripts packageInfo
│   ├── types/           job.types.ts admin.types.ts dashboard.types.ts …
│   ├── styles/          _variables _mixins _reset _typography
│   │                    _utilities _animations main.scss
│   └── theme/
├── .env.development     VITE_API_BASE_URL, development only (committed)
├── Dockerfile           node build → nginx (VITE_API_BASE_URL is a build ARG)
├── nginx.conf           SPA fallback so a hard refresh on a deep route works
└── vite.config.ts       dev/preview pinned to 5173
```
