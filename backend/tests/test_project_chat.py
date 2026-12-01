"""Project chat (app/modules/chat): cited answers over a project's interviews."""

import json
import re

import pytest

from app.modules.analysis.engine import Turn
from app.modules.chat.engine import ChatTurn, ClaudeChat, ExtractiveChat, renumber

FGD = """[00:00:05] MODERATOR: Biasanya beli teh kemasan di mana?
[00:00:15] Bu Rina: Di warung depan gang, karena dekat.
[00:00:28] Bu Dewi: Saya di minimarket, sering ada promo.
[00:00:55] MODERATOR: Bagaimana pendapat soal harga?
[00:01:02] Bu Rina: Harganya naik terus, selisih lima ratus sudah terasa."""

TURNS = [Turn("t1", 0, "MODERATOR", "researcher", "Biasanya beli teh kemasan di mana?"),
         Turn("t1", 1, "Bu Rina", "participant", "Di warung depan gang, karena dekat."),
         Turn("t1", 2, "Bu Dewi", "participant", "Saya di minimarket, sering ada promo."),
         Turn("t1", 4, "Bu Rina", "participant", "Harganya naik terus, selisih lima ratus sudah terasa.")]


# --- engine ---------------------------------------------------------------------

def test_renumber_drops_bad_markers_and_compacts():
    text, ids = renumber("Warung [2] dan minimarket [3]. Juga [9].", ["t1:0", "t1:1", "t1:2"], {"t1:1", "t1:2"})
    assert text == "Warung [1] dan minimarket [2]. Juga." and ids == ["t1:1", "t1:2"]


def test_renumber_reuses_number_for_repeated_turn():
    text, ids = renumber("A [1], B [2], again [1].", ["t1:1", "t1:2"], {"t1:1", "t1:2"})
    assert text == "A [1], B [2], again [1]." and ids == ["t1:1", "t1:2"]


def test_extractive_answer_cites_matching_turns():
    a = ExtractiveChat().answer("Bagaimana soal harga?", [], TURNS, {"t1": "FGD 1"})
    assert a.citations[0] == "t1:4" and a.mode == "extractive" and "[1]" in a.text


def test_extractive_no_match():
    a = ExtractiveChat().answer("iklan televisi", [], TURNS, {"t1": "FGD 1"})
    assert a.citations == [] and "No passage" in a.text


class _Block:
    type = "text"

    def __init__(self, text):
        self.text = text


class _Resp:
    def __init__(self, payload, stop="end_turn"):
        self.stop_reason, self.content = stop, [_Block(json.dumps(payload))]
        self.usage = type("U", (), {"input_tokens": 100, "output_tokens": 20})()


class _Fake:
    def __init__(self, payload):
        self.calls, self.payload = [], payload
        self.beta = type("B", (), {"messages": self})()

    def create(self, **kw):
        self.calls.append(kw)
        return _Resp(self.payload)


def test_claude_chat_request_and_citation_validation():
    fake = _Fake({"answer": "Harga terasa mahal [1]; moderator bertanya [2]; ngarang [3].",
                  "turn_ids": ["t1:4", "t1:0", "t9:9"]})
    bot = ClaudeChat("k", "claude-opus-5-5", "medium", client=fake)
    a = bot.answer("Soal harga?", [ChatTurn("user", "Halo"), ChatTurn("assistant", "Hai")], TURNS, {"t1": "FGD 1"})

    req = fake.calls[0]
    assert req["model"] == "claude-opus-5-5" and req["output_config"]["effort"] == "medium"
    assert req["fallbacks"] == "default"
    corpus = req["system"][1]
    assert corpus["cache_control"] == {"type": "ephemeral"} and "[t1:4] Bu Rina (participant)" in corpus["text"]
    assert [m["role"] for m in req["messages"]] == ["user", "assistant", "user"]
    assert a.citations == ["t1:4", "t1:0"] and "ngarang." in a.text and a.tokens == 120


# --- API --------------------------------------------------------------------------

@pytest.fixture
def extractive(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")


def _paste(client, headers, project_id):
    r = client.post(f"/projects/{project_id}/transcripts", headers=headers,
                    json={"title": "FGD 1", "method": "FGD", "content": FGD})
    return r.json()["id"]


def _chat(client, headers, project_id):
    return client.post(f"/projects/{project_id}/chats", headers=headers, json={}).json()["id"]


class TestChatApi:
    def test_ask_and_get_cited_answer(self, client, researcher_headers, test_project, extractive):
        _paste(client, researcher_headers, test_project.id)
        cid = _chat(client, researcher_headers, test_project.id)

        r = client.post(f"/chats/{cid}/messages", headers=researcher_headers,
                        json={"content": "Bagaimana pendapat soal harga?"})
        assert r.status_code == 200
        chat = r.json()
        assert chat["mode"] == "extractive" and chat["interviews"] == 1
        assert chat["title"] == "Bagaimana pendapat soal harga?"
        user, bot = chat["messages"]
        assert user["role"] == "user" and bot["role"] == "assistant"
        assert bot["citations"][0]["text"] == "Harganya naik terus, selisih lima ratus sudah terasa."
        assert bot["citations"][0]["start_sec"] == 62.0

        listed = client.get(f"/projects/{test_project.id}/chats", headers=researcher_headers).json()
        assert listed[0]["message_count"] == 2

    def test_chats_are_personal(self, client, researcher_headers, admin_headers, test_project, extractive):
        cid = _chat(client, researcher_headers, test_project.id)
        assert client.get(f"/chats/{cid}", headers=admin_headers).status_code == 404
        assert client.get(f"/projects/{test_project.id}/chats", headers=admin_headers).json() == []

    def test_viewer_can_chat(self, client, researcher_headers, viewer_headers, test_project, extractive):
        _paste(client, researcher_headers, test_project.id)
        cid = _chat(client, viewer_headers, test_project.id)
        assert client.post(f"/chats/{cid}/messages", headers=viewer_headers,
                           json={"content": "harga"}).status_code == 200

    def test_no_interviews(self, client, researcher_headers, test_project, extractive):
        cid = _chat(client, researcher_headers, test_project.id)
        r = client.post(f"/chats/{cid}/messages", headers=researcher_headers, json={"content": "harga?"})
        assert r.status_code == 400

    def test_model_failure_is_a_readable_502_and_nothing_saved(
            self, client, researcher_headers, test_project, monkeypatch):
        from app.modules.analysis.engine import AnalystError
        from app.modules.chat import engine

        class Boom(engine.ExtractiveChat):
            def answer(self, *a, **k):
                raise AnalystError("The model declined to answer this question.")

        monkeypatch.setattr(engine, "chatbot_for", lambda *a: Boom())
        _paste(client, researcher_headers, test_project.id)
        cid = _chat(client, researcher_headers, test_project.id)
        r = client.post(f"/chats/{cid}/messages", headers=researcher_headers, json={"content": "harga?"})
        assert r.status_code == 502 and "declined" in r.json()["detail"]
        assert client.get(f"/chats/{cid}", headers=researcher_headers).json()["messages"] == []

    def test_gemini_answer_through_api(self, client, researcher_headers, test_project, monkeypatch):
        from types import SimpleNamespace

        from app.core.llm_providers import GeminiJSON
        from app.modules.chat import engine

        class FakeGenai:
            def __init__(self):
                self.models = self

            def generate_content(self, **kw):
                tid = re.search(r"\[([0-9a-f]+:\d+)\]", kw["config"].system_instruction).group(1)   # first turn in corpus
                return SimpleNamespace(
                    prompt_feedback=None, candidates=[SimpleNamespace(finish_reason="STOP")],
                    text=json.dumps({"answer": "Harga terasa naik [1].", "turn_ids": [tid]}),
                    usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=3))

        monkeypatch.setattr(engine, "chatbot_for",
                            lambda *a: engine.LLMChat(GeminiJSON("g", "gemini-2.5-flash", client=FakeGenai())))
        _paste(client, researcher_headers, test_project.id)
        cid = _chat(client, researcher_headers, test_project.id)
        r = client.post(f"/chats/{cid}/messages", headers=researcher_headers, json={"content": "harga?"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["mode"] == "gemini" and len(body["messages"][1]["citations"]) == 1

    def test_delete(self, client, researcher_headers, test_project, extractive):
        cid = _chat(client, researcher_headers, test_project.id)
        assert client.delete(f"/chats/{cid}", headers=researcher_headers).json() == {"deleted": cid}
        assert client.get(f"/chats/{cid}", headers=researcher_headers).status_code == 404
