"""Assemble the ISO 20252 fieldwork-validation audit data for one batch.

Pure data assembly (reads through the repository, no writes). The docx/xlsx
renderers and the JSON endpoint all consume `AuditBundle`, so every format
shows identical numbers.

Wording rule: this supports fieldwork-validation record-keeping. It does not
quote ISO clause numbers or required sample percentages; clause mapping is for
Kadence QA to confirm.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from .. import engine
from .recorder import legacy_review_events, rules_hash
from .schemas import (
    AuditCover, AuditCoverage, AuditInterviewer, AuditLogSummary, AuditMethod,
    AuditMethodCheck, AuditOutcomes, AuditReportOut, CheckCoverage, ExcludedInterview,
)

CHECK_LABEL = {
    "speeder": "Speeder", "too_long": "Implausibly long", "straightlining": "Straightlining",
    "gps_out_of_area": "GPS outside sampling area", "gps_identical": "Identical GPS",
    "duplicate_openend": "Duplicate answers", "audio_presence": "No audio",
    "cadence_impossible": "Impossible cadence", "eligibility": "Ineligible respondent",
    "audio_mismatch": "Audio vs answers mismatch",
}

SEVERITY_ORDER = {"critical": 0, "warn": 1, "info": 2}

# Interviewer recommendation tool defaults (documented in the report itself).
REMOVE_CONFIRMED_AT = 3
HIGH_ANOMALY = 0.6
MONITOR_ANOMALY = 0.3

SUPPORT_STATEMENT = ("This report supports ISO 20252 fieldwork-validation record-keeping. "
                     "Clause mapping to be confirmed by Kadence QA.")


@dataclass
class AuditBundle:
    report: AuditReportOut
    flag_register: list[dict] = field(default_factory=list)
    event_log: list[dict] = field(default_factory=list)


def label(check: str) -> str:
    return CHECK_LABEL.get(check, check.replace("_", " ").capitalize())


def _pct(n: int, d: int) -> float:
    return round(100.0 * n / d, 1) if d else 0.0


def evidence_summary(check: str, d: Optional[dict]) -> str:
    """One plain-language line of evidence for the register."""
    d = d or {}
    try:
        if check == "speeder":
            return f"Duration {d.get('duration_sec')}s, below {d.get('threshold')}s minimum"
        if check == "too_long":
            return f"Duration {d.get('duration_sec')}s, above {d.get('threshold')}s maximum"
        if check == "straightlining":
            return f"Identical answer ({d.get('value')}) across {len(d.get('block') or [])} rating questions"
        if check == "gps_out_of_area":
            return f"GPS {d.get('lat')}, {d.get('lng')} outside the sampling area"
        if check == "gps_identical":
            return (f"GPS {d.get('lat')}, {d.get('lng')} reused by {d.get('count')} interviews "
                    f"of the same interviewer")
        if check == "duplicate_openend":
            return f"Identical answer set repeated in {d.get('count')} interviews of the same interviewer"
        if check == "audio_presence":
            return str(d.get("reason") or "No audio recording")
        if check == "cadence_impossible":
            return (f"Interview {str(d.get('reason', '')).replace('_', ' ')} with {d.get('with')} "
                    f"(gap {d.get('gap_sec')}s, minimum {d.get('min_gap_sec')}s)")
        if check == "eligibility":
            # Flags written before QC setup existed carry q1_age instead of question/value.
            question, value = d.get("question") or "q1_age", d.get("value", d.get("q1_age"))
            return f"{question} = {value}, not in allowed {d.get('allowed')}"
    except Exception:  # noqa — evidence is best-effort text
        pass
    items = [f"{k}={v}" for k, v in d.items() if k != "reviewer_note"]
    return "; ".join(items)[:300]


def _run_notes(checks: list[dict], flags) -> dict[str, tuple[bool, str]]:
    """check -> (ran, what it covered or why it did not run)."""
    notes = {c["check"]: (c["ran"], f"{c['evaluated']} of {c['total']} interviews" if c["ran"]
                          else f"Not run: {c['reason']}") for c in checks}
    heard = any(f.check == engine.AUDIO_MISMATCH for f in flags)
    notes[engine.AUDIO_MISMATCH] = (heard, "On request, per interview" if heard else
                                    "Not part of the batch run (on request, per interview)")
    return notes


def _method_checks(rules: dict, notes: dict[str, tuple[bool, str]]) -> list[AuditMethodCheck]:
    bb = rules.get("gps_bbox")
    quota = engine.eligibility_rule(rules)
    rating = rules.get("straightlining_block")
    compared = rules.get("duplicate_block")
    rows = [
        ("speeder", "Interview duration is shorter than a plausible minimum.",
         f"duration < {rules['speeder_below']} s" if rules.get("speeder_below") else "not set"),
        ("too_long", "Interview duration is longer than a plausible maximum.",
         f"duration > {rules['too_long_above']} s" if rules.get("too_long_above") else "not set"),
        ("straightlining", "The same answer is given to every question in the rating block.",
         f"block: {', '.join(rating)}" if rating else "not set"),
        ("gps_out_of_area", "Interview location falls outside the sampling area.",
         f"lat {bb['lat_min']}..{bb['lat_max']}, lng {bb['lng_min']}..{bb['lng_max']}" if bb else "not set"),
        ("gps_identical", "Two or more interviews by the same interviewer share identical coordinates.",
         "identical coordinates (6 d.p.) within one interviewer, 2+ interviews"),
        ("duplicate_openend", "Two or more interviews by the same interviewer have an identical full answer set.",
         f"identical answers across {len(compared)} questions, 2+ interviews" if compared else "not set"),
        ("cadence_impossible", "Back-to-back interviews by one interviewer overlap or are too close together.",
         f"gap < {rules.get('cadence_min_gap_sec')} s or overlap"),
        ("eligibility", "Respondent does not meet the screening criteria (a screen-out, not fraud).",
         f"{quota[0]} in {quota[1]}" if quota else "not set"),
        ("audio_presence", "No audio recording is attached to the interview.", "audio reference missing"),
        ("audio_mismatch", "Audio contradicts the recorded answers or is too short / single speaker.",
         f"speakers >= {rules.get('audio_min_speakers')}, speech span >= "
         f"{rules.get('audio_min_speech_ratio')} x duration"),
    ]
    return [AuditMethodCheck(check=c, label=label(c), severity=engine.SEVERITY.get(c, "warn"),
                             description=desc, threshold=thr, ran=notes[c][0], run_note=notes[c][1])
            for c, desc, thr in rows]


METHOD_STATEMENTS = [
    "Every imported interview goes through the automated checks (100% of the batch, not a sample). The table of checks shows how many interviews each check could judge, and which checks did not run and why.",
    "All checks are deterministic rules: the same data and the same thresholds always produce the same flags. No AI model decides whether an interview is valid.",
    "A flag is a signal, not a verdict. A human reviewer confirms or dismisses each flag; dismissing a critical flag requires a written reason.",
    "Every review action is recorded in an append-only log with the reviewer, time, reason and the interview status before and after. Events cannot be edited or deleted.",
    "Fraud (fabrication) signals and eligibility (screen-out) signals are reported on separate axes.",
    "Interviewer recommendations are indicative and for the fieldwork manager to decide; they are not decisions.",
    SUPPORT_STATEMENT,
]


def _recommend(confirmed: int, open_fab: int, anomaly: float) -> tuple[str, str]:
    if confirmed >= REMOVE_CONFIRMED_AT:
        return (f"Consider removing from project and back-checking all interviews "
                f"({confirmed} interviews with confirmed fraud)", "remove")
    if confirmed >= 1:
        return (f"Back-check all interviews by this interviewer "
                f"({confirmed} with confirmed fraud)", "back_check")
    if open_fab or anomaly >= HIGH_ANOMALY:
        return ("Complete review of outstanding flags; consider back-checking a sample", "back_check")
    if anomaly >= MONITOR_ANOMALY:
        return ("Monitor; spot back-check suggested", "monitor")
    return ("No action indicated by the checks", "none")


def build_audit(repo, batch, user=None) -> AuditBundle:
    interviews = repo.all_interviews(batch.id)
    iv_by_id = {iv.id: iv for iv in interviews}
    flags = repo.flags_for_batch(batch.id)
    events = repo.all_events(batch.id)
    rules = engine.resolve_rules(batch.rules, interviews)
    checks = engine.check_status(interviews, rules)
    names = repo.user_names({f.reviewer_id for f in flags if f.reviewer_id}
                            | {e.actor_id for e in events if e.actor_id})
    now = datetime.utcnow()

    # --- cover -------------------------------------------------------------
    starts = [iv.started_at for iv in interviews if iv.started_at]
    ends = [iv.ended_at or iv.started_at for iv in interviews if (iv.ended_at or iv.started_at)]
    project = repo.get_project(batch.project_id)
    runs = [e for e in events if e.action == "qc_run"]
    n_rule_changes = sum(1 for e in events if e.action == "rules_changed")
    cover = AuditCover(
        batch_id=batch.id, batch_name=batch.name, project_id=batch.project_id,
        project_name=getattr(project, "name", None), data_source=batch.source or "unknown",
        batch_status=batch.status or "unknown",
        fieldwork_start=min(starts) if starts else None, fieldwork_end=max(ends) if ends else None,
        generated_at=now, generated_by=(getattr(user, "name", None) or getattr(user, "email", None)),
        rules_version=f"v{n_rule_changes + 1}-{rules_hash(rules)}",
        last_qc_run_at=(runs[-1].created_at if runs else batch.completed_at),
    )

    # --- coverage ----------------------------------------------------------
    received = len(interviews)
    checked = sum(1 for iv in interviews if iv.qc_status != "pending")
    st = Counter(f.status for f in flags)
    sev = Counter(f.severity for f in flags)
    per_check: dict[str, Counter] = defaultdict(Counter)
    for f in flags:
        per_check[f.check][f.status] += 1
        per_check[f.check]["_total"] += 1
        per_check[f.check]["_sev:" + f.severity] += 1
    by_check = []
    for c, cnt in per_check.items():
        sev_c = min((k[5:] for k in cnt if k.startswith("_sev:")), key=lambda s: SEVERITY_ORDER.get(s, 9))
        by_check.append(CheckCoverage(check=c, label=label(c), severity=sev_c, flags=cnt["_total"],
                                      open=cnt["open"], confirmed=cnt["confirmed"],
                                      dismissed=cnt["dismissed"]))
    by_check.sort(key=lambda r: (-r.flags, r.check))

    flags_by_iv: dict[str, list] = defaultdict(list)
    for f in flags:
        flags_by_iv[f.interview_id].append(f)
    flagged_ivs = [i for i, fl in flags_by_iv.items() if fl]
    fully = sum(1 for i in flagged_ivs if all(f.status != "open" for f in flags_by_iv[i]))
    flags_with_events = {e.flag_id for e in events
                         if e.flag_id and e.action in ("confirmed", "dismissed", "reopened")}
    legacy_unknown = sum(1 for f in flags if f.status != "open" and f.reviewed_at is None
                         and f.id not in flags_with_events)
    open_n = st["open"]
    pending_n = received - checked
    complete = open_n == 0 and pending_n == 0 and received > 0
    if received == 0:
        statement = "NOT YET VALIDATED: no interviews have been imported."
    elif pending_n:
        statement = (f"NOT YET VALIDATED: automated checks have not completed for "
                     f"{pending_n} of {received} interviews.")
    elif open_n:
        open_ivs = sum(1 for i in flagged_ivs if any(f.status == "open" for f in flags_by_iv[i]))
        statement = (f"NOT YET VALIDATED: {open_n} of {len(flags)} flags remain open "
                     f"(awaiting human review) across {open_ivs} interviews.")
    else:
        statement = (f"All {len(flags)} flags raised have been reviewed by a human reviewer."
                     if flags else "No flags were raised; all interviews passed the automated checks.")
    not_run = [label(c["check"]) for c in checks if not c["ran"]] if received else []
    if not_run:
        statement += f" Checks that did not run on this batch: {', '.join(not_run)}."
    coverage = AuditCoverage(
        interviews_received=received, interviews_checked=checked, pct_checked=_pct(checked, received),
        flags_total=len(flags), flags_open=open_n, flags_confirmed=st["confirmed"],
        flags_dismissed=st["dismissed"], flags_reviewed=st["confirmed"] + st["dismissed"],
        pct_flags_reviewed=_pct(st["confirmed"] + st["dismissed"], len(flags)),
        flags_by_severity={k: sev.get(k, 0) for k in ("critical", "warn", "info")},
        by_check=by_check, flagged_interviews=len(flagged_ivs),
        flagged_interviews_fully_reviewed=fully,
        pct_flagged_interviews_reviewed=_pct(fully, len(flagged_ivs)),
        legacy_reviews_time_unknown=legacy_unknown,
        checks_not_run=not_run, validation_complete=complete, validation_statement=statement,
    )

    # --- exclusions (latest exclude/reinstate event per interview) ---------
    latest: dict[str, Any] = {}
    for e in events:
        if e.action in ("interview_excluded", "interview_reinstated") and e.interview_id:
            latest[e.interview_id] = e
    excluded = []
    for iid, e in latest.items():
        if e.action == "interview_excluded" and iid in iv_by_id:
            iv = iv_by_id[iid]
            excluded.append(ExcludedInterview(
                interview_id=iid, external_id=iv.external_id, interviewer_id=iv.interviewer_id,
                reason=e.note, excluded_by=e.actor_name, excluded_at=e.created_at))
    excluded.sort(key=lambda x: (x.external_id or ""))

    # --- outcomes ----------------------------------------------------------
    qs = Counter(iv.qc_status for iv in interviews)
    fab = engine.FABRICATION_CHECKS

    def _ivs_with(checks, statuses):
        return {f.interview_id for f in flags if f.check in checks and f.status in statuses}

    outcomes = AuditOutcomes(
        passed=qs["pass"], flag=qs["flag"], review=qs["review"], reject=qs["reject"],
        pending=qs["pending"],
        fraud_suspected=len(_ivs_with(fab, ("open", "confirmed"))),
        fraud_confirmed=len(_ivs_with(fab, ("confirmed",))),
        ineligible_suspected=len(_ivs_with({engine.ELIGIBILITY}, ("open", "confirmed"))),
        ineligible_confirmed=len(_ivs_with({engine.ELIGIBILITY}, ("confirmed",))),
        excluded_count=len(excluded), excluded=excluded,
    )

    # --- interviewers ------------------------------------------------------
    active = repo.active_checks_by_interview(batch.id)
    scores = engine.compute_interviewer_scores(interviews, active)
    ivs_by_interviewer: dict[Any, list] = defaultdict(list)
    for iv in interviews:
        ivs_by_interviewer[iv.interviewer_id].append(iv)
    interviewers = []
    for s in sorted(scores, key=lambda x: (-x["anomaly_score"], str(x["interviewer_id"]))):
        gids = {iv.id for iv in ivs_by_interviewer[s["interviewer_id"]]}
        gflags = [f for f in flags if f.interview_id in gids]
        confirmed_fraud = len({f.interview_id for f in gflags
                               if f.check in fab and f.status == "confirmed"})
        open_fab = sum(1 for f in gflags if f.check in fab and f.status == "open")
        rec, lvl = _recommend(confirmed_fraud, open_fab, s["anomaly_score"])
        interviewers.append(AuditInterviewer(
            interviewer_id=str(s["interviewer_id"]), interviews=s["n_interviews"],
            flagged_interviews=round(s["flag_rate"] * s["n_interviews"]),
            flag_rate=s["flag_rate"], anomaly_score=s["anomaly_score"],
            open_flags=sum(1 for f in gflags if f.status == "open"),
            confirmed_fraud_interviews=confirmed_fraud, recommendation=rec, recommendation_level=lvl))

    # --- method ------------------------------------------------------------
    statements = list(METHOD_STATEMENTS)
    statements.insert(-1,
        f"Interviewer recommendations use tool defaults: confirmed fraud in {REMOVE_CONFIRMED_AT}+ "
        f"interviews suggests removal; any confirmed fraud suggests a full back-check; anomaly score "
        f">= {HIGH_ANOMALY} or open fabrication flags suggest a sample back-check; >= {MONITOR_ANOMALY} "
        f"suggests monitoring.")
    method = AuditMethod(checks=_method_checks(rules, _run_notes(checks, flags)), statements=statements, rules=rules)

    # --- event log + register ---------------------------------------------
    legacy = legacy_review_events([f for f in flags if f.id not in flags_with_events], iv_by_id, names)
    event_log = legacy + [{
        "id": e.id, "batch_id": e.batch_id, "interview_id": e.interview_id, "flag_id": e.flag_id,
        "actor_id": e.actor_id, "actor_name": e.actor_name, "action": e.action, "check": e.check,
        "severity": e.severity, "interviewer_id": e.interviewer_id, "from_status": e.from_status,
        "to_status": e.to_status, "note": e.note, "qc_status_before": e.qc_status_before,
        "qc_status_after": e.qc_status_after, "qc_score_before": e.qc_score_before,
        "qc_score_after": e.qc_score_after, "meta": e.meta, "created_at": e.created_at,
        "time_unknown": False,
    } for e in events]
    for row in event_log:
        iv = iv_by_id.get(row.get("interview_id"))
        row["external_id"] = iv.external_id if iv else None

    last_decision: dict[str, Any] = {}
    for e in events:
        if e.flag_id and e.action in ("confirmed", "dismissed"):
            last_decision[e.flag_id] = e
    register = []
    for f in sorted(flags, key=lambda x: (str(getattr(iv_by_id.get(x.interview_id), "external_id", "")),
                                          SEVERITY_ORDER.get(x.severity, 9), x.check)):
        iv = iv_by_id.get(f.interview_id)
        ev = last_decision.get(f.id)
        reviewed_at = f.reviewed_at or (ev.created_at if ev else None)
        register.append({
            "flag_id": f.id, "interview_id": f.interview_id,
            "external_id": iv.external_id if iv else None,
            "interviewer_id": iv.interviewer_id if iv else None,
            "check": f.check, "check_label": label(f.check), "severity": f.severity,
            "evidence": evidence_summary(f.check, f.detail), "status": f.status,
            "reviewer": names.get(f.reviewer_id) if f.reviewer_id else None,
            "reviewed_at": reviewed_at,
            "time_unknown": f.status != "open" and reviewed_at is None,
            "reason": (f.detail or {}).get("reviewer_note") or (ev.note if ev else None),
            "interview_qc_status": iv.qc_status if iv else None,
        })

    stamped = [r["created_at"] for r in event_log if r["created_at"]]
    log = AuditLogSummary(
        events_total=len(event_log), by_action=dict(Counter(r["action"] for r in event_log)),
        first_event_at=min(stamped) if stamped else None, last_event_at=max(stamped) if stamped else None)

    return AuditBundle(
        report=AuditReportOut(cover=cover, coverage=coverage, outcomes=outcomes,
                              interviewers=interviewers, method=method, log=log),
        flag_register=register, event_log=event_log)
