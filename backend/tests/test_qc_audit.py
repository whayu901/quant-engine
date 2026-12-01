"""QC review audit trail + ISO 20252 fieldwork-validation audit report."""

import io
from collections import Counter
from pathlib import Path

import pytest

SAMPLE_CSV = Path(__file__).parent / "fixtures" / "fieldwork_qc_sample.csv"
API = "/api/v1/fieldwork-qc"


def _batch(db, project, **kw):
    from app.modules.fieldwork_qc.importer import import_into_batch
    from app.modules.fieldwork_qc.models import FieldworkBatch
    batch = FieldworkBatch(org_id=project.org_id, project_id=project.id, name="Audit Batch",
                           source="excel", **kw)
    db.add(batch); db.commit(); db.refresh(batch)
    import_into_batch(db, batch, SAMPLE_CSV.read_bytes(), "fieldwork_qc_sample.csv")
    return batch


@pytest.fixture
def ran(client, researcher_headers, test_project, eager_tasks, db):
    batch = _batch(db, test_project)
    r = client.post(f"{API}/batches/{batch.id}/run", headers=researcher_headers)
    assert r.status_code == 200, r.text
    return batch


def _flags(db, batch):
    from app.modules.fieldwork_qc.models import QCFlag
    return (db.query(QCFlag).filter(QCFlag.batch_id == batch.id)
            .order_by(QCFlag.check, QCFlag.interview_id, QCFlag.id).all())


def _events(db, batch):
    from app.modules.fieldwork_qc.models import QCReviewEvent
    return (db.query(QCReviewEvent).filter(QCReviewEvent.batch_id == batch.id)
            .order_by(QCReviewEvent.created_at, QCReviewEvent.id).all())


def _resolve(client, headers, flag, status, note=None):
    body = {"status": status}
    if note is not None:
        body["note"] = note
    return client.post(f"{API}/flags/{flag.id}/resolve", json=body, headers=headers)


# --- events ---------------------------------------------------------------------------

def test_run_records_qc_run_event(ran, db, test_researcher_user):
    evs = [e for e in _events(db, ran) if e.action == "qc_run"]
    assert len(evs) == 1
    e = evs[0]
    assert e.actor_id == test_researcher_user.id
    assert e.meta["flags_total"] == 70 and e.meta["interviews"] == 52
    assert e.meta["rules"]["speeder_below"] == 240          # rules snapshot
    assert e.meta["flags_by_check"]["speeder"] == 14


def test_review_writes_event_with_actor_time_reason(client, researcher_headers, ran, db,
                                                    test_researcher_user):
    from app.modules.fieldwork_qc.models import Interview
    flag = next(f for f in _flags(db, ran) if f.check == "speeder")
    iv = db.get(Interview, flag.interview_id)
    before = (iv.qc_status, iv.qc_score)

    r = _resolve(client, researcher_headers, flag, "dismissed", "Short survey variant, verified")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["reviewed_at"] and body["reason"] == "Short survey variant, verified"
    assert body["reviewer_name"] and body["review_time_unknown"] is False

    ev = [e for e in _events(db, ran) if e.flag_id == flag.id]
    assert len(ev) == 1
    e = ev[0]
    assert (e.action, e.from_status, e.to_status) == ("dismissed", "open", "dismissed")
    assert e.actor_id == test_researcher_user.id and e.actor_name
    assert e.note == "Short survey variant, verified" and e.created_at is not None
    assert (e.qc_status_before, e.qc_score_before) == before
    db.refresh(iv)
    assert (e.qc_status_after, e.qc_score_after) == (iv.qc_status, iv.qc_score)


def test_dismiss_critical_requires_reason(client, researcher_headers, ran, db):
    crit = next(f for f in _flags(db, ran) if f.severity == "critical")
    n_before = len(_events(db, ran))
    for note in (None, "", "   "):
        r = _resolve(client, researcher_headers, crit, "dismissed", note)
        assert r.status_code == 422, r.text
        assert "reason" in r.text.lower()
    db.refresh(crit)
    assert crit.status == "open" and crit.reviewed_at is None
    assert len(_events(db, ran)) == n_before           # nothing recorded for the refusal

    assert _resolve(client, researcher_headers, crit, "dismissed", "Re-listened, genuine").status_code == 200
    # confirming a critical flag needs no reason
    other = next(f for f in _flags(db, ran) if f.severity == "critical" and f.id != crit.id)
    assert _resolve(client, researcher_headers, other, "confirmed").status_code == 200


def test_events_are_append_only(client, researcher_headers, admin_headers, ran, db):
    flag = _flags(db, ran)[0]
    assert _resolve(client, researcher_headers, flag, "confirmed").status_code == 200
    ev = [e for e in _events(db, ran) if e.flag_id == flag.id][0]

    # no mutation routes exist for audit events
    from app.main import app
    for route in app.routes:
        path = getattr(route, "path", "")
        if "audit-events" in path or "qc_review" in path:
            assert set(route.methods) <= {"GET", "HEAD"}, (path, route.methods)
    for method in ("put", "patch", "delete"):
        r = getattr(client, method)(f"{API}/batches/{ran.id}/audit-events/{ev.id}", headers=admin_headers)
        assert r.status_code in (404, 405)

    # and the ORM refuses it too
    ev.note = "tampered"
    with pytest.raises(RuntimeError):
        db.flush()
    db.rollback()


def test_reopen_and_history(client, researcher_headers, ran, db):
    flag = _flags(db, ran)[0]
    assert _resolve(client, researcher_headers, flag, "confirmed", "ok").status_code == 200
    r = client.post(f"{API}/flags/{flag.id}/reopen", json={"note": "second opinion"},
                    headers=researcher_headers)
    assert r.status_code == 200 and r.json()["status"] == "open" and r.json()["reviewed_at"] is None
    assert r.json()["reason"] is None
    again = client.post(f"{API}/flags/{flag.id}/reopen", json={}, headers=researcher_headers)
    assert again.status_code in (400, 409, 422)       # already open -> readable business-rule error
    actions = [e.action for e in _events(db, ran) if e.flag_id == flag.id]
    assert actions == ["confirmed", "reopened"]

    h = client.get(f"{API}/interviews/{flag.interview_id}/history", headers=researcher_headers)
    assert h.status_code == 200
    assert [e["action"] for e in h.json() if e["flag_id"] == flag.id] == ["confirmed", "reopened"]
    d = client.get(f"{API}/interviews/{flag.interview_id}", headers=researcher_headers).json()
    assert len(d["history"]) >= 2 and d["excluded"] is False


def test_exclusion_rules_change_and_filters(client, researcher_headers, ran, db):
    from app.modules.fieldwork_qc.models import Interview
    iv = db.query(Interview).filter(Interview.batch_id == ran.id, Interview.external_id == "R1042").one()

    r = client.post(f"{API}/interviews/{iv.id}/exclude", json={"reason": ""}, headers=researcher_headers)
    assert r.status_code == 422
    r = client.post(f"{API}/interviews/{iv.id}/exclude", json={"reason": "Fabricated - confirmed by back-check"},
                    headers=researcher_headers)
    assert r.status_code == 200 and r.json()["excluded"] is True
    assert r.json()["exclusion_reason"].startswith("Fabricated")

    rep = client.get(f"{API}/batches/{ran.id}/audit-report", headers=researcher_headers).json()
    assert rep["outcomes"]["excluded_count"] == 1
    assert rep["outcomes"]["excluded"][0]["external_id"] == "R1042"

    r = client.post(f"{API}/interviews/{iv.id}/reinstate", json={"reason": "Back-check cleared"},
                    headers=researcher_headers)
    assert r.status_code == 200 and r.json()["excluded"] is False
    rep = client.get(f"{API}/batches/{ran.id}/audit-report", headers=researcher_headers).json()
    assert rep["outcomes"]["excluded_count"] == 0

    v1 = rep["cover"]["rules_version"]
    r = client.put(f"{API}/batches/{ran.id}/rules", json={"rules": {"speeder_below": 200},
                                                          "reason": "Pilot showed short variant"},
                   headers=researcher_headers)
    assert r.status_code == 200
    ev = [e for e in _events(db, ran) if e.action == "rules_changed"][0]
    assert ev.meta["changed"]["speeder_below"] == {"from": 240, "to": 200}
    rep = client.get(f"{API}/batches/{ran.id}/audit-report", headers=researcher_headers).json()
    assert rep["cover"]["rules_version"] != v1 and rep["cover"]["rules_version"].startswith("v2-")

    # filters + pagination
    base = f"{API}/batches/{ran.id}/audit-events"
    allr = client.get(base, headers=researcher_headers).json()
    assert allr["total"] == 4          # qc_run, excluded, reinstated, rules_changed
    assert allr["items"][0]["action"] == "rules_changed"   # newest first
    f = client.get(base, params={"action": "interview_excluded"}, headers=researcher_headers).json()
    assert f["total"] == 1 and f["items"][0]["interviewer_id"] == iv.interviewer_id
    f = client.get(base, params={"interviewer_id": iv.interviewer_id}, headers=researcher_headers).json()
    assert f["total"] == 2
    f = client.get(base, params={"limit": 1, "skip": 1}, headers=researcher_headers).json()
    assert len(f["items"]) == 1 and f["has_more"] is True


# --- report ------------------------------------------------------------------------------

def _script_reviews(client, headers, db, batch):
    """Confirm 10 critical, dismiss 8 critical (with reason) + 5 warn, leave 47 open."""
    flags = _flags(db, batch)
    crit = [f for f in flags if f.severity == "critical"]
    warn = [f for f in flags if f.severity == "warn"]
    assert len(flags) == 70
    confirmed, dismissed = crit[:10], crit[10:18] + warn[:5]
    for f in confirmed:
        assert _resolve(client, headers, f, "confirmed").status_code == 200
    for f in dismissed:
        note = "verified genuine" if f.severity == "critical" else None
        assert _resolve(client, headers, f, "dismissed", note).status_code == 200
    return confirmed, dismissed


def test_report_numbers_match_fixture_after_scripted_reviews(client, researcher_headers, ran, db):
    confirmed, dismissed = _script_reviews(client, researcher_headers, db, ran)
    rep = client.get(f"{API}/batches/{ran.id}/audit-report", headers=researcher_headers).json()
    cov = rep["coverage"]

    assert cov["interviews_received"] == 52 and cov["interviews_checked"] == 52
    assert cov["pct_checked"] == 100.0
    assert cov["flags_total"] == 70
    assert (cov["flags_confirmed"], cov["flags_dismissed"]) == (10, 13)
    assert cov["flags_reviewed"] == 23 and cov["flags_open"] == 47
    assert cov["pct_flags_reviewed"] == round(100 * 23 / 70, 1)
    assert cov["validation_complete"] is False
    assert "NOT YET VALIDATED" in cov["validation_statement"] and "47 of 70" in cov["validation_statement"]
    assert sum(c["flags"] for c in cov["by_check"]) == 70
    assert {c["check"]: c["flags"] for c in cov["by_check"]}["speeder"] == 14
    assert cov["flags_by_severity"]["critical"] + cov["flags_by_severity"]["warn"] == 70

    # flagged-interview coverage computed independently from the DB
    by_iv = {}
    for f in _flags(db, ran):
        db.refresh(f)
        by_iv.setdefault(f.interview_id, []).append(f.status)
    assert cov["flagged_interviews"] == len(by_iv)
    assert cov["flagged_interviews_fully_reviewed"] == sum(
        1 for s in by_iv.values() if "open" not in s)

    # outcomes: separate fraud / eligibility axes + status counts
    out = rep["outcomes"]
    from app.modules.fieldwork_qc.models import Interview
    st = Counter(i.qc_status for i in db.query(Interview).filter(Interview.batch_id == ran.id))
    assert (out["passed"], out["flag"], out["reject"]) == (st["pass"], st["flag"], st["reject"])
    assert out["passed"] + out["flag"] + out["review"] + out["reject"] + out["pending"] == 52
    fab = {"gps_identical", "duplicate_openend", "cadence_impossible", "audio_mismatch"}
    assert out["fraud_confirmed"] == len({f.interview_id for f in confirmed if f.check in fab})
    assert out["ineligible_confirmed"] == len({f.interview_id for f in confirmed if f.check == "eligibility"})
    assert out["fraud_suspected"] >= out["fraud_confirmed"]

    # interviewers + recommendation framed as non-decision
    ints = rep["interviewers"]
    assert len(ints) == 7 and sum(i["interviews"] for i in ints) == 52
    assert all("not a decision" in i["recommendation_note"] for i in ints)
    assert ints[0]["interviewer_id"] == "INT-007"

    # method + log
    assert "ISO 20252" in " ".join(rep["method"]["statements"])
    assert rep["log"]["by_action"]["confirmed"] == 10 and rep["log"]["by_action"]["dismissed"] == 13
    assert rep["log"]["by_action"]["qc_run"] == 1
    assert rep["cover"]["fieldwork_start"] and rep["cover"]["fieldwork_end"]
    assert rep["cover"]["generated_by"]


def test_report_complete_when_everything_reviewed(client, researcher_headers, ran, db):
    for f in _flags(db, ran):
        assert _resolve(client, researcher_headers, f, "confirmed" if f.severity == "critical" else "dismissed",
                        "n/a").status_code == 200
    cov = client.get(f"{API}/batches/{ran.id}/audit-report", headers=researcher_headers).json()["coverage"]
    assert cov["flags_open"] == 0 and cov["validation_complete"] is True
    assert cov["pct_flags_reviewed"] == 100.0 and cov["pct_flagged_interviews_reviewed"] == 100.0


def test_docx_and_xlsx_contain_key_sections(client, researcher_headers, viewer_headers, ran, db):
    from docx import Document
    from openpyxl import load_workbook
    _script_reviews(client, researcher_headers, db, ran)

    r = client.get(f"{API}/batches/{ran.id}/audit-report.docx", headers=viewer_headers)  # viewers may read
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    doc = Document(io.BytesIO(r.content))
    text = "\n".join(p.text for p in doc.paragraphs)
    heads = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    for h in ("1. Validation coverage", "2. Outcomes", "3. Interviewers", "4. Method",
              "Appendix A. Flag register", "Appendix B. Review event log"):
        assert h in heads, heads
    assert "NOT YET VALIDATED" in text
    assert "Clause mapping to be confirmed by Kadence QA" in text
    assert "not decisions" in text
    cells = "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    assert "R1042" in cells and "Speeder" in cells and "open - not validated" in cells

    r = client.get(f"{API}/batches/{ran.id}/audit-report.xlsx", headers=researcher_headers)
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Summary", "Coverage by check", "Interviewers", "Excluded", "Method",
                             "Flag register", "Event log"]
    reg = list(wb["Flag register"].iter_rows(values_only=True))
    assert len(reg) == 71 and reg[0][0] == "Interview"
    statuses = Counter(row[5] for row in reg[1:])
    assert statuses["confirmed"] == 10 and statuses["dismissed"] == 13
    assert statuses["open (not validated)"] == 47
    assert any(row[9] == "verified genuine" for row in reg[1:])
    log = list(wb["Event log"].iter_rows(values_only=True))
    assert len(log) == 1 + 23 + 1                          # header + reviews + qc_run
    summary = "\n".join(str(c) for row in wb["Summary"].iter_rows(values_only=True) for c in row if c)
    assert "NOT YET VALIDATED" in summary


def test_legacy_reviewed_flags_show_time_unknown(client, researcher_headers, ran, db, test_researcher_user):
    """Flags reviewed before the audit trail (reviewer set, no event, no reviewed_at)."""
    flag = _flags(db, ran)[0]
    flag.status, flag.reviewer_id = "confirmed", test_researcher_user.id
    db.commit()

    iv = client.get(f"{API}/interviews/{flag.interview_id}", headers=researcher_headers).json()
    f = next(x for x in iv["flags"] if x["id"] == flag.id)
    assert f["review_time_unknown"] is True and f["reviewed_at"] is None and f["reviewer_name"]
    hist = [h for h in iv["history"] if h["flag_id"] == flag.id]
    assert len(hist) == 1 and hist[0]["time_unknown"] is True and hist[0]["created_at"] is None

    rep = client.get(f"{API}/batches/{ran.id}/audit-report", headers=researcher_headers).json()
    assert rep["coverage"]["legacy_reviews_time_unknown"] == 1
    assert rep["coverage"]["flags_confirmed"] == 1

    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(client.get(f"{API}/batches/{ran.id}/audit-report.xlsx",
                                             headers=researcher_headers).content))
    reg = list(wb["Flag register"].iter_rows(values_only=True))
    assert sum(1 for r in reg[1:] if r[8] and "unknown" in r[8]) == 1
    log = list(wb["Event log"].iter_rows(values_only=True))
    assert any(r[1] == "no" for r in log[1:])


def test_org_isolation(client, researcher_headers, ran, db, org_factory, user_factory):
    from app import security
    other = org_factory.create(db, name="Other Org Audit")
    u = user_factory.create(db, org=other, email="other-audit@test.com", role="admin",
                            password="OtherPass123")
    h = {"Authorization": f"Bearer {security.create_token(u.id)}"}
    flag = _flags(db, ran)[0]
    assert _resolve(client, researcher_headers, flag, "confirmed").status_code == 200

    for path in (f"/batches/{ran.id}/audit-events", f"/batches/{ran.id}/audit-report",
                 f"/batches/{ran.id}/audit-report.docx", f"/batches/{ran.id}/audit-report.xlsx",
                 f"/interviews/{flag.interview_id}/history"):
        assert client.get(API + path, headers=h).status_code == 404, path
    assert client.post(f"{API}/flags/{flag.id}/reopen", json={}, headers=h).status_code == 404
    assert client.post(f"{API}/interviews/{flag.interview_id}/exclude", json={"reason": "x"},
                       headers=h).status_code == 404
    assert client.put(f"{API}/batches/{ran.id}/rules", json={"rules": {}}, headers=h).status_code == 404


def test_viewer_cannot_review_or_change(client, viewer_headers, ran, db):
    flag = _flags(db, ran)[0]
    assert client.post(f"{API}/flags/{flag.id}/reopen", json={}, headers=viewer_headers).status_code == 403
    assert client.put(f"{API}/batches/{ran.id}/rules", json={"rules": {}}, headers=viewer_headers).status_code == 403


def test_rerun_records_discarded_reviews(client, researcher_headers, ran, db):
    _script_reviews(client, researcher_headers, db, ran)
    assert client.post(f"{API}/batches/{ran.id}/run", headers=researcher_headers).status_code == 200
    runs = [e for e in _events(db, ran) if e.action == "qc_run"]
    assert len(runs) == 2 and runs[1].meta["prior_reviewed_flags_discarded"] == 23
    assert "reviewed again" in runs[1].note
    # the earlier review events survive the re-run
    assert sum(1 for e in _events(db, ran) if e.action in ("confirmed", "dismissed")) == 23
