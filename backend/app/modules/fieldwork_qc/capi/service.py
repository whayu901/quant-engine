"""CAPI import — ViewModel: preview, import with a mapping, saved mapping profiles.

Tenant-scoped through ``CapiRepository``; raises domain exceptions only.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from ....core.exceptions import (
    BusinessRuleViolationException, ConflictException, PayloadTooLargeException,
    ResourceNotFoundException, ValidationException,
)
from ....models import User, _uid
from ....storage import storage
from .. import importer
from . import mapping as M
from . import profiles as P
from .models import FieldworkImportProfile
from .repository import CapiRepository
from .schemas import PreviewOut, ProfileIn, ProfileOut

ALLOWED_EXT = (".csv", ".xlsx", ".xlsm")
MAX_BYTES = 25 * 1024 * 1024
PREVIEW_ROWS = 10
PROBLEM_CAP = 100


def _saved_out(p: FieldworkImportProfile) -> ProfileOut:
    return ProfileOut(id=p.id, key=f"saved:{p.id}", name=p.name, label=p.name,
                      source_tool=p.source_tool, builtin=False, mapping=p.mapping,
                      created_at=p.created_at)


def _builtin_out(b: dict) -> ProfileOut:
    return ProfileOut(id=None, key=b["name"], name=b["name"], label=b["label"],
                      source_tool=b["source_tool"], builtin=True,
                      description=b.get("description"), mapping=b["mapping"])


def validate_mapping(mapping: Any) -> dict:
    if not isinstance(mapping, dict) or not isinstance(mapping.get("fields"), dict):
        raise ValidationException("mapping must be an object with a 'fields' object")
    for f, spec in mapping["fields"].items():
        if f not in M.MAPPABLE_FIELDS:
            raise ValidationException(f"unknown field '{f}' in mapping")
        if not isinstance(spec, dict) or not isinstance(spec.get("columns", []), list):
            raise ValidationException(f"mapping.fields.{f}.columns must be a list")
    if not (mapping["fields"].get("external_id") or {}).get("columns"):
        raise ValidationException("mapping must name a column for external_id")
    return mapping


class CapiImportService:
    def __init__(self, repo: CapiRepository, user: User):
        self.repo = repo
        self.user = user

    # --- profiles ------------------------------------------------------------

    def list_profiles(self) -> list[ProfileOut]:
        return ([_builtin_out(P.BUILTINS[n]) for n in P.BUILTINS]
                + [_saved_out(p) for p in self.repo.list_profiles()])

    def create_profile(self, body: ProfileIn) -> ProfileOut:
        name = body.name.strip()
        if not name:
            raise ValidationException("name is required")
        if name.lower() in P.BUILTINS or self.repo.get_profile_by_name(name):
            raise ConflictException(f"A mapping profile named '{name}' already exists")
        validate_mapping(body.mapping)
        p = FieldworkImportProfile(org_id=self.user.org_id, name=name, source_tool=body.source_tool,
                                   mapping=body.mapping, created_by=self.user.id)
        self.repo.add(p)
        self.repo.commit()
        self.repo.refresh(p)
        return _saved_out(p)

    def delete_profile(self, profile_id: str) -> None:
        p = self.repo.get_profile(profile_id)
        if not p:
            raise ResourceNotFoundException("ImportProfile", profile_id)
        self.repo.delete(p)
        self.repo.commit()

    def _saved_for_detection(self) -> list[dict]:
        return [{"id": p.id, "name": p.name, "mapping": p.mapping} for p in self.repo.list_profiles()]

    def _profile_mapping(self, key: str) -> tuple[str, dict]:
        """``builtin name`` | ``saved:<id>`` | ``<id>`` -> (key, mapping)."""
        b = P.get_builtin(key)
        if b:
            return b["name"], b["mapping"]
        pid = key.split(":", 1)[1] if key.startswith("saved:") else key
        p = self.repo.get_profile(pid)
        if not p:
            raise ResourceNotFoundException("ImportProfile", key)
        return f"saved:{p.id}", p.mapping

    # --- shared parse ------------------------------------------------------------

    def _read(self, filename: str, content: bytes) -> tuple[list[str], list[dict]]:
        if not (filename or "").lower().endswith(ALLOWED_EXT):
            raise BusinessRuleViolationException(
                "import_file_type", f"Unsupported file type; expected one of {ALLOWED_EXT}")
        if not content:
            raise BusinessRuleViolationException("import_file_empty", "Empty file")
        if len(content) > MAX_BYTES:
            raise PayloadTooLargeException("File too large (max 25 MB)")
        try:
            headers, rows = importer.read_table(content, filename)
        except ValueError as e:
            raise BusinessRuleViolationException("import_file_type", str(e))
        except Exception as e:  # corrupt xlsx etc.
            raise BusinessRuleViolationException("import_file_unreadable", f"Cannot read file: {e}")
        if not headers:
            raise BusinessRuleViolationException("import_file_empty", "No header row found")
        return headers, rows

    def _choose(self, headers: list[str], profile: Optional[str], mapping: Optional[dict]):
        detection = P.detect(headers, self._saved_for_detection())
        if mapping:
            return detection, "custom", validate_mapping(mapping)
        if profile:
            key, m = self._profile_mapping(profile)
            return detection, key, m
        key = detection["best"]["key"]
        return detection, key, self._profile_mapping(key)[1]

    # --- preview ------------------------------------------------------------------

    def preview(self, filename: str, content: bytes, profile: Optional[str] = None,
                mapping: Optional[dict] = None) -> PreviewOut:
        headers, rows = self._read(filename, content)
        detection, used_key, m = self._choose(headers, profile, mapping)
        res = M.resolve(m, headers)
        parsed, skipped, problems = M.apply_mapping(m, rows, headers)

        warnings: list[str] = []
        f = res["fields"]
        if not f["external_id"]:
            warnings.append("No column mapped to external_id: no row can be imported.")
        for field in M.RECOMMENDED_FIELDS:
            if not f[field]:
                warnings.append(f"No column mapped to {field}; related QC checks will not run.")
        if not (f["gps_lat"] and f["gps_lng"]) and not f["gps_combined"]:
            warnings.append("No GPS columns mapped; location checks will not run.")
        if not f["audio_ref"]:
            warnings.append("No audio column mapped; audio-presence checks will flag every interview.")
        if detection["best"]["level"] == "low" and used_key != "custom" and not profile:
            warnings.append("Format not recognised; review the mapping before importing.")

        counts_by_field: dict[str, int] = {}
        for p in problems:
            counts_by_field[p["field"]] = counts_by_field.get(p["field"], 0) + 1

        sample: dict[str, list] = {}
        for h in headers:
            vals = []
            for r in rows:
                v = r.get(h)
                if v is not None and str(v).strip() != "":
                    vals.append(M._jsonable(v))
                    if len(vals) == 3:
                        break
            sample[h] = vals

        def _row_out(c: dict) -> dict:
            return {**{k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in c.items()}}

        return PreviewOut(
            filename=filename, headers=headers,
            detected=detection["best"], candidates=detection["candidates"],
            profile_used=used_key, mapping=m,
            resolved={k: (None if v is None else
                          {"column": v["column"], "date_column": v["date_column"],
                           "unit": v["unit"], "format": v["format"]})
                      for k, v in res["fields"].items()},
            sample_values=sample, answer_columns=res["answer_columns"],
            unmapped_columns=res["unmapped"],
            preview_rows=[_row_out(c) for c in parsed[:PREVIEW_ROWS]],
            problems=problems[:PROBLEM_CAP], problems_total=len(problems),
            problem_counts=counts_by_field, skipped=skipped[:PROBLEM_CAP],
            counts={"rows": len(rows), "importable": len(parsed), "skipped": len(skipped),
                    "with_problems": len({p["row"] for p in problems})},
            warnings=warnings,
        )

    # --- import ---------------------------------------------------------------------

    def import_mapped(self, batch_id: str, filename: str, content: bytes,
                      profile: Optional[str] = None, mapping: Optional[dict] = None,
                      save_as: Optional[str] = None):
        from ..schemas import FieldworkImportOut

        batch = self.repo.get_batch(batch_id)
        if not batch:
            raise ResourceNotFoundException("FieldworkBatch", batch_id)
        headers, rows = self._read(filename, content)
        _, used_key, m = self._choose(headers, profile, mapping)
        if not M.resolve(m, headers)["fields"]["external_id"]:
            raise ValidationException(
                "No column in the file matches the external_id mapping; adjust the mapping.")

        saved: Optional[ProfileOut] = None
        if save_as and save_as.strip():
            saved = self.create_profile(ProfileIn(name=save_as, mapping=m))  # fail before importing

        parsed, skipped, problems = M.apply_mapping(m, rows, headers)
        storage_key = f"fieldwork/{self.user.org_id}/{batch_id}/{_uid()}_{filename}"
        storage.save(storage_key, content)
        now = datetime.utcnow()
        job = self.repo.new_import_job(
            project_id=batch.project_id, batch_id=batch_id, source=used_key.split(":")[0][:32],
            status="running", payload_ref=storage_key, started_at=now)
        batch.status = "importing"
        self.repo.commit()

        try:
            fmt = "xlsx" if filename.lower().endswith((".xlsx", ".xlsm")) else "csv"
            summary = importer.persist_rows(self.repo.db, batch, parsed, skipped, fmt)
            summary.update({
                "profile": used_key, "profile_saved_as": saved.name if saved else None,
                "problems_total": len(problems), "problems": problems[:PROBLEM_CAP],
            })
            job.result_summary = summary
            job.status = "completed"
            batch.status = "pending"   # imported; awaiting QC run (same as the task path)
        except Exception as e:  # noqa
            self.repo.db.rollback()
            job = self.repo.db.get(type(job), job.id)
            job.status = "failed"
            job.error = str(e)[:1000]
            batch = self.repo.get_batch(batch_id)
            batch.status = "failed"
        job.completed_at = datetime.utcnow()
        self.repo.commit()
        return FieldworkImportOut(import_job_id=job.id, batch_id=batch_id, status=job.status,
                                  result_summary=job.result_summary, error=job.error)
