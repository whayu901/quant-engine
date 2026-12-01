"""
Fieldwork QC — Phase 2 import.

Parses an uploaded CSV/XLSX of fielding data into Interview rows. Pure and
deterministic: no detector logic here (that is Phase 3), no external services.

Column mapping (the rest of the columns are treated as survey answers):
    external_id, interviewer_id, respondent_ref,
    started_at, ended_at (ISO 8601), duration_sec (int),
    gps_lat, gps_lng (float), audio_ref (filename pointer)

Everything not in that meta set (e.g. q1_age .. q10_nps) goes into `answers`.
`answers` is kept pure (survey responses only) so Phase 3 detectors can hash and
compare it directly. `audio_ref` is stored on its own Interview column for Phase 5
(audio-vs-answers); no MediaAsset is created at import time, so `media_id` is
always null in Phase 2.

Re-importing the same batch is idempotent: rows whose (batch_id, external_id)
already exists — or that duplicate an external_id within the file — are skipped
and reported in the result summary, never inserted twice.
"""

import csv
import io
from datetime import datetime
from typing import Any, Optional

from .models import Interview

# Meta columns consumed into dedicated Interview fields (not survey answers).
META_COLUMNS = {
    "external_id", "interviewer_id", "respondent_ref",
    "started_at", "ended_at", "duration_sec",
    "gps_lat", "gps_lng", "audio_ref",
}


def _clean(value: Any) -> Optional[str]:
    """Normalise a cell to a stripped string, or None when blank."""
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _parse_dt(value: Any) -> Optional[datetime]:
    if isinstance(value, datetime):
        return value
    s = _clean(value)
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def _parse_int(value: Any) -> Optional[int]:
    s = _clean(value)
    if s is None:
        return None
    try:
        return int(float(s))
    except ValueError:
        return None


def _parse_float(value: Any) -> Optional[float]:
    s = _clean(value)
    if s is None:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _rows_from_bytes(content: bytes, filename: str) -> list[dict]:
    """Read CSV or XLSX bytes into a list of header->value dicts."""
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        try:
            header = [str(h).strip() if h is not None else "" for h in next(rows_iter)]
        except StopIteration:
            return []
        out = []
        for raw in rows_iter:
            if raw is None or all(c is None for c in raw):
                continue
            out.append({header[i]: raw[i] if i < len(raw) else None
                        for i in range(len(header))})
        wb.close()
        return out
    # default: CSV
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(r) for r in reader]


def parse_rows(raw_rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """
    Normalise a list of raw header->value dicts into (normalised_rows, skipped).

    Each normalised row is a dict of Interview kwargs (minus org/project/batch
    ids). ``skipped`` is a list of {row, external_id, reason} for rows we could
    not import (currently: missing external_id).

    This is the portable normalisation core used by both the file-upload path
    (``parse_fieldwork_rows``) and the integration-fetch path
    (``import_rows_into_batch``).
    """
    parsed: list[dict] = []
    skipped: list[dict] = []

    for i, raw in enumerate(raw_rows, start=1):
        external_id = _clean(raw.get("external_id"))
        if not external_id:
            skipped.append({"row": i, "external_id": None, "reason": "missing external_id"})
            continue

        # answers = survey responses only (no meta keys) so detectors can hash it.
        answers = {k: v for k, v in raw.items() if k not in META_COLUMNS and k}

        parsed.append({
            "external_id": external_id,
            "interviewer_id": _clean(raw.get("interviewer_id")),
            "respondent_ref": _clean(raw.get("respondent_ref")),
            "started_at": _parse_dt(raw.get("started_at")),
            "ended_at": _parse_dt(raw.get("ended_at")),
            "duration_sec": _parse_int(raw.get("duration_sec")),
            "gps_lat": _parse_float(raw.get("gps_lat")),
            "gps_lng": _parse_float(raw.get("gps_lng")),
            "audio_ref": _clean(raw.get("audio_ref")),
            "answers": answers,
        })

    return parsed, skipped


def parse_fieldwork_rows(content: bytes, filename: str) -> tuple[list[dict], list[dict]]:
    """
    Parse raw upload bytes into (normalised_rows, skipped).

    Each normalised row is a dict of Interview kwargs (minus org/project/batch
    ids). `skipped` is a list of {row, external_id, reason} for rows we could
    not import (currently: missing external_id).
    """
    return parse_rows(_rows_from_bytes(content, filename))


def _persist(
    db,
    batch,
    parsed: list[dict],
    skipped: list[dict],
    source_format: str,
) -> dict:
    """Dedup-check parsed rows, create Interview rows, commit, and return stats.

    Idempotent on (batch_id, external_id): rows already present in the batch or
    duplicated within the current run are appended to ``skipped`` with reason
    "duplicate external_id in batch".

    ``skipped`` is mutated in-place (rows with missing external_id are already
    present from ``parse_rows``; this function appends dedup hits).
    """
    # Existing external_ids already in this batch -> skip (idempotent re-import).
    existing = {
        x[0] for x in
        db.query(Interview.external_id).filter(Interview.batch_id == batch.id).all()
    }
    seen: set[str] = set()
    imported = 0
    for row in parsed:
        ext = row["external_id"]
        if ext in existing or ext in seen:
            skipped.append({"row": None, "external_id": ext,
                            "reason": "duplicate external_id in batch"})
            continue
        seen.add(ext)
        db.add(Interview(
            org_id=batch.org_id,
            project_id=batch.project_id,
            batch_id=batch.id,
            qc_status="pending",
            **row,
        ))
        imported += 1
    db.commit()

    return {
        "imported": imported,
        "skipped": len(skipped),
        "skipped_reasons": skipped,
        "source_format": source_format,
    }


def import_into_batch(db, batch, content: bytes, filename: str) -> dict:
    """
    Parse `content` and create Interview rows under `batch`. Operates on the
    given db session (commits). Idempotent on (batch_id, external_id). Returns a
    result_summary dict of stats.
    """
    parsed, skipped = parse_fieldwork_rows(content, filename)
    name = (filename or "").lower()
    fmt = "xlsx" if name.endswith((".xlsx", ".xlsm", ".xls")) else "csv"
    return _persist(db, batch, parsed, skipped, fmt)


def import_rows_into_batch(
    db,
    batch,
    raw_rows: list[dict],
    source_format: str = "integration",
) -> dict:
    """
    Normalise ``raw_rows`` (integration-fetched, csv.DictReader-shape dicts) and
    create Interview rows under ``batch``.

    Idempotent on (batch_id, external_id) — same dedup semantics as
    ``import_into_batch``.  Returns a result_summary dict of stats.
    """
    parsed, skipped = parse_rows(raw_rows)
    return _persist(db, batch, parsed, skipped, source_format)


# ---------------------------------------------------------------------------
# Phase Q — CAPI adapters (see capi/). The functions above are unchanged; the
# fixture CSV path (``import_into_batch``) still goes through ``parse_rows``.
# ---------------------------------------------------------------------------

def read_table(content: bytes, filename: str) -> tuple[list[str], list[dict]]:
    """Read a CSV/XLSX export into ``(headers, rows)``.

    Unlike ``_rows_from_bytes`` this also returns the header row for header-only
    files, sniffs the CSV delimiter (Indonesian Excel exports ``;``), tolerates
    non-UTF-8 text (Windows-1252), and drops fully empty rows.
    """
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            ws = wb.active
            it = ws.iter_rows(values_only=True)
            header_row = next(it, None)
            if header_row is None:
                return [], []
            headers = [str(h).strip() if h is not None else "" for h in header_row]
            rows = []
            for raw in it:
                if raw is None or all(c is None or str(c).strip() == "" for c in raw):
                    continue
                rows.append({headers[i]: (raw[i] if i < len(raw) else None)
                             for i in range(len(headers)) if headers[i]})
            return [h for h in headers if h], rows
        finally:
            wb.close()
    if name.endswith(".xls"):
        raise ValueError("Legacy .xls is not supported; save the export as .xlsx or .csv")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    sample = text[:4096]
    delimiter = ","
    first_line = sample.splitlines()[0] if sample.splitlines() else ""
    counts = {d: first_line.count(d) for d in (",", ";", "\t", "|")}
    best = max(counts, key=counts.get)
    if counts[best] > 0:
        delimiter = best
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    headers = [h.strip() for h in (reader.fieldnames or []) if h and h.strip()]
    rows = []
    for r in reader:
        r = {(k or "").strip(): v for k, v in r.items() if k and k.strip()}
        if all(v is None or str(v).strip() == "" for v in r.values()):
            continue
        rows.append(r)
    return headers, rows


def persist_rows(db, batch, parsed: list[dict], skipped: list[dict], source_format: str) -> dict:
    """Public wrapper over ``_persist`` for the CAPI adapters (same idempotent dedup)."""
    return _persist(db, batch, parsed, skipped, source_format)
