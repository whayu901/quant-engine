"""LLM provider switch (app/core/llm_providers): Gemini + Claude behind one interface."""

import json
from types import SimpleNamespace

import pytest
from google.genai import errors as gerr

from app.core.llm_providers import (
    ClaudeJSON, GeminiJSON, LLMError, SystemBlock, friendly_llm_error, llm_for,
)
from app.modules.analysis.engine import ExtractiveAnalyst, LLMAnalyst, analyst_for
from app.modules.chat.engine import ExtractiveChat, LLMChat, chatbot_for

SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}},
          "required": ["answer"], "additionalProperties": False}


def _settings(**kw):
    base = dict(llm_provider="anthropic", anthropic_api_key="", gemini_api_key="", gemini_model="gemini-2.5-flash",
                analysis_model="claude-sonnet-5", analysis_effort="high", chat_model="claude-sonnet-5",
                chat_effort="medium")
    return SimpleNamespace(**{**base, **kw})


# --- switch -----------------------------------------------------------------------

class TestSwitch:
    def test_gemini_selected(self):
        llm = llm_for(_settings(llm_provider="gemini", gemini_api_key="g"), "analysis")
        assert isinstance(llm, GeminiJSON) and llm.model == "gemini-2.5-flash" and llm.retries == 2

    def test_gemini_chat_does_not_retry(self):
        assert llm_for(_settings(llm_provider="gemini", gemini_api_key="g"), "chat").retries == 0

    def test_anthropic_selected_defaults_to_sonnet_5(self):
        llm = llm_for(_settings(anthropic_api_key="a"), "chat")
        assert isinstance(llm, ClaudeJSON) and llm.model == "claude-sonnet-5" and llm.effort == "medium"

    def test_missing_key_means_extractive(self):
        s = _settings(llm_provider="gemini", anthropic_api_key="a")   # gemini chosen, only Claude key set
        assert llm_for(s, "analysis") is None
        assert isinstance(analyst_for(s), ExtractiveAnalyst) and isinstance(chatbot_for(s), ExtractiveChat)

    def test_factories_wrap_the_provider(self):
        s = _settings(llm_provider="gemini", gemini_api_key="g")
        a, c = analyst_for(s), chatbot_for(s)
        assert isinstance(a, LLMAnalyst) and a.mode == "gemini"
        assert isinstance(c, LLMChat) and c.model == "gemini-2.5-flash"


# --- Claude -----------------------------------------------------------------------

class _ClaudeFake:
    def __init__(self):
        self.calls = []
        self.beta = SimpleNamespace(messages=self)

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(stop_reason="end_turn",
                               content=[SimpleNamespace(type="text", text='{"answer": "ok"}')],
                               usage=SimpleNamespace(input_tokens=10, output_tokens=2))


@pytest.mark.parametrize("model,fallback", [("claude-sonnet-5", False), ("claude-opus-5-5", True)])
def test_claude_fallbacks_only_on_supported_models(model, fallback):
    fake = _ClaudeFake()
    r = ClaudeJSON("k", model, "high", client=fake).complete(
        [SystemBlock("rules"), SystemBlock("corpus", cache=True)], [{"role": "user", "content": "q"}], SCHEMA)
    req = fake.calls[0]
    assert r.data == {"answer": "ok"} and r.tokens == 12
    assert ("fallbacks" in req) is fallback and ("betas" in req) is fallback
    assert req["system"][1]["cache_control"] == {"type": "ephemeral"} and "cache_control" not in req["system"][0]


# --- Gemini -----------------------------------------------------------------------

class _GeminiFake:
    def __init__(self, *outcomes):
        self.calls, self._outcomes = [], list(outcomes)
        self.models = self

    def generate_content(self, **kw):
        self.calls.append(kw)
        o = self._outcomes.pop(0)
        if isinstance(o, Exception):
            raise o
        return o


def _gemini_resp(payload, finish="STOP"):
    return SimpleNamespace(prompt_feedback=None, text=json.dumps(payload),
                           candidates=[SimpleNamespace(finish_reason=finish)],
                           usage_metadata=SimpleNamespace(prompt_token_count=50, candidates_token_count=5))


class TestGemini:
    def test_request_shape(self):
        fake = _GeminiFake(_gemini_resp({"answer": "halo"}))
        r = GeminiJSON("g", "gemini-2.5-flash", client=fake).complete(
            [SystemBlock("rules"), SystemBlock("corpus", cache=True)],
            [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}, {"role": "user", "content": "c"}],
            SCHEMA)
        kw = fake.calls[0]
        cfg = kw["config"]
        assert r.data == {"answer": "halo"} and r.tokens == 55
        assert kw["model"] == "gemini-2.5-flash"
        assert [c["role"] for c in kw["contents"]] == ["user", "model", "user"]
        assert cfg.system_instruction == "rules\n\ncorpus"
        assert cfg.response_mime_type == "application/json"
        assert "additionalProperties" not in json.dumps(cfg.response_json_schema)
        assert "additionalProperties" in json.dumps(SCHEMA)   # caller's schema untouched

    def test_safety_block_is_an_llm_error(self):
        fake = _GeminiFake(_gemini_resp({}, finish="SAFETY"))
        with pytest.raises(LLMError, match="declined"):
            GeminiJSON("g", "m", client=fake).complete([SystemBlock("s")], [{"role": "user", "content": "q"}], SCHEMA)

    def test_rate_limit_is_retried(self):
        busy = gerr.ClientError(429, {"error": {"code": 429, "message": "Resource exhausted", "status": "RESOURCE_EXHAUSTED"}})
        fake = _GeminiFake(busy, _gemini_resp({"answer": "ok"}))
        r = GeminiJSON("g", "m", client=fake, retries=2, backoff_sec=0).complete(
            [SystemBlock("s")], [{"role": "user", "content": "q"}], SCHEMA)
        assert r.data == {"answer": "ok"} and len(fake.calls) == 2

    def test_overloaded_is_retried_even_for_chat(self):
        busy = gerr.ServerError(503, {"error": {"code": 503, "message": "The model is overloaded", "status": "UNAVAILABLE"}})
        fake = _GeminiFake(busy, _gemini_resp({"answer": "ok"}))
        llm = GeminiJSON("g", "m", client=fake, retries=0)
        llm.server_backoff_sec = 0
        r = llm.complete([SystemBlock("s")], [{"role": "user", "content": "q"}], SCHEMA)
        assert r.data == {"answer": "ok"} and len(fake.calls) == 2


@pytest.mark.parametrize("code,message,expected", [
    (429, "Resource exhausted", "rate limit"),
    (400, "API key not valid. Please pass a valid API key.", "GEMINI_API_KEY"),
    (404, "models/x is not found", "GEMINI_MODEL"),
])
def test_friendly_gemini_errors(code, message, expected):
    e = gerr.ClientError(code, {"error": {"code": code, "message": message, "status": "X"}})
    assert expected in friendly_llm_error(e)
