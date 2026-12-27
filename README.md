# Hirynex

Hirynex is an AI hiring and workforce automation platform (`v2.0.0`) that combines job parsing, explainable candidate matching, multi-channel outreach, voice-screening integrations, executive analytics, and no-smartphone site attendance in one web app. Live external actions stay explicitly configuration dependent while local workflows run cleanly out of the box.

## Implemented features

- **AI Hiring (`/hiring`)**: Create/edit/delete jobs with word-boundary JD parsing (skills, languages, shift, city normalization, experience), individual or **bulk CSV candidate import** with deduplication, pipeline stage dropdowns, recruiter notes, demo-record call blocking, and live Hunar Voice AI screening with safe recording links.
- **People Search & Outreach (`/search`)**: Search provider chain `PDL → Apollo → built-in talent graph` with transparent fallback reasons, explainable scoring (`match_reasons`), select-all controls, demo-safe WhatsApp/Email simulation, opt-out protection, **campaign history & per-message delivery logs** (including failure details).
- **Executive Analytics (`/dashboard`)**: KPI cards (candidates, engaged+, conversion %, avg score, campaigns, attendance %), visual pipeline/call/delivery breakdowns, filterable structured call answers, and **formula-safe CSV candidate export**.
- **Attendance at Scale (`/attendance`)**: 100 seeded sites and 1,000 synthetic workers, city/code search, single-query `GROUP BY` aggregations with **distinct worker counts** (no double counting), mandatory spoken PIN verification for landline/IVR, idempotent `hunar_call_id` webhook handling (`identity_verified: "no"` → `needs_review`), optional real mobile override for Voice AI tests, and **daily attendance CSV export**.
- **Architecture & Hardening (`/design`)**: Channel reliability matrix, signal flow, and production hardening status.
- **Security & Ops**: Optional `API_AUTH_TOKEN` (`Authorization: Bearer` / `X-API-Key`), optional `HUNAR_WEBHOOK_SECRET` HMAC-SHA256 webhook verification, security headers (`nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`), `X-Request-ID`, SQLite `WAL` + foreign keys + additive startup schema upgrades, `/api/health` DB connectivity check, and custom `error.tsx` / `not-found.tsx` boundaries.

External calls, people search, WhatsApp, and SMTP depend on valid credentials and explicit candidate consent. Demo candidates and `DEMO-LANDLINE-*` numbers are blocked from live voice calls.

## Architecture and stack

```mermaid
flowchart LR
  Browser --> Frontend["Next.js 16.5 / React 19.3 (Node 24 LTS)"]
  Frontend --> API["FastAPI 0.168 / Pydantic 2.14"]
  API --> Security["Optional API Auth & HMAC Webhook"]
  API --> DB["SQLAlchemy 2.1 / SQLite WAL"]
  API --> Demo["Demo talent graph / seed data"]
  API --> Hunar["Hunar Voice AI (optional)"]
  API --> Search["PDL / Apollo (optional)"]
  API --> Delivery["Twilio WhatsApp / SMTP (optional)"]
```

- **Frontend**: Next.js `16.5.3`, React `19.3.1`, TypeScript `5.9.3`, Tailwind CSS `4`, ESLint `10`, shadcn / Base UI.
- **Backend**: Python `3.12+`, FastAPI `0.168.5`, Uvicorn `0.58.0`, SQLAlchemy `2.1.10`, Pydantic `2.14.4`, HTTPX `0.29.0`.
- **CI**: GitHub Actions (`.github/workflows/ci.yml`) pinned to verified v7 action SHAs on Node `24` and Python `3.12`.

## Quick start (Docker Compose)

```bash
cp .env.example .env
docker compose up --build -d
```

- Frontend: `http://localhost:3000` (if port `3000` is busy, set `FRONTEND_PORT=3001` and `FRONTEND_ORIGIN=http://localhost:3001` in `.env`)
- Backend API & Swagger docs: `http://localhost:8000` / `http://localhost:8000/docs`

SQLite data persists in the `hirynex_data` Docker volume (`/app/data/frontline.db`) and upgrades additively at startup.

## Local setup (without Docker)

Copy `.env.example` to `.env` in the repository root and leave external keys empty for local demo mode.

```bash
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

## Key environment variables

See [`.env.example`](.env.example) for the complete template:

- `HUNAR_API_KEY`, `HUNAR_API_BASE`, `PUBLIC_BASE_URL` (HTTPS required for Hunar callbacks)
- `PDL_API_KEY`, `APOLLO_API_KEY` (optional search providers)
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM` (optional live WhatsApp)
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` (optional live email)
- `FRONTEND_ORIGIN`, `FRONTEND_PORT` (CORS origin and Compose frontend host port)
- `API_AUTH_TOKEN` (optional token auth on `/api/*` except `/api/health` and `/api/webhooks/hunar`)
- `HUNAR_WEBHOOK_SECRET` (optional HMAC-SHA256 verification on `POST /api/webhooks/hunar`)
- `LOG_LEVEL`, `DATABASE_URL`

## Core API endpoints

| Group | Endpoints |
|---|---|
| Meta | `GET /`, `GET /api/health`, `GET /api/status` |
| Jobs | `GET /api/jobs`, `POST /api/jobs`, `GET /api/jobs/{id}`, `PATCH /api/jobs/{id}`, `DELETE /api/jobs/{id}` |
| Candidates | `GET /api/candidates`, `POST /api/candidates`, `POST /api/candidates/bulk`, `GET/PATCH/DELETE /api/candidates/{id}` |
| Search & Outreach | `POST /api/search`, `GET /api/outreach`, `GET /api/outreach/{id}`, `POST /api/outreach/launch` |
| Voice & Webhooks | `GET/POST /api/agents`, `GET/POST /api/calls`, `POST /api/calls/sync-open`, `POST /api/calls/{id}/refresh`, `POST /api/webhooks/hunar` |
| Attendance | `GET /api/attendance/summary`, `GET /api/attendance/sites`, `GET /api/attendance/sites/{id}`, `POST /api/attendance/mark`, `POST /api/attendance/voice-checkin`, `GET /api/attendance/export` |
| Dashboard | `GET /api/dashboard`, `GET /api/dashboard/export-candidates` |

## Validation and production notes

```bash
cd backend && python -m compileall -q app && python -m unittest discover -s tests -v
cd frontend && npx next typegen && npx tsc --noEmit && npm run lint && npm run build -- --webpack
```

The backend suite (`test_smoke.py` + `test_api.py`) covers 11 isolated tests including JD parsing word boundaries, PDL phone extraction, mocked Twilio error reporting, bulk import deduplication, distinct attendance counts, demo guards, webhook HMAC verification, optional API auth, and CSV exports.

> **Before public production deployment:**
> - Set `API_AUTH_TOKEN` and `HUNAR_WEBHOOK_SECRET` — do **not** put server secrets into `NEXT_PUBLIC_*` browser env vars; use session cookies / OAuth / a server-side BFF proxy for multi-user browser auth.
> - Replace single-node SQLite with managed PostgreSQL (`psycopg` v3 driver; SQLAlchemy 2.1 default) and Alembic migrations.
> - Move high-volume outreach calls to a background queue (e.g., Redis/Celery or worker service).
> - Note: `starlette.testclient` currently prints a deprecation notice recommending `httpx2` in the future; `httpx` remains supported in this release.

## Attribution and licensing

The maintainer confirmed publication rights for this application's source code. No root license file is included yet; review any third-party assets before adding them.

Repository: [Gaurav598/Hirenex-AI-Hiring-Workforce-Automation](https://github.com/Gaurav598/Hirenex-AI-Hiring-Workforce-Automation)
