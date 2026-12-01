"""Clips — Model layer: ffmpeg work (cut a clip, render a reel). No DB, no HTTP.

Everything here takes local file paths and raises `MediaError` with a readable message.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import textwrap
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

W, H, FPS = 1280, 720, 30
_FONTS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/Library/Fonts/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)
_ENCODE = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(FPS),
           "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k", "-movflags", "+faststart"]


class MediaError(RuntimeError):
    """ffmpeg is missing or a media operation failed (message is safe to show users)."""


@lru_cache(maxsize=1)
def ffmpeg_path() -> Optional[str]:
    for cand in (shutil.which("ffmpeg"), "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"):
        if cand and os.path.exists(cand):
            return cand
    return None


@lru_cache(maxsize=1)
def ffprobe_path() -> Optional[str]:
    ff = ffmpeg_path()
    if not ff:
        return None
    sibling = os.path.join(os.path.dirname(ff), "ffprobe")
    return shutil.which("ffprobe") or (sibling if os.path.exists(sibling) else None)


@lru_cache(maxsize=1)
def _font() -> Optional[str]:
    ff = ffmpeg_path()
    if not ff:
        return None
    try:
        has_drawtext = "drawtext" in subprocess.run(
            [ff, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=20).stdout
    except Exception:  # noqa
        return None
    if not has_drawtext:
        return None
    return next((f for f in _FONTS if os.path.exists(f)), None)


def _run(args: list[str], what: str) -> None:
    ff = ffmpeg_path()
    if not ff:
        raise MediaError("ffmpeg is not installed on the server")
    try:
        r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", *args],
                           capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        raise MediaError(f"{what} timed out")
    if r.returncode != 0:
        tail = (r.stderr or "").strip().splitlines()[-1:] or ["unknown error"]
        raise MediaError(f"{what} failed: {tail[0][:300]}")


def probe(path: str) -> dict:
    """{"duration": float|None, "has_audio": bool, "has_video": bool}; empty facts if unreadable."""
    fp = ffprobe_path()
    out = {"duration": None, "has_audio": False, "has_video": False}
    if not fp:
        return out
    try:
        r = subprocess.run([fp, "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                            "-of", "json", path], capture_output=True, text=True, timeout=60)
        data = json.loads(r.stdout or "{}")
    except Exception:  # noqa
        return out
    kinds = {s.get("codec_type") for s in data.get("streams", [])}
    out["has_audio"], out["has_video"] = "audio" in kinds, "video" in kinds
    try:
        out["duration"] = float(data["format"]["duration"])
    except (KeyError, TypeError, ValueError):
        pass
    return out


# --- one clip -------------------------------------------------------------------

def cut_clip(src: str, dst: str, start: float, end: float, kind: str) -> None:
    """Cut [start, end] from `src` into a browser-playable file: .mp4 (video) or .m4a (audio)."""
    dur = max(end - start, 0.1)
    if kind == "video":
        _run(["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", src, "-map", "0:v:0", "-map", "0:a:0?",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
              "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", dst], "Cutting the clip")
    else:
        _run(["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", src, "-vn", "-c:a", "aac", "-b:a", "128k",
              "-f", "ipod", dst], "Cutting the clip")
    if not os.path.exists(dst) or os.path.getsize(dst) == 0:
        raise MediaError("Cutting the clip produced no output")


# --- reel -------------------------------------------------------------------------

@dataclass
class ReelSegment:
    """One entry of a reel, ready to render."""
    src: Optional[str]            # local media path, None for a text-only quote clip
    kind: Optional[str]           # "video" | "audio" | None
    start: float
    end: float
    quote: str
    caption: str                  # e.g. "Dewi · FGD Jakarta"


def _wrap(text: str, width: int, max_chars: int) -> str:
    text = " ".join((text or "").split())
    if len(text) > max_chars:
        text = text[: max_chars - 1].rstrip() + "…"
    return "\n".join(textwrap.wrap(text, width=width)) or " "


def _write_text(workdir: str, name: str, text: str) -> str:
    path = os.path.join(workdir, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def _q(path: str) -> str:
    return path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _drawtext(textfile: str, *, size: int, y: str, box: bool = False, enable: str = "") -> str:
    font = _font()
    if not font:
        return ""
    f = (f"drawtext=fontfile='{_q(font)}':textfile='{_q(textfile)}':fontcolor=white:fontsize={size}"
         f":line_spacing=10:x=(w-text_w)/2:y={y}")
    if box:
        f += ":box=1:boxcolor=black@0.55:boxborderw=14"
    if enable:
        f += f":enable='{enable}'"
    return f


def _scale() -> str:
    return (f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
            f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={FPS}")


def _card(workdir: str, name: str, lines: list[tuple[str, int, str]], seconds: float, out: str) -> None:
    """A black card with silent audio. `lines` = [(text, fontsize, y-expression)]."""
    vf = [f for i, (text, size, y) in enumerate(lines)
          if text.strip() and (f := _drawtext(_write_text(workdir, f"{name}_{i}.txt", text), size=size, y=y))]
    _run(["-f", "lavfi", "-i", f"color=c=0x101828:s={W}x{H}:r={FPS}:d={seconds:.2f}",
          "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{seconds:.2f}",
          *(["-vf", ",".join(vf)] if vf else []), *_ENCODE, out], "Rendering a title card")


def _segment(workdir: str, n: int, seg: ReelSegment, out: str) -> None:
    quote = _wrap(seg.quote, 44, 420)
    caption = _wrap(seg.caption, 70, 120)
    if seg.src and seg.kind == "video":
        info = probe(seg.src)
        dur = max(seg.end - seg.start, 0.1)
        lower = _drawtext(_write_text(workdir, f"cap{n}.txt", caption), size=28, y="h-text_h-48",
                          box=True, enable="lt(t,4)")
        vf = _scale() + ("," + lower if lower else "")
        args = ["-ss", f"{seg.start:.3f}", "-t", f"{dur:.3f}", "-i", seg.src]
        if info["has_audio"]:
            args += ["-map", "0:v:0", "-map", "0:a:0", "-vf", vf]
        else:
            args += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v:0", "-map", "1:a:0",
                     "-vf", vf, "-shortest"]
        _run([*args, "-t", f"{dur:.3f}", *_ENCODE, out], "Rendering a video clip")
    elif seg.src and seg.kind == "audio":
        dur = max(seg.end - seg.start, 0.1)
        vf = ",".join(f for f in (
            _drawtext(_write_text(workdir, f"q{n}.txt", quote), size=34, y="(h-text_h)/2-30"),
            _drawtext(_write_text(workdir, f"c{n}.txt", caption), size=26, y="h-120")) if f)
        _run(["-f", "lavfi", "-i", f"color=c=0x101828:s={W}x{H}:r={FPS}",
              "-ss", f"{seg.start:.3f}", "-t", f"{dur:.3f}", "-i", seg.src, "-map", "0:v:0", "-map", "1:a:0",
              *(["-vf", vf] if vf else []), "-shortest", "-t", f"{dur:.3f}", *_ENCODE, out],
             "Rendering an audio clip")
    else:  # text-only quote clip: reading time ~ 3 words/second
        seconds = quote_seconds(seg.quote)
        _card(workdir, f"qc{n}", [(quote, 34, "(h-text_h)/2-30"), (caption, 26, "h-120")], seconds, out)


def render_reel(segments: list[ReelSegment], title: str, out: str, workdir: str) -> float:
    """Render title card + every segment into one MP4. Returns the total duration (seconds)."""
    if not segments:
        raise MediaError("The reel has no clips")
    parts = []
    intro = os.path.join(workdir, "part_intro.mp4")
    _card(workdir, "intro", [(_wrap(title, 36, 120), 48, "(h-text_h)/2")], 2.5, intro)
    parts.append(intro)
    for n, seg in enumerate(segments):
        part = os.path.join(workdir, f"part_{n:03d}.mp4")
        _segment(workdir, n, seg, part)
        parts.append(part)
    listing = _write_text(workdir, "concat.txt", "".join(f"file '{p}'\n" for p in parts))
    _run(["-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", "-movflags", "+faststart", out],
         "Joining the clips")
    if not os.path.exists(out) or os.path.getsize(out) == 0:
        raise MediaError("Rendering produced no output")
    return probe(out)["duration"] or 0.0


def quote_seconds(text: str) -> float:
    """How long a text-only quote clip stays on screen: ~3 words per second, 3-15 s."""
    return min(max(3.0, len((text or "").split()) / 3.0), 15.0)
