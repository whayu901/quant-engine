---
tags: [anchor, status]
---

# Build Status

_Updated 2026-06-30 — the Fieldwork QC wedge is now end-to-end (backend + UI), tech debt cleared, all merged to main._

## Pilot readiness: QC on any questionnaire — 2026-12-29 (branch, tests + build pass, tried in the browser)

Reading the code against what a real export looks like showed it would have judged a real study by the
demo's rules. Changed:
- **False fraud flags:** blank cells no longer count as identical answers; rows without an interviewer are
  no longer compared as one person (one such row also made the whole run fail); GPS 0,0 is "no fix".
- **Demo rules stay with the demo questionnaire.** Any other batch starts with length, rating questions,
  compared questions, quota and sampling area unset.
- **Checks that did not run are reported** on the dashboard and in the audit report (statement + "Run on").
- **QC setup screen** per batch (dashboard → QC setup): suggests question blocks, saves the rules, re-runs.
- `GET /batches/{id}/setup`; `PUT /batches/{id}/rules` now validates. No migration.
- Verified 2026-12-29: backend suite 631 passed, 1 skipped (needs seed data), including 22 new tests in
  `tests/test_qc_setup.py`; `next build` passes with type checking.
- Tried in the browser on a throwaway SQLite database, with import and QC running in the background like the
  Celery worker. Demo CSV: 52 interviews / 70 flags, no warnings. A synthetic Surabaya study with unknown
  question names: 0 flags before setup, then exactly the 9 planted issues after setup.
- Fixed from that trial: an allowed answer typed without Enter was dropped (valid respondents got rejected);
  the setup error was hidden when the form was scrolled; the batch list stayed on "Running"; the one-click
  demo CSV import showed "Import failed" and never ran QC when tasks run in a worker (Docker).
- **Not tried yet:** the real Docker stack (Postgres + Celery) and a real SurveyToGo export.

## Phase Q — Fieldwork QC into Kadence's workflow — 2026-12-01 (branch, 2 parallel agents, integrated + verified)

- **CAPI import adapters** (`fieldwork_qc/capi/`): SurveyToGo profile, saved mapping profiles (k-oins-ready), import wizard, Dooblo client (unverified). Verified on a scratch batch: synthetic SurveyToGo export → 52 imported, 1 skipped, 1 row problem → QC → 70 flags (same as the reference CSV).
- **Audit trail + ISO 20252 report** (`fieldwork_qc/audit/`): append-only review events, reason required to dismiss critical flags, Word/Excel audit report, dashboard audit card. Verified on the scratch batch (422 without reason, events with actor/time/reason, report "NOT YET VALIDATED: 67 of 70").
- Main demo batch untouched (52 interviews / 70 flags). Migrations `d1a1b2c3d4e5` + `d2b2c3d4e5f6` merged by `d3c3d4e5f6a7`.

## Phase 2e + 2f — 2026-12-01 (branch, 2 parallel agents, integrated + verified)

- **2e Concept testing (qual)** — `app/modules/concepts/` (routes `/projects/{id}/concept-tests`, `/concept-tests/{id}[/run|/results]`; legacy quant routes under `/api/v1/quant` untouched). Verified live with Gemini on the demo FGD (preferred concept, sentiment %, ratings with n, matrix with quotes). Fix during integration: participant codes (p1, p2) no longer leak into synthesis prose.
- **2f Masked deliverables** — `?mask_pii=true` on `report.docx` / `report.pptx`; reel render `{mask_pii: true}` (verified: NIK → `[NIK]`, speaker → "Participant 1" on the card).
- Migrations `c6f6a7b8c9d0` + `c7a7b8c9d0e1` merged by `c8b8c9d0e1f2` (applied on Postgres). Tests: 574 passed.

## Phase 1b + 2a–2d — 2026-12-01 (branch, built by 4 parallel agents, integrated + verified)

- **1b Meet/Zoom import** (`app/modules/integrations/`): OAuth connect per user, recordings list, import recording or transcript. Tested with fakes only (40 tests); live test needs Google/Zoom app credentials.
- **2a PPTX export** of grids (`analysis/pptx_export.py`).
- **2b Clips & reels** (`app/modules/clips/`, new routes; legacy `/api/v1` clips router still mounted for share links/templates). Docker runtime image now has `fonts-dejavu-core` for title cards.
- **2c PII masking** (`transcripts/pii.py`) wired into `analysis/runner.build_docs`, so grid, content analysis and chat send masked text to the LLM.
- **2d Translation** (`transcripts/translation.py`, Celery `translate_transcript`).
- Migrations `c1a1b2c3d4e5`, `c3c3d4e5f6a7`, `c4d4e5f6a7b8` merged by `c5e5f6a7b8c9` (applied on Postgres). Tests: 549 passed.

## LLM provider switch — 2026-12-01 (branch)

`LLM_PROVIDER=gemini | anthropic` (`app/core/llm_providers.py`). Gemini (`gemini-2.5-flash`, free
tier, **dummy data only**) is the working provider while flows are refined; Claude defaults moved
to `claude-sonnet-5` for the switch back. UI chips show "AI · Gemini" / "AI · Claude" /
"Extractive", plus a dummy-data reminder on Gemini results. **Verified live** on the seeded demo
FGD: grid + content analysis + chat all answer in Bahasa Indonesia with verbatim citations.
Live test fixes: Gemini client pinned to API `v1beta`; 5xx "overloaded" retried; chat schema
accepts `gemini`; transcripts with status `completed` (seed + legacy ingestion) now count as ready
for analysis/chat; chat column no longer overflows on long quotes. Tests: 409 passed.

## Phase 1e — project chat — 2026-12-01 (branch)

Project → **Chat** tab: ask questions about all interviews; answers cite turns with `[n]`
markers that open the quote. Live API check: the key in `.env` is accepted but the Anthropic
account has **no credits**, so grids/chat show "The Anthropic account has no credits left" until
credits are added (Console → Plans & Billing). Tests: 394 passed.
Since 2026-12-01 the repo folder itself is on `feat/direction-b-foundation` (no worktrees) and
the Docker demo stack runs it (migration `b1a0c0d1e2f3` applied, QC demo data intact).

## Phase 1c + 1d — analysis grid & content analysis — 2026-12-01 (branch)

Project → **Analysis** tab → new grid (name + research questions + interviews) → grid of
participants × questions with quoted evidence → evidence drawer → "Open" lands on the highlighted
turn → **Content analysis** tab (per-question synthesis, coverage, key points) → **.docx export**.
Found and replaced: the old "analysis grid" returned 4 hard-coded themes regardless of input.
Also fixed: hydration mismatch on every protected page (`ProtectedRoute`). Tests: 382 passed.
**Caveat:** without a valid `ANTHROPIC_API_KEY` results are extractive (labelled). The Claude path
is unit-tested with a fake client but not yet run against the live API.

## Phase 1a — interviews in — 2026-12-01 (branch `feat/direction-b-foundation`)

A researcher can now: create a project → add interviews (upload a recording, upload .txt/.docx,
or paste text) → open the transcript → play the recording and click any turn to jump to it →
mark speakers as researcher/participant and rename them → search / show participants only.
Backend `transcripts` module (MVVM) + migration `b1a0c0d1e2f3` (`transcripts.speaker_roles`).
Tests: 365 passed. Verified in the browser on an isolated SQLite DB (desktop + 375px mobile).
**Caveat:** transcription is still the mock provider; real Bahasa ASR needs `DEEPGRAM_API_KEY`.
Next: [[roadmap-indonesia]] slices 1b–1e.

## Direction B foundation — 2026-11-30 (branch `feat/direction-b-foundation`, not merged)

Phase 0 of [[roadmap-indonesia]]: backend modules auth / projects / fieldwork_qc moved to the MVVM
layout under `app/modules/`; frontend login + Fieldwork QC moved to the web-ecommerce structure
(views + logic hooks + `store/requests` + `store/queries`). Verified: QC tests 45/45, full-suite
failure set unchanged (39 failed / 25 errors, all pre-existing), end-to-end in the browser against
the demo DB. Conventions: [[architecture]].

Test suite repaired on the same branch: **344 passed, 1 skipped, 0 failed**. App bugs found and
fixed along the way: Clips & Reels router never mounted (missing jobs); `segment_index` → `idx` in
RAG indexing + ingestion + integrations + live recorder; template chat sessions; `decode_token(None)`.
Dead parallel architecture + its unit tests removed. Multimodal router still unmounted (known).

## Demo prep — 2026-11-30 (demo to Kadence: Mon 2026-12-07)

Full-stack smoke test of the QC flow (login → batch list → dashboard → interview → resolve flag;
import CSV → run → results match answer key). Fixed demo blockers:
- **Login loop:** token lived only in localStorage but `middleware.ts` gates on the `qe_token`
  cookie → every protected page bounced to /login. Now synced (`frontend/lib/auth-cookie.ts`).
- **CORS:** Docker backend allowed only :5173 (Vite era); Next.js runs on :3000. Added to compose + default.
- **db port 5433** remap (noted 2026-07-01) was never committed — now in `docker-compose.yml`.
- **New batch dialog** called `/api/projects` (404) → now `/projects`, single project pre-selected.
- **Flag evidence** shown as plain-language sentences (raw JSON behind a toggle); human check labels;
  critical flags first; answers sorted q1..q10; chart animations off (no half-drawn charts).
Runbook + talk track: [[demo-runbook]]. Known: frontend `Dockerfile` is still Vite-era — run the
frontend natively (`npm run build && npm run start`).

## Built — THE MOAT: Fieldwork QC / Verifier ✅ (new)

End-to-end and **validated against synthetic ground truth** (52 interviews; detector output matches
the answer key exactly). Detectors are **deterministic → demoable now without a real LLM**.

- **Backend (Phase 1–4):** models (FieldworkBatch / Interview / QCFlag / InterviewerScore, Alembic);
  CSV/XLSX import (ImportJob, idempotent); **9 detectors** (speeder, too_long, straightlining,
  gps_out_of_area, gps_identical, duplicate_openend, audio_presence, cadence_impossible, eligibility);
  QC scoring + status; interviewer-anomaly scoring; report (**fraud separated from eligibility**);
  reviewer console (resolve flags → recompute). Tenant-scoped, role-gated.
- **Frontend (Phase 6, Next.js + MUI):** batch list; batch dashboard (stat cards, per-check bar,
  trend line, anomaly leaderboard, GPS map with sampling-bbox overlay); interview table; interview
  detail (answers, map, flags + Confirm/Dismiss). Read-only + resolve.

## Built — CoLoop-parity base (table-stakes, Phase 0–7)

Auth/RBAC; ingestion (multi-format, SEA langs); analysis grid; chat/RAG (pgvector); quant
(surveys/stats); collaboration/enterprise (teams, SSO, audit); media; visualization. Backend
FastAPI + Postgres/SQLite + Alembic + Celery/Redis; frontend Next.js + MUI.

- Note: built largely against a **mock LLM** (`llm_mock.py`) — verify with real keys.

## Cleared — tech debt ✅

- Migration chain runs from an empty DB (`alembic upgrade head` green; single head).
- **Postgres verified (2026-07-01):** full stack now boots via `docker-compose up` on Postgres 16
  (backend `/health` 200; db/redis/minio healthy). Fixed several SQLite-only migration/seed bugs
  (`sa.DATETIME()`→`sa.DateTime()`, dropped a btree index on a JSON column, seed model-registration +
  field drift + FK-order flushes, added missing `slowapi` dep). Note: host 5432 is usually taken by a
  native Postgres → `db` container remapped to host 5433 (backend reaches `db:5432` internally).
- Frontend builds clean (`next build` green, no `ignoreBuildErrors`); dead Tailwind code removed.
- Open item: orphan `frontend/src/` is gitignored (harmless to CI/deploy; tidy up locally so local == repo).

## NOT built — needs an external input before it's worth doing

- **Phase 5 (audio-vs-answers):** needs real silent-audio + ASR. `audio_ref` is a placeholder.
  Buildable mock-first, but low real value until real audio exists.
- **Live integrations (SurveyToGo/Dooblo, tSurvey, KOINS, WhatsApp):** need API access/creds.
  The adapter can be **stubbed/pluggable now** (mock provider), real creds later.
- **Deploy + real LLM + UU PDP/PDPA hardening:** needs a hosting target, API keys
  (Anthropic/Deepgram), and a compliance pass.

## Next (GTM-first — see goals.md / strategy-vs-coloop.md)

The wedge is done. Highest-value next is **NOT more features** — it's making the wedge demoable and
pitching Kadence as a design partner. Heavy infra (Phase 5, live integrations, deploy) only earns its
cost **after** a partner is interested.
