---
tags: [reference, architecture]
---
# Architecture

> If this conflicts with the actual repo, the repo wins — update this file.

## Stack
- **Backend:** FastAPI (Python) — chosen over Node because the roadmap grows into quant/stats/ML.
- **Async:** Celery + Redis (transcription, analysis, QC runs as tasks).
- **DB:** Postgres (Docker, host port 5433) / SQLite (tests). Every row scoped by `org_id`.
- **Storage:** pluggable local / S3 / MinIO.
- **ASR:** pluggable provider (mock / Deepgram / AssemblyAI / Whisper). Indonesia default: Deepgram.
- **LLM:** switchable — Gemini (testing, dummy data) or Anthropic Claude (`claude-sonnet-5`), via `LLM_PROVIDER`; new modules fall back to extractive mode without a key, legacy routers to `llm_mock.py`.
- **Frontend:** Next.js (App Router) + MUI + React Query (server state) + Redux (auth only).
- **Auth:** JWT, roles (admin / researcher / viewer). Token in localStorage **and** `qe_token`
  cookie (the Next.js middleware gates routes on the cookie).

## Backend conventions — MVVM for an API (Direction B, 2026-11-30)

MVVM is a UI pattern; on the API it maps to three layers per **domain module**:

| MVVM | File | May | Must not |
|---|---|---|---|
| **View** | `router.py` | parse request, pick the service via `Depends`, return its DTO | query the DB, contain rules, raise `HTTPException` for business errors |
| **ViewModel** | `service.py` + `schemas.py` | business rules, tenant checks, state changes, dispatch Celery tasks; return Pydantic DTOs | import FastAPI, return ORM objects |
| **Model** | `models.py` + `repository.py` (+ pure logic e.g. `engine.py`) | SQLAlchemy entities, tenant-scoped queries | make business decisions |

```
backend/app/
  core/           exceptions.py (domain errors), http_errors.py (domain error -> HTTP status)
  modules/
    auth/         router · service · repository           (User/Org entities stay in app/models.py)
    projects/     router · service · repository           (Project entity stays in app/models.py)
    fieldwork_qc/ router · service · repository · models · schemas · engine · importer · sources
  main.py         mounts module routers + registers the domain-error handler
```

Errors: services raise `app.core.exceptions.*` (`ResourceNotFoundException` → 404,
`ValidationException` → 422, `BusinessRuleViolationException` → 400, `ConflictException` → 409,
`AuthenticationException` → 401, `AuthorizationException` → 403). Pass `details={"field": ...}`
for form errors; the response keeps the `{"detail": {"message", "field"}}` shape.

**Migrated so far:** auth, projects, transcripts, analysis (new grids + content analysis),
chat (project thought-partner; the legacy `/api/v1/chat/*` router with OpenAI embeddings and a
retired Claude model is unused by the UI), fieldwork_qc. **Still legacy** (`app/routers/*`, `models_phaseN.py`, `schemas_phaseN.py`): the old
`/api/v1/analysis/*` endpoints (mock-only grid in `app/analysis_grid.py`, not used by the UI —
remove once nothing calls them), chat, clips, quantitative, collaboration, admin, usage, websocket,
multimodal.

**New modules (Direction B):** `integrations` (Meet/Zoom OAuth + import, `RecordingProvider`),
`clips` (clips + reels, ffmpeg cut/render), `transcripts/pii.py` (UU PDP masking, applied before
every LLM call via `analysis/runner.build_docs`) and `transcripts/translation.py`.

**LLM calls** (new code): `app/core/llm_providers.py` is the provider switch (`LLM_PROVIDER`).
`llm_for(settings, purpose)` returns a `JsonLLM` — `GeminiJSON` (google-genai,
`response_json_schema`, retries 429 for analysis) or `ClaudeJSON` (Anthropic
`beta.messages.create` with structured output via `output_config.format`, `effort`, prompt caching;
server-side refusal fallbacks only on models that support them) — or `None` → extractive mode.
`analysis/engine.LLMAnalyst` and `chat/engine.LLMChat` only see that interface, and
`friendly_llm_error` turns provider errors into readable UI messages. Citations are validated
against the transcript's own turn ids, so a model can't cite a turn that doesn't exist or belongs
to someone else. The legacy pipeline in `app/llm.py` still uses `MODEL_NAME`. Migrate one module per change, API paths
unchanged, test failure list unchanged or shorter.

**Removed 2026-11-30:** the unused parallel "clean architecture" attempt (`app/core/{database,
security,cache}.py`, `app/core/domain`, `app/core/interfaces`, `app/controllers/`,
`app/repositories/`, `app/services/auth_service.py`) and its `tests/unit/`. Nothing imported it.

**Known broken, not mounted:** `routers/multimodal.py` (waveform / video sync). It needs
`deps.get_current_active_user` and `settings.STORAGE_PATH`, and importing it pulls in
`models_phase6`, which redefines `media_processing_jobs` and crashes startup. `main.py` swallows
its `ImportError`. Not on the Indonesia P0/P1 path; fix when that feature is picked up.

**Tests:** `cd backend && pytest` → 344 passed, 1 skipped (needs seed data). Every test runs in a
rolled-back transaction (SQLite savepoints), rate limits are off, and uploads go to a temp dir.
Async tests run via `pytest-asyncio` (`asyncio_mode = auto`).

## Frontend conventions — follow `elangsung/web-ecommerce` (structure, not stack)

```
app/<route>/page.tsx                  routing only, ≤15 lines, NO hooks
views/<domain>/<X>View.tsx            presentational ('use client'), reads one logic hook
views/<domain>/logic/use<X>.ts        ALL state, effects, handlers, derived data
components/atoms/                     primitives, no domain knowledge
components/moleculs/                  domain-aware pieces (StatCard, fieldwork/FlagCard, InterviewTable…)
components/layouts/                   AppShell (auth guard + sidebar), PageLoader
store/requests/<domain>.ts            plain HTTP calls, one file per domain
store/queries/<domain>.ts             React Query hooks + keys (our equivalent of web-ecommerce slices)
helpers/<domain>/                     pure helpers (labels, colours, formatters)
```

Differences from web-ecommerce, on purpose: MUI instead of Tailwind; React Query instead of Redux
for server state (Redux stays for auth only). **Migrated:** login, projects (list + detail),
transcript viewer, Fieldwork QC (list, dashboard, interview). **Still legacy:** dashboard, analysis,
settings, admin, register.

Recordings need the bearer token, so the viewer fetches them as a Blob and plays an object URL
(`store/requests/transcripts.ts → recordingBlob`). Fine for interview-length files; switch to
short-lived signed URLs if very large videos become common.

## Boundaries
- **FastAPI owns the product hot path** (auth, tenant, usage, NDA client data stays in-infra).
- **n8n** = ecosystem conductor + visible-demo pipeline only; never in the NDA hot path.

## Indonesia-first requirements (see [[roadmap-indonesia]])
Bahasa Indonesia + Indo-English code-mix ASR · hosting in a Jakarta region + UU PDP ·
Google Meet / Zoom / Teams recording import · Google Drive · WhatsApp later.
