---
tags: [anchor, roadmap]
date: 2026-11-30
---
# Roadmap · Indonesia-first, CoLoop-complete

Why this exists: Kadence's president director saw the work (2026-11-30) and said, in short, "good,
but not as complete as CoLoop". Direction changes per [[2026-11-30-direction-B-indonesia-coloop-complete]].
Source for CoLoop: coloop.ai/features, trust centre, pricing, enterprise pages, read 2026-11-30.

## The honest finding

The vault said the CoLoop-parity base was "done". The code says otherwise:

- **Backend:** most qual modules exist (grids, content analysis, chat/RAG, concept testing, clips/reels,
  evidence, reports), but they all run on **mock LLM + mock transcription** by default, and several are
  **not reachable**: `live_recorder.py` and `integrations.py` have no router; `ingestion`,
  `visualization` and `enterprise` routers exist but are **not mounted** in `main.py`.
- **Frontend:** only Fieldwork QC is a real product surface. There is **no UI** for upload,
  transcripts, grids, chat, clips, reports. A buyer clicking around sees a landing page and a QC module.

So the gap to CoLoop is mainly **UI + real AI + wiring**, not missing algorithms. That is good news:
most of the work is finishing, not inventing.

## Gap matrix (CoLoop → us)

Legend: ✅ works · 🟡 exists but mock / not mounted / partial · ❌ missing.  Priority = for Indonesia.

| CoLoop capability | Backend | UI | Prio | Indonesia note |
|---|---|---|---|---|
| Upload audio/video/transcript/spreadsheet | ✅ media + transcript upload | ❌ | **P0** | |
| **Meeting recording: Google Meet / Zoom / Teams** | 🟡 `live_recorder.py` (mock Recall.ai, no router) | ❌ | **P0** | Meet + Zoom dominate in ID; WhatsApp call later |
| Transcription (100+ langs) | 🟡 Deepgram/AssemblyAI/Whisper adapters, default `mock` | ❌ viewer | **P0** | Bahasa Indonesia + Indo-English code-mix; Jawa/Sunda later |
| Speaker labels (researcher vs participant), segments | 🟡 diarization only | ❌ | **P0** | |
| Translation / SimTrans | 🟡 translate endpoint (router not mounted) | ❌ | P1 | ID↔EN for global clients |
| PII redaction / masking | 🟡 enterprise module (router not mounted) | ❌ | P1 | **UU PDP** — selling point |
| Analysis grid | ✅ (mock LLM) | ❌ | **P0** | |
| Content analysis vs discussion guide | ✅ (mock LLM) | ❌ | **P0** | |
| Quote finder / evidence panel (claim → verbatim) | 🟡 evidence endpoints | ❌ | **P0** | trust = core of CoLoop's pitch |
| Thought-partner chat (RAG) | ✅ (mock LLM) | ❌ | **P0** | |
| Concept testing mode | ✅ (mock LLM) | ❌ | P1 | |
| Clips & highlight reels | ✅ | ❌ | P1 | |
| Report / PPT / Word export | 🟡 report export | ❌ | P1 | Kadence delivers in PPT |
| Skills / reusable templates | 🟡 prompts/templates | ❌ | P2 | |
| Memory (cross-project repository) | 🟡 cross-project search | ❌ | P2 | |
| Workspaces, roles, free viewers | 🟡 RBAC + collaboration | 🟡 | P2 | |
| Integrations (Drive, OneDrive, SharePoint, dscout…) | 🟡 mocks | ❌ | P2 | Google Drive first |
| API + MCP access | ❌ | — | P3 | |
| SOC 2 / GDPR / residency | ❌ | — | P3 | Instead: **UU PDP + hosting in Jakarta region** |
| **Fieldwork QC (not in CoLoop)** | ✅ | ✅ | keep | still our differentiator |

## Meeting recording — approach

Google Meet has no official "bot joins the call" API. Options, in order of effort:

1. **Import after the call (official APIs, cheap, reliable).** Google Meet REST API + Drive API pull
   the recording/transcript of a Workspace meeting; Zoom Cloud Recording API the same for Zoom.
   Needs OAuth per user and the meeting to be recorded by the host.
2. **Bot joins live (Recall.ai or similar).** One API for Meet, Zoom, Teams, Webex; works with any
   account. Paid per recorded hour; data passes through a US vendor (UU PDP disclosure needed).
3. **Self-built bot** (headless Chrome joining Meet). Brittle, breaks with Meet UI changes. Not advised.

Recommendation: ship **1** for Meet + Zoom (+ manual upload) first, add **2** behind the same
`RecordingProvider` interface when a client needs live joining. The existing `live_recorder.py`
already models platforms/statuses — refactor it into that interface instead of starting over.

## Architecture target

### Backend — "MVVM" for an API
MVVM is a UI pattern; on a FastAPI backend the faithful equivalent is:

| MVVM role | Backend layer | Rule |
|---|---|---|
| **Model** | `models.py` (SQLAlchemy) + `repository.py` | data + queries only, no HTTP, no business rules |
| **ViewModel** | `service.py` + `schemas.py` (Pydantic DTOs) | all business logic; returns DTOs, never ORM objects |
| **View** | `router.py` | thin HTTP: parse → call service → return DTO. No queries, no logic |

Organised **by domain module**, replacing today's `models_phase1..7.py` / `schemas_phase5..7.py` sprawl:

```
backend/app/
  core/            config, database, security, deps, errors, storage, llm/ (provider + mock)
  modules/
    auth/          router.py  service.py  repository.py  models.py  schemas.py
    projects/
    media/         uploads + transcription (providers: deepgram|assemblyai|whisper|mock)
    recordings/    meeting recording (providers: google_meet|zoom|recall|mock)
    analysis/      grids, content analysis, evidence, themes, reports
    chat/          RAG + thought partner
    clips/
    concept_testing/
    fieldwork_qc/  (already the cleanest — template for the others)
  workers/         celery app + tasks per module
  main.py          mounts every module router; nothing else
```

Migration is **incremental (strangler)**: one module at a time, API paths unchanged, tests green after
each move. No big-bang rewrite.

### Frontend — follow `elangsung/web-ecommerce`
- `app/**/page.tsx` = routing + metadata only (≤15 lines, **no hooks**).
- `views/<domain>/<X>View.tsx` = presentational, `'use client'`.
- `views/<domain>/logic/use<X>.ts` = **all** state, effects, handlers.
- `components/atoms` (Button, Badge…) → `components/moleculs` (domain-aware) → `sections`.
- `store/requests/<domain>.ts` (one request file per domain) + `store/slices/<domain>Slice.ts`,
  derived data via `createSelector`.
- Decision to confirm: web-ecommerce uses **Tailwind + Redux Toolkit**; we use **MUI + React Query**.
  We adopt the *structure* (page/view/logic, atoms/moleculs, per-domain requests) without a UI-library
  rewrite unless decided otherwise.

## Decisions confirmed by Wahyu (2026-11-30)
- Demo on 2026-12-07 still happens on **`main` (frozen)**; all Direction B work on branch
  `feat/direction-b-foundation`, merged after the demo.
- Recording: **official APIs first** (Google Meet/Drive + Zoom Cloud Recording); Recall.ai bot later.
- Frontend: adopt web-ecommerce **structure only**, keep MUI + React Query.
- Providers: **Anthropic (LLM) + Deepgram (ASR, Bahasa Indonesia)**.

## Phase 0 progress (branch `feat/direction-b-foundation`)
- ✅ Backend module pattern: `auth`, `projects`, `fieldwork_qc` migrated to router/service/repository;
  domain errors mapped centrally. Test failure set identical to before (no regressions).
- ✅ Frontend structure: login + all Fieldwork QC screens split into page / view / logic;
  `store/requests` + `store/queries`; moleculs (`StatCard`, `FlagCard`); `AppShell`.
- ✅ Conventions documented in [[architecture]].
- ⏳ Real providers: needs `ANTHROPIC_API_KEY` + `DEEPGRAM_API_KEY`, then set
  `TRANSCRIPTION_PROVIDER=deepgram` and test Bahasa transcripts + diarization.
- ✅ Test suite green (344 passed, 1 skipped; was 284 passed / 39 failed / 25 errors / 2 files
  not collectable). Fixing it surfaced **real app bugs**, now fixed: the **Clips & Reels router
  was never mounted** (missing background jobs, now implemented); **RAG indexing and every
  segment-writing ingestion path** (XLSX/WhatsApp upload, integrations, live recorder) used a
  non-existent `segment_index` column; chat sessions from a template saved messages with no
  session id; `decode_token(None)` crashed.

## Phase 1 progress — core qual loop

Sliced so each step is usable on its own:

| Slice | Scope | Status |
|---|---|---|
| **1a · Interviews in** | Projects UI rebuilt (was calling a 404 endpoint); project detail with interview list; add interview by recording upload / .txt-.docx / paste; transcript viewer (recording playback, click-to-seek, active-turn highlight, search, participants-only filter); **speaker roles** researcher/participant + display names (CoLoop parity); pasted "NAME: text" transcripts split into turns; retry failed transcription; Deepgram `nova-2` for Bahasa Indonesia. Backend `transcripts` module migrated to MVVM. | ✅ 2026-12-01 (mock ASR — real Deepgram untested until a key is added) |
| **1b · Meet / Zoom import** | `integrations` module: per-user OAuth (Google Meet REST v2 + Drive, Zoom Cloud Recording), tokens encrypted at rest, recent recordings list, import as **recording** (downloaded → our Bahasa transcription) or as the **Meet/Zoom transcript** (speaker turns). Settings → Connections; Add interview → "Meet / Zoom" tab. `RecordingProvider` interface so a Recall.ai bot can slot in later. | ✅ code 2026-12-01 (fakes only — needs `GOOGLE_CLIENT_ID`/`ZOOM_CLIENT_ID` to test live: [[integrations-setup]]) |
| **1c · Analysis grid** | New `analysis` module (MVVM). Grid = participants × research questions over chosen interviews; one Claude call per interview, cells cite **turn ids** and quotes are read back from the transcript (never generated). Researcher turns are context only. Offline **extractive** mode (keyword + light Indonesian stemming) when no key. Edit questions / re-run / delete; progress polling. | ✅ 2026-12-01 (extractive verified in browser; Claude path unit-tested with a fake client, not yet against the live API) |
| **1d · Evidence + content analysis** | Question-by-question synthesis with coverage ("5 of 7 participants"), key points with quotes, **evidence drawer**, "Open" jumps to the highlighted turn in the transcript, **.docx export**. Reuses `content_analysis_reports`. | ✅ 2026-12-01 |
| **1e · Chat** | New `chat` module (MVVM). Personal chats per project; no embeddings — the whole project corpus goes to Claude in a **cached** system block (keyword pre-filter only for huge projects); answers carry `[n]` markers resolved to verbatim turns (evidence drawer). Extractive fallback lists the best-matching participant turns. | ✅ 2026-12-01 (extractive verified in browser; Claude path unit-tested — the live API call reached Anthropic but the account has **no credits**) |

## Phase 2 progress — deliverables

| Slice | Scope | Status |
|---|---|---|
| **2a · PowerPoint export** | `GET /grids/{id}/report.pptx`: 16:9 deck (title, agenda, per-question summary + verbatim "voices", participant × question table split across slides, method appendix). Export menu Word / PowerPoint. | ✅ 2026-12-01 (content checked; visual check in PowerPoint/Keynote still to do) |
| **2b · Clips & highlight reels** | `clips` module: clip from transcript turns or an evidence quote (text-only "quote clips" for transcripts without media), ffmpeg cut on demand + cached, Clips tab, reels (order, preview in browser, render to MP4 with title/quote cards). | ✅ 2026-12-01 (render verified in Docker with a quote clip; video clips tested with ffmpeg fixtures) |
| **2c · PII masking (UU PDP)** | Deterministic detectors (name/honorific, phone, email, NIK, NPWP, card, bank account, address, plate, DOB, project terms) → consistent placeholders. Masked transcript view + PII summary; **masked before any AI call** (`MASK_PII_FOR_AI`, default on) while UI quotes stay verbatim. | ✅ 2026-12-01 |
| **2d · Translation ID↔EN** | Batch translation through the active LLM provider, aligned by turn; Original / Masked / English toggle in the transcript viewer. | ✅ 2026-12-01 (verified live with Gemini) |
| **2e · Concept testing (qual)** | `concepts` module reusing `concept_tests`: concepts + aliases + dimensions over chosen interviews → per participant × concept reaction (summary, sentiment, likes/dislikes, inferred 1–5 ratings) with verbatim turn citations; synthesis per concept + preferred concept + who-preferred-what. Percentages/averages computed in code. Concepts tab + results page (banner, scorecards, matrix, evidence drawer). | ✅ 2026-12-01 (verified live with Gemini on the demo FGD) |
| **2f · Masked deliverables** | Word/PowerPoint exports and reel renders can mask PII (UU PDP) with the same placeholders as the Masked transcript view; audio itself is not bleeped (UI says so). | ✅ 2026-12-01 |

Follow-ups noticed: the seeded demo interview's recording file doesn't exist (player shows 404); spoken names in reel audio are not bleeped.

## Phases

| Phase | Scope | Done when |
|---|---|---|
| **0 · Foundation** | Backend skeleton (`core/`, `modules/`), move `fieldwork_qc` + `auth` + `projects` as the pattern; frontend skeleton (`views/`, `logic/`, `atoms/moleculs`, `store/requests`), move Fieldwork QC + login. Real LLM provider switch (Anthropic) + real ASR provider. | QC demo still works; tests green; one module per layer shows the pattern |
| **1 · Core qual loop (P0)** | Project → upload / import Meet+Zoom recording → Bahasa transcript with speaker roles → transcript viewer → analysis grid → content analysis → evidence panel → chat | A full interview project can be run end-to-end in the UI, in Bahasa |
| **2 · Deliverables (P1)** | Clips & reels UI, PPT/Word export, concept testing UI, translation ID↔EN, PII masking (UU PDP) | A Kadence-style deliverable comes out of the tool |
| **Q · Fieldwork QC into Kadence's workflow** (✅ built 2026-12-01 — needs a real SurveyToGo export + Kadence QA review) | CAPI import adapters with column mapping (SurveyToGo export now, k-oins when its format is known, Dooblo API when credentials arrive); complete review audit trail; **ISO 20252 fieldwork-validation audit report** (coverage, flags, decisions with who/when/why, interviewer outcomes). See [[2026-12-01-next-phase-fieldwork-qc-integration-iso20252]]. | A real SurveyToGo export can be QC'd end to end and produces an audit report Kadence QA would file |
| **3 · Scale (P2)** — ⏸ after the pilot | Live bot (Recall.ai), Skills/templates, cross-project memory, workspaces + viewers, Google Drive import | |
| **4 · Enterprise (P3)** — ⏸ after the pilot | API/MCP, hosting in Jakarta region, UU PDP documentation, audit | |

## Schedule (updated 2026-12-29)

- **Now: pilot of Phase Q on one real SurveyToGo export.** What we need and when it counts as done:
  [[2026-12-29-pilot-first-fieldwork-qc]].
- **Phase 3 and Phase 4: on hold** until the pilot has a result. Not started.

### Earlier schedule (set 2026-12-01, superseded)

- **Until Mon 7 Dec — demo prep only:** turn on real transcription (Deepgram), clean test data out
  of the demo project, update [[demo-runbook]] (open with Fieldwork QC + SurveyToGo import + ISO
  20252 report, then the qual flow). No new features.
- **Week of 8 Dec — Phase 3 + Phase 4 ("full war"):** parallel agents, one per item, same pattern
  as Phases 1–Q. Needs from Wahyu/Kadence before or during that week: Recall.ai account (paid per
  recorded hour; US vendor → UU PDP disclosure), a cloud account + choice for Jakarta hosting
  (e.g. AWS ap-southeast-3), and legal/QA input for the UU PDP documentation.
- Feedback from the demo can reorder this.

SEA expansion (Taglish/Singlish, PDPA, other markets) is **parked**, not dropped.
