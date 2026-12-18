# ADR 0002: React UI served by the API, bilingual es-MX and en

- Status: Accepted
- Date: 2026-12-18

## Context
Tlapia needs two screens: policyholder intake and adjuster review. The architecture review proposed FastAPI + HTMX to avoid a frontend build. The owner prefers React, which adds roughly 3–5 hours of work.

## Decision
- **React + Vite + TypeScript** in `web/`, built to static files and served by FastAPI from the same Cloud Run service. The service stays single and scale-to-zero (ADR 0001).
- **A typed API client generated from FastAPI's OpenAPI schema**, so the UI and API contracts cannot drift silently.
- **Locales are exactly `es-MX` (default) and `en`.**
  - UI strings live in message catalogs; the i18n library is chosen in M3 after checking current docs.
  - Domain enums and field names are English and language-neutral.
  - Only free-text output (the claim summary) is written in the claim's locale.
  - Evals report accuracy per locale.

## Rejected alternatives
- **FastAPI + HTMX.** No build step, but less reusable and a weaker full-stack demonstration.
- **A separate frontend service.** A second deployment and CORS, with no benefit at this scale.
