"""Zoom: user-managed OAuth + Cloud Recording API."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Optional
from urllib.parse import quote, urlencode

from ....config import settings
from .base import (
    DownloadedMedia, ProviderError, RecordingInfo, RecordingProvider, TokenSet,
    TranscriptData, parse_vtt,
)

AUTH_URL = "https://zoom.us/oauth/authorize"
TOKEN_URL = "https://zoom.us/oauth/token"
API = "https://api.zoom.us/v2"
WINDOW_DAYS = 30        # Zoom accepts at most one month between from and to
MAX_DAYS = 90


def _parse_ts(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.replace(tzinfo=None)  # Zoom sends UTC ("...Z")


def _meeting_ref(uuid: str) -> str:
    """UUIDs that begin with "/" or contain "//" must be double URL-encoded."""
    return quote(quote(uuid, safe=""), safe="") if uuid.startswith("/") or "//" in uuid else quote(uuid, safe="")


def _safe_name(value: str) -> str:
    return re.sub(r"[^\w .-]+", "_", value).strip() or "zoom-recording"


class ZoomProvider(RecordingProvider):
    name = "zoom"
    label = "Zoom"

    def is_configured(self) -> bool:
        return bool(settings.zoom_client_id and settings.zoom_client_secret)

    # --- OAuth ------------------------------------------------------------------------

    def auth_url(self, state: str) -> str:
        return AUTH_URL + "?" + urlencode({
            "response_type": "code", "client_id": settings.zoom_client_id,
            "redirect_uri": settings.zoom_redirect_uri, "state": state})

    def _token_request(self, data: dict) -> dict:
        r = self.http.post(TOKEN_URL, data=data,
                           auth=(settings.zoom_client_id, settings.zoom_client_secret))
        if r.status_code >= 400:
            body = {}
            try:
                body = r.json()
            except ValueError:
                pass
            if body.get("error") == "invalid_grant" or r.status_code == 401:
                raise ProviderError("reconnect", "Zoom access was revoked or expired. Reconnect Zoom.")
            raise ProviderError("upstream", "Zoom rejected the sign-in. Try connecting again.")
        return r.json()

    def _tokens(self, payload: dict) -> TokenSet:
        t = TokenSet(access_token=payload["access_token"], refresh_token=payload.get("refresh_token"),
                     expires_in=payload.get("expires_in"), scopes=(payload.get("scope") or "").split())
        try:
            me = self.http.get(f"{API}/users/me", headers={"Authorization": f"Bearer {t.access_token}"})
            if me.status_code < 400:
                j = me.json()
                t.account_email = j.get("email")
                t.account_name = j.get("display_name") or " ".join(
                    x for x in (j.get("first_name"), j.get("last_name")) if x) or None
        except Exception:  # noqa  (label only)
            pass
        return t

    def exchange_code(self, code: str) -> TokenSet:
        return self._tokens(self._token_request({
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": settings.zoom_redirect_uri}))

    def refresh(self, refresh_token: str) -> TokenSet:
        # Zoom rotates refresh tokens: the new one must replace the old.
        return self._tokens(self._token_request({
            "grant_type": "refresh_token", "refresh_token": refresh_token}))

    # --- Cloud Recording API ---------------------------------------------------------------

    def _get(self, url: str, token: str, params: Optional[dict] = None) -> dict:
        r = self.http.get(url, headers={"Authorization": f"Bearer {token}"}, params=params)
        return self.check(r).json()

    @staticmethod
    def _media_file(files: list[dict]) -> Optional[dict]:
        """Prefer the audio-only M4A (smaller, same speech), else the MP4."""
        done = [f for f in files if (f.get("status") or "completed") == "completed"]
        for kind in ("M4A", "MP4"):
            for f in done:
                if (f.get("file_type") or "").upper() == kind and f.get("download_url"):
                    return f
        return None

    @staticmethod
    def _transcript_file(files: list[dict]) -> Optional[dict]:
        for f in files:
            if (f.get("file_type") or "").upper() == "TRANSCRIPT" and f.get("download_url") \
                    and (f.get("status") or "completed") == "completed":
                return f
        return None

    def _normalise(self, m: dict) -> RecordingInfo:
        files = m.get("recording_files") or []
        media = self._media_file(files)
        has_transcript = any((f.get("file_type") or "").upper() == "TRANSCRIPT" for f in files)
        processing = any((f.get("status") or "completed") != "completed" for f in files)
        return RecordingInfo(
            id=m.get("uuid") or str(m.get("id")),
            title=m.get("topic") or "Zoom meeting",
            start_time=_parse_ts(m.get("start_time")),
            duration_sec=int(m["duration"]) * 60 if m.get("duration") is not None else None,
            has_recording=media is not None,
            has_transcript=has_transcript,
            processing=processing,
            size_bytes=(media or {}).get("file_size") or m.get("total_size"),
        )

    def list_recordings(self, access_token: str, days: int) -> list[RecordingInfo]:
        days = max(1, min(days, MAX_DAYS))
        end = datetime.utcnow().date()
        start = end - timedelta(days=days)
        out: list[RecordingInfo] = []
        seen: set[str] = set()
        cursor = end
        while cursor > start:
            lo = max(start, cursor - timedelta(days=WINDOW_DAYS))
            params = {"from": lo.isoformat(), "to": cursor.isoformat(), "page_size": 100}
            while True:
                data = self._get(f"{API}/users/me/recordings", access_token, params)
                for m in data.get("meetings", []):
                    info = self._normalise(m)
                    if info.id not in seen:
                        seen.add(info.id)
                        out.append(info)
                if not data.get("next_page_token"):
                    break
                params["next_page_token"] = data["next_page_token"]
            cursor = lo
        out.sort(key=lambda r: r.start_time or datetime.min, reverse=True)
        return out

    def _meeting(self, token: str, recording_id: str) -> dict:
        return self._get(f"{API}/meetings/{_meeting_ref(recording_id)}/recordings", token)

    def download_recording(self, access_token: str, recording_id: str, max_bytes: int) -> DownloadedMedia:
        meeting = self._meeting(access_token, recording_id)
        files = meeting.get("recording_files") or []
        f = self._media_file(files)
        if not f:
            if any((x.get("status") or "completed") != "completed" for x in files):
                raise ProviderError("not_ready", "Zoom is still processing this recording. "
                                                 "Try again in a few minutes.")
            raise ProviderError("not_found", "This meeting has no cloud recording. Record to the cloud "
                                             "(not locally) on a plan that includes cloud recording.")
        if int(f.get("file_size") or 0) > max_bytes:
            raise ProviderError("too_large", f"The recording is larger than {max_bytes // (1024 * 1024)} MB.")
        ext = (f.get("file_extension") or f["file_type"]).lower()
        data, ctype = self.stream_bytes(f["download_url"], {"Authorization": f"Bearer {access_token}"}, max_bytes)
        topic = meeting.get("topic") or "Zoom meeting"
        return DownloadedMedia(
            filename=f"{_safe_name(topic)}.{ext}",
            content_type="audio/mp4" if ext == "m4a" else "video/mp4",
            data=data, title=topic)

    def fetch_transcript(self, access_token: str, recording_id: str) -> TranscriptData:
        meeting = self._meeting(access_token, recording_id)
        files = meeting.get("recording_files") or []
        f = self._transcript_file(files)
        if not f:
            if any((x.get("file_type") or "").upper() == "TRANSCRIPT" for x in files):
                raise ProviderError("not_ready", "Zoom is still processing this transcript. "
                                                 "Try again in a few minutes.")
            raise ProviderError("not_found", "This meeting has no Zoom transcript. Turn on audio "
                                             "transcription for cloud recordings, or import the recording.")
        raw, _ = self.stream_bytes(f["download_url"], {"Authorization": f"Bearer {access_token}"},
                                   10 * 1024 * 1024)
        segments = parse_vtt(raw.decode("utf-8-sig", errors="ignore"))
        return TranscriptData(title=meeting.get("topic") or "Zoom meeting", segments=segments)
