# Qual Engine

AI platform for market-research operations, **Indonesia first**, built to win Kadence
International. Two halves:

- **Qual research platform**: upload or record interviews (Google Meet / Zoom), transcribe in
  Bahasa Indonesia, then analyse with grids, evidence, chat, clips and reports. The goal is to match
  CoLoop feature for feature.
- **Fieldwork QC / Verifier**: checks that fieldwork data is real (speeders, curbstoning, GPS,
  duplicate answers, impossible cadence). CoLoop doesn't have this; it's our differentiator.

> **Read next:** [`context/00-START-HERE.md`](context/00-START-HERE.md). The `context/` folder is
> the project's single source of truth (goals, roadmap, architecture, decisions). It doubles as an
> Obsidian vault.

---

## Run it locally

Requirements: Docker Desktop, Node 20+, Python 3.12 (only for running tests outside Docker).

```bash
# 1. Backend stack: Postgres, Redis, MinIO, API, Celery worker
cp .env.example .env            # set SECRET_KEY; LLM_PROVIDER + GEMINI_API_KEY or ANTHROPIC_API_KEY, DEEPGRAM_API_KEY for real AI
docker compose up -d db redis minio backend worker
curl localhost:8000/health      # -> "status":"healthy"   ·   API docs: http://localhost:8000/docs

# 2. Frontend (run natively; the frontend Dockerfile is outdated)
cd frontend && npm install
npm run dev                     # http://localhost:3000   (production-like: npm run build && npm run start)
```

The backend container runs `alembic upgrade head` and `seed.py` on start. Demo login (local seed
data only): **researcher@demo.com / research123**. The seeded "Jakarta Fieldwork QC — Demo" batch
holds 52 interviews and 70 flags.

| Service | Host port | Notes |
|---|---|---|
| Frontend (Next.js) | 3000 | `frontend/.env.local` → `NEXT_PUBLIC_API_URL=http://localhost:8000` |
| API (FastAPI) | 8000 | `/docs` for Swagger |
| Postgres | **5433** | 5432 is usually taken by a native Postgres on macOS |
| Redis | 6379 | Celery broker |
| MinIO | 9000 / 9001 | S3-compatible storage + console |

Without API keys the app uses a **mock LLM** and **mock transcription**. Everything works, but the
AI output is canned. Set `ANTHROPIC_API_KEY` and `TRANSCRIPTION_PROVIDER=deepgram` +
`DEEPGRAM_API_KEY` in `.env` for real output.

## Everyday commands

```bash
# Backend tests (SQLite, no services needed): 344 passed, 1 skipped
cd backend && python -m pytest

# Frontend type-check (ESLint isn't configured yet)
cd frontend && npx tsc --noEmit

# Database migrations (inside the backend container)
docker compose exec backend alembic upgrade head
docker compose exec backend alembic revision --autogenerate -m "describe change"

# Logs
docker compose logs -f backend worker
```

## Repository map

```
backend/                 FastAPI + SQLAlchemy + Alembic + Celery
  app/modules/<domain>/  NEW layout (MVVM): router.py · service.py · repository.py · models.py · schemas.py
  app/routers/           legacy routers, being migrated into app/modules/ one domain at a time
  app/core/              domain exceptions + their HTTP mapping
  app/tasks.py           Celery / background jobs
  alembic/               migrations
  tests/                 pytest suite (fixtures in tests/conftest.py)
frontend/                Next.js (App Router) + MUI + React Query
  app/**/page.tsx        routing only
  views/<domain>/        <X>View.tsx (UI) + logic/use<X>.ts (state & handlers)
  store/requests|queries HTTP calls · React Query hooks
  components/            atoms · moleculs · layouts
context/                 source of truth: goals, roadmap, architecture, decisions (Obsidian vault)
n8n/                     optional demo workflow (see n8n/README.md)
.claude/agents/          Claude Code sub-agent definitions
```

Code conventions (backend MVVM layers, frontend page/view/logic split, how errors work, which
modules are still legacy) are in [`context/architecture.md`](context/architecture.md). Read it
before adding a feature.

## Where to find things

| You want… | Read |
|---|---|
| Why this exists, what we're building next | [`context/goals.md`](context/goals.md), [`context/roadmap-indonesia.md`](context/roadmap-indonesia.md) |
| What works today vs what's mocked | [`context/build-status.md`](context/build-status.md) |
| How the code is organised | [`context/architecture.md`](context/architecture.md) |
| The Fieldwork QC module in depth | [`context/fieldwork-qc.md`](context/fieldwork-qc.md) |
| Why a past decision was made | [`context/decisions/`](context/decisions/) |
| Market-research jargon (FGD, IDI, curbstoning…) | [`context/glossary.md`](context/glossary.md) |
| Running the Kadence demo | [`context/demo-runbook.md`](context/demo-runbook.md) |
| Live API reference | http://localhost:8000/docs |

## Security notes
- API keys live server-side in `.env` (git-ignored) and are never sent to the browser.
- Every tenant table carries `org_id`; services and repositories always filter by it.
- Change `SECRET_KEY` and the DB/MinIO credentials for any shared or real deployment.
