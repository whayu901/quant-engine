"""Word rendering of the audit report (python-docx)."""

from __future__ import annotations

import io
from datetime import datetime

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.shared import Pt, RGBColor, Inches

from .report import AuditBundle, SUPPORT_STATEMENT

RED = RGBColor(0xB4, 0x23, 0x18)


def fmt_dt(v) -> str:
    return v.strftime("%d %b %Y %H:%M UTC") if isinstance(v, datetime) else "—"


def fmt_d(v) -> str:
    return v.strftime("%d %b %Y") if isinstance(v, datetime) else "—"


def _table(doc, header: list[str], rows: list[list], widths=None, size: int = 9):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Light Grid Accent 1"
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(size)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            cells[i].paragraphs[0].add_run("" if v is None else str(v)).font.size = Pt(size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    return t


def _kv(doc, pairs: list[tuple[str, str]]):
    t = doc.add_table(rows=0, cols=2)
    t.style = "Light List Accent 1"
    for k, v in pairs:
        cells = t.add_row().cells
        cells[0].text = ""
        cells[0].paragraphs[0].add_run(k).bold = True
        cells[1].text = str(v)
    return t


def render_docx(bundle: AuditBundle) -> bytes:
    rep = bundle.report
    c, cov, out = rep.cover, rep.coverage, rep.outcomes
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)

    # --- cover ---------------------------------------------------------------
    doc.add_heading("Fieldwork Validation Audit Report", level=0)
    p = doc.add_paragraph()
    p.add_run(SUPPORT_STATEMENT).italic = True
    _kv(doc, [
        ("Project", c.project_name or c.project_id),
        ("Batch", c.batch_name),
        ("Data source", c.data_source),
        ("Fieldwork period", f"{fmt_d(c.fieldwork_start)} to {fmt_d(c.fieldwork_end)}"),
        ("Last automated QC run", fmt_dt(c.last_qc_run_at)),
        ("Rules version", c.rules_version),
        ("Generated", f"{fmt_dt(c.generated_at)} by {c.generated_by or 'system'}"),
    ])
    doc.add_paragraph()
    status = doc.add_paragraph()
    run = status.add_run(cov.validation_statement)
    run.bold = True
    run.font.size = Pt(12)
    if not cov.validation_complete:
        run.font.color.rgb = RED

    # --- 1 coverage ---------------------------------------------------------------
    doc.add_heading("1. Validation coverage", level=1)
    _kv(doc, [
        ("Interviews received", cov.interviews_received),
        ("Automatically checked", f"{cov.interviews_checked} ({cov.pct_checked}%)"),
        ("Flags raised", f"{cov.flags_total} (critical {cov.flags_by_severity.get('critical', 0)}, "
                         f"warn {cov.flags_by_severity.get('warn', 0)}, info {cov.flags_by_severity.get('info', 0)})"),
        ("Flags reviewed by a human", f"{cov.flags_reviewed} of {cov.flags_total} ({cov.pct_flags_reviewed}%) "
                                      f"- {cov.flags_confirmed} confirmed, {cov.flags_dismissed} dismissed"),
        ("Flagged interviews fully reviewed",
         f"{cov.flagged_interviews_fully_reviewed} of {cov.flagged_interviews} "
         f"({cov.pct_flagged_interviews_reviewed}%)"),
        ("Outstanding (open) flags", cov.flags_open),
    ])
    if cov.legacy_reviews_time_unknown:
        doc.add_paragraph(f"{cov.legacy_reviews_time_unknown} flags were reviewed before the audit trail "
                          f"existed; reviewer is known but the time of review is not recorded.")
    doc.add_paragraph()
    doc.add_paragraph("Flags by check").runs[0].bold = True
    _table(doc, ["Check", "Severity", "Flags", "Open", "Confirmed", "Dismissed"],
           [[r.label, r.severity, r.flags, r.open, r.confirmed, r.dismissed] for r in cov.by_check])

    # --- 2 outcomes ---------------------------------------------------------------
    doc.add_heading("2. Outcomes", level=1)
    _table(doc, ["Interview status", "Count"],
           [["Pass", out.passed], ["Flag (warnings only)", out.flag], ["Review", out.review],
            ["Reject (critical flag)", out.reject], ["Not yet checked", out.pending]])
    doc.add_paragraph()
    doc.add_paragraph("Fraud and eligibility are separate axes; one interview can appear on both.")
    _table(doc, ["Axis", "Suspected (open or confirmed)", "Confirmed by reviewer"],
           [["Fraud (fabrication checks)", out.fraud_suspected, out.fraud_confirmed],
            ["Eligibility (screen-out, not fraud)", out.ineligible_suspected, out.ineligible_confirmed]])
    doc.add_paragraph()
    doc.add_paragraph(f"Interviews excluded from the dataset: {out.excluded_count}").runs[0].bold = True
    if out.excluded:
        _table(doc, ["Interview", "Interviewer", "Reason", "Excluded by", "Excluded at"],
               [[e.external_id or e.interview_id, e.interviewer_id, e.reason, e.excluded_by,
                 fmt_dt(e.excluded_at)] for e in out.excluded])

    # --- 3 interviewers -----------------------------------------------------------------
    doc.add_heading("3. Interviewers", level=1)
    doc.add_paragraph("Recommendations are for the fieldwork manager and are not decisions.").runs[0].italic = True
    _table(doc, ["Interviewer", "Interviews", "Flag rate", "Anomaly", "Open flags", "Confirmed fraud",
                 "Recommendation (not a decision)"],
           [[i.interviewer_id, i.interviews, f"{round(i.flag_rate * 100)}%", f"{i.anomaly_score:.2f}",
             i.open_flags, i.confirmed_fraud_interviews, i.recommendation] for i in rep.interviewers],
           size=8)

    # --- 4 method ---------------------------------------------------------------------------
    doc.add_heading("4. Method", level=1)
    for s in rep.method.statements:
        doc.add_paragraph(s, style="List Bullet")
    doc.add_paragraph()
    doc.add_paragraph(f"Checks and thresholds (rules version {c.rules_version})").runs[0].bold = True
    _table(doc, ["Check", "Severity", "What it tests", "Threshold", "Run on"],
           [[m.label, m.severity, m.description, m.threshold, m.run_note] for m in rep.method.checks], size=8)

    # --- appendix (landscape) -----------------------------------------------------------------
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    doc.add_heading("Appendix A. Flag register", level=1)
    _table(doc, ["Interview", "Interviewer", "Check", "Severity", "Evidence", "Status", "Reviewer",
                 "Reviewed at", "Reason"],
           [[r["external_id"], r["interviewer_id"], r["check_label"], r["severity"], r["evidence"],
             "open - not validated" if r["status"] == "open" else r["status"], r["reviewer"],
             "time unknown" if r["time_unknown"] else fmt_dt(r["reviewed_at"]) if r["reviewed_at"] else "",
             r["reason"]] for r in bundle.flag_register], size=7)
    doc.add_heading("Appendix B. Review event log", level=1)
    _table(doc, ["When", "Actor", "Action", "Interview", "Check", "From", "To", "Status before/after",
                 "Note"],
           [[("time unknown" if r["time_unknown"] else fmt_dt(r["created_at"])),
             r["actor_name"] or ("system" if r["action"] == "qc_run" else ""), r["action"],
             r.get("external_id"), r["check"], r["from_status"], r["to_status"],
             f"{r['qc_status_before'] or '—'} > {r['qc_status_after'] or '—'}"
             if r.get("qc_status_after") or r.get("qc_status_before") else "",
             r["note"]] for r in bundle.event_log], size=7)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
