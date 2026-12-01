"""Built-in mapping profiles + format detection.

Profiles
--------
``qual_engine_csv``  today's fixture format (canonical column names, ISO dates).
                     Stays the default for that file.
``surveytogo``       SurveyToGo / Dooblo CAPI exports (Excel / CSV / SPSS->CSV).
``generic``          union of every alias; used only to *suggest* a mapping for an
                     unknown tool (k-oins) that the user then edits and saves.

SurveyToGo header assumptions -- UNVERIFIED, MUST BE CONFIRMED AGAINST A REAL KADENCE EXPORT
---------------------------------------------------------------------------------------------
Dooblo's export headers vary with the version and the "export options" ticked, and we have
not seen a Kadence file yet. We therefore match several aliases per field (case-insensitive,
spaces/punctuation ignored, so ``Subject ID`` == ``SubjectID``):

  external_id     SbjNum, Subject ID, SubjectID, SubjectNumber, Subject Number, Subject, ResponseID
  interviewer_id  Srvyr, Surveyor, SurveyorName, Surveyor Name, SurveyorID, Interviewer, InterviewerID
  started_at      VStart, Start, StartTime, Start Time, SurveyStart, StartDate   (+ "Date" / "Time" when split)
  ended_at        VEnd, End, EndTime, End Time, SurveyEnd, EndDate
  duration_sec    Duration, Interview Duration, InterviewLength, Length (seconds, HH:MM:SS or mm:ss; units: auto)
  gps_lat/lng     Latitude+Longitude, LocationLatitude+LocationLongitude, Lat+Lng/Lon, or one "GPS"/"Location" cell
  audio_ref       Audio, AudioFile, Audio File, RecordingFile, Recording, Recording File
  system columns  (excluded from answers) Upload, UploadDate, Date, Time, Version, SurveyID, DeviceID, Status,
                  Language, Duration-like and the aliases above. Everything else is an answer.
Dates are read day-first (dd/MM/yyyy[ HH:mm[:ss]]) or ISO; epoch and Excel serials also work.
Question columns keep the questionnaire's variable names; the engine's detectors look for
q1_age / q3..q9 so a real export may need ``answers.renames`` (editable in the wizard).

Detection
---------
Each profile gets a confidence 0..1 from how many core fields resolve and how many
tool-specific "signature" headers are present. >=0.8 high, >=0.5 medium, else low (the
wizard then asks the user to confirm the mapping). Saved org profiles are scored by how
much of their mapped columns exist in the file; an exact match beats built-ins.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Optional

from .mapping import CANONICAL_FIELDS, header_index, norm, resolve

BUILTIN_ORDER = ["qual_engine_csv", "surveytogo"]

_CANONICAL_MAPPING = {
    "fields": {
        "external_id": {"columns": ["external_id"]},
        "interviewer_id": {"columns": ["interviewer_id"]},
        "respondent_ref": {"columns": ["respondent_ref"]},
        "started_at": {"columns": ["started_at"], "format": "iso"},
        "ended_at": {"columns": ["ended_at"], "format": "iso"},
        "duration_sec": {"columns": ["duration_sec"], "unit": "seconds"},
        "gps_lat": {"columns": ["gps_lat"]},
        "gps_lng": {"columns": ["gps_lng"]},
        "audio_ref": {"columns": ["audio_ref"]},
    },
    "answers": {"columns": None, "exclude": [], "renames": {}},
    "derive_duration": False,   # parity with importer.parse_rows (no derived values)
}

_SURVEYTOGO_MAPPING = {
    "fields": {
        "external_id": {"columns": ["SbjNum", "Subject ID", "SubjectID", "Subject Number",
                                    "SubjectNumber", "Subject", "ResponseID"]},
        "interviewer_id": {"columns": ["Srvyr", "Surveyor", "SurveyorName", "Surveyor Name",
                                       "SurveyorID", "Interviewer", "InterviewerID"]},
        "respondent_ref": {"columns": ["RespondentID", "Respondent", "RespondentRef"]},
        "started_at": {"columns": ["VStart", "Start", "StartTime", "Start Time", "SurveyStart"],
                       "date_columns": ["Date", "StartDate", "InterviewDate"], "format": "auto"},
        "ended_at": {"columns": ["VEnd", "End", "EndTime", "End Time", "SurveyEnd", "EndDate"],
                     "date_columns": ["Date", "EndDate", "InterviewDate"], "format": "auto"},
        "duration_sec": {"columns": ["Duration", "Interview Duration", "InterviewLength", "Length"],
                         "unit": "auto"},
        "gps_lat": {"columns": ["Latitude", "LocationLatitude", "Lat"]},
        "gps_lng": {"columns": ["Longitude", "LocationLongitude", "Lng", "Lon", "Long"]},
        "gps_combined": {"columns": ["GPS", "Location", "GPS Location", "Coordinates"]},
        "audio_ref": {"columns": ["Audio", "AudioFile", "Audio File", "RecordingFile",
                                  "Recording File", "Recording"]},
    },
    "answers": {
        "columns": None,
        "exclude": ["Upload", "UploadDate", "Upload Date", "Date", "Time", "Version", "SurveyID",
                    "DeviceID", "Status", "Language", "Duration", "Interview Duration"],
        "renames": {},
    },
    "derive_duration": True,
}

# Tool-specific headers that make a detection confident (normalised on use).
_SIGNATURES = {
    "surveytogo": ["SbjNum", "Srvyr", "VStart", "VEnd", "Upload", "SurveyorName", "SubjectID"],
    "qual_engine_csv": list(CANONICAL_FIELDS),
}

BUILTINS: dict[str, dict] = {
    "qual_engine_csv": {
        "name": "qual_engine_csv", "label": "Qual Engine CSV (canonical columns)",
        "source_tool": "qual_engine", "mapping": _CANONICAL_MAPPING,
        "description": "The fixture/demo format: canonical column names, ISO dates.",
    },
    "surveytogo": {
        "name": "surveytogo", "label": "SurveyToGo / Dooblo export",
        "source_tool": "surveytogo", "mapping": _SURVEYTOGO_MAPPING,
        "description": "Header aliases are assumptions; confirm against a real Kadence export.",
    },
}


def _generic_mapping() -> dict:
    """Union of canonical + SurveyToGo aliases: a best-effort starting point for an unknown tool."""
    m = deepcopy(_SURVEYTOGO_MAPPING)
    for field, spec in _CANONICAL_MAPPING["fields"].items():
        cols = m["fields"].setdefault(field, {"columns": []})["columns"]
        for c in spec["columns"]:
            if norm(c) not in {norm(x) for x in cols}:
                cols.append(c)
    for f in ("started_at", "ended_at"):
        m["fields"][f]["format"] = "auto"
    m["fields"]["duration_sec"]["unit"] = "auto"
    m["derive_duration"] = True
    return m


BUILTINS["generic"] = {
    "name": "generic", "label": "Generic / other tool (map manually)",
    "source_tool": "generic", "mapping": _generic_mapping(),
    "description": "Best-guess mapping for an unknown export, e.g. k-oins. Review, then save it.",
}


def get_builtin(name: str) -> Optional[dict]:
    return BUILTINS.get((name or "").lower())


def _level(conf: float) -> str:
    return "high" if conf >= 0.8 else "medium" if conf >= 0.5 else "low"


def score_builtin(name: str, headers: list[str]) -> float:
    mapping = BUILTINS[name]["mapping"]
    res = resolve(mapping, headers)
    f = res["fields"]
    core = 0.0
    core += 0.4 if f["external_id"] else 0.0
    core += 0.2 if f["interviewer_id"] else 0.0
    core += 0.2 if (f["started_at"] or f["duration_sec"]) else 0.0
    core += 0.2 if (f["ended_at"] or f["duration_sec"]) else 0.0
    idx = header_index(headers)
    sigs = [norm(s) for s in _SIGNATURES.get(name, [])]
    hits = sum(1 for s in sigs if s in idx)
    need = 3 if name == "qual_engine_csv" else 2
    sig = min(1.0, hits / need)
    if name == "generic":
        return round(min(0.45, core * 0.45), 3)    # never "wins" detection on its own
    return round(0.5 * core + 0.5 * sig, 3)


def score_saved(mapping: dict, headers: list[str]) -> float:
    """Fraction of the saved mapping's referenced columns present in the file."""
    idx = header_index(headers)
    wanted = 0
    present = 0
    for spec in (mapping.get("fields") or {}).values():
        cols = [c for c in (spec.get("columns") or [])]
        if not cols:
            continue
        wanted += 1
        if any(norm(c) in idx for c in cols):
            present += 1
    if wanted < 2:
        return 0.0
    ratio = present / wanted
    return round(0.5 + 0.5 * ratio, 3) if ratio >= 0.75 else round(0.5 * ratio, 3)


def detect(headers: list[str], saved_profiles: Optional[list[dict]] = None) -> dict:
    """Rank candidate profiles for a file's headers.

    ``saved_profiles``: ``[{id, name, mapping}]`` of the caller's org.
    Returns ``{best: {...}, candidates: [{key, kind, name, id, confidence, level}]}``.
    """
    cands: list[dict] = []
    for name in BUILTINS:
        conf = score_builtin(name, headers)
        cands.append({"key": name, "kind": "builtin", "id": None, "name": name,
                      "label": BUILTINS[name]["label"], "confidence": conf, "level": _level(conf)})
    for p in saved_profiles or []:
        conf = score_saved(p["mapping"], headers)
        cands.append({"key": f"saved:{p['id']}", "kind": "saved", "id": p["id"], "name": p["name"],
                      "label": p["name"], "confidence": conf, "level": _level(conf)})
    # Saved profiles win ties (they were built from a real export of this tool).
    cands.sort(key=lambda c: (c["confidence"], c["kind"] == "saved"), reverse=True)
    best = cands[0]
    if best["confidence"] < 0.5:
        best = next(c for c in cands if c["key"] == "generic")
        best = {**best, "level": "low"}
    return {"best": best, "candidates": cands}
