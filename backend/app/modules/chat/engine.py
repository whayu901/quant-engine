"""Chat engine — Model layer (no DB, no HTTP).

A "thought partner" over one project's interviews. No embeddings: interview projects
are small enough to give Claude the whole corpus (every turn, with its id), placed in a
cached system block so follow-up questions reuse it. Answers mark claims with [1], [2]…
that point at turn ids; ids are validated and quotes are read back from the transcript.

Without an API key (or credits) `ExtractiveChat` answers with the most relevant turns.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional, Protocol

from ..analysis.engine import AnalystError, Turn, keyword_tokens

# ~4 chars per token: keep the corpus well inside the context window.
MAX_CORPUS_CHARS = 1_600_000
HISTORY_MESSAGES = 10


@dataclass
class ChatTurn:
    role: str            # user | assistant
    content: str


@dataclass
class ChatAnswer:
    text: str
    citations: list[str] = field(default_factory=list)   # Turn.key; marker [n] = citations[n-1]
    mode: str = "extractive"
    tokens: int = 0


class ChatBot(Protocol):
    mode: str
    model: Optional[str]

    def answer(self, question: str, history: list[ChatTurn], turns: list[Turn],
               titles: dict[str, str]) -> ChatAnswer: ...


def relevant_turns(question: str, turns: list[Turn], limit: int) -> list[Turn]:
    """Keyword-overlap ranking (participants first on ties), best first."""
    q = keyword_tokens(question)
    scored = []
    for t in turns:
        s = len(q & keyword_tokens(t.text))
        if s:
            scored.append((s + (0.25 if t.role == "participant" else 0), t))
    scored.sort(key=lambda x: (-x[0], x[1].transcript_id, x[1].idx))
    return [t for _, t in scored[:limit]]


def renumber(text: str, cited: list[str], allowed: set[str]) -> tuple[str, list[str]]:
    """Keep only markers that point at real turns and renumber them 1..n in order of use."""
    new_ids: list[str] = []
    index: dict[str, int] = {}

    def repl(m: re.Match) -> str:
        n = int(m.group(1))
        if not 1 <= n <= len(cited) or cited[n - 1] not in allowed:
            return ""
        key = cited[n - 1]
        if key not in index:
            new_ids.append(key)
            index[key] = len(new_ids)
        return f"[{index[key]}]"

    out = re.sub(r"\[(\d{1,3})\]", repl, text)
    return re.sub(r"[ \t]+([.,;:])", r"\1", out).strip(), new_ids


class ExtractiveChat:
    mode = "extractive"
    model: Optional[str] = None

    def answer(self, question, history, turns, titles) -> ChatAnswer:
        # Answers come from participants; the moderator's question often repeats the user's
        # words, so moderator turns are only used when no participant turn matches.
        top = (relevant_turns(question, [t for t in turns if t.role == "participant"], limit=5)
               or relevant_turns(question, turns, limit=5))
        if not top:
            return ChatAnswer("No passage in this project's interviews matches your question. "
                              "Try other keywords (extractive mode — no AI).")
        lines = [f"[{i}] {t.speaker} ({titles.get(t.transcript_id, 'interview')})" for i, t in enumerate(top, 1)]
        text = ("These are the passages that best match your question (extractive mode — add "
                "Anthropic credits / an API key for an AI answer):\n" + "\n".join(lines))
        return ChatAnswer(text, [t.key for t in top])


_SYSTEM = (
    "You are a thought partner for a qualitative market researcher in Indonesia. You answer "
    "questions about the interview and focus-group transcripts below — only from them, never "
    "from general knowledge. Answer in the language of the question. Be concise and specific: "
    "say how many / which participants hold a view and note disagreements. Back every factual "
    "claim with markers [1], [2]… placed right after it; the n-th marker refers to the n-th id "
    "in your turn_ids list. Cite participants' turns, not the moderator's, unless the question "
    "is about what was asked. If the transcripts don't answer the question, say so plainly."
)

_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "turn_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "turn_ids"],
    "additionalProperties": False,
}


class ClaudeChat:
    mode = "claude"

    def __init__(self, api_key: str, model: str, effort: str = "medium", client=None):
        import anthropic
        self.model = model
        self.effort = effort
        self._client = client or anthropic.Anthropic(api_key=api_key)

    @staticmethod
    def corpus(turns: list[Turn], titles: dict[str, str], question: str) -> str:
        chosen = turns
        if sum(len(t.text) for t in turns) > MAX_CORPUS_CHARS:
            chosen = sorted(relevant_turns(question, turns, limit=1500),
                            key=lambda t: (t.transcript_id, t.idx))
        blocks, current = [], None
        for t in chosen:
            if t.transcript_id != current:
                current = t.transcript_id
                blocks.append(f"\n## Interview: {titles.get(current, current)}")
            blocks.append(f"[{t.key}] {t.speaker} ({t.role}): {t.text}")
        return "TRANSCRIPTS" + "\n".join(blocks)

    def answer(self, question, history, turns, titles) -> ChatAnswer:
        if not turns:
            return ChatAnswer("This project has no ready interviews yet.", mode=self.mode)
        messages = [{"role": h.role, "content": h.content} for h in history[-HISTORY_MESSAGES:]]
        messages.append({"role": "user", "content": question})
        resp = self._client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            # Stable prefix (instructions + corpus) is cached; the conversation follows it.
            system=[{"type": "text", "text": _SYSTEM},
                    {"type": "text", "text": self.corpus(turns, titles, question),
                     "cache_control": {"type": "ephemeral"}}],
            output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": _SCHEMA}},
            messages=messages,
        )
        if resp.stop_reason == "refusal":
            raise AnalystError("The model declined to answer this question.")
        if resp.stop_reason == "max_tokens":
            raise AnalystError("The answer was cut off; try a narrower question.")
        raw = next((b.text for b in resp.content if b.type == "text"), "")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise AnalystError(f"Unreadable model output: {e}") from e
        text, cites = renumber(data.get("answer", ""), data.get("turn_ids", []), {t.key for t in turns})
        usage = getattr(resp, "usage", None)
        tokens = (getattr(usage, "input_tokens", 0) or 0) + (getattr(usage, "output_tokens", 0) or 0)
        return ChatAnswer(text, cites, self.mode, tokens)


def chatbot_for(api_key: str, model: str, effort: str) -> ChatBot:
    return ClaudeChat(api_key, model, effort) if api_key else ExtractiveChat()
