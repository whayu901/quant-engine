"""QC on a questionnaire that is NOT the reference dataset: no false fraud flags
from messy exports, no silently skipped checks, and per-batch setup."""

import csv
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.modules.fieldwork_qc import engine, qc_setup

SAMPLE_CSV = Path(__file__).parent / "fixtures" / "fieldwork_qc_sample.csv"
API = "/api/v1/fieldwork-qc"

RATINGS = ["P1_rasa", "P2_harga", "P3_kemasan", "P4_aroma"]
COMPARED = RATINGS + ["P5_alasan"]


def _iv(ext, answers=None, **kw):
    base = dict(id=ext, external_id=ext, interviewer_id="SRV-1", started_at=None, ended_at=None,
                duration_sec=None, gps_lat=None, gps_lng=None, audio_ref=None, qc_status="pending")
    return SimpleNamespace(**{**base, "answers": answers or {}, **kw})


def _checks(interviews, rules):
    return Counter(flag["check"] for _, flag in engine.run_all_detectors(interviews, rules))


# --- messy exports must not look like fraud ---------------------------------------

def test_blank_answers_are_missing_not_identical():
    """Questions skipped by routing arrive as "" and must not count as answers."""
    blank = {k: "" for k in COMPARED} | {"S5_usia": " "}
    rules = {"straightlining_block": RATINGS, "duplicate_block": COMPARED,
             "eligibility": {"question": "S5_usia", "allowed": ["2"]}}
    assert not _checks([_iv("A", blank), _iv("B", dict(blank))], rules)


def test_interviews_without_interviewer_are_not_treated_as_one_person():
    start = datetime(2026, 12, 1, 9)
    same = dict(interviewer_id=None, gps_lat=-7.25, gps_lng=112.75, started_at=start,
                ended_at=start + timedelta(minutes=30))
    answers = {k: "5" for k in COMPARED}
    group = [_iv("A", answers, **same), _iv("B", dict(answers), **same)]
    assert not _checks(group, {"duplicate_block": COMPARED, "cadence_min_gap_sec": 60})
    assert engine.compute_interviewer_scores(group, {}) == []

    # The same two rows WITH an interviewer are exactly what the checks exist for.
    for iv in group:
        iv.interviewer_id = "SRV-1"
    assert _checks(group, {"duplicate_block": COMPARED, "cadence_min_gap_sec": 60}) == {
        "gps_identical": 2, "duplicate_openend": 2, "cadence_impossible": 2}


def test_zero_zero_gps_means_no_fix():
    group = [_iv("A", gps_lat=0.0, gps_lng=0.0), _iv("B", gps_lat=0.0, gps_lng=0.0)]
    box = {"lat_min": -8, "lat_max": -7, "lng_min": 112, "lng_max": 113}
    assert not _checks(group, {"gps_bbox": box})


def test_zero_zero_gps_is_reported_at_import():
    from app.modules.fieldwork_qc.capi import mapping as M, profiles as P
    parsed, _, problems = M.apply_mapping(P.BUILTINS["surveytogo"]["mapping"], [
        {"SbjNum": "A1", "Srvyr": "S1", "Latitude": "0", "Longitude": "0"}])
    assert parsed[0]["gps_lat"] is None and parsed[0]["gps_lng"] is None
    assert [p["field"] for p in problems] == ["gps"]


def test_no_audio_anywhere_is_a_check_that_did_not_run():
    assert not _checks([_iv("A"), _iv("B")], {})
    assert _checks([_iv("A"), _iv("B", audio_ref="b.wav")], {}) == {"audio_presence": 1}


def test_eligibility_matches_excel_numbers_and_text():
    rules = {"eligibility": {"question": "S5_usia", "allowed": ["2", 3]}}
    group = [_iv("A", {"S5_usia": 2}), _iv("B", {"S5_usia": 3.0}), _iv("C", {"S5_usia": "3"}),
             _iv("D", {"S5_usia": 9})]
    flagged = [(iv.external_id, f["detail"]) for iv, f in engine.run_all_detectors(group, rules)]
    assert flagged == [("D", {"question": "S5_usia", "value": 9, "allowed": ["2", 3]})]


# --- which rules apply, and what did not run -----------------------------------------

def test_reference_rules_do_not_leak_into_another_study():
    other = [_iv("A", {"P1_rasa": "5"}, duration_sec=30, gps_lat=-7.25, gps_lng=112.75)]
    rules = engine.resolve_rules(None, other)
    assert all(rules[k] is None for k in engine.STUDY_RULES)
    assert not _checks(other, rules)
    assert engine.resolve_rules({"speeder_below": 60}, other)["speeder_below"] == 60

    reference = [_iv("R", {k: "1" for k in engine.DEFAULT_RULES["duplicate_block"]})]
    assert engine.resolve_rules(None, reference) == engine.DEFAULT_RULES
    assert engine.resolve_rules({"gps_bbox": None}, reference)["gps_bbox"] is None


def test_check_status_separates_missing_rule_from_missing_data():
    group = [_iv("A", {"P1_rasa": "5"}, duration_sec=900), _iv("B", {}, duration_sec=None)]
    rules = engine.resolve_rules({"speeder_below": 600, "straightlining_block": RATINGS}, group)
    status = {c["check"]: c for c in engine.check_status(group, rules)}
    assert len(status) == 9
    assert status["speeder"]["ran"] and (status["speeder"]["evaluated"], status["speeder"]["total"]) == (1, 2)
    assert not status["too_long"]["ran"] and status["too_long"]["needs_setup"]
    assert not status["straightlining"]["ran"] and not status["straightlining"]["needs_setup"]
    assert all(c["reason"] for c in status.values() if not c["ran"])


# --- suggestions ---------------------------------------------------------------------

def test_suggestions_on_the_reference_questionnaire():
    with open(SAMPLE_CSV, newline="") as f:
        rows = [_iv(r["external_id"], {k: v for k, v in r.items() if k[0] == "q"})
                for r in csv.DictReader(f)]
    d = qc_setup.describe(rows)
    assert d["suggested_rating_block"] == engine.DEFAULT_RULES["straightlining_block"]
    assert set(engine.DEFAULT_RULES["duplicate_block"]) <= set(d["suggested_duplicate_block"])


# --- end to end through the API --------------------------------------------------------

@pytest.fixture
def study(db, test_project):
    """Six interviews in Surabaya from a study the detectors have never seen."""
    from app.modules.fieldwork_qc.models import FieldworkBatch, Interview
    batch = FieldworkBatch(org_id=test_project.org_id, project_id=test_project.id,
                           name="Pilot", source="surveytogo")
    db.add(batch); db.commit(); db.refresh(batch)
    ratings = [(5, 4, 3, 5), (4, 4, 4, 4), (2, 5, 1, 3), (5, 3, 4, 5), (5, 4, 3, 5), (1, 2, 5, 4)]
    reasons = ["enak", "biasa", "mahal", "murah", "enak", "lama"]
    ages = ["2", "2", "3", "2", "2", "9"]
    for n in range(6):
        start = datetime(2026, 12, 1, 9 + n)
        seconds = 300 if n == 3 else 1800
        db.add(Interview(
            org_id=batch.org_id, project_id=batch.project_id, batch_id=batch.id,
            external_id=f"K-{n}", interviewer_id=None if n == 5 else "SRV-1",
            started_at=start, ended_at=start + timedelta(seconds=seconds), duration_sec=seconds,
            gps_lat=-7.25 - n / 1000, gps_lng=112.75, qc_status="pending",
            answers={"nama": f"Responden {n}", "S5_usia": ages[n],
                     **{k: str(v) for k, v in zip(RATINGS, ratings[n])}, "P5_alasan": reasons[n]}))
    db.commit()
    return batch


RULES = {
    "speeder_below": 600, "too_long_above": 5400,
    "straightlining_block": RATINGS, "duplicate_block": COMPARED,
    "eligibility": {"question": "S5_usia", "allowed": ["2", "3"]},
    "gps_bbox": {"lat_min": -7.4, "lat_max": -7.1, "lng_min": 112.6, "lng_max": 112.9},
}


def _run(client, headers, batch):
    r = client.post(f"{API}/batches/{batch.id}/run", headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "completed", r.text      # one row has no interviewer
    return r.json()["result_summary"]


def test_unconfigured_study_raises_no_flags_and_says_what_did_not_run(
        client, researcher_headers, study, eager_tasks):
    summary = _run(client, researcher_headers, study)
    assert summary["by_check"] == {} and summary["by_status"]["pass"] == 6

    report = client.get(f"{API}/batches/{study.id}/audit-report", headers=researcher_headers).json()
    assert set(report["coverage"]["checks_not_run"]) == {
        "Speeder", "Implausibly long", "Straightlining", "GPS outside sampling area",
        "No audio", "Ineligible respondent", "Duplicate answers"}
    assert "did not run" in report["coverage"]["validation_statement"]
    method = {m["check"]: m for m in report["method"]["checks"]}
    assert not method["speeder"]["ran"] and method["speeder"]["threshold"] == "not set"
    assert method["gps_identical"]["ran"] and method["gps_identical"]["run_note"] == "5 of 6 interviews"
    for ext in ("docx", "xlsx"):
        r = client.get(f"{API}/batches/{study.id}/audit-report.{ext}", headers=researcher_headers)
        assert r.status_code == 200 and r.content

    scores = client.get(f"{API}/batches/{study.id}/interviewers", headers=researcher_headers).json()
    assert [(s["interviewer_id"], s["n_interviews"]) for s in scores] == [("SRV-1", 5)]


def test_setup_then_run_finds_the_planted_issues(client, researcher_headers, study, eager_tasks):
    setup = client.get(f"{API}/batches/{study.id}/setup", headers=researcher_headers).json()
    assert setup["interviews"] == 6 and setup["median_duration_sec"] == 1800
    assert setup["suggested_rating_block"] == RATINGS
    assert setup["suggested_duplicate_block"] == ["S5_usia", *COMPARED]      # not "nama"
    assert next(q for q in setup["questions"] if q["key"] == "S5_usia")["choices"] == ["2", "3", "9"]

    r = client.put(f"{API}/batches/{study.id}/rules", json={"rules": RULES}, headers=researcher_headers)
    assert r.status_code == 200, r.text
    assert _run(client, researcher_headers, study)["by_check"] == {
        "speeder": 1, "straightlining": 1, "duplicate_openend": 2, "eligibility": 1}

    after = client.get(f"{API}/batches/{study.id}/setup", headers=researcher_headers).json()
    assert [(c["check"], c["needs_setup"]) for c in after["checks"] if not c["ran"]] == [
        ("audio_presence", False)]


@pytest.mark.parametrize("bad", [
    {"speeder_below": 0},
    {"speeder_below": 900, "too_long_above": 600},
    {"cadence_min_gap_sec": -1},
    {"gps_bbox": {"lat_min": -7.4, "lat_max": -7.1}},
    {"gps_bbox": {"lat_min": -7.1, "lat_max": -7.4, "lng_min": 112.6, "lng_max": 112.9}},
    {"straightlining_block": RATINGS[:2]},
    {"duplicate_block": RATINGS},                       # too few for a critical flag
    {"straightlining_block": ["P1_rasa", "P2_harga", "tidak_ada"]},
    {"eligibility": {"question": "S5_usia", "allowed": []}},
    {"eligibility": {"question": "tidak_ada", "allowed": ["1"]}},
])
def test_rules_that_cannot_work_are_rejected(client, researcher_headers, study, db, bad):
    r = client.put(f"{API}/batches/{study.id}/rules", json={"rules": bad}, headers=researcher_headers)
    assert r.status_code == 422, r.text
    db.refresh(study)
    assert study.rules is None


def test_setup_is_tenant_scoped(client, researcher_headers, db, org_factory, project_factory):
    from app.modules.fieldwork_qc.models import FieldworkBatch
    org = org_factory.create(db, name="Setup Other Org")
    project = project_factory.create(db, org=org)
    batch = FieldworkBatch(org_id=org.id, project_id=project.id, name="Foreign")
    db.add(batch); db.commit(); db.refresh(batch)
    r = client.get(f"{API}/batches/{batch.id}/setup", headers=researcher_headers)
    assert r.status_code == 404, r.text
