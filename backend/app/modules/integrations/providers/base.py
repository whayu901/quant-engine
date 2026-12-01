"""The provider interface. Google Meet and Zoom implement it today; a Recall.ai
bot (live joining) can be added later behind the same interface."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import httpx


class ProviderError(Exception):
    """Something the user can act on. `kind` maps to an HTTP status in the service:
    reconnect | not_ready | forbidden | not_found | too_large | upstream."""

    def __init__(self, kind: str, message: str):
        self.kind = kind
        self.message = message
        super().__init__(message)


@dataclass
class TokenSet:
    access_token: str
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None         # seconds
    scopes: list[str] = field(default_factory=list)
    account_email: Optional[str] = None
    account_name: Optional[str] = None


@dataclass
class RecordingInfo:
    id: str
    title: str
    start_time: Optional[datetime] = None
    duration_sec: Optional[int] = None
    has_recording: bool = False
    has_transcript: bool = False
    processing: bool = False
    size_bytes: Optional[int] = None


@dataclass
class DownloadedMedia:
    filename: str
    content_type: str
    data: bytes
    title: Optional[str] = None


@dataclass
class TranscriptData:
    title: str
    segments: list[dict]                     # {"speaker", "start", "end", "text"}
    language: Optional[str] = None


class RecordingProvider(ABC):
    name: str = ""
    label: str = ""

    def __init__(self, http: Optional[httpx.Client] = None):
        self.http = http or httpx.Client(timeout=60.0)

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def auth_url(self, state: str) -> str: ...

    @abstractmethod
    def exchange_code(self, code: str) -> TokenSet: ...

    @abstractmethod
    def refresh(self, refresh_token: str) -> TokenSet: ...

    @abstractmethod
    def list_recordings(self, access_token: str, days: int) -> list[RecordingInfo]: ...

    @abstractmethod
    def download_recording(self, access_token: str, recording_id: str,
                           max_bytes: int) -> DownloadedMedia: ...

    @abstractmethod
    def fetch_transcript(self, access_token: str, recording_id: str) -> TranscriptData: ...

    # --- shared HTTP helpers -------------------------------------------------------

    def check(self, resp: httpx.Response) -> httpx.Response:
        """Turn an error response into a ProviderError with a readable message."""
        if resp.status_code < 400:
            return resp
        code = resp.status_code
        if code == 401:
            raise ProviderError("reconnect", f"Your {self.label} connection expired. Reconnect {self.label}.")
        if code == 403:
            raise ProviderError("forbidden", f"{self.label} refused access (no permission to read this "
                                             "recording). Only the host or someone it is shared with can import it.")
        if code == 404:
            raise ProviderError("not_found", f"{self.label} could not find this recording.")
        if code == 429:
            raise ProviderError("upstream", f"{self.label} rate limit reached. Try again in a minute.")
        raise ProviderError("upstream", f"{self.label} returned an error ({code}). Try again later.")

    def stream_bytes(self, url: str, headers: dict, max_bytes: int, params: Optional[dict] = None):
        """Download into memory, aborting once max_bytes is exceeded. Returns (bytes, content_type)."""
        too_big = ProviderError("too_large", f"The recording is larger than {max_bytes // (1024 * 1024)} MB.")
        with self.http.stream("GET", url, headers=headers, params=params, follow_redirects=True) as r:
            if r.status_code >= 400:
                r.read()
                self.check(r)
            declared = r.headers.get("content-length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                raise too_big
            buf = bytearray()
            for chunk in r.iter_bytes():
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    raise too_big
            return bytes(buf), r.headers.get("content-type", "")


# --- helpers shared by transcript parsers -----------------------------------------------

def merge_turns(segments: list[dict]) -> list[dict]:
    """Merge consecutive entries from the same speaker into one turn."""
    out: list[dict] = []
    for s in segments:
        if out and out[-1]["speaker"] == s["speaker"]:
            out[-1]["text"] = f'{out[-1]["text"]} {s["text"]}'.strip()
            if s.get("end") is not None:
                out[-1]["end"] = s["end"]
        else:
            out.append(dict(s))
    return out


_TS = r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})"
_CUE = re.compile(rf"{_TS}\s*-->\s*{_TS}")
_SPEAKER = re.compile(r"^([^:\n]{1,64}?):\s+(.+)$", re.S)


def _secs(h, m, s, ms) -> float:
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000


def parse_vtt(text: str) -> list[dict]:
    """WebVTT -> speaker turns. Zoom writes cues as `Name: text`."""
    segments: list[dict] = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        lines = [ln for ln in block.strip().split("\n") if ln.strip()]
        cue_idx = next((i for i, ln in enumerate(lines) if _CUE.search(ln)), None)
        if cue_idx is None:
            continue
        m = _CUE.search(lines[cue_idx])
        start, end = _secs(*m.groups()[0:4]), _secs(*m.groups()[4:8])
        body = " ".join(ln.strip() for ln in lines[cue_idx + 1:])
        if not body:
            continue
        sm = _SPEAKER.match(body)
        speaker, content = (sm.group(1).strip(), sm.group(2).strip()) if sm else ("Speaker", body)
        segments.append({"speaker": speaker, "start": start, "end": end, "text": content})
    return merge_turns(segments)
