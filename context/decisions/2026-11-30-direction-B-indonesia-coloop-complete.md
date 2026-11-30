---
tags: [decision]
date: 2026-11-30
---
# Decision · Direction B — Indonesia first, become CoLoop-complete

Supersedes the "stop expanding parity" part of [[2026-06-30-direction-A-parity-as-tablestakes]].

## Context
Wahyu showed the work to Kadence's president director (2026-11-30). Feedback: good, but **not as
complete as CoLoop**. A code check confirmed it: the qual modules exist in the backend but run on
mocks, several are not mounted, and there is almost no qual UI (see [[roadmap-indonesia]]).

## Decision (by Wahyu)
1. **Market: Indonesia first.** The wider SEA layer (Taglish/Singlish, PDPA, other markets) is
   parked, not dropped.
2. **Close the CoLoop gap for real**: a buyer must be able to run a full qual project in the UI, in
   Bahasa Indonesia, with real AI (no mocks in the demo path).
3. **Meeting integrations** (Google Meet, Zoom, Teams…) for recording are in scope, first-class.
4. **Fieldwork QC stays** as the differentiator CoLoop doesn't have; it is not expanded further now.
5. **Clean architecture**: backend reorganised by domain module in an MVVM-style split
   (router = View, service + DTO = ViewModel, model + repository = Model); frontend follows the
   `elangsung/web-ecommerce` structure (thin page / view / logic hook, atoms / moleculs, per-domain requests).
   Done incrementally, never as a big-bang rewrite.

## Why
The buyer judges completeness against CoLoop. Without the core qual loop working in the UI, the
QC wedge alone does not win the account. Indonesia first keeps scope (language, compliance,
integrations) small enough to finish.

## Status
Plan: [[roadmap-indonesia]]. Phase 0 (foundation) next.
