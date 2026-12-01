"""Fieldwork QC — CAPI import endpoints (View layer, thin).

    POST   /api/v1/fieldwork-qc/imports/preview                 detect + map + preview a file
    POST   /api/v1/fieldwork-qc/batches/{id}/import-with-mapping import using a chosen/edited mapping
    GET    /api/v1/fieldwork-qc/import-profiles                 built-in + saved mapping profiles
    POST   /api/v1/fieldwork-qc/import-profiles                 save a mapping for next time
    DELETE /api/v1/fieldwork-qc/import-profiles/{id}

The original ``POST /batches/{id}/import`` (router.py) is untouched: the plain demo CSV path.
"""

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from ... import models
from ...core.exceptions import ValidationException
from ...database import get_db
from ...deps import get_current_user, require_role
from .capi.repository import CapiRepository
from .capi.schemas import PreviewOut, ProfileIn, ProfileOut
from .capi.service import CapiImportService
from .schemas import FieldworkImportOut

router = APIRouter(prefix="/api/v1/fieldwork-qc", tags=["fieldwork-qc-import"])

_writer = require_role("admin", "researcher")


def _service(user: models.User, db: Session) -> CapiImportService:
    return CapiImportService(CapiRepository(db, user.org_id), user)


def reader_service(user: models.User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> CapiImportService:
    return _service(user, db)


def writer_service(user: models.User = Depends(_writer),
                   db: Session = Depends(get_db)) -> CapiImportService:
    return _service(user, db)


def _mapping_form(raw: Optional[str]) -> Optional[dict]:
    if not raw or not raw.strip():
        return None
    try:
        value = json.loads(raw)
    except ValueError:
        raise ValidationException("mapping must be valid JSON")
    return value


@router.post("/imports/preview", response_model=PreviewOut)
async def preview_import(file: UploadFile = File(...), profile: Optional[str] = Form(None),
                         mapping: Optional[str] = Form(None),
                         svc: CapiImportService = Depends(writer_service)):
    return svc.preview(file.filename or "", await file.read(), profile or None,
                       _mapping_form(mapping))


@router.post("/batches/{batch_id}/import-with-mapping", response_model=FieldworkImportOut)
async def import_with_mapping(batch_id: str, file: UploadFile = File(...),
                              profile: Optional[str] = Form(None),
                              mapping: Optional[str] = Form(None),
                              save_as: Optional[str] = Form(None),
                              svc: CapiImportService = Depends(writer_service)):
    return svc.import_mapped(batch_id, file.filename or "", await file.read(),
                             profile or None, _mapping_form(mapping), save_as)


@router.get("/import-profiles", response_model=List[ProfileOut])
def list_profiles(svc: CapiImportService = Depends(reader_service)):
    return svc.list_profiles()


@router.post("/import-profiles", response_model=ProfileOut)
def create_profile(body: ProfileIn, svc: CapiImportService = Depends(writer_service)):
    return svc.create_profile(body)


@router.delete("/import-profiles/{profile_id}", status_code=204)
def delete_profile(profile_id: str, svc: CapiImportService = Depends(writer_service)):
    svc.delete_profile(profile_id)
