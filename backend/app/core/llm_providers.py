"""LLM providers behind one small interface, switched with LLM_PROVIDER.

Every caller (analysis grid, content analysis, project chat) needs the same thing: send
system text + a conversation, get JSON back that matches a schema. Each provider implements
`complete(system, messages, schema) -> JsonReply`; nothing else in the app knows which one
is active.

    LLM_PROVIDER=gemini     -> GeminiJSON  (GEMINI_API_KEY, GEMINI_MODEL)
    LLM_PROVIDER=anthropic  -> ClaudeJSON  (ANTHROPIC_API_KEY, ANALYSIS_MODEL / CHAT_MODEL)

No key for the selected provider -> callers fall back to their extractive (no-AI) mode.
"""

from __future__ import annotations

import copy
import json
import time
from dataclasses import dataclass
from typing import Any, Optional, Protocol


class LLMError(RuntimeError):
    """The model could not produce a usable answer (refusal, truncation, bad JSON)."""


@dataclass
class SystemBlock:
    text: str
    cache: bool = False     # stable prefix worth caching (Claude prompt caching)


@dataclass
class JsonReply:
    data: dict
    tokens: int = 0


class JsonLLM(Protocol):
    mode: str               # "claude" | "gemini"
    model: str

    def complete(self, system: list[SystemBlock], messages: list[dict], schema: dict) -> JsonReply: ...


def _parse(text: str) -> dict:
    try:
        return json.loads(text or "")
    except json.JSONDecodeError as e:
        raise LLMError(f"Unreadable model output: {e}") from e


# --- Anthropic ------------------------------------------------------------------

# Models that accept server-side refusal fallbacks (beta server-side-fallback-2026-07-01).
_FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}


class ClaudeJSON:
    mode = "claude"

    def __init__(self, api_key: str, model: str, effort: str = "high", client=None):
        import anthropic
        self.model = model
        self.effort = effort
        self._client = client or anthropic.Anthropic(api_key=api_key)

    def complete(self, system, messages, schema) -> JsonReply:
        extra: dict[str, Any] = {}
        if self.model in _FALLBACK_MODELS:
            extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        resp = self._client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=[{"type": "text", "text": b.text, **({"cache_control": {"type": "ephemeral"}} if b.cache else {})}
                    for b in system],
            output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": schema}},
            messages=messages,
            **extra,
        )
        if resp.stop_reason == "refusal":
            raise LLMError("The model declined to analyse this content.")
        if resp.stop_reason == "max_tokens":
            raise LLMError("The answer was cut off (too much output); try a narrower request.")
        text = next((b.text for b in resp.content if b.type == "text"), "")
        usage = getattr(resp, "usage", None)
        tokens = (getattr(usage, "input_tokens", 0) or 0) + (getattr(usage, "output_tokens", 0) or 0)
        return JsonReply(_parse(text), tokens)


# --- Google Gemini --------------------------------------------------------------

_BLOCKED = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}


def _gemini_schema(schema: dict) -> dict:
    """Gemini's JSON-schema support is a subset; drop keywords it may reject.
    Our own code validates the result anyway."""
    s = copy.deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            node.pop("additionalProperties", None)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(s)
    return s


class GeminiJSON:
    mode = "gemini"

    def __init__(self, api_key: str, model: str, client=None, retries: int = 2, backoff_sec: float = 15.0):
        if client is None:
            from google import genai
            from google.genai import types
            # v1beta: system_instruction + response_json_schema are rejected on v1.
            client = genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))
        self.model = model
        self._client = client
        self.retries = retries
        self.backoff_sec = backoff_sec

    SERVER_RETRIES = 2
    server_backoff_sec = 3.0

    def _call(self, **kw):
        from google.genai import errors
        for attempt in range(max(self.retries, self.SERVER_RETRIES) + 1):
            try:
                return self._client.models.generate_content(**kw)
            except errors.ClientError as e:
                # Free tier: requests-per-minute limits are low; wait and retry a couple of times.
                if e.code == 429 and attempt < self.retries:
                    time.sleep(self.backoff_sec * (attempt + 1))
                    continue
                raise
            except errors.ServerError:
                # 500/503 "model overloaded" is common and short-lived: always allow quick retries.
                if attempt < max(self.retries, self.SERVER_RETRIES):
                    time.sleep(self.server_backoff_sec * (attempt + 1))
                    continue
                raise

    def complete(self, system, messages, schema) -> JsonReply:
        from google.genai import types
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                    for m in messages]
        resp = self._call(
            model=self.model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction="\n\n".join(b.text for b in system),
                response_mime_type="application/json",
                response_json_schema=_gemini_schema(schema),
                max_output_tokens=16000,
            ),
        )
        feedback = getattr(resp, "prompt_feedback", None)
        if feedback is not None and getattr(feedback, "block_reason", None):
            raise LLMError("The model declined to analyse this content.")
        cands = getattr(resp, "candidates", None) or []
        reason = str(getattr(cands[0], "finish_reason", "") or "") if cands else ""
        reason = reason.split(".")[-1]
        if reason in _BLOCKED:
            raise LLMError("The model declined to analyse this content.")
        if reason == "MAX_TOKENS":
            raise LLMError("The answer was cut off (too much output); try a narrower request.")
        usage = getattr(resp, "usage_metadata", None)
        tokens = (getattr(usage, "prompt_token_count", 0) or 0) + (getattr(usage, "candidates_token_count", 0) or 0)
        return JsonReply(_parse(getattr(resp, "text", "") or ""), tokens)


# --- selection + errors -------------------------------------------------------------

def llm_for(settings, purpose: str) -> Optional[JsonLLM]:
    """The configured provider for `purpose` ("analysis" | "chat"), or None (-> extractive)."""
    provider = (settings.llm_provider or "").strip().lower()
    if provider == "gemini" and settings.gemini_api_key:
        return GeminiJSON(settings.gemini_api_key, settings.gemini_model,
                          retries=2 if purpose == "analysis" else 0)
    if provider == "anthropic" and settings.anthropic_api_key:
        if purpose == "chat":
            return ClaudeJSON(settings.anthropic_api_key, settings.chat_model, settings.chat_effort)
        return ClaudeJSON(settings.anthropic_api_key, settings.analysis_model, settings.analysis_effort)
    return None


def friendly_llm_error(exc: Exception) -> str:
    """A sentence a researcher can act on, for any provider failure."""
    if isinstance(exc, LLMError):
        return str(exc)
    try:
        from google.genai import errors as gerr
        if isinstance(exc, gerr.ClientError):
            msg = (exc.message or "").lower()
            if exc.code == 429:
                return ("Gemini rate limit reached (free tier allows only a few requests per minute). "
                        "Wait a minute and try again.")
            if exc.code in (400, 401, 403) and ("api key" in msg or "permission" in msg or exc.code != 400):
                return "The Gemini API key was rejected. Check GEMINI_API_KEY in .env."
            if exc.code == 404:
                return "The Gemini model was not found. Check GEMINI_MODEL in .env."
            return f"Gemini rejected the request: {(exc.message or '')[:300]}"
        if isinstance(exc, gerr.ServerError):
            return "Gemini is temporarily unavailable. Try again in a moment."
    except ImportError:
        pass
    try:
        import anthropic
        if isinstance(exc, anthropic.AuthenticationError):
            return "The Anthropic API key was rejected. Check ANTHROPIC_API_KEY in .env."
        if isinstance(exc, anthropic.PermissionDeniedError):
            return "The Anthropic API key has no access to the configured model."
        if isinstance(exc, anthropic.NotFoundError):
            return "The Claude model was not found. Check ANALYSIS_MODEL / CHAT_MODEL in .env."
        if isinstance(exc, anthropic.RateLimitError):
            return "Rate limited by the Anthropic API. Try again in a minute."
        if isinstance(exc, anthropic.APIConnectionError):
            return "Could not reach the Anthropic API (network)."
        if isinstance(exc, anthropic.BadRequestError):
            msg = getattr(exc, "message", "") or str(exc)
            body = getattr(exc, "body", None)
            if isinstance(body, dict):
                msg = (body.get("error") or {}).get("message") or msg
            if "credit balance" in msg.lower():
                return ("The Anthropic account has no credits left. Add credits in the Anthropic "
                        "Console (Plans & Billing), then try again.")
            return f"The Anthropic API rejected the request: {msg[:300]}"
    except ImportError:
        pass
    return f"Analysis failed: {str(exc)[:500]}"
