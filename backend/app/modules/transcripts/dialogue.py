"""Pure helpers for transcript structure (no DB, no HTTP) — part of the Model layer.

- `parse_dialogue`: turn a pasted/uploaded text transcript ("MODERATOR: ...") into speaker
  segments so text transcripts get the same viewer + speaker roles as recorded ones.
- `guess_role` / `summarize_speakers`: who is the researcher, who is the participant.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional

RESEARCHER = "researcher"
PARTICIPANT = "participant"
ROLES = (RESEARCHER, PARTICIPANT)

# Speaker names that are almost always the research side (EN + Bahasa Indonesia).
_RESEARCHER_HINTS = (
    "moderator", "mod", "interviewer", "int", "fasilitator", "facilitator",
    "pewawancara", "peneliti", "researcher", "host", "pemandu",
)

# "[00:01:23] NAME: text", "(01:23) NAME: text" or "NAME: text".
_TS = r"(?:[\[(]?(?P<ts>\d{1,2}:\d{2}(?::\d{2})?)[\])]?\s*)?"
_LINE = re.compile(_TS + r"(?P<speaker>[A-Za-z][\w .'\-/]{0,39}?)\s*[:：]\s*(?P<text>\S.*)$")


def _seconds(ts: Optional[str]) -> Optional[float]:
    if not ts:
        return None
    parts = [int(p) for p in ts.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    h, m, s = parts
    return float(h * 3600 + m * 60 + s)


def parse_dialogue(text: str) -> list[dict]:
    """Split `SPEAKER: utterance` lines into segments.

    Lines without a speaker prefix are appended to the previous turn. Returns []
    when the text doesn't look like a dialogue (fewer than two speaker turns), so
    free-form notes are left alone instead of being mangled.
    """
    segments: list[dict] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _LINE.match(line)
        # Guard against prose that merely contains a colon ("Note: ...") being read as a
        # speaker: speaker names are short (max 5 words).
        if m and len(m.group("speaker").split()) <= 5:
            segments.append({
                "speaker": m.group("speaker").strip(),
                "start": _seconds(m.group("ts")),
                "end": None,
                "text": m.group("text").strip(),
            })
        elif segments:
            segments[-1]["text"] += " " + line
    if len(segments) < 2:
        return []
    # A timestamped turn ends where the next one starts.
    for cur, nxt in zip(segments, segments[1:]):
        if cur["start"] is not None and nxt["start"] is not None:
            cur["end"] = nxt["start"]
    return segments


def guess_role(speaker: Optional[str]) -> str:
    name = (speaker or "").strip().lower()
    first = re.split(r"[\s_\-.]+", name)[0] if name else ""
    return RESEARCHER if first in _RESEARCHER_HINTS or name in _RESEARCHER_HINTS else PARTICIPANT


def summarize_speakers(segments: Iterable, roles: Optional[dict]) -> list[dict]:
    """One entry per speaker in order of first appearance, with the effective role
    (explicit setting wins over the guess), turn count and talk time."""
    roles = roles or {}
    out: dict[str, dict] = {}
    for seg in segments:
        spk = getattr(seg, "speaker", None) or "Unknown"
        entry = out.get(spk)
        if entry is None:
            set_ = roles.get(spk) or {}
            entry = out[spk] = {
                "speaker": spk,
                "role": set_.get("role") or guess_role(spk),
                "role_source": "set" if set_.get("role") else "guessed",
                "label": set_.get("label"),
                "turns": 0,
                "talk_time_sec": 0.0,
            }
        entry["turns"] += 1
        start, end = getattr(seg, "start_sec", None), getattr(seg, "end_sec", None)
        if start is not None and end is not None and end > start:
            entry["talk_time_sec"] += end - start
    for e in out.values():
        e["talk_time_sec"] = round(e["talk_time_sec"], 1)
    return list(out.values())
