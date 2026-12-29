---
tags: [reference, module, fieldwork-qc]
---
# Fieldwork QC / Verifier

The module CoLoop doesn't have: verify that fieldwork data is **real and clean** before anyone
analyses it — the work Kadence's QC team does by hand today (e.g. 600+ files/day on MyPertamina).
Replaces the old `FIELDWORK_QC_SPEC.md` and `fieldwork_qc_dataset_README.md`.

## Flow
1. Create a **batch** (one fielding dataset, tied to a project).
2. **Import** interviews: upload CSV/XLSX, or pull from an `Integration` (`mock` today;
   SurveyToGo/Dooblo is a stub until we get API credentials).
3. **QC setup** (dashboard → QC setup) for any questionnaire other than the demo's: interview length, rating
   questions, questions to compare, screening quota, sampling area. Unset = that check does not run.
4. **Run** the detectors (Celery task `run_fieldwork_qc`, idempotent — re-running replaces old flags).
5. Review: dashboard → interviewer leaderboard → interview detail → **Confirm / Dismiss** each flag.
   The interview is re-scored from its non-dismissed flags. Nothing is auto-rejected without a flag
   a human can see and overturn.

## Detectors (`backend/app/modules/fieldwork_qc/engine.py`)
Deterministic and explainable — every flag stores its evidence in `detail`; no LLM involved.

| Check | Severity | Catches |
|---|---|---|
| `speeder` | warn | duration below `speeder_below` (240s) |
| `too_long` | warn | duration above `too_long_above` (2400s) |
| `straightlining` | warn | identical answers across the rating block |
| `gps_out_of_area` | warn | GPS outside the sampling bounding box |
| `audio_presence` | warn | no recording linked |
| `gps_identical` | **critical** | same coordinates reused across interviews by one interviewer |
| `duplicate_openend` | **critical** | identical answer vector incl. open-end (copy-paste) |
| `cadence_impossible` | **critical** | next interview starts < `cadence_min_gap_sec` (60s) after the last |
| `eligibility` | **critical** | respondent outside quota (screen-out, *not* fraud) |
| `audio_mismatch` | **critical** | recording doesn't support the answers (Phase 5, needs real ASR) |

- **Fraud** = `gps_identical`, `duplicate_openend`, `cadence_impossible`, `audio_mismatch`.
  The report keeps fraud and eligibility on separate axes.
- **Score**: start at 1.0, −0.2 per warn, −0.5 per critical → `pass | flag | review | reject`.
- **Interviewer anomaly** = 0.5 × fabrication ratio + 0.2 × speeder ratio + 0.3 × flag rate.
- **Rules** are per batch (`FieldworkBatch.rules`), merged over `DEFAULT_RULES` — thresholds,
  `gps_bbox`, the straightlining/duplicate blocks, `eligibility` (`{question, allowed}`), audio thresholds.
  The `STUDY_RULES` defaults (length, blocks, quota, area) describe the demo study, so they only apply when
  the batch has the demo's questions. `None` switches a check off.
- **Checks that did not run** (`engine.check_status`) are shown on the dashboard and in the audit report with
  the reason: a missing rule, or data that does not contain what the check needs.
- **Missing data is never evidence:** blank answers, rows without an interviewer and GPS 0,0 are skipped.

## Code map (MVVM, see [[architecture]])
```
backend/app/modules/fieldwork_qc/
  models.py      FieldworkBatch, Interview, QCFlag, InterviewerScore
  engine.py      detectors, scoring, report (pure functions)
  qc_setup.py    questionnaire profile, suggested blocks, rule validation (pure)
  importer.py    CSV/XLSX -> Interview rows (idempotent on external_id)
  sources.py     integration providers (mock, surveytogo stub)
  repository.py  tenant-scoped queries        (Model)
  service.py     business operations          (ViewModel)
  router.py      /api/v1/fieldwork-qc/*       (View)
backend/app/tasks.py   run_fieldwork_qc · import_fieldwork_batch · verify_interview_audio
frontend/views/fieldwork-qc/   BatchListView · BatchDashboardView · InterviewDetailView (+ logic/)
```

## Test dataset (`backend/tests/fixtures/`)
Synthetic, seeded (`random.seed(42)`), safe to commit. Regenerate/scale with
`backend/scripts/gen_fieldwork_data.py`.
- `fieldwork_qc_sample.csv` — 52 interviews, 7 interviewers: 24 clean, 28 with planted issues.
- `fieldwork_qc_expected.csv` — answer key: `external_id -> expected_checks`.

Columns: `external_id, interviewer_id, respondent_ref, started_at, ended_at, duration_sec, gps_lat,
gps_lng, audio_ref` (empty = no audio), `q1_age` (band), `q2_gender`, `q3..q8` (Likert 1–5 block),
`q9_brand_word` (open-end), `q10_nps`.

| Interviewer | Planted behaviour |
|---|---|
| INT-001/002/003 | clean, plus one missing-audio row and two eligibility failures |
| INT-004 | speeders (one also ineligible) |
| INT-005 | straightliners + one `too_long` |
| INT-006 | GPS out of area (Surabaya) + identical coordinates |
| INT-007 | **full curbstoner** — every check fires; tops the anomaly ranking |

Expected totals: speeder 14 · straightlining 13 · gps_identical 12 · audio_presence 9 ·
duplicate_openend 8 · cadence_impossible 8 · eligibility 3 · gps_out_of_area 2 · too_long 1
(70 flags; 24 pass / 13 flag / 15 reject). `tests/test_fieldwork_qc.py` asserts all of this.

## CAPI import (Phase Q, 2026-12-01) — `fieldwork_qc/capi/`
Import wizard (batch list → upload icon): upload → detected profile + confidence → column mapping →
preview with row problems → import → run QC. Profiles: `qual_engine_csv` (fixture format),
`surveytogo` (header aliases like SbjNum/Srvyr/VStart/VEnd/Latitude, day-first dates, decimal-comma
GPS, `HH:MM:SS` durations, `;` delimiter, xlsx), `generic` + **saved org profiles** (for k-oins until
its format is known). Endpoints: `POST /imports/preview`, `POST /batches/{id}/import-with-mapping`,
`GET/POST/DELETE /import-profiles`. Dooblo API client in `capi/dooblo.py` (contract assumed —
unverified until Kadence grants access).
**Confirm with Kadence:** real SurveyToGo header names. Question names can be anything: pick them in QC
setup (renaming columns in a saved profile is no longer needed).
Verified: the synthetic SurveyToGo export (`tests/fixtures/capi/`) yields the same 70 flags.

## Audit trail + ISO 20252 report (Phase Q, 2026-12-01) — `fieldwork_qc/audit/`
- Append-only `qc_review_events` (who / when / from→to / reason) for confirm, dismiss, reopen,
  notes, exclude/reinstate, rules changes and QC runs; `qc_flags.reviewed_at`. Dismissing a
  **critical** flag requires a written reason (422 otherwise). Old reviews without events show as
  "reviewed, time not recorded" (no invented timestamps).
- Report: `GET /batches/{id}/audit-report[.docx|.xlsx]` — cover, validation statement ("NOT YET
  VALIDATED: N of M flags open" until all reviewed), coverage, outcomes (fraud vs eligibility),
  interviewers with *recommendations* (not decisions), method with batch thresholds, flag register
  and event log. States it *supports* ISO 20252 record-keeping; clause mapping to be confirmed by
  Kadence QA — no clause numbers are quoted.
- Dashboard "Fieldwork validation audit" card; interview detail shows reviewer/time/reason per flag
  and a History timeline.
- Note: re-running QC resets flags to open (review events are kept); the report's interviewer table
  is recomputed from non-dismissed flags, the dashboard leaderboard uses run-time scores.

## Not built yet
- Real audio-vs-answers (needs real recordings + ASR; the check runs on mocked transcripts today).
- Live SurveyToGo/Dooblo pull (client written, needs API access from Kadence) and k-oins (format unknown).
