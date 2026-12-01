"""Generate synthetic SurveyToGo-style exports from ``fieldwork_qc_sample.csv``.

Run ``python make_fixtures.py`` to (re)write the checked-in files; tests also call
``build_*`` directly to assert the files have not drifted.

The planted QC issues are those of the canonical fixture, so after import + QC the
flag totals are identical (70 flags). What changes is the *shape*, with the quirks
real CAPI exports have. Headers are ASSUMPTIONS (see capi/profiles.py), not a real
Kadence file.

Variant A  ``surveytogo_export_a.csv``  (semicolon CSV, Indonesian Excel locale)
    SbjNum;Srvyr;Upload;VStart;VEnd;Duration;Latitude;Longitude;Audio;DeviceID;Version;...
    dates dd/MM/yyyy HH:mm:ss, Duration HH:MM:SS, GPS decimal comma "-6,372497".
Variant B  ``surveytogo_export_b.xlsx``
    Subject ID, Surveyor Name, Date, Start Time, End Time, Interview Duration (seconds),
    GPS ("lat,lng" in one cell), Audio File, Upload, Survey ID, ... ; date + time split,
    numeric answer cells.
Both add: one row with no subject id (skipped), one unparseable end time on an
interviewer's last interview (ended_at empty, no detector depends on it).
"""

import csv
import io
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
SAMPLE = HERE.parent / "fieldwork_qc_sample.csv"

NUMERIC_Q = {"q3_brand_quality", "q4_value", "q5_trust", "q6_innovation", "q7_service",
             "q8_recommend", "q10_nps"}


def _canonical():
    with open(SAMPLE, newline="") as f:
        return list(csv.DictReader(f))


def _broken_end_row(rows) -> str:
    """external_id of the chronologically last interview of the first interviewer."""
    first = rows[0]["interviewer_id"]
    mine = [r for r in rows if r["interviewer_id"] == first]
    return max(mine, key=lambda r: r["started_at"])["external_id"]


def _hms(sec: int) -> str:
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def _dmy(iso: str, with_time=True) -> str:
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M:%S" if with_time else "%d/%m/%Y")


def _questions(rows):
    return [k for k in rows[0] if k.startswith("q")]


def build_csv_a() -> bytes:
    rows = _canonical()
    bad = _broken_end_row(rows)
    qs = _questions(rows)
    headers = ["SbjNum", "Srvyr", "Upload", "VStart", "VEnd", "Duration", "Latitude",
               "Longitude", "Audio", "DeviceID", "Version"] + qs
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\r\n")
    w.writerow(headers)
    for r in rows:
        w.writerow([
            r["external_id"], r["interviewer_id"], _dmy(r["ended_at"]),
            _dmy(r["started_at"]), "n/a" if r["external_id"] == bad else _dmy(r["ended_at"]),
            _hms(int(r["duration_sec"])),
            r["gps_lat"].replace(".", ","), r["gps_lng"].replace(".", ","),
            r["audio_ref"], "TAB-" + r["interviewer_id"][-3:], "7.4.2",
        ] + [r[q] for q in qs])
    # broken row: nobody typed a subject number
    w.writerow(["", "INT-001", _dmy("2026-06-24T11:00:00"), _dmy("2026-06-24T10:50:00"),
                _dmy("2026-06-24T11:00:00"), "00:10:00", "-6,2", "106,8", "", "TAB-001", "7.4.2"]
               + ["" for _ in qs])
    return out.getvalue().encode("utf-8-sig")


def build_xlsx_b() -> bytes:
    import openpyxl
    rows = _canonical()
    bad = _broken_end_row(rows)
    qs = _questions(rows)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Export"
    ws.append(["Subject ID", "Surveyor Name", "Date", "Start Time", "End Time",
               "Interview Duration", "GPS", "Audio File", "Upload", "Survey ID", "Version"] + qs)
    for r in rows:
        s, e = datetime.fromisoformat(r["started_at"]), datetime.fromisoformat(r["ended_at"])
        ws.append([
            r["external_id"], r["interviewer_id"], s.strftime("%d/%m/%Y"),
            s.strftime("%H:%M:%S"), "n/a" if r["external_id"] == bad else e.strftime("%H:%M:%S"),
            int(r["duration_sec"]), f'{r["gps_lat"]},{r["gps_lng"]}',
            r["audio_ref"] or None, e.strftime("%d/%m/%Y %H:%M"), "SV-2026-014", "7.4.2",
        ] + [int(r[q]) if q in NUMERIC_Q else r[q] for q in qs])
    ws.append([None] * (11 + len(qs)))          # trailing blank row Excel exports often carry
    ws.append([None, "INT-001", "24/06/2026", "10:50:00", "11:00:00", 600, "-6.2,106.8"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


if __name__ == "__main__":
    (HERE / "surveytogo_export_a.csv").write_bytes(build_csv_a())
    (HERE / "surveytogo_export_b.xlsx").write_bytes(build_xlsx_b())
    print("written")
