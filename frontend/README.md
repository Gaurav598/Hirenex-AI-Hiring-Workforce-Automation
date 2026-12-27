# Hirynex frontend

Next.js 16 (App Router, React 19, Tailwind CSS 4, Node 24 LTS) interface for the Hirynex hiring and workforce automation platform. See the [root README](../README.md) for architecture, Docker Compose quick start, backend setup, API endpoints, and security notes.

## Pages

- `/` — System readiness pills, live database KPIs, and launch checklist.
- `/hiring` — Job creation & parsed JD chips, bulk CSV candidate import, stage/notes pipeline, and Hunar Voice screenings.
- `/search` — Explainable people search (score bars + match reasons), multi-channel outreach, and campaign delivery logs.
- `/dashboard` — Executive analytics, visual pipeline/call/delivery bars, call answer viewer, and CSV export.
- `/attendance` — 100-site filterable attendance control tower, PIN check-in, Voice AI override, and CSV export.
- `/design` — No-smartphone workforce architecture and production hardening checklist.

## Local development

Copy `.env.example` to `.env.local` and set `NEXT_PUBLIC_API_URL` to the FastAPI origin (default `http://127.0.0.1:8000`). Run `npm ci` and `npm run dev`.

Validate before opening a PR:

```bash
npx next typegen && npx tsc --noEmit && npm run lint && npm run build -- --webpack
```
