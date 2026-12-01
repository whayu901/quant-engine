"""Analysis engine — Model layer (no DB, no HTTP).

Turns transcripts into an analysis grid (participants x research questions) and a
question-by-question synthesis (content analysis), the way CoLoop does it:

* Every claim cites **turns**, never free text. The analyst returns turn ids; the quote
  shown to the user is always read back from the transcript, so it is verbatim by
  construction and can't be invented.
* Researcher turns are context only. Answers are attributed to participants.

Two analysts implement the same interface:
* `ClaudeAnalyst`  — Anthropic API, structured JSON output (used when ANTHROPIC_API_KEY is set).
* `ExtractiveAnalyst` — offline fallback: picks the participant turns most relevant to each
  question by keyword overlap. Honest, deterministic, clearly labelled "no AI".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional, Protocol

ANSWERED = "answered"
NOT_DISCUSSED = "not_discussed"


# --- inputs -------------------------------------------------------------------

@dataclass(frozen=True)
class Turn:
    transcript_id: str
    idx: int
    speaker: str
    role: str                # researcher | participant
    text: str
    start_sec: Optional[float] = None

    @property
    def key(self) -> str:
        return f"{self.transcript_id}:{self.idx}"


@dataclass(frozen=True)
class Question:
    id: str
    text: str


@dataclass(frozen=True)
class Participant:
    id: str                  # "<transcript_id>::<speaker>"
    transcript_id: str
    speaker: str
    label: str               # display name (speaker label or raw name)


@dataclass
class InterviewDoc:
    transcript_id: str
    title: str
    turns: list[Turn]
    participants: list[Participant]


# --- outputs ------------------------------------------------------------------

@dataclass
class CellResult:
    participant_id: str
    question_id: str
    status: str                       # answered | not_discussed
    summary: str = ""
    citations: list[str] = field(default_factory=list)   # Turn.key values


@dataclass
class KeyPoint:
    text: str
    citations: list[str] = field(default_factory=list)


@dataclass
class QuestionSynthesis:
    question_id: str
    summary: str
    points: list[KeyPoint] = field(default_factory=list)


class Analyst(Protocol):
    mode: str
    model: Optional[str]

    def analyze_interview(self, doc: InterviewDoc, questions: list[Question]) -> list[CellResult]: ...

    def synthesize(self, questions: list[Question], cells: list[CellResult],
                   turns: dict[str, Turn], participants: dict[str, Participant]) -> list[QuestionSynthesis]: ...


def participants_of(transcript_id: str, turns: list[Turn], labels: dict[str, Optional[str]]) -> list[Participant]:
    """Participant speakers in order of first appearance."""
    seen: dict[str, Participant] = {}
    for t in turns:
        if t.role == "participant" and t.speaker not in seen:
            seen[t.speaker] = Participant(id=f"{transcript_id}::{t.speaker}", transcript_id=transcript_id,
                                          speaker=t.speaker, label=labels.get(t.speaker) or t.speaker)
    return list(seen.values())


def clean_citations(keys: list[str], allowed: set[str], limit: int = 4) -> list[str]:
    """Keep only citations that point at allowed turns (dedupe, keep order)."""
    out: list[str] = []
    for k in keys:
        if k in allowed and k not in out:
            out.append(k)
        if len(out) >= limit:
            break
    return out


# --- extractive (offline) analyst ------------------------------------------------

_STOP = set("""
yang dan di ke dari ini itu untuk dengan pada adalah atau juga saja sudah akan bisa ada tidak
apa bagaimana kenapa mengapa siapa kapan mana kalau jika kita kami saya anda kamu mereka dia
nya lah kah pun para oleh dalam karena seperti lebih sangat agar supaya biasanya menurut soal
the and for with that this what how why who when which are was were you your they them our
about from into have has had does did do any some more most very just also than then there
""".split())


# Longest prefix first; the stem must keep >= 4 letters so short words survive.
_PREFIXES = ("meng", "meny", "peng", "mem", "men", "pem", "pen", "ber", "ter", "per", "me", "pe", "di", "ke")


def _strip(w: str, suffixes: tuple[str, ...]) -> str:
    for suf in suffixes:
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def _stem(w: str) -> str:
    """Very light Indonesian stemming: "membeli" -> "beli", "kemasannya"/"kemasan" -> "kemas",
    "perhatikan" -> "hati". Good enough for keyword matching; not a linguistic stemmer."""
    w = _strip(_strip(w, ("nya", "lah")), ("kan", "an"))
    for pre in _PREFIXES:
        if w.startswith(pre) and len(w) - len(pre) >= 4:
            return w[len(pre):]
    return w


def _tokens(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-zA-ZÀ-ÿ]+", (text or "").lower())
            if len(w) >= 3 and w not in _STOP}


# Public name for other modules (chat retrieval).
keyword_tokens = _tokens


class ExtractiveAnalyst:
    """Keyword-overlap retrieval. No summarising: cells show the participant's own words."""

    mode = "extractive"
    model: Optional[str] = None

    def __init__(self, per_cell: int = 2, excerpt_chars: int = 220, min_score: float = 1.0):
        self.per_cell = per_cell
        self.excerpt_chars = excerpt_chars
        self.min_score = min_score

    def _excerpt(self, text: str) -> str:
        text = " ".join(text.split())
        return text if len(text) <= self.excerpt_chars else text[: self.excerpt_chars].rsplit(" ", 1)[0] + "…"

    def analyze_interview(self, doc: InterviewDoc, questions: list[Question]) -> list[CellResult]:
        # A participant turn also "inherits" the words of the researcher turn right before it,
        # so "Yes, the cheaper one" still matches a question about price.
        # The first reply after a prompt answers it most directly, so it gets full context
        # credit; later replies in the same exchange get half.
        prompt_for: dict[str, tuple[str, float]] = {}
        last_researcher, replies = "", 0
        for t in doc.turns:
            if t.role == "researcher":
                last_researcher, replies = t.text, 0
            else:
                prompt_for[t.key] = (last_researcher, 1.0 if replies == 0 else 0.5)
                replies += 1

        # A word shared by several questions ("kemasan" in Q1 and Q3) tells them apart less,
        # so it counts 1/df.
        q_tokens_by_id = {q.id: _tokens(q.text) for q in questions}
        df: dict[str, int] = {}
        for toks in q_tokens_by_id.values():
            for w in toks:
                df[w] = df.get(w, 0) + 1

        def overlap(q_tokens: set[str], text: str) -> float:
            return sum(1.0 / df[w] for w in q_tokens & _tokens(text))

        cells: list[CellResult] = []
        for q in questions:
            q_tokens = q_tokens_by_id[q.id]
            for p in doc.participants:
                scored = []
                for t in doc.turns:
                    if t.speaker != p.speaker or t.role != "participant":
                        continue
                    prompt, weight = prompt_for.get(t.key, ("", 0.0))
                    score = overlap(q_tokens, t.text) + weight * overlap(q_tokens, prompt)
                    # A later reply that only shares one word with the prompt is noise.
                    if score >= self.min_score:
                        scored.append((score, t))
                scored.sort(key=lambda s: (-s[0], s[1].idx))
                top = [t for _, t in scored[: self.per_cell]]
                if top:
                    cells.append(CellResult(p.id, q.id, ANSWERED, self._excerpt(top[0].text),
                                            [t.key for t in top]))
                else:
                    cells.append(CellResult(p.id, q.id, NOT_DISCUSSED))
        return cells

    def synthesize(self, questions, cells, turns, participants) -> list[QuestionSynthesis]:
        out = []
        for q in questions:
            answered = [c for c in cells if c.question_id == q.id and c.status == ANSWERED]
            total = len({c.participant_id for c in cells if c.question_id == q.id})
            points = [KeyPoint(f"{participants[c.participant_id].label}: {c.summary}", c.citations[:1])
                      for c in answered[:3] if c.participant_id in participants]
            summary = ("Participants' most relevant turns, in their own words (extractive mode — "
                       "add an Anthropic API key for an AI synthesis)."
                       if answered else "No participant discussed this question.")
            out.append(QuestionSynthesis(q.id, summary, points))
        return out


# --- Claude analyst ----------------------------------------------------------------

_CELL_SCHEMA = {
    "type": "object",
    "properties": {
        "answers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "participant": {"type": "string"},
                    "question_id": {"type": "string"},
                    "status": {"type": "string", "enum": [ANSWERED, NOT_DISCUSSED]},
                    "summary": {"type": "string"},
                    "turn_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["participant", "question_id", "status", "summary", "turn_ids"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["answers"],
    "additionalProperties": False,
}

_SYNTH_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question_id": {"type": "string"},
                    "summary": {"type": "string"},
                    "points": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "text": {"type": "string"},
                                "turn_ids": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["text", "turn_ids"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["question_id", "summary", "points"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["questions"],
    "additionalProperties": False,
}

_SYSTEM = (
    "You are a senior qualitative market researcher at an agency in Indonesia. You analyse "
    "interview and focus-group transcripts (often Bahasa Indonesia mixed with English). "
    "Rules: attribute statements only to participants, never to the researcher/moderator; "
    "support every answer with the ids of the participant turns that say it; if a participant "
    "did not address a question, mark it not_discussed instead of guessing. Write summaries in "
    "the same language as the research questions, concise and neutral."
)


class AnalystError(RuntimeError):
    """The model could not produce a usable answer (refusal, truncation, bad JSON)."""


class ClaudeAnalyst:
    mode = "claude"

    def __init__(self, api_key: str, model: str, effort: str = "high", client=None):
        import anthropic
        self.model = model
        self.effort = effort
        self._client = client or anthropic.Anthropic(api_key=api_key)

    def _ask(self, prompt: str, schema: dict) -> dict:
        # Beta endpoint for server-side refusal fallbacks; thinking is always on for this
        # model family (omit `thinking`), depth is set with effort.
        resp = self._client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=_SYSTEM,
            output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": prompt}],
        )
        if resp.stop_reason == "refusal":
            raise AnalystError("The model declined to analyse this content.")
        if resp.stop_reason == "max_tokens":
            raise AnalystError("The analysis was cut off (too much output); try fewer questions.")
        text = next((b.text for b in resp.content if b.type == "text"), "")
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise AnalystError(f"Unreadable model output: {e}") from e

    @staticmethod
    def _questions_block(questions: list[Question]) -> str:
        return "\n".join(f"- {q.id}: {q.text}" for q in questions)

    def analyze_interview(self, doc: InterviewDoc, questions: list[Question]) -> list[CellResult]:
        if not doc.participants:
            return []
        lines = [f"[{t.key}] {t.speaker} ({t.role}): {t.text}" for t in doc.turns]
        prompt = (
            f"Interview: {doc.title}\n"
            f"Participants (answer for each of them): {', '.join(p.speaker for p in doc.participants)}\n\n"
            f"Research questions:\n{self._questions_block(questions)}\n\n"
            "For EVERY participant x question pair return one answer: a 1-2 sentence summary of "
            "what that participant said, and the turn_ids (the bracketed ids, max 3) of their own "
            "turns that support it. Use status not_discussed with an empty summary and no turn_ids "
            "when they did not address it.\n\nTranscript:\n" + "\n".join(lines)
        )
        data = self._ask(prompt, _CELL_SCHEMA)
        by_speaker = {p.speaker: p for p in doc.participants}
        own_turns = {p.speaker: {t.key for t in doc.turns if t.speaker == p.speaker} for p in doc.participants}
        qids = {q.id for q in questions}

        results: dict[tuple[str, str], CellResult] = {}
        for a in data.get("answers", []):
            p = by_speaker.get(a.get("participant", ""))
            if not p or a.get("question_id") not in qids:
                continue
            cites = clean_citations(a.get("turn_ids", []), own_turns[p.speaker], limit=3)
            status = a.get("status") if cites else NOT_DISCUSSED   # no evidence -> not counted
            results[(p.id, a["question_id"])] = CellResult(
                p.id, a["question_id"], status,
                (a.get("summary") or "").strip() if status == ANSWERED else "", cites if status == ANSWERED else [])
        # Fill any pair the model skipped.
        for q in questions:
            for p in doc.participants:
                results.setdefault((p.id, q.id), CellResult(p.id, q.id, NOT_DISCUSSED))
        return list(results.values())

    def synthesize(self, questions, cells, turns, participants) -> list[QuestionSynthesis]:
        blocks = []
        for q in questions:
            rows = []
            for c in cells:
                if c.question_id != q.id or c.status != ANSWERED or c.participant_id not in participants:
                    continue
                quotes = " | ".join(f"[{k}] {turns[k].text}" for k in c.citations if k in turns)
                rows.append(f"  * {participants[c.participant_id].label}: {c.summary} — {quotes}")
            blocks.append(f"{q.id}: {q.text}\n" + ("\n".join(rows) if rows else "  (no participant discussed this)"))
        prompt = (
            "Write a content analysis across all participants, question by question. For each "
            "question: a 2-3 sentence summary of the overall pattern (say how widespread a view "
            "is, note disagreements), then 2-4 key points, each citing the turn ids (the "
            "bracketed ids given below, max 3 per point) that best evidence it. Only cite ids "
            "that appear below.\n\n" + "\n\n".join(blocks)
        )
        data = self._ask(prompt, _SYNTH_SCHEMA)
        allowed = set(turns)
        by_q = {s.get("question_id"): s for s in data.get("questions", [])}
        out = []
        for q in questions:
            s = by_q.get(q.id) or {}
            points = [KeyPoint(p.get("text", "").strip(), clean_citations(p.get("turn_ids", []), allowed, 3))
                      for p in s.get("points", []) if p.get("text")]
            out.append(QuestionSynthesis(q.id, (s.get("summary") or "").strip(), points))
        return out


def analyst_for(api_key: str, model: str, effort: str) -> Analyst:
    """Claude when a key is configured, otherwise the offline extractive analyst."""
    return ClaudeAnalyst(api_key, model, effort) if api_key else ExtractiveAnalyst()
