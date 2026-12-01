---
tags: [decision]
date: 2026-12-01
---

# Next phase: Fieldwork QC integration + ISO 20252 audit report (not Phase 3 qual)

**Decision.** After Phase 2 (qual deliverables) the next phase is **Phase Q — Fieldwork QC into
Kadence's workflow**: (1) import adapters for Kadence's CAPI exports — SurveyToGo today, k-oins
(their in-house replacement, status unknown) next — via a column-mapping layer so any CAPI export
works; (2) an **ISO 20252 fieldwork-validation audit report** with a complete review trail.
Phase 3 (live bot, Skills, cross-project memory, workspaces, Drive) waits.

**Why.** Wahyu's map of Kadence (from working there): Kadence already owns or is building the data
collection stack — SurveyToGo (external CAPI vendor), k-oins (in-house replacement), and a Global
IT team that builds software and is actively hiring. The **open gap is automated QC / fraud
detection — no tool exists**. Kadence is ISO 20252 certified, which requires fieldwork validation
and records of it; today that is manual and sample-based. Qual parity (CoLoop) is a market others
already sell into, and Global IT could build it; the QC layer is the part nobody covers.
Positioning: **a QC layer on top of their CAPI, not a replacement** — partner with Global IT.

**Risks noted.** Global IT may build QC themselves if we're slow; k-oins format/API unknown (the
mapping layer hedges this); ISO 20252 clause wording must be confirmed with Kadence QA — we
support the records, we don't certify.

**Open questions (ask Wahyu / Kadence).** What the president director looked at when saying "not as
complete as CoLoop"; who decides software purchases (country leadership vs Global IT); k-oins
export format and go-live date; SurveyToGo/Dooblo API access.
