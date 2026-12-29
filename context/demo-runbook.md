---
tags: [demo, gtm]
date: 2026-11-30
---
# Demo Runbook · Kadence — Monday 2026-12-07

> **Done, went well.** Next step: the pilot, [[2026-12-29-pilot-first-fieldwork-qc]].

Audience: **Kadence president director**. Goal of the meeting: get Kadence to agree to a
**design-partner pilot** for Fieldwork QC on one real project. Not a feature tour.
Pitch line: *"amplify your people, own a layer no vendor covers"* — see [[goals]], [[strategy-vs-coloop]].

Show **only the Fieldwork QC module**. Do not wander into the qual-parity screens (landing page,
analysis grid, chat) — that is CoLoop territory and dilutes the message.

---

## T-1 day / morning of: setup (≈10 min)

1. Start Docker Desktop, then from the repo root:
   ```bash
   docker compose up -d db redis minio backend worker
   ```
   `db` is on host port **5433** (a native Postgres usually owns 5432).
2. Check: `curl localhost:8000/health` → `"status":"healthy"`.
3. Frontend — use a **production build** for the demo (faster, no dev overlay / devtools button):
   ```bash
   cd frontend && npm run build && npm run start
   ```
   → http://localhost:3000
4. Log in: `researcher@demo.com` / `research123` (local seed user).
5. Open **Fieldwork QC → "Jakarta Fieldwork QC — Demo"**. Expect: 52 interviews · Approved 24 ·
   Fraud rejected 12 · Ineligible 3 · Needs review 13 · 70 flags. INT-007 tops the leaderboard.
6. Pre-open tabs: (a) batch list, (b) batch dashboard, (c) interview **R1042** (INT-007).
7. Keep `backend/tests/fixtures/fieldwork_qc_sample.csv` on the desktop for the live-upload moment.

**Do NOT click Confirm/Dismiss on the main demo batch while rehearsing** — it permanently changes the
numbers. Rehearse on a throwaway batch (create → import the CSV → it runs automatically).

---

## The 10-minute flow

| # | Min | Screen | What to say (Bahasa) |
|---|---|---|---|
| 1 | 1 | *(no screen)* | "Tim quant Kadence sekarang verifikasi 600+ file per hari secara manual. Satu interviewer nakal bisa merusak satu proyek — dan biasanya ketahuan telat, setelah klien komplain." |
| 2 | 1 | Batch list → **New batch** → upload CSV | "Ini data fieldwork mentah — export dari SurveyToGo / Excel, apa adanya. Upload, sistem langsung jalan." |
| 3 | 2 | Batch dashboard — stat cards | "52 interview, dalam hitungan detik: 24 lolos, 12 terindikasi **fabrikasi**, 3 **tidak eligible**. Fraud dan eligibility dipisah — screen-out itu bukan kecurangan, perlakuannya beda." |
| 4 | 1 | "Flags by check" chart | "Sembilan pemeriksaan otomatis: speeder, straightlining, GPS, jawaban duplikat, jeda antar-interview yang mustahil, audio, eligibility." |
| 5 | 2 | **Interviewer anomaly leaderboard** | "Ini yang paling penting: bukan cuma interview mana yang jelek, tapi **interviewer mana**. INT-007 — skor anomali 1.00. Semua interview-nya kena." |
| 6 | 1 | **GPS map** | "Kotak biru = area sampling. Titik di Surabaya itu di luar area. Dan delapan interview INT-007 semua di titik GPS yang **sama persis**." |
| 7 | 2 | Interview **R1042** detail | Read the flag sentences aloud: same GPS ×8, identical answers ×8, only 30s between interviews, 102s duration. "Mustahil secara fisik. Ini curbstoning — diisi dari meja, bukan di lapangan." |
| 8 | — | Confirm/Dismiss buttons *(point, don't click)* | "Keputusan akhir tetap di tangan QC officer Kadence — sistem yang menyaring, manusia yang memutuskan. Satu orang bisa review 600 file karena hanya perlu melihat yang di-flag." |
| 9 | 1 | *(close)* | "CoLoop dan tool AI lain mulai dari transkrip — mereka tidak pernah menyentuh **bagaimana data dikumpulkan**. Ini layer yang belum dimiliki vendor mana pun." → **the ask** |

**The ask:** one real (anonymised) fieldwork export from a recent Kadence project → we run it and
come back within a week with the findings. Nice-to-have: name a QC lead as the design-partner contact.

---

## Likely questions — honest answers

- **"Bisa baca langsung dari SurveyToGo / tSurvey?"** — The import pipeline and integration adapter
  exist; live connection needs API access from Kadence. CSV/XLSX export works today.
- **"Cek audio?"** — Audio *presence* is checked today. Matching audio content against answers
  (ASR) is the next phase; needs sample recordings from Kadence.
- **"Data kami disimpan di mana?"** — Designed for in-region hosting (Indonesia/SEA) and UU PDP;
  hosting target is chosen with the partner. Today's demo runs fully on this laptop.
- **"Aturannya bisa diubah?"** — Yes: thresholds (min/max duration, GPS area, quota bands, min gap
  between interviews) are per-batch rules.
- **"Berapa harganya?"** — Don't price on Monday. Pilot first; pricing follows measured hours saved.

## If something breaks
- Blank page / redirected to login → log in again (session cookie `qe_token`).
- Backend down → `docker compose restart backend` (≈15s), check `/health`.
- Charts look half-drawn → refresh once.
- Fallback: screenshots of each screen in a folder on the desktop (take them during rehearsal).
