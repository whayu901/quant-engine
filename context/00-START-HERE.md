---
tags: [moc, index]
---
# 00 · Start Here

The project's single source of truth. Developers start with `README.md` (setup) and then this
page. Claude Code reads it every session; humans can edit it in Obsidian.

## The anchor — read first
- [[goals]] — north star, current direction (B: Indonesia first), non-goals
- [[roadmap-indonesia]] — **current plan**: CoLoop gap matrix, recording approach, phases, progress
- [[build-status]] — what works today vs what's mocked (don't redo settled work)
- [[strategy-vs-coloop]] — how we win against CoLoop

## How the code works
- [Manual book (7 bab, dengan diagram)](manual/00-mulai-di-sini.md) — panduan memahami seluruh software, urutan belajar, checklist per bab; [temuan penting](manual/99-temuan-penting.md)
- [[architecture]] — stack, backend MVVM modules, frontend page/view/logic, errors, tests
- [[fieldwork-qc]] — the Fieldwork QC module: detectors, scoring, code map, test dataset
- [[integrations-setup]] — where secrets go (`.env` only), AI keys, Google Meet / Zoom credentials

## Reference
- [[glossary]] — Kadence / market-research terms
- [[agent-catalog]] — research agents mapped to the value chain
- [[demo-runbook]] — Kadence demo 2026-12-07 (done, went well): setup, 10-min flow, Q&A
- [[fde-learning]] — personal study plan (FDE labs L0–L9, worksheets, progress table); the pilot always comes first

## Decisions (newest first)
- [[2026-12-29-pilot-first-fieldwork-qc]]
- [[2026-12-01-next-phase-fieldwork-qc-integration-iso20252]]
- [[2026-12-01-llm-provider-switch-gemini-first]]
- [[2026-11-30-direction-B-indonesia-coloop-complete]]
- [[2026-06-30-direction-A-parity-as-tablestakes]]
- [[2026-06-22-quant-first-and-fieldwork-wedge]]

## How this vault works
- `CLAUDE.md` (repo root) tells Claude to read these notes at every session start.
- Docs are kept **few on purpose**: update a note here rather than adding a new top-level file.
- New decision -> add a dated note in `decisions/` and link it above.
- New module worth explaining -> add a note like [[fieldwork-qc]] and link it under "How the code works".
- This folder **is** the Obsidian vault — open `context/` as a vault in Obsidian.
