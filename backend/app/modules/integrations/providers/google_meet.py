"""Google Meet: Meet REST API v2 (conference records, recordings, transcripts) + Drive download."""

from __future__ import annotations

import base64
import json
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode

from ....config import settings
from .base import (
    DownloadedMedia, ProviderError, RecordingInfo, RecordingProvider, TokenSet,
    TranscriptData, merge_turns,
)

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
MEET_API = "https://meet.googleapis.com/v2"
DRIVE_API = "https://www.googleapis.com/drive/v3"
SCOPES = [
    "https://www.googleapis.com/auth/meetings.space.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
    "openid", "email",  # only to label the connected account
]
MAX_RECORDS = 50


def _parse_ts(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _file_id(value: str) -> str:
    return (value or "").split("/")[-1]


class GoogleMeetProvider(RecordingProvider):
    name = "google"
    label = "Google"

    def is_configured(self) -> bool:
        return bool(settings.google_client_id and settings.google_client_secret)

    # --- OAuth ------------------------------------------------------------------------

    def auth_url(self, state: str) -> str:
        return AUTH_URL + "?" + urlencode({
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
        })

    def _token_request(self, data: dict) -> dict:
        r = self.http.post(TOKEN_URL, data={
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret, **data})
        if r.status_code >= 400:
            body = {}
            try:
                body = r.json()
            except ValueError:
                pass
            if body.get("error") == "invalid_grant":
                raise ProviderError("reconnect", "Google access was revoked or expired. Reconnect Google.")
            raise ProviderError("upstream", "Google rejected the sign-in. Try connecting again.")
        return r.json()

    @staticmethod
    def _to_tokens(payload: dict) -> TokenSet:
        email = name = None
        id_token = payload.get("id_token")
        if id_token:
            try:  # straight from Google over TLS, so the payload is trusted for labelling only
                seg = id_token.split(".")[1]
                claims = json.loads(base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4)))
                email, name = claims.get("email"), claims.get("name")
            except Exception:  # noqa
                pass
        return TokenSet(access_token=payload["access_token"], refresh_token=payload.get("refresh_token"),
                        expires_in=payload.get("expires_in"),
                        scopes=(payload.get("scope") or "").split(),
                        account_email=email, account_name=name)

    def exchange_code(self, code: str) -> TokenSet:
        return self._to_tokens(self._token_request({
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": settings.google_redirect_uri}))

    def refresh(self, refresh_token: str) -> TokenSet:
        t = self._to_tokens(self._token_request({
            "grant_type": "refresh_token", "refresh_token": refresh_token}))
        t.refresh_token = t.refresh_token or refresh_token  # Google only sends it once
        return t

    # --- Meet REST API ------------------------------------------------------------------

    def _get(self, url: str, token: str, params: Optional[dict] = None) -> dict:
        r = self.http.get(url, headers={"Authorization": f"Bearer {token}"}, params=params)
        return self.check(r).json()

    def _paged(self, path: str, token: str, key: str, params: Optional[dict] = None,
               limit: int = 500) -> list[dict]:
        items: list[dict] = []
        params = dict(params or {})
        while True:
            data = self._get(f"{MEET_API}/{path}", token, params)
            items += data.get(key, [])
            nxt = data.get("nextPageToken")
            if not nxt or len(items) >= limit:
                return items
            params["pageToken"] = nxt

    def _sub(self, path: str, token: str, key: str) -> list[dict]:
        """Sub-resources: a record we may not read in detail counts as "none"."""
        try:
            return self._paged(path, token, key, {"pageSize": 100})
        except ProviderError as e:
            if e.kind in ("forbidden", "not_found"):
                return []
            raise

    @staticmethod
    def _drive_file(recordings: list[dict]) -> Optional[str]:
        for r in recordings:
            f = (r.get("driveDestination") or {}).get("file")
            if r.get("state") == "FILE_GENERATED" and f:
                return _file_id(f)
        return None

    def list_recordings(self, access_token: str, days: int) -> list[RecordingInfo]:
        since = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        records = self._paged("conferenceRecords", access_token, "conferenceRecords",
                              {"filter": f'start_time>="{since}"', "pageSize": 100}, limit=MAX_RECORDS)
        records.sort(key=lambda r: r.get("startTime", ""), reverse=True)
        out: list[RecordingInfo] = []
        for rec in records[:MAX_RECORDS]:
            name = rec["name"]
            start, end = _parse_ts(rec.get("startTime")), _parse_ts(rec.get("endTime"))
            recordings = self._sub(f"{name}/recordings", access_token, "recordings")
            transcripts = self._sub(f"{name}/transcripts", access_token, "transcripts")
            out.append(RecordingInfo(
                id=_file_id(name),
                title=f"Google Meet {start:%Y-%m-%d %H:%M}" if start else "Google Meet",
                start_time=start,
                duration_sec=int((end - start).total_seconds()) if start and end else None,
                has_recording=self._drive_file(recordings) is not None,
                has_transcript=any(t.get("state") == "FILE_GENERATED" for t in transcripts),
                processing=any(x.get("state") in ("STARTED", "ENDED") for x in recordings + transcripts),
            ))
        return out

    def download_recording(self, access_token: str, recording_id: str, max_bytes: int) -> DownloadedMedia:
        name = f"conferenceRecords/{recording_id}"
        recordings = self._sub(f"{name}/recordings", access_token, "recordings")
        file_id = self._drive_file(recordings)
        if not file_id:
            if any(r.get("state") in ("STARTED", "ENDED") for r in recordings):
                raise ProviderError("not_ready", "Google is still processing this recording. "
                                                 "Try again in a few minutes.")
            raise ProviderError("not_found", "This meeting has no recording. The host has to record it "
                                             "(needs a Workspace edition that allows recording).")
        headers = {"Authorization": f"Bearer {access_token}"}
        meta = self.check(self.http.get(f"{DRIVE_API}/files/{file_id}", headers=headers, params={
            "fields": "name,mimeType,size", "supportsAllDrives": "true"})).json()
        if int(meta.get("size") or 0) > max_bytes:
            raise ProviderError("too_large",
                                f"The recording is larger than {max_bytes // (1024 * 1024)} MB.")
        data, ctype = self.stream_bytes(f"{DRIVE_API}/files/{file_id}", headers, max_bytes,
                                        {"alt": "media", "supportsAllDrives": "true"})
        filename = meta.get("name") or f"meet-{recording_id}.mp4"
        return DownloadedMedia(filename=filename, content_type=meta.get("mimeType") or ctype or "video/mp4",
                               data=data, title=filename.rsplit(".", 1)[0])

    def fetch_transcript(self, access_token: str, recording_id: str) -> TranscriptData:
        name = f"conferenceRecords/{recording_id}"
        transcripts = self._sub(f"{name}/transcripts", access_token, "transcripts")
        ready = next((t for t in transcripts if t.get("state") == "FILE_GENERATED"), None)
        if not ready:
            if transcripts:
                raise ProviderError("not_ready", "Google is still processing this transcript. "
                                                 "Try again in a few minutes.")
            raise ProviderError("not_found", "This meeting has no Meet transcript. Turn transcription on "
                                             "during the call, or import the recording instead.")
        record = self._get(f"{MEET_API}/{name}", access_token)
        t0 = _parse_ts(record.get("startTime"))
        names: dict[str, str] = {}
        for p in self._paged(f"{name}/participants", access_token, "participants", {"pageSize": 250}):
            user = p.get("signedinUser") or p.get("anonymousUser") or p.get("phoneUser") or {}
            names[p["name"]] = user.get("displayName") or ""
        entries = self._paged(ready["name"] + "/entries", access_token, "transcriptEntries",
                              {"pageSize": 100}, limit=20000)
        segments, anon = [], {}
        for e in entries:
            text = (e.get("text") or "").strip()
            if not text:
                continue
            who = e.get("participant", "")
            speaker = names.get(who) or anon.setdefault(who, f"Speaker {len(anon) + 1}")
            s, en = _parse_ts(e.get("startTime")), _parse_ts(e.get("endTime"))
            segments.append({
                "speaker": speaker, "text": text,
                "start": (s - t0).total_seconds() if s and t0 else None,
                "end": (en - t0).total_seconds() if en and t0 else None})
        segments = merge_turns(segments)
        lang = next((e.get("languageCode") for e in entries if e.get("languageCode")), None)
        title = f"Google Meet {t0:%Y-%m-%d %H:%M}" if t0 else "Google Meet"
        return TranscriptData(title=title, segments=segments, language=lang)
