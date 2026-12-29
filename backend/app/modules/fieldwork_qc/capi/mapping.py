"""Apply a mapping to raw export rows -> canonical interview records.

A *mapping* is plain JSON (so it can be saved per org and edited in the UI)::

    {
      "fields": {
        "external_id":    {"columns": ["SbjNum", "Subject ID"]},     # aliases, first present wins
        "interviewer_id": {"columns": ["Srvyr"]},
        "respondent_ref": {"columns": []},
        "started_at":     {"columns": ["VStart"], "date_columns": ["Date"], "format": "auto"},
        "ended_at":       {"columns": ["VEnd"],   "date_columns": ["Date"], "format": "auto"},
        "duration_sec":   {"columns": ["Duration"], "unit": "auto"},    # auto|seconds|minutes|hms
        "gps_lat":        {"columns": ["Latitude"]},
        "gps_lng":        {"columns": ["Longitude"]},
        "gps_combined":   {"columns": ["GPS"]},                          # "lat,lng" in one cell
        "audio_ref":      {"columns": ["Audio"]}
      },
      "answers": {"columns": null,            # null = every column not used elsewhere
                  "exclude": ["Upload"],       # system columns that are NOT answers
                  "renames": {"Q1 Age": "q1_age"}},
      "derive_duration": true                  # duration = end - start when the column is empty
    }

Column names match case-insensitively and ignoring spaces/punctuation
(``Subject ID`` == ``SubjectID`` == ``subject_id``).

The result rows are exactly what ``importer.parse_rows`` yields, so the detectors
need no change. Pure: no DB, no I/O.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time
from typing import Any, Optional

from . import transforms as T

CANONICAL_FIELDS = [
    "external_id", "interviewer_id", "respondent_ref", "started_at", "ended_at",
    "duration_sec", "gps_lat", "gps_lng", "audio_ref",
]
# Fields a user can map in the UI (gps_combined is an alternative to lat+lng).
MAPPABLE_FIELDS = CANONICAL_FIELDS + ["gps_combined"]
REQUIRED_FIELDS = ["external_id"]
RECOMMENDED_FIELDS = ["interviewer_id", "started_at", "duration_sec"]


def norm(name: Any) -> str:
    """Normalise a header for matching: lowercase, alphanumerics only."""
    return re.sub(r"[^0-9a-z]", "", str(name or "").lower())


def header_index(headers: list[str]) -> dict[str, str]:
    """normalised -> first actual header."""
    idx: dict[str, str] = {}
    for h in headers:
        idx.setdefault(norm(h), h)
    return idx


def _cols(spec: Optional[dict], key: str = "columns") -> list[str]:
    return list((spec or {}).get(key) or [])


def resolve_column(spec: Optional[dict], idx: dict[str, str], key: str = "columns") -> Optional[str]:
    for alias in _cols(spec, key):
        hit = idx.get(norm(alias))
        if hit is not None:
            return hit
    return None


def resolve(mapping: dict, headers: list[str]) -> dict:
    """Which actual column feeds each field, and what is left over.

    Returns ``{fields: {field: {column, date_column, unit, format} | None},
    used: set[str], answer_columns: [...], unmapped: [...]}``.
    """
    idx = header_index(headers)
    fields_spec = mapping.get("fields") or {}
    out: dict[str, Optional[dict]] = {}
    used: set[str] = set()
    for f in MAPPABLE_FIELDS:
        spec = fields_spec.get(f)
        col = resolve_column(spec, idx)
        if col is None:
            out[f] = None
            continue
        info = {"column": col, "date_column": None,
                "unit": (spec or {}).get("unit"), "format": (spec or {}).get("format")}
        used.add(col)
        if f in ("started_at", "ended_at"):
            dcol = resolve_column(spec, idx, "date_columns")
            info["date_column"] = dcol
            if dcol:
                used.add(dcol)
        out[f] = info

    ans_spec = mapping.get("answers") or {}
    exclude = {norm(c) for c in (ans_spec.get("exclude") or [])}
    explicit = ans_spec.get("columns")
    if explicit is not None:
        answer_columns = [idx[norm(c)] for c in explicit if norm(c) in idx and idx[norm(c)] not in used]
    else:
        answer_columns = [h for h in headers if h and h not in used and norm(h) not in exclude]
    # A shared date column (e.g. "Date" for both start and end) is still a system column.
    answer_columns = [h for h in answer_columns if h not in used]
    unmapped = [h for h in headers if h and h not in used and h not in answer_columns]
    return {"fields": out, "used": used, "answer_columns": answer_columns, "unmapped": unmapped}


def _jsonable(v: Any) -> Any:
    if isinstance(v, (datetime, date, time)):
        return v.isoformat()
    return v


def _timestamp(raw: dict, info: Optional[dict]) -> tuple[Optional[datetime], Optional[str]]:
    if not info:
        return None, None
    value = raw.get(info["column"])
    fmt = info.get("format") or "auto"
    dt, err = T.parse_datetime(value, fmt)
    if err or dt is None:
        return dt, err
    dcol = info.get("date_column")
    if dcol:
        dval = raw.get(dcol)
        if T.is_time_only(value):
            d, derr = T.parse_datetime(dval, fmt if fmt not in ("epoch",) else "auto")
            if derr:
                return None, f"date column {dcol}: {derr}"
            if d is not None:
                return T.combine_date_time(d, dt), None
    return dt, None


def apply_mapping(mapping: dict, raw_rows: list[dict], headers: Optional[list[str]] = None,
                  ) -> tuple[list[dict], list[dict], list[dict]]:
    """Map raw rows. Returns ``(canonical_rows, skipped, problems)``.

    ``skipped``: rows that cannot be imported (``{row, external_id, reason}``,
    same shape as ``importer.parse_rows``). ``problems``: non-fatal per-row issues
    (``{row, external_id, field, severity, message}``); the row is still imported
    with that field empty.
    """
    if headers is None:
        headers = list(raw_rows[0].keys()) if raw_rows else []
    res = resolve(mapping, headers)
    f = res["fields"]
    renames = {norm(k): v for k, v in ((mapping.get("answers") or {}).get("renames") or {}).items()}
    derive = mapping.get("derive_duration", True)

    parsed: list[dict] = []
    skipped: list[dict] = []
    problems: list[dict] = []

    for i, raw in enumerate(raw_rows, start=1):
        ext = T.blank(raw.get(f["external_id"]["column"])) if f["external_id"] else None
        if not ext:
            skipped.append({"row": i, "external_id": None, "reason": "missing external_id"})
            continue

        def problem(field: str, message: str, severity: str = "warning"):
            problems.append({"row": i, "external_id": ext, "field": field,
                             "severity": severity, "message": message})

        interviewer = T.blank(raw.get(f["interviewer_id"]["column"])) if f["interviewer_id"] else None
        if f["interviewer_id"] and not interviewer:
            problem("interviewer_id", "missing interviewer")
        respondent = T.blank(raw.get(f["respondent_ref"]["column"])) if f["respondent_ref"] else None

        started, err = _timestamp(raw, f["started_at"])
        if err:
            problem("started_at", err)
        ended, err = _timestamp(raw, f["ended_at"])
        if err:
            problem("ended_at", err)
        if started and ended and ended < started:
            problem("ended_at", "ended_at is before started_at")

        duration = None
        if f["duration_sec"]:
            spec = f["duration_sec"]
            duration, err = T.parse_duration(raw.get(spec["column"]), spec.get("unit") or "auto")
            if err:
                problem("duration_sec", err)
        if duration is None and derive and started and ended and ended >= started:
            duration = int((ended - started).total_seconds())

        lat = lng = None
        if f["gps_lat"] and f["gps_lng"]:
            lat, e1 = T.parse_coordinate(raw.get(f["gps_lat"]["column"]))
            lng, e2 = T.parse_coordinate(raw.get(f["gps_lng"]["column"]))
            if e1 or e2:
                problem("gps", e1 or e2)
        elif f["gps_combined"]:
            lat, lng, err = T.split_lat_lng(raw.get(f["gps_combined"]["column"]))
            if err:
                problem("gps", err)
        if (lat is None) != (lng is None):
            lat = lng = None
        if lat is not None and (not -90 <= lat <= 90 or not -180 <= lng <= 180):
            problem("gps", f"GPS out of range ({lat}, {lng})")
            lat = lng = None
        if lat == 0 and lng == 0:
            problem("gps", "GPS is 0,0 (the device had no fix)")
            lat = lng = None

        audio = T.blank(raw.get(f["audio_ref"]["column"])) if f["audio_ref"] else None

        answers: dict[str, Any] = {}
        for col in res["answer_columns"]:
            key = renames.get(norm(col), col)
            answers[key] = _jsonable(raw.get(col))

        parsed.append({
            "external_id": ext, "interviewer_id": interviewer, "respondent_ref": respondent,
            "started_at": started, "ended_at": ended, "duration_sec": duration,
            "gps_lat": lat, "gps_lng": lng, "audio_ref": audio, "answers": answers,
        })
    return parsed, skipped, problems


def flatten_for_parse_rows(canonical: list[dict]) -> list[dict]:
    """Canonical records -> csv.DictReader-shaped dicts (what ``sources`` providers return)."""
    return [{**{k: v for k, v in c.items() if k != "answers"}, **(c.get("answers") or {})}
            for c in canonical]
