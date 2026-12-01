"""Integrations — ViewModel layer.

Connect a meeting provider (OAuth), list its recent recordings, and import one into a
project as an interview — either the recording (downloaded in the background, then
transcribed by the transcripts pipeline) or the platform's own transcript (speaker turns).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional
from urllib.parse import urlencode

from jose import JWTError, jwt
from sqlalchemy.orm import Session

from ... import models
from ...config import settings
from ...core.exceptions import (
    BusinessRuleViolationException, ExternalServiceException, PayloadTooLargeException,
    ResourceNotFoundException,
)
from ...schemas import TranscriptOut
from ..transcripts.repository import TranscriptRepository
from ..transcripts.service import MAX_MEDIA_BYTES
from . import providers
from .connections import store_tokens, valid_access_token
from .providers.base import ProviderError, RecordingProvider
from .repository import ConnectionRepository
from .schemas import ImportIn, IntegrationStatusOut, RecordingOut

STATE_TTL = timedelta(minutes=10)
_ALGO = "HS256"
LABELS = {"google": "Google Meet", "zoom": "Zoom"}


def _tasks():
    from . import tasks  # lazy: pulls in the Celery app
    return tasks


def to_domain(e: ProviderError, provider: str):
    """Provider failure -> domain exception with a message the UI can show as is."""
    rule = {"reconnect": "reconnect_required", "not_ready": "recording_processing",
            "forbidden": "no_permission", "not_found": "recording_not_found"}.get(e.kind)
    if e.kind == "too_large":
        return PayloadTooLargeException(e.message)
    if rule:
        return BusinessRuleViolationException(rule, e.message)
    return ExternalServiceException(provider, e.message)


# --- OAuth state: signed, short-lived, carries the user (the callback has no Bearer header) ---

def make_state(user_id: str, provider: str) -> str:
    return jwt.encode({"sub": user_id, "prov": provider, "typ": "oauth_state",
                       "exp": datetime.utcnow() + STATE_TTL}, settings.secret_key, algorithm=_ALGO)


def read_state(state: str, provider: str) -> str:
    try:
        claims = jwt.decode(state, settings.secret_key, algorithms=[_ALGO])
    except JWTError:
        raise BusinessRuleViolationException("bad_state", "The sign-in link expired. Try connecting again.")
    if claims.get("typ") != "oauth_state" or claims.get("prov") != provider:
        raise BusinessRuleViolationException("bad_state", "Invalid sign-in state. Try connecting again.")
    return claims["sub"]


def frontend_redirect(**query) -> str:
    return f"{settings.frontend_url.rstrip('/')}/settings?{urlencode(query)}"


def complete_callback(db: Session, provider_name: str, code: Optional[str], state: Optional[str]) -> None:
    """OAuth redirect target: exchange the code and store the (encrypted) tokens."""
    provider = providers.build_provider(provider_name)
    if not code or not state:
        raise BusinessRuleViolationException("oauth_denied", f"{LABELS[provider_name]} sign-in was cancelled.")
    user = db.get(models.User, read_state(state, provider_name))
    if not user:
        raise BusinessRuleViolationException("bad_state", "Unknown user. Try connecting again.")
    if not provider.is_configured():
        raise BusinessRuleViolationException("not_configured", f"{LABELS[provider_name]} is not set up yet.")
    repo = ConnectionRepository(db, user.org_id)
    try:
        tokens = provider.exchange_code(code)
    except ProviderError as e:
        raise to_domain(e, provider_name)
    store_tokens(repo, user.id, provider_name, tokens, existing=repo.get(user.id, provider_name))


class IntegrationService:
    def __init__(self, db: Session, user: models.User):
        self.db = db
        self.user = user
        self.repo = ConnectionRepository(db, user.org_id)

    # --- helpers ---------------------------------------------------------------------

    def _provider(self, name: str) -> RecordingProvider:
        return providers.build_provider(name)

    def _configured(self, name: str) -> RecordingProvider:
        p = self._provider(name)
        if not p.is_configured():
            raise BusinessRuleViolationException(
                "not_configured", f"{LABELS[name]} is not set up yet. See integrations-setup.")
        return p

    def _connected(self, name: str):
        p = self._configured(name)
        conn = self.repo.get(self.user.id, name)
        if not conn:
            raise BusinessRuleViolationException(
                "not_connected", f"Connect {LABELS[name]} in Settings first.")
        return p, conn

    def _token(self, p: RecordingProvider, conn) -> str:
        try:
            return valid_access_token(self.repo, conn, p)
        except ProviderError as e:
            raise to_domain(e, p.name)

    # --- connections ---------------------------------------------------------------------

    def status(self) -> list[IntegrationStatusOut]:
        out = []
        for name in ("google", "zoom"):
            conn = self.repo.get(self.user.id, name)
            out.append(IntegrationStatusOut(
                provider=name, label=LABELS[name], configured=self._provider(name).is_configured(),
                connected=conn is not None,
                account=(conn.account_email or conn.account_name) if conn else None,
                connected_at=conn.created_at if conn else None))
        return out

    def connect_url(self, name: str) -> str:
        return self._configured(name).auth_url(make_state(self.user.id, name))

    def disconnect(self, name: str) -> dict:
        self._provider(name)  # validates the name
        conn = self.repo.get(self.user.id, name)
        if conn:
            self.repo.delete(conn)
        return {"disconnected": name}

    # --- recordings ----------------------------------------------------------------------

    def recordings(self, name: str, days: int) -> list[RecordingOut]:
        p, conn = self._connected(name)
        try:
            items = p.list_recordings(self._token(p, conn), days)
        except ProviderError as e:
            raise to_domain(e, name)
        return [RecordingOut(**vars(i)) for i in items]

    # --- import --------------------------------------------------------------------------

    def import_recording(self, project_id: str, body: ImportIn) -> TranscriptOut:
        trepo = TranscriptRepository(self.db, self.user.org_id)
        if not trepo.get_project(project_id):
            raise ResourceNotFoundException("Project", project_id)
        p, conn = self._connected(body.provider)
        label = LABELS[body.provider]
        language = body.language if body.language is not None else (settings.default_language or "")

        if body.source == "transcript":
            try:
                data = p.fetch_transcript(self._token(p, conn), body.recording_id)
            except ProviderError as e:
                raise to_domain(e, body.provider)
            segments = [s for s in data.segments if (s.get("text") or "").strip()]
            if not segments:
                raise BusinessRuleViolationException("transcript_empty", f"The {label} transcript is empty.")
            t = trepo.add_transcript(
                project_id=project_id, title=body.title or data.title, method=body.method,
                content="\n".join(f'{s["speaker"]}: {s["text"]}' for s in segments),
                source_filename=f"{label} transcript", language=data.language or language or None)
            trepo.replace_segments(t, segments)
            trepo.commit()
            trepo.refresh(t)
            return TranscriptOut.model_validate(t)

        # recording: placeholder interview now, download + ASR in the background
        title = body.title or f"{label} recording"
        media = trepo.add_media(project_id=project_id, filename=title, kind="video")
        t = trepo.add_transcript(
            project_id=project_id, title=title, method=body.method, content="",
            source_media_id=media.id, source_filename=f"{label} recording",
            language=language or None, transcription_status="pending")
        trepo.commit()
        _tasks().import_meeting_recording.delay(t.id, conn.id, body.recording_id, bool(body.title))
        trepo.refresh(t)
        return TranscriptOut.model_validate(t)
