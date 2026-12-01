"""Phase Q — CAPI import adapters (SurveyToGo now, k-oins/other via custom mapping).

Fixtures under tests/fixtures/capi/ are SYNTHETIC SurveyToGo-style exports generated from
fieldwork_qc_sample.csv (see make_fixtures.py); after import they carry the same planted
issues, so QC must give the same 70 flags as the canonical fixture.
"""

import csv
import io
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
CAPI = FIXTURES / "capi"
SAMPLE_CSV = FIXTURES / "fieldwork_qc_sample.csv"
EXPECTED_CSV = FIXTURES / "fieldwork_qc_expected.csv"
CSV_A = CAPI / "surveytogo_export_a.csv"
XLSX_B = CAPI / "surveytogo_export_b.xlsx"

EXPECTED_TOTALS = {
    "speeder": 14, "straightlining": 13, "gps_identical": 12, "audio_presence": 9,
    "duplicate_openend": 8, "cadence_impossible": 8, "eligibility": 3,
    "gps_out_of_area": 2, "too_long": 1,
}
API = "/api/v1/fieldwork-qc"

sys.path.insert(0, str(CAPI))
import make_fixtures  # noqa: E402


# --- helpers -----------------------------------------------------------------

def _batch(db, project):
    from app.modules.fieldwork_qc.models import FieldworkBatch
    b = FieldworkBatch(org_id=project.org_id, project_id=project.id, name="CAPI", source="surveytogo")
    db.add(b); db.commit(); db.refresh(b)
    return b


def _upload(client, headers, url, name, content, **form):
    return client.post(url, headers=headers, data=form,
                       files={"file": (name, content, "application/octet-stream")})


def _preview(client, headers, name, content, **form):
    r = _upload(client, headers, f"{API}/imports/preview", name, content, **form)
    assert r.status_code == 200, r.text
    return r.json()


def _import(client, headers, batch_id, name, content, **form):
    r = _upload(client, headers, f"{API}/batches/{batch_id}/import-with-mapping", name, content, **form)
    assert r.status_code == 200, r.text
    return r.json()


def _canonical_by_ext():
    from app.modules.fieldwork_qc import importer
    rows, _ = importer.parse_fieldwork_rows(SAMPLE_CSV.read_bytes(), "x.csv")
    return {r["external_id"]: r for r in rows}


def _interviews(db, batch):
    from app.modules.fieldwork_qc.models import Interview
    return {i.external_id: i for i in db.query(Interview).filter(Interview.batch_id == batch.id)}


def _assert_same_as_canonical(db, batch, ignore_end=()):
    canon = _canonical_by_ext()
    got = _interviews(db, batch)
    assert set(got) == set(canon) and len(got) == 52
    for ext, c in canon.items():
        iv = got[ext]
        assert iv.interviewer_id == c["interviewer_id"], ext
        assert iv.started_at == c["started_at"], ext
        assert iv.duration_sec == c["duration_sec"], ext
        assert iv.gps_lat == pytest.approx(c["gps_lat"]) and iv.gps_lng == pytest.approx(c["gps_lng"]), ext
        assert (iv.audio_ref or None) == (c["audio_ref"] or None), ext
        assert {k: str(v) for k, v in iv.answers.items()} == {k: str(v) for k, v in c["answers"].items()}, ext
        if ext not in ignore_end:
            assert iv.ended_at == c["ended_at"], ext


def _run_qc_totals(client, headers, db, batch):
    from app.modules.fieldwork_qc.models import QCFlag
    r = client.post(f"{API}/batches/{batch.id}/run", headers=headers)
    assert r.status_code == 200 and r.json()["status"] == "completed", r.text
    flags = db.query(QCFlag).filter(QCFlag.batch_id == batch.id).all()
    return dict(Counter(f.check for f in flags)), len(flags)


def _expected_checks():
    out = {}
    with open(EXPECTED_CSV, newline="") as f:
        for row in csv.DictReader(f):
            raw = row["expected_checks"].strip()
            out[row["external_id"]] = set() if raw == "(clean)" else set(raw.split("|"))
    return out


# --- transforms ----------------------------------------------------------------

def test_transforms_dates_durations_gps():
    from app.modules.fieldwork_qc.capi import transforms as T

    assert T.parse_datetime("24/06/2026 09:20:00")[0] == datetime(2026, 6, 24, 9, 20)
    assert T.parse_datetime("24/06/2026 09:20", "dd/MM/yyyy HH:mm")[0] == datetime(2026, 6, 24, 9, 20)
    assert T.parse_datetime("03/04/2026")[0] == datetime(2026, 4, 3)           # day-first
    assert T.parse_datetime("2026-06-24T09:20:00")[0] == datetime(2026, 6, 24, 9, 20)
    assert T.parse_datetime("1782292800", "epoch")[0] == datetime(2026, 6, 24, 9, 20)
    assert T.parse_datetime("1782292800000")[0] == datetime(2026, 6, 24, 9, 20)
    assert T.parse_datetime(46197.5)[0] == datetime(2026, 6, 24, 12, 0)         # Excel serial
    assert T.parse_datetime("") == (None, None)
    assert T.parse_datetime("n/a")[1]
    assert T.parse_datetime("24/06/2026 09:20", "yyyy-MM-dd")[1]

    assert T.parse_duration("00:06:54")[0] == 414
    assert T.parse_duration("6:54")[0] == 414
    assert T.parse_duration("414")[0] == 414
    assert T.parse_duration("6,9", "minutes")[0] == 414
    assert T.parse_duration("abc")[1]

    assert T.parse_coordinate("-6,2088")[0] == -6.2088
    assert T.parse_coordinate("-6.2088")[0] == -6.2088
    assert T.split_lat_lng("-6.2088,106.8456")[:2] == (-6.2088, 106.8456)
    assert T.split_lat_lng("-6,2088;106,8456")[:2] == (-6.2088, 106.8456)
    assert T.split_lat_lng("-6,2088,106,8456")[:2] == (-6.2088, 106.8456)
    assert T.split_lat_lng("-6.2088 106.8456")[:2] == (-6.2088, 106.8456)
    assert T.split_lat_lng("oops")[2]


def test_apply_mapping_problems_and_derived_duration():
    from app.modules.fieldwork_qc.capi import mapping as M, profiles as P

    rows = [
        {"SbjNum": "A1", "Srvyr": "S1", "VStart": "24/06/2026 09:00:00", "VEnd": "24/06/2026 09:10:00",
         "Latitude": "-6,2", "Longitude": "106,8", "q1": "x", "Upload": "u"},
        {"SbjNum": "A2", "Srvyr": "", "VStart": "31/31/2026", "VEnd": "24/06/2026 09:10:00",
         "Latitude": "95", "Longitude": "106", "q1": "y"},
        {"SbjNum": "", "Srvyr": "S1"},
        {"SbjNum": "A4", "Srvyr": "S1", "VStart": "24/06/2026 10:00:00", "VEnd": "24/06/2026 09:00:00",
         "Latitude": "abc", "Longitude": "106", "q1": "z"},
    ]
    parsed, skipped, problems = M.apply_mapping(P.BUILTINS["surveytogo"]["mapping"], rows)
    assert [p["external_id"] for p in parsed] == ["A1", "A2", "A4"]
    assert parsed[0]["duration_sec"] == 600                      # derived from start/end
    assert parsed[0]["gps_lat"] == -6.2 and parsed[0]["answers"] == {"q1": "x"}   # Upload excluded
    assert parsed[1]["gps_lat"] is None and parsed[1]["gps_lng"] is None
    assert skipped == [{"row": 3, "external_id": None, "reason": "missing external_id"}]
    msgs = {(p["external_id"], p["field"]) for p in problems}
    assert ("A2", "interviewer_id") in msgs and ("A2", "started_at") in msgs and ("A2", "gps") in msgs
    assert ("A4", "ended_at") in msgs and ("A4", "gps") in msgs


def test_split_date_and_time_columns_and_renames():
    from app.modules.fieldwork_qc.capi import mapping as M, profiles as P

    rows = [{"Subject ID": "1", "Surveyor": "S", "Date": "24/06/2026", "Start Time": "09:00:00",
             "End Time": "09:07:30", "Duration": "450", "Q1 Age": "18-24"}]
    m = json.loads(json.dumps(P.BUILTINS["surveytogo"]["mapping"]))
    m["answers"]["renames"] = {"Q1 Age": "q1_age"}
    parsed, _, problems = M.apply_mapping(m, rows)
    assert not problems
    assert parsed[0]["started_at"] == datetime(2026, 6, 24, 9, 0)
    assert parsed[0]["ended_at"] == datetime(2026, 6, 24, 9, 7, 30)
    assert parsed[0]["answers"] == {"q1_age": "18-24"}


# --- detection -------------------------------------------------------------------

def test_detection_picks_right_profile(client, researcher_headers):
    a = _preview(client, researcher_headers, "a.csv", CSV_A.read_bytes())
    assert a["detected"]["name"] == "surveytogo" and a["detected"]["level"] == "high"
    b = _preview(client, researcher_headers, "b.xlsx", XLSX_B.read_bytes())
    assert b["detected"]["name"] == "surveytogo" and b["detected"]["level"] == "high"
    c = _preview(client, researcher_headers, "c.csv", SAMPLE_CSV.read_bytes())
    assert c["detected"]["name"] == "qual_engine_csv" and c["detected"]["level"] == "high"
    unknown = b"Kode;Petugas;Mulai\n1;x;y\n"
    u = _preview(client, researcher_headers, "u.csv", unknown)
    assert u["detected"]["level"] == "low" and u["detected"]["name"] == "generic"
    assert any("not recognised" in w for w in u["warnings"])
    assert u["resolved"]["external_id"] is None


def test_preview_variant_a_columns_problems_and_rows(client, researcher_headers):
    p = _preview(client, researcher_headers, "a.csv", CSV_A.read_bytes())
    assert p["counts"] == {"rows": 53, "importable": 52, "skipped": 1, "with_problems": 1}
    r = p["resolved"]
    assert r["external_id"]["column"] == "SbjNum" and r["interviewer_id"]["column"] == "Srvyr"
    assert r["started_at"]["column"] == "VStart" and r["duration_sec"]["column"] == "Duration"
    assert r["gps_lat"]["column"] == "Latitude" and r["audio_ref"]["column"] == "Audio"
    assert "Upload" not in p["answer_columns"] and "DeviceID" not in p["answer_columns"]
    assert "q9_brand_word" in p["answer_columns"]
    assert len(p["preview_rows"]) == 10
    row = p["preview_rows"][0]
    assert row["external_id"] == "R1001" and row["started_at"] == "2026-06-24T09:20:00"
    assert row["duration_sec"] == 414 and row["gps_lat"] == pytest.approx(-6.372497)
    assert p["problems_total"] == 1 and p["problems"][0]["field"] == "ended_at"
    assert p["sample_values"]["SbjNum"][0] == "R1001"


def test_preview_variant_b_split_date_time_and_combined_gps(client, researcher_headers):
    p = _preview(client, researcher_headers, "b.xlsx", XLSX_B.read_bytes())
    r = p["resolved"]
    assert r["started_at"]["column"] == "Start Time" and r["started_at"]["date_column"] == "Date"
    assert r["gps_combined"]["column"] == "GPS" and r["gps_lat"] is None
    assert p["counts"]["importable"] == 52 and p["counts"]["skipped"] == 1
    assert p["preview_rows"][0]["started_at"] == "2026-06-24T09:20:00"


def test_fixtures_have_not_drifted():
    assert CSV_A.read_bytes() == make_fixtures.build_csv_a()
    from openpyxl import load_workbook
    new = load_workbook(io.BytesIO(make_fixtures.build_xlsx_b())).active
    old = load_workbook(XLSX_B).active
    assert [list(r) for r in new.iter_rows(values_only=True)] == [list(r) for r in old.iter_rows(values_only=True)]


# --- import -> QC parity ------------------------------------------------------------

@pytest.mark.parametrize("name,path", [("a.csv", CSV_A), ("b.xlsx", XLSX_B)])
def test_surveytogo_import_then_qc_matches_canonical_totals(
        client, researcher_headers, test_project, eager_tasks, db, name, path):
    batch = _batch(db, test_project)
    out = _import(client, researcher_headers, batch.id, name, path.read_bytes())
    assert out["status"] == "completed"
    s = out["result_summary"]
    assert s["imported"] == 52 and s["skipped"] == 1 and s["profile"] == "surveytogo"
    assert s["problems_total"] == 1
    bad_end = make_fixtures._broken_end_row(make_fixtures._canonical())
    _assert_same_as_canonical(db, batch, ignore_end={bad_end})
    assert _interviews(db, batch)[bad_end].ended_at is None

    totals, n = _run_qc_totals(client, researcher_headers, db, batch)
    assert totals == EXPECTED_TOTALS and n == 70

    from app.modules.fieldwork_qc.models import QCFlag
    got = {ext: set() for ext in _interviews(db, batch)}
    iv_by_id = {i.id: i.external_id for i in _interviews(db, batch).values()}
    for f in db.query(QCFlag).filter(QCFlag.batch_id == batch.id):
        got[iv_by_id[f.interview_id]].add(f.check)
    assert got == _expected_checks()


def test_qual_engine_csv_profile_equals_legacy_parser():
    from app.modules.fieldwork_qc import importer
    from app.modules.fieldwork_qc.capi import mapping as M, profiles as P

    headers, rows = importer.read_table(SAMPLE_CSV.read_bytes(), "x.csv")
    parsed, skipped, problems = M.apply_mapping(P.BUILTINS["qual_engine_csv"]["mapping"], rows, headers)
    legacy, legacy_skipped = importer.parse_fieldwork_rows(SAMPLE_CSV.read_bytes(), "x.csv")
    assert parsed == legacy and skipped == legacy_skipped and problems == []


def test_import_with_default_profile_uses_detection(client, researcher_headers, test_project, db):
    batch = _batch(db, test_project)
    out = _import(client, researcher_headers, batch.id, "fieldwork_qc_sample.csv", SAMPLE_CSV.read_bytes())
    assert out["result_summary"]["profile"] == "qual_engine_csv"
    assert out["result_summary"]["imported"] == 52


def test_reimport_is_idempotent(client, researcher_headers, test_project, db):
    batch = _batch(db, test_project)
    first = _import(client, researcher_headers, batch.id, "a.csv", CSV_A.read_bytes())
    second = _import(client, researcher_headers, batch.id, "a.csv", CSV_A.read_bytes())
    assert first["result_summary"]["imported"] == 52
    assert second["result_summary"]["imported"] == 0
    assert len(_interviews(db, batch)) == 52
    assert any(s["reason"] == "duplicate external_id in batch"
               for s in second["result_summary"]["skipped_reasons"])


def test_legacy_import_endpoint_still_works(client, researcher_headers, test_project, eager_tasks, db):
    batch = _batch(db, test_project)
    r = _upload(client, researcher_headers, f"{API}/batches/{batch.id}/import",
                "fieldwork_qc_sample.csv", SAMPLE_CSV.read_bytes())
    assert r.status_code == 200 and r.json()["result_summary"]["imported"] == 52


# --- custom mapping (k-oins style) --------------------------------------------------

KOINS_1 = ("Kode Responden,Petugas,Mulai,Selesai,Durasi (menit),Koordinat,Jawaban 1\n"
           "K-1,PTG-9,2026-07-01 08:00,2026-07-01 08:12,12,\"-6.2,106.8\",ya\n"
           "K-2,PTG-9,2026-07-01 08:30,2026-07-01 08:41,11,\"-6.21,106.81\",tidak\n")
KOINS_2 = KOINS_1.replace("K-1", "K-3").replace("K-2", "K-4")

KOINS_MAPPING = {
    "fields": {
        "external_id": {"columns": ["Kode Responden"]},
        "interviewer_id": {"columns": ["Petugas"]},
        "started_at": {"columns": ["Mulai"], "format": "yyyy-MM-dd HH:mm"},
        "ended_at": {"columns": ["Selesai"], "format": "yyyy-MM-dd HH:mm"},
        "duration_sec": {"columns": ["Durasi (menit)"], "unit": "minutes"},
        "gps_combined": {"columns": ["Koordinat"]},
    },
    "answers": {"columns": None, "exclude": [], "renames": {"Jawaban 1": "q1"}},
    "derive_duration": True,
}


def test_custom_mapping_save_and_reuse(client, researcher_headers, test_project, db):
    unknown = _preview(client, researcher_headers, "k.csv", KOINS_1.encode())
    assert unknown["detected"]["level"] == "low"

    # Preview with the user-edited mapping.
    p = _preview(client, researcher_headers, "k.csv", KOINS_1.encode(), mapping=json.dumps(KOINS_MAPPING))
    assert p["profile_used"] == "custom" and p["counts"]["importable"] == 2 and not p["problems"]
    assert p["preview_rows"][0]["duration_sec"] == 720
    assert p["preview_rows"][0]["gps_lat"] == -6.2 and p["preview_rows"][0]["answers"] == {"q1": "ya"}

    # Import + "Save this mapping as ...".
    b1 = _batch(db, test_project)
    out = _import(client, researcher_headers, b1.id, "k.csv", KOINS_1.encode(),
                  mapping=json.dumps(KOINS_MAPPING), save_as="k-oins v1")
    assert out["result_summary"]["imported"] == 2
    assert out["result_summary"]["profile_saved_as"] == "k-oins v1"

    profiles = client.get(f"{API}/import-profiles", headers=researcher_headers).json()
    saved = [x for x in profiles if not x["builtin"]]
    assert [x["name"] for x in saved] == ["k-oins v1"]
    assert {x["name"] for x in profiles if x["builtin"]} == {"qual_engine_csv", "surveytogo", "generic"}

    # Next export of the same tool is auto-detected from the saved profile.
    nxt = _preview(client, researcher_headers, "k2.csv", KOINS_2.encode())
    assert nxt["detected"]["kind"] == "saved" and nxt["detected"]["name"] == "k-oins v1"
    assert nxt["detected"]["level"] == "high"
    b2 = _batch(db, test_project)
    out2 = _import(client, researcher_headers, b2.id, "k2.csv", KOINS_2.encode(), profile=saved[0]["key"])
    assert out2["result_summary"]["imported"] == 2
    assert out2["result_summary"]["profile"] == saved[0]["key"]
    assert _interviews(db, b2)["K-3"].duration_sec == 720

    # Names are unique per org (and cannot shadow built-ins).
    dup = client.post(f"{API}/import-profiles", headers=researcher_headers,
                      json={"name": "k-oins v1", "mapping": KOINS_MAPPING})
    assert dup.status_code == 409
    shadow = client.post(f"{API}/import-profiles", headers=researcher_headers,
                         json={"name": "SurveyToGo", "mapping": KOINS_MAPPING})
    assert shadow.status_code == 409

    # Delete.
    assert client.delete(f"{API}/import-profiles/{saved[0]['id']}", headers=researcher_headers).status_code == 204
    after = client.get(f"{API}/import-profiles", headers=researcher_headers).json()
    assert not [x for x in after if not x["builtin"]]


def test_invalid_mapping_rejected(client, researcher_headers):
    r = client.post(f"{API}/import-profiles", headers=researcher_headers,
                    json={"name": "bad", "mapping": {"fields": {"nonsense": {"columns": ["x"]}}}})
    assert r.status_code == 422 or r.status_code == 400, r.text
    r = client.post(f"{API}/import-profiles", headers=researcher_headers,
                    json={"name": "bad2", "mapping": {"fields": {"interviewer_id": {"columns": ["x"]}}}})
    assert r.status_code in (400, 422), r.text
    r = _upload(client, researcher_headers, f"{API}/imports/preview", "k.csv", KOINS_1.encode(),
                mapping="{not json")
    assert r.status_code in (400, 422), r.text


def test_save_as_name_conflict_fails_before_importing(client, researcher_headers, test_project, db):
    _import(client, researcher_headers, _batch(db, test_project).id, "k.csv", KOINS_1.encode(),
            mapping=json.dumps(KOINS_MAPPING), save_as="dup")
    b = _batch(db, test_project)
    r = _upload(client, researcher_headers, f"{API}/batches/{b.id}/import-with-mapping", "k2.csv",
                KOINS_2.encode(), mapping=json.dumps(KOINS_MAPPING), save_as="dup")
    assert r.status_code == 409
    assert _interviews(db, b) == {}


# --- tenancy / roles ------------------------------------------------------------------

def test_saved_profiles_are_org_isolated(client, researcher_headers, db, org_factory, user_factory,
                                         test_project):
    from app import security
    mine = client.post(f"{API}/import-profiles", headers=researcher_headers,
                       json={"name": "mine", "mapping": KOINS_MAPPING}).json()

    other_org = org_factory.create(db, name="Other CAPI Org")
    other_user = user_factory.create(db, org=other_org, email="r2@other.test", role="researcher")
    other = {"Authorization": f"Bearer {security.create_token(other_user.id)}"}

    listing = client.get(f"{API}/import-profiles", headers=other).json()
    assert [x for x in listing if not x["builtin"]] == []
    assert client.delete(f"{API}/import-profiles/{mine['id']}", headers=other).status_code == 404
    # Same name is allowed in another org; foreign profile ids cannot be used.
    assert client.post(f"{API}/import-profiles", headers=other,
                       json={"name": "mine", "mapping": KOINS_MAPPING}).status_code == 200
    r = _upload(client, other, f"{API}/imports/preview", "k.csv", KOINS_1.encode(), profile=mine["key"])
    assert r.status_code == 404
    # A foreign org's batch is invisible.
    b = _batch(db, test_project)
    r = _upload(client, other, f"{API}/batches/{b.id}/import-with-mapping", "k.csv", KOINS_1.encode(),
                mapping=json.dumps(KOINS_MAPPING))
    assert r.status_code == 404


def test_roles_and_file_validation(client, viewer_headers, researcher_headers, test_project, db):
    b = _batch(db, test_project)
    assert _upload(client, viewer_headers, f"{API}/imports/preview", "a.csv", CSV_A.read_bytes()).status_code == 403
    assert _upload(client, viewer_headers, f"{API}/batches/{b.id}/import-with-mapping", "a.csv",
                   CSV_A.read_bytes()).status_code == 403
    assert client.get(f"{API}/import-profiles", headers=viewer_headers).status_code == 200
    assert client.post(f"{API}/import-profiles", headers=viewer_headers,
                       json={"name": "x", "mapping": KOINS_MAPPING}).status_code == 403
    assert _upload(client, researcher_headers, f"{API}/imports/preview", "a.pdf", b"x").status_code in (400, 422)
    assert _upload(client, researcher_headers, f"{API}/imports/preview", "a.csv", b"").status_code in (400, 422)


# --- Dooblo client (fake transport; UNVERIFIED against the real API) ----------------------

class FakeTransport:
    """Pretends to be the Dooblo API; records requests."""

    def __init__(self, items, page_size=20, token_ok=True):
        self.items, self.page_size, self.token_ok = items, page_size, token_ok
        self.calls = []

    def request(self, method, url, *, headers, params=None, json=None):
        self.calls.append((method, url, dict(headers), dict(params or {}), json))
        if url.endswith("/auth/token"):
            if json == {"username": "u", "password": "p"} and self.token_ok:
                return 200, {"token": "tok-1"}
            return 401, None
        if headers.get("Authorization") != "Bearer tok-1" and headers.get("Authorization") != "Bearer static":
            return 401, None
        if url.endswith("/surveys"):
            return 200, {"Items": [{"Id": 77, "Name": "Brand tracker"}], "HasMore": False}
        if url.endswith("/surveys/77/interviews"):
            i = params["pageIndex"]
            chunk = self.items[i * self.page_size:(i + 1) * self.page_size]
            return 200, {"Items": chunk, "HasMore": (i + 1) * self.page_size < len(self.items)}
        return 404, None


def _api_items():
    items = []
    for r in make_fixtures._canonical():
        items.append({
            "SbjNum": r["external_id"], "Srvyr": r["interviewer_id"],
            "VStart": make_fixtures._dmy(r["started_at"]), "VEnd": make_fixtures._dmy(r["ended_at"]),
            "Duration": int(r["duration_sec"]), "Latitude": float(r["gps_lat"]),
            "Longitude": float(r["gps_lng"]), "Audio": r["audio_ref"], "Upload": "2026-06-25",
            "Answers": [{"Name": k, "Value": v} for k, v in r.items() if k.startswith("q")],
        })
    return items


def test_dooblo_client_paging_auth_and_mapping():
    from app.modules.fieldwork_qc.capi import dooblo, mapping as M, profiles as P

    t = FakeTransport(_api_items())
    client = dooblo.DoobloClient(t, base_url="https://fake.test/api/", username="u", password="p")
    assert client.list_surveys() == [{"id": "77", "name": "Brand tracker"}]
    rows = client.fetch_interviews("77", since=datetime(2026, 6, 1))
    assert len(rows) == 52
    pages = [c[3]["pageIndex"] for c in t.calls if c[1].endswith("/interviews")]
    assert pages == [0, 1, 2]
    assert t.calls[-1][3]["fromDate"] == "2026-06-01T00:00:00"
    assert "q1_age" in rows[0] and "Answers" not in rows[0]

    parsed, skipped, problems = M.apply_mapping(P.BUILTINS["surveytogo"]["mapping"], rows)
    assert len(parsed) == 52 and not skipped and not problems
    canon = _canonical_by_ext()
    assert parsed[0]["started_at"] == canon["R1001"]["started_at"] and parsed[0]["answers"].get("q9_brand_word")


def test_dooblo_client_auth_errors():
    from app.modules.fieldwork_qc.capi import dooblo

    bad = dooblo.DoobloClient(FakeTransport([], token_ok=False), username="u", password="p")
    with pytest.raises(ValueError, match="authentication failed"):
        bad.list_surveys()
    with pytest.raises(ValueError, match="credentials"):
        dooblo.DoobloClient(FakeTransport([])).authenticate()
    wrong = dooblo.DoobloClient(FakeTransport([]), api_token="nope")
    with pytest.raises(ValueError, match="authentication failed"):
        wrong.list_surveys()


def test_surveytogo_source_via_fake_transport_end_to_end(
        client, researcher_headers, test_project, eager_tasks, db, monkeypatch):
    from app.models_phase1 import Integration
    from app.modules.fieldwork_qc.capi import dooblo

    fake = FakeTransport(_api_items())
    monkeypatch.setattr(dooblo, "make_transport", lambda: fake)
    integ = Integration(org_id=test_project.org_id, kind="surveytogo", name="STG",
                        config={"api_token": "static", "project_id": "77", "since": "2026-06-01"})
    db.add(integ); db.commit(); db.refresh(integ)
    batch = _batch(db, test_project)

    r = client.post(f"{API}/batches/{batch.id}/import-from-integration", headers=researcher_headers,
                    json={"integration_id": integ.id})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "completed", r.text
    assert r.json()["result_summary"]["imported"] == 52
    _assert_same_as_canonical(db, batch)
    totals, n = _run_qc_totals(client, researcher_headers, db, batch)
    assert totals == EXPECTED_TOTALS and n == 70


def test_mock_source_still_works():
    from app.modules.fieldwork_qc import sources
    rows = sources.fetch_interviews(SimpleNamespace(kind="mock", config={}), None)
    assert len(rows) == 52
    with pytest.raises(ValueError, match="credentials"):
        sources.fetch_interviews(SimpleNamespace(kind="surveytogo", config={}), None)
