"""Concept testing engine — Model layer (no DB, no HTTP).

Per interview: for every participant x concept, did they react to it, how (summary, sentiment,
likes, dislikes, inferred 1-5 ratings per dimension), and which of *their own* turns say so.
Across interviews: a synthesis per concept plus an overall preferred concept.

As in the analysis grid, models only return turn ids ("<transcript_id>:<idx>"); quotes are read
back verbatim from the transcript. Percentages and rating averages are computed here, in code,
never by the model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional, Protocol

from ...core.llm_providers import JsonLLM, SystemBlock, llm_for
from ..analysis.engine import InterviewDoc, Participant, Turn, clean_citations

SENTIMENTS = ("positive", "mixed", "negative", "neutral")

DEFAULT_DIMENSIONS = [
    {"id": "appeal", "label": "Appeal"},
    {"id": "clarity", "label": "Clarity"},
    {"id": "believability", "label": "Believability"},
    {"id": "uniqueness", "label": "Uniqueness"},
    {"id": "purchase_intent", "label": "Purchase intent"},
]


# --- inputs / outputs -------------------------------------------------------------

@dataclass(frozen=True)
class Concept:
    id: str
    label: str
    description: str = ""
    aliases: tuple[str, ...] = ()


@dataclass
class Claim:
    text: str
    citations: list[str] = field(default_factory=list)


@dataclass
class ConceptCell:
    participant_id: str
    concept_id: str
    discussed: bool = False
    summary: str = ""
    sentiment: Optional[str] = None            # None in extractive mode / not discussed
    citations: list[str] = field(default_factory=list)   # evidence for the summary
    likes: list[Claim] = field(default_factory=list)
    dislikes: list[Claim] = field(default_factory=list)
    ratings: dict[str, int] = field(default_factory=dict)  # dimension id -> 1..5 (absent = not evidenced)

    def all_citations(self) -> list[str]:
        out: list[str] = []
        for k in [*self.citations, *(c for cl in (*self.likes, *self.dislikes) for c in cl.citations)]:
            if k not in out:
                out.append(k)
        return out


@dataclass
class Preference:
    participant_id: str
    concept_id: str
    reason: str
    citations: list[str] = field(default_factory=list)


@dataclass
class InterviewResult:
    cells: list[ConceptCell] = field(default_factory=list)
    preferences: list[Preference] = field(default_factory=list)


@dataclass
class Theme:
    text: str
    count: int
    citations: list[str] = field(default_factory=list)


@dataclass
class ConceptSynthesis:
    concept_id: str
    summary: str = ""
    top_likes: list[Theme] = field(default_factory=list)
    top_dislikes: list[Theme] = field(default_factory=list)


@dataclass
class Overall:
    preferred_concept_id: Optional[str] = None
    summary: str = ""
    reasons: list[Claim] = field(default_factory=list)


@dataclass
class Synthesis:
    concepts: list[ConceptSynthesis]
    overall: Overall


class ConceptAnalyst(Protocol):
    mode: str
    model: Optional[str]

    def analyze_interview(self, doc: InterviewDoc, concepts: list[Concept],
                          dimensions: list[dict]) -> InterviewResult: ...

    def synthesize(self, concepts: list[Concept], dimensions: list[dict], cells: list[ConceptCell],
                   preferences: list[Preference], turns: dict[str, Turn],
                   participants: dict[str, Participant]) -> Synthesis: ...


# --- aggregates computed in code ------------------------------------------------------

def aggregate(concepts: list[Concept], dimensions: list[dict], cells: list[ConceptCell]) -> dict[str, dict]:
    """Per concept: who discussed it, sentiment split (among those with a sentiment) and mean
    inferred rating per dimension with n."""
    out: dict[str, dict] = {}
    for c in concepts:
        mine = [x for x in cells if x.concept_id == c.id]
        discussed = [x for x in mine if x.discussed]
        counts = {s: sum(x.sentiment == s for x in discussed) for s in SENTIMENTS}
        rated = sum(counts.values())
        pct = {s: (round(100.0 * n / rated, 1) if rated else None) for s, n in counts.items()}
        ratings = {}
        for d in dimensions:
            vals = [x.ratings[d["id"]] for x in discussed if d["id"] in x.ratings]
            ratings[d["id"]] = {"avg": round(sum(vals) / len(vals), 2) if vals else None, "n": len(vals)}
        out[c.id] = {"discussed": len(discussed), "total": len(mine), "sentiment_counts": counts,
                     "sentiment_n": rated, "sentiment_pct": pct, "ratings": ratings}
    return out


# --- extractive (offline) analyst -------------------------------------------------------

def _pattern(terms: list[str]) -> Optional[re.Pattern]:
    terms = [t.strip() for t in terms if t and t.strip()]
    if not terms:
        return None
    body = "|".join(re.escape(t) for t in sorted(set(terms), key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{body})(?!\w)", re.IGNORECASE)


class ExtractiveConceptAnalyst:
    """Finds participant turns that name a concept (label or alias), or that are the first reply
    to a moderator turn naming it. No sentiment, no summary: the participant's own words."""

    mode = "extractive"
    model: Optional[str] = None

    def __init__(self, per_cell: int = 3, excerpt_chars: int = 220):
        self.per_cell = per_cell
        self.excerpt_chars = excerpt_chars

    def _excerpt(self, text: str) -> str:
        text = " ".join(text.split())
        return text if len(text) <= self.excerpt_chars else text[: self.excerpt_chars].rsplit(" ", 1)[0] + "…"

    def analyze_interview(self, doc, concepts, dimensions) -> InterviewResult:
        cells: list[ConceptCell] = []
        for c in concepts:
            pat = _pattern([c.label, *c.aliases])
            hits: dict[str, list[Turn]] = {p.speaker: [] for p in doc.participants}
            replied: set[str] = set()
            prompted = False
            for t in doc.turns:
                if t.role == "researcher":
                    prompted = bool(pat and pat.search(t.text))
                    replied = set()
                    continue
                if t.speaker not in hits:
                    continue
                direct = bool(pat and pat.search(t.text))
                first_reply = prompted and t.speaker not in replied
                replied.add(t.speaker)
                if direct or first_reply:
                    hits[t.speaker].append(t)
            for p in doc.participants:
                ts = hits[p.speaker][: self.per_cell]
                if ts:
                    cells.append(ConceptCell(p.id, c.id, True, self._excerpt(ts[0].text), None,
                                             [t.key for t in ts]))
                else:
                    cells.append(ConceptCell(p.id, c.id, False))
        return InterviewResult(cells, [])

    def synthesize(self, concepts, dimensions, cells, preferences, turns, participants) -> Synthesis:
        out = []
        for c in concepts:
            n = sum(x.discussed for x in cells if x.concept_id == c.id)
            out.append(ConceptSynthesis(
                c.id, (f"{n} participant(s) reacted to or were asked about this concept. Their words are "
                       "shown as-is (extractive mode: no sentiment or summary without an AI key)."
                       if n else "No participant mentioned this concept.")))
        return Synthesis(out, Overall(None, "", []))


# --- LLM analyst ------------------------------------------------------------------------

_CLAIM = {
    "type": "object",
    "properties": {"text": {"type": "string"}, "turn_ids": {"type": "array", "items": {"type": "string"}}},
    "required": ["text", "turn_ids"],
    "additionalProperties": False,
}

_INTERVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "cells": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "participant": {"type": "string"},
                    "concept_id": {"type": "string"},
                    "discussed": {"type": "boolean"},
                    "summary": {"type": "string"},
                    "sentiment": {"type": "string", "enum": list(SENTIMENTS)},
                    "turn_ids": {"type": "array", "items": {"type": "string"}},
                    "likes": {"type": "array", "items": _CLAIM},
                    "dislikes": {"type": "array", "items": _CLAIM},
                    "ratings": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"dimension": {"type": "string"}, "score": {"type": "integer"}},
                            "required": ["dimension", "score"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["participant", "concept_id", "discussed", "summary", "sentiment",
                             "turn_ids", "likes", "dislikes", "ratings"],
                "additionalProperties": False,
            },
        },
        "preferences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "participant": {"type": "string"},
                    "concept_id": {"type": "string"},
                    "reason": {"type": "string"},
                    "turn_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["participant", "concept_id", "reason", "turn_ids"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["cells", "preferences"],
    "additionalProperties": False,
}

_THEME = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "participants": {"type": "array", "items": {"type": "string"}},
        "turn_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["text", "participants", "turn_ids"],
    "additionalProperties": False,
}

_SYNTH_SCHEMA = {
    "type": "object",
    "properties": {
        "concepts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "concept_id": {"type": "string"},
                    "summary": {"type": "string"},
                    "top_likes": {"type": "array", "items": _THEME},
                    "top_dislikes": {"type": "array", "items": _THEME},
                },
                "required": ["concept_id", "summary", "top_likes", "top_dislikes"],
                "additionalProperties": False,
            },
        },
        "overall": {
            "type": "object",
            "properties": {
                "preferred_concept_id": {"type": "string"},
                "summary": {"type": "string"},
                "reasons": {"type": "array", "items": _CLAIM},
            },
            "required": ["preferred_concept_id", "summary", "reasons"],
            "additionalProperties": False,
        },
    },
    "required": ["concepts", "overall"],
    "additionalProperties": False,
}

_SYSTEM = (
    "You are a senior qualitative market researcher at an agency in Indonesia, analysing concept "
    "tests inside interview and focus-group transcripts (often Bahasa Indonesia mixed with English). "
    "The moderator showed several concepts; you report how each participant reacted to each one. "
    "Rules: attribute reactions only to participants, never to the moderator; support every claim with "
    "the ids of that participant's own turns; if a participant did not react to a concept, set "
    "discussed=false instead of guessing; never invent opinions. Write in the language of the transcript, "
    "concise and neutral."
)


class LLMConceptAnalyst:
    def __init__(self, llm: JsonLLM):
        self.llm = llm
        self.mode = llm.mode
        self.model = llm.model

    def _ask(self, prompt: str, schema: dict) -> dict:
        return self.llm.complete([SystemBlock(_SYSTEM)], [{"role": "user", "content": prompt}], schema).data

    @staticmethod
    def _concepts_block(concepts: list[Concept]) -> str:
        lines = []
        for c in concepts:
            extra = f" (people may also say: {', '.join(c.aliases)})" if c.aliases else ""
            lines.append(f"- {c.id}: {c.label}" + (f" — {c.description}" if c.description else "") + extra)
        return "\n".join(lines)

    def analyze_interview(self, doc, concepts, dimensions) -> InterviewResult:
        if not doc.participants:
            return InterviewResult()
        lines = [f"[{t.key}] {t.speaker} ({t.role}): {t.text}" for t in doc.turns]
        dims = "\n".join(f"- {d['id']}: {d['label']}" for d in dimensions) or "(none: return an empty ratings list)"
        prompt = (
            f"Interview: {doc.title}\n"
            f"Participants: {', '.join(p.speaker for p in doc.participants)}\n\n"
            f"Concepts shown:\n{self._concepts_block(concepts)}\n\n"
            f"Evaluation dimensions:\n{dims}\n\n"
            "For EVERY participant x concept pair return one cell: discussed (did this participant react "
            "to the concept?), a 1-2 sentence summary of their reaction, sentiment (positive / mixed / "
            "negative / neutral), likes and dislikes (short phrases, each with turn_ids), the turn_ids "
            "(bracketed ids, max 3) of their own turns supporting the summary, and for each dimension a "
            "score 1-5 inferred ONLY from what they said (0 when not evidenced). If not discussed: "
            "empty summary, no turn_ids, no likes/dislikes, sentiment neutral, no ratings.\n"
            "Also return, in `preferences`, one entry per participant who explicitly said which concept "
            "they prefer (concept_id, reason, turn_ids); omit participants who did not choose.\n\n"
            "Transcript:\n" + "\n".join(lines)
        )
        data = self._ask(prompt, _INTERVIEW_SCHEMA)

        by_speaker = {p.speaker: p for p in doc.participants}
        own = {p.speaker: {t.key for t in doc.turns if t.speaker == p.speaker} for p in doc.participants}
        cids = {c.id for c in concepts}
        dim_ids = {d["id"] for d in dimensions}

        cells: dict[tuple[str, str], ConceptCell] = {}
        for a in data.get("cells", []):
            p = by_speaker.get(a.get("participant", ""))
            if not p or a.get("concept_id") not in cids:
                continue
            cites = clean_citations(a.get("turn_ids", []), own[p.speaker], limit=3)
            if not (a.get("discussed") and cites):        # no evidence -> not counted
                continue
            sent = a.get("sentiment")
            ratings = {}
            for r in a.get("ratings", []):
                s = r.get("score")
                if r.get("dimension") in dim_ids and isinstance(s, int) and 1 <= s <= 5:
                    ratings[r["dimension"]] = s
            cells[(p.id, a["concept_id"])] = ConceptCell(
                p.id, a["concept_id"], True, (a.get("summary") or "").strip(),
                sent if sent in SENTIMENTS else None, cites,
                self._claims(a.get("likes"), own[p.speaker]), self._claims(a.get("dislikes"), own[p.speaker]),
                ratings)
        for c in concepts:
            for p in doc.participants:
                cells.setdefault((p.id, c.id), ConceptCell(p.id, c.id, False))

        prefs, seen = [], set()
        for a in data.get("preferences", []):
            p = by_speaker.get(a.get("participant", ""))
            cites = clean_citations(a.get("turn_ids", []), own[p.speaker], 3) if p else []
            if p and a.get("concept_id") in cids and cites and p.id not in seen:
                seen.add(p.id)
                prefs.append(Preference(p.id, a["concept_id"], (a.get("reason") or "").strip(), cites))
        return InterviewResult(list(cells.values()), prefs)

    @staticmethod
    def _claims(raw, allowed: set[str]) -> list[Claim]:
        out = []
        for x in raw or []:
            cites = clean_citations(x.get("turn_ids", []), allowed, 2)
            if (x.get("text") or "").strip() and cites:
                out.append(Claim(x["text"].strip(), cites))
        return out[:5]

    def synthesize(self, concepts, dimensions, cells, preferences, turns, participants) -> Synthesis:
        code = {pid: f"p{i}" for i, pid in enumerate(participants, start=1)}
        by_code = {v: k for k, v in code.items()}
        agg = aggregate(concepts, dimensions, cells)
        allowed: dict[str, set[str]] = {c.id: set() for c in concepts}
        blocks = []
        for c in concepts:
            rows = []
            for x in cells:
                if x.concept_id != c.id or not x.discussed or x.participant_id not in code:
                    continue
                allowed[c.id].update(x.all_citations())
                lk = "; ".join(f"{k.text} [{','.join(k.citations)}]" for k in x.likes) or "-"
                dk = "; ".join(f"{k.text} [{','.join(k.citations)}]" for k in x.dislikes) or "-"
                rows.append(f"  * {code[x.participant_id]} ({participants[x.participant_id].label}), "
                            f"{x.sentiment or 'n/a'}: {x.summary} | likes: {lk} | dislikes: {dk}")
            a = agg[c.id]
            blocks.append(f"{c.id}: {c.label} — {a['discussed']} of {a['total']} participants reacted\n"
                          + ("\n".join(rows) if rows else "  (nobody reacted)"))
        pref_lines = [f"  * {code[p.participant_id]} prefers {p.concept_id}: {p.reason} [{','.join(p.citations)}]"
                      for p in preferences if p.participant_id in code]
        prompt = (
            "Synthesise this concept test across all participants. For each concept: a 2-3 sentence "
            "summary of the overall reaction (say how widespread views are, note disagreements); then "
            "top_likes and top_dislikes (max 4 each): a theme `text`, the participant codes (p1, p2...) "
            "who raised it, and up to 3 turn_ids (only ids shown in brackets below) that best evidence "
            "it. Then `overall`: which concept was preferred (preferred_concept_id, or '' if no clear "
            "winner), a short summary comparing the concepts, and reasons with turn_ids. Base the "
            "winner on what participants said and chose, not on guesses. Participant codes (p1, p2...) "
            "go ONLY in the `participants` arrays: never write them in summary, theme or reason text — "
            "refer to people by their label or as e.g. 'two of three participants'.\n\n"
            "Concept results:\n" + "\n\n".join(blocks)
            + "\n\nExplicit preferences:\n" + ("\n".join(pref_lines) or "  (none)")
        )
        data = self._ask(prompt, _SYNTH_SCHEMA)
        labels = {cd: participants[pid].label for pid, cd in code.items()}

        def prose(text: str) -> str:
            # Safety net: models sometimes still cite "p1"/"(p1, p2)" in prose; show labels instead.
            return re.sub(r"\b[pP](\d+)\b", lambda m: labels.get(f"p{m.group(1)}", m.group(0)), text or "").strip()

        all_allowed = set().union(*allowed.values()) | {k for p in preferences for k in p.citations}
        by_c = {s.get("concept_id"): s for s in data.get("concepts", [])}

        def themes(raw, concept_id) -> list[Theme]:
            out = []
            for t in raw or []:
                cites = clean_citations(t.get("turn_ids", []), allowed[concept_id], 3)
                pids = {by_code[x] for x in t.get("participants", []) if x in by_code}
                if not pids:
                    pids = {f"{k.rsplit(':', 1)[0]}::{turns[k].speaker}" for k in cites if k in turns}
                if (t.get("text") or "").strip() and cites and pids:
                    out.append(Theme(prose(t["text"]), len(pids), cites))
            out.sort(key=lambda t: -t.count)
            return out[:4]

        syn = []
        for c in concepts:
            s = by_c.get(c.id) or {}
            syn.append(ConceptSynthesis(c.id, prose(s.get("summary") or ""),
                                        themes(s.get("top_likes"), c.id), themes(s.get("top_dislikes"), c.id)))
        o = data.get("overall") or {}
        pref = o.get("preferred_concept_id")
        reasons = [Claim(prose(r["text"]), clean_citations(r.get("turn_ids", []), all_allowed, 3))
                   for r in o.get("reasons", []) if (r.get("text") or "").strip()]
        overall = Overall(pref if pref in {c.id for c in concepts} else None,
                          prose(o.get("summary") or ""), reasons[:5])
        return Synthesis(syn, overall)


def analyst_for(settings) -> ConceptAnalyst:
    """The analyst for the configured LLM_PROVIDER, or the offline extractive one."""
    llm = llm_for(settings, "analysis")
    return LLMConceptAnalyst(llm) if llm else ExtractiveConceptAnalyst()
