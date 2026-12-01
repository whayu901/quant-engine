"""Transcript translation, Bahasa Indonesia <-> English (engine + background job body).

`translate_segments` is pure given an LLM (`.complete(system, messages, schema)`): it sends the
turns in batches, keeps every turn's `idx`, checks that each idx came back, retries a failed batch
once and then fails with a sentence a researcher can act on. `run_translation` is the job body the
Celery task calls: it loads the row, (optionally) masks PII first, translates, stores the result.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

from ...config import settings
from ...core.llm_providers import LLMError, SystemBlock, friendly_llm_error, llm_for  # noqa: F401 (llm_for patched in tests)

LANGUAGES = {"en": "English", "id": "Bahasa Indonesia"}
NEEDS_PROVIDER = "Translation needs an AI provider: set LLM_PROVIDER and its key (GEMINI_API_KEY or ANTHROPIC_API_KEY)."

MAX_BATCH_CHARS = 5000
MAX_BATCH_ITEMS = 40

SCHEMA = {
    "type": "object",
    "properties": {
        "segments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"idx": {"type": "integer"}, "text": {"type": "string"}},
                "required": ["idx", "text"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["segments"],
    "additionalProperties": False,
}


class TranslationError(RuntimeError):
    """The model did not return a usable translation."""


def system_prompt(target: str) -> str:
    lang = LANGUAGES[target]
    return (
        f"You translate market-research interview transcripts into {lang}.\n"
        "The user message is JSON: {\"segments\": [{\"idx\": int, \"text\": str}]}. Each segment is one "
        "speaker turn. Return JSON {\"segments\": [{\"idx\": int, \"text\": str}]} with EXACTLY the same idx "
        "values, one output per input, same order, translating only `text`.\n"
        "Rules:\n"
        f"- Translate into natural, spoken {lang}. Keep the register (casual stays casual, hesitations and "
        "fillers like 'hmm', 'eh', 'nah' may be kept or rendered naturally). Never summarise, shorten, "
        "explain or add anything.\n"
        "- Speech is often code-mixed Indonesian-English; keep established English loanwords, brand and product "
        f"names, and any text already in {lang}, as they are.\n"
        "- Keep placeholders such as [NAMA_1], [TELEPON], [EMAIL], [ALAMAT], [NIK] exactly as written, in "
        "square brackets. Do not translate or guess what is behind them.\n"
        "- Do not translate person names. Keep numbers, prices (Rp 15.000) and units.\n"
        "- If a segment is only a name, a number or a sound, return it unchanged."
    )


def make_batches(items: list[dict], max_chars: int = MAX_BATCH_CHARS,
                 max_items: int = MAX_BATCH_ITEMS) -> list[list[dict]]:
    batches: list[list[dict]] = []
    cur: list[dict] = []
    size = 0
    for it in items:
        n = len(it["text"])
        if cur and (size + n > max_chars or len(cur) >= max_items):
            batches.append(cur)
            cur, size = [], 0
        cur.append(it)
        size += n
    if cur:
        batches.append(cur)
    return batches


def _check(batch: list[dict], data: dict) -> dict[int, str]:
    rows = data.get("segments") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise TranslationError("missing segments")
    got: dict[int, str] = {}
    for r in rows:
        if isinstance(r, dict) and isinstance(r.get("idx"), int) and isinstance(r.get("text"), str):
            got[r["idx"]] = r["text"]
    missing = [it["idx"] for it in batch if it["idx"] not in got or not got[it["idx"]].strip()]
    if missing:
        raise TranslationError(f"missing or empty turns {missing[:5]}")
    return {it["idx"]: got[it["idx"]].strip() for it in batch}


def _translate_batch(llm, batch: list[dict], target: str) -> tuple[dict[int, str], int]:
    """One batch; a bad answer (not JSON, idx missing) is retried once."""
    system = [SystemBlock(system_prompt(target), cache=True)]
    messages = [{"role": "user", "content": json.dumps({"segments": batch}, ensure_ascii=False)}]
    tokens, last = 0, ""
    for _attempt in range(2):
        try:
            reply = llm.complete(system, messages, SCHEMA)
            tokens += reply.tokens
            return _check(batch, reply.data), tokens
        except (LLMError, TranslationError) as e:
            last = str(e)
    first, final = batch[0]["idx"], batch[-1]["idx"]
    raise TranslationError(
        f"The AI did not return a complete translation for turns {first}-{final} ({last}). Try again.")


@dataclass
class TranslationOutcome:
    segments: list[dict]       # [{"idx", "text"}] for every input item, input order
    tokens: int = 0


def translate_segments(llm, items: list[dict], target: str,
                       on_batch: Optional[Callable[[int, int], None]] = None) -> TranslationOutcome:
    """items: [{"idx": int, "text": str}]. Empty texts are passed through, never sent."""
    if target not in LANGUAGES:
        raise ValueError(f"Unsupported target language: {target}")
    to_send = [{"idx": i["idx"], "text": i["text"]} for i in items if (i.get("text") or "").strip()]
    done: dict[int, str] = {}
    tokens = 0
    for batch in make_batches(to_send):
        out, used = _translate_batch(llm, batch, target)
        done.update(out)
        tokens += used
        if on_batch:
            on_batch(len(done), len(to_send))
    return TranslationOutcome([{"idx": i["idx"], "text": done.get(i["idx"], "")} for i in items], tokens)


# --- job body ---------------------------------------------------------------------------

def run_translation(db, translation_id: str) -> None:
    """Translate one `TranscriptTranslation` row. Never raises: failures land on the row."""
    from ... import models
    from .models import TranscriptTranslation
    from .pii import PiiContext, mask_turns, project_terms_for

    row = db.get(TranscriptTranslation, translation_id)
    if row is None:
        return
    try:
        transcript = db.get(models.Transcript, row.transcript_id)
        if transcript is None:
            raise TranslationError("The transcript no longer exists.")
        llm = llm_for(settings, "analysis")
        if llm is None:
            raise TranslationError(NEEDS_PROVIDER)

        items = [{"idx": s.idx, "text": (s.text or "").strip()} for s in transcript.segments]
        masked = bool(settings.mask_pii_for_ai)
        if masked:
            ctx = PiiContext.from_transcript(transcript, project_terms_for(transcript))
            items = mask_turns(items, ctx)

        row.status, row.error, row.segments = "running", "", []
        row.mode, row.model, row.masked = llm.mode, getattr(llm, "model", None), masked
        row.progress_done, row.progress_total = 0, sum(1 for i in items if i["text"])
        db.commit()

        def progress(done: int, total: int) -> None:
            row.progress_done, row.progress_total = done, total
            db.commit()

        outcome = translate_segments(llm, items, row.language, on_batch=progress)
        row.segments, row.tokens, row.status = outcome.segments, outcome.tokens, "done"
        row.progress_done = row.progress_total
    except Exception as e:  # noqa: BLE001 — surfaced to the researcher on the row
        db.rollback()
        row = db.get(TranscriptTranslation, translation_id)
        if row is None:
            return
        row.status = "error"
        row.error = (str(e) if isinstance(e, TranslationError) else friendly_llm_error(e))[:1000]
    row.updated_at = datetime.utcnow()
    db.commit()
