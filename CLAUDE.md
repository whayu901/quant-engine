# Quant Engine — Project Memory

> Claude Code loads this file every session. Read it first, then re-anchor before acting.

**What this is:** a Southeast-Asia-first AI platform for market-research operations, built to
win **Kadence International** as a client by doing what CoLoop.ai can't.

## Session-start protocol (every time)
1. Read `context/00-START-HERE.md`, `context/goals.md`, `context/roadmap-indonesia.md`,
   `context/strategy-vs-coloop.md`, `context/build-status.md`.
2. Don't rebuild or re-decide settled things; check `context/decisions/` for the *why*.
3. If a request conflicts with `goals.md` or its non-goals, flag it and ask. Do not silently drift.

## Source of truth — read this twice
`context/` is the **single source of truth**. The 40+ `*.md` files at the repo root are
**historical / working notes** — do NOT treat them as current strategy. If anything conflicts
with `context/goals.md` or `context/strategy-vs-coloop.md`, **the vault wins.** (One old doc
literally says the goal is to "compete with coloop.ai" on qual — that is the superseded strategy.)

## The rule that prevents drift (Direction B — 2026-11-30, supersedes A)
Kadence's buyer judged us against CoLoop and found us incomplete. Current direction:
1. **Indonesia first** — SEA layer parked.
2. **CoLoop-complete for real**: the qual modules mostly exist in the backend but run on mocks, some
   aren't mounted, and there is almost no qual UI. Finish + wire + build UI; don't reinvent.
3. **Meeting integrations** (Google Meet, Zoom, Teams) for recording are first-class.
4. **Fieldwork QC** stays as the differentiator; don't expand it now.
5. **Architecture**: backend by domain module, MVVM-style (router=View, service+DTO=ViewModel,
   model+repository=Model); frontend follows `elangsung/web-ecommerce` (thin page / view / logic hook).
   Incremental migration only.
Plan + gap matrix: `context/roadmap-indonesia.md`.

## Keeping this memory fresh
- Meaningful decision -> append a dated note to `context/decisions/`.
- Build state changed -> update `context/build-status.md`.
- You edit the vault with normal file tools (it's in this repo; no MCP needed). Human edits in Obsidian.

## Stack (summary; see `context/architecture.md` and `context/build-status.md`)
FastAPI + Postgres/SQLite + Alembic + Celery + Redis (multi-tenant, JWT/RBAC, usage metering) ·
React + Vite frontend · pgvector RAG · pluggable ASR + S3/MinIO · n8n (demo conductor only).
