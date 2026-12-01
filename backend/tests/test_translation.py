"""Transcript translation (Bahasa Indonesia <-> English): batching, validation, job, endpoints."""

import pytest

from app.config import settings
from app.core.llm_providers import JsonReply, LLMError
from app.modules.transcripts import translation as tr


class FakeLLM:
    """Echoes each segment as "<TARGET>: text" unless told to misbehave."""
    mode, model = "gemini", "fake-flash"

    def __init__(self, drop=None, fail_first=0, error=None):
        self.calls, self.drop, self.fail_first, self.error = [], drop, fail_first, error

    def complete(self, system, messages, schema):
        import json
        if self.error:
            raise self.error
        payload = json.loads(messages[0]["content"])
        self.calls.append(payload["segments"])
        if len(self.calls) <= self.fail_first:
            return JsonReply({"segments": []}, 1)
        segs = [{"idx": s["idx"], "text": "EN: " + s["text"]} for s in payload["segments"] if s["idx"] != self.drop]
        return JsonReply({"segments": segs}, 10)


def items(n, size=10):
    return [{"idx": i, "text": f"kalimat {i} " + "x" * size} for i in range(n)]


# --- engine ---------------------------------------------------------------------------

class TestEngine:
    def test_batches_respect_item_and_char_limits(self):
        b = tr.make_batches(items(100, 10), max_chars=10_000, max_items=40)
        assert [len(x) for x in b] == [40, 40, 20]
        b = tr.make_batches(items(6, 1000), max_chars=2500, max_items=40)
        assert [len(x) for x in b] == [2, 2, 2]
        assert [i["idx"] for x in b for i in x] == list(range(6))

    def test_alignment_and_empty_turns_are_not_sent(self):
        llm = FakeLLM()
        src = [{"idx": 0, "text": "halo"}, {"idx": 1, "text": ""}, {"idx": 5, "text": "oke"}]
        out = tr.translate_segments(llm, src, "en")
        assert out.segments == [{"idx": 0, "text": "EN: halo"}, {"idx": 1, "text": ""}, {"idx": 5, "text": "EN: oke"}]
        assert [s["idx"] for c in llm.calls for s in c] == [0, 5] and out.tokens == 10

    def test_a_bad_batch_is_retried_once(self):
        llm = FakeLLM(fail_first=1)
        out = tr.translate_segments(llm, items(3), "id")
        assert len(llm.calls) == 2 and [s["idx"] for s in out.segments] == [0, 1, 2]

    def test_missing_idx_fails_readably_after_one_retry(self):
        llm = FakeLLM(drop=1)
        with pytest.raises(tr.TranslationError) as e:
            tr.translate_segments(llm, items(3), "en")
        assert len(llm.calls) == 2 and "turns 0-2" in str(e.value) and "Try again" in str(e.value)

    def test_unsupported_language(self):
        with pytest.raises(ValueError):
            tr.translate_segments(FakeLLM(), items(1), "fr")

    def test_prompt_protects_names_placeholders_and_code_mixing(self):
        p = tr.system_prompt("en")
        assert "[NAMA_1]" in p and "code-mixed" in p and "Do not translate person names" in p


# --- API --------------------------------------------------------------------------

DIALOG = """MODERATOR: Selamat pagi Bu Sari, boleh perkenalan?
Ibu Sari: Saya Sari, HP 0812-3456-7890. Biasanya beli teh botol di warung.
MODERATOR: Terima kasih."""


def _paste(client, headers, project_id, content=DIALOG):
    r = client.post(f"/projects/{project_id}/transcripts", headers=headers,
                    json={"title": "FGD", "method": "FGD", "content": content})
    assert r.status_code == 200
    return r.json()["id"]


@pytest.fixture
def llm(monkeypatch):
    fake = FakeLLM()
    monkeypatch.setattr(tr, "llm_for", lambda s, purpose: fake)
    return fake


class TestTranslationApi:
    def test_translate_masks_first_then_stores_aligned_segments(self, client, researcher_headers, test_project,
                                                                eager_tasks, llm, monkeypatch):
        monkeypatch.setattr(settings, "mask_pii_for_ai", True)
        tid = _paste(client, researcher_headers, test_project.id)
        r = client.post(f"/transcripts/{tid}/translations", headers=researcher_headers, json={"target": "en"})
        assert r.status_code == 200, r.text
        got = client.get(f"/transcripts/{tid}/translations/en", headers=researcher_headers).json()
        assert got["status"] == "done" and got["masked"] is True
        assert got["mode"] == "gemini" and got["model"] == "fake-flash"
        assert [s["idx"] for s in got["segments"]] == [0, 1, 2]
        sent = " ".join(s["text"] for call in llm.calls for s in call)
        assert "0812" not in sent and "Sari" not in sent and "[TELEPON]" in sent and "[NAMA_1]" in sent
        assert got["segments"][2]["text"] == "EN: Terima kasih."
        listing = client.get(f"/transcripts/{tid}/translations", headers=researcher_headers).json()
        assert [(x["language"], x["status"]) for x in listing] == [("en", "done")]
        assert "segments" not in listing[0]

    def test_masking_can_be_switched_off(self, client, researcher_headers, test_project, eager_tasks, llm, monkeypatch):
        monkeypatch.setattr(settings, "mask_pii_for_ai", False)
        tid = _paste(client, researcher_headers, test_project.id)
        client.post(f"/transcripts/{tid}/translations", headers=researcher_headers, json={"target": "id"})
        got = client.get(f"/transcripts/{tid}/translations/id", headers=researcher_headers).json()
        assert got["masked"] is False and "0812-3456-7890" in got["segments"][1]["text"]

    def test_rerequest_overwrites(self, client, researcher_headers, test_project, eager_tasks, llm):
        tid = _paste(client, researcher_headers, test_project.id)
        for _ in range(2):
            assert client.post(f"/transcripts/{tid}/translations", headers=researcher_headers,
                               json={"target": "en"}).status_code == 200
        assert len(client.get(f"/transcripts/{tid}/translations", headers=researcher_headers).json()) == 1

    def test_no_ai_provider_is_a_clear_400(self, client, researcher_headers, test_project, monkeypatch):
        monkeypatch.setattr(settings, "gemini_api_key", "")
        monkeypatch.setattr(settings, "anthropic_api_key", "")
        tid = _paste(client, researcher_headers, test_project.id)
        r = client.post(f"/transcripts/{tid}/translations", headers=researcher_headers, json={"target": "en"})
        assert r.status_code == 400
        assert "set LLM_PROVIDER and its key" in r.text
        assert client.get(f"/transcripts/{tid}/translations", headers=researcher_headers).json() == []

    def test_model_failure_lands_on_the_row(self, client, researcher_headers, test_project, eager_tasks, monkeypatch):
        monkeypatch.setattr(tr, "llm_for", lambda s, p: FakeLLM(error=LLMError("The model declined to analyse this content.")))
        tid = _paste(client, researcher_headers, test_project.id)
        assert client.post(f"/transcripts/{tid}/translations", headers=researcher_headers,
                           json={"target": "en"}).status_code == 200
        got = client.get(f"/transcripts/{tid}/translations/en", headers=researcher_headers).json()
        assert got["status"] == "error" and "declined" in got["error"] and got["segments"] == []

    def test_incomplete_answer_is_reported(self, client, researcher_headers, test_project, eager_tasks, monkeypatch):
        monkeypatch.setattr(tr, "llm_for", lambda s, p: FakeLLM(drop=1))
        tid = _paste(client, researcher_headers, test_project.id)
        client.post(f"/transcripts/{tid}/translations", headers=researcher_headers, json={"target": "en"})
        got = client.get(f"/transcripts/{tid}/translations/en", headers=researcher_headers).json()
        assert got["status"] == "error" and "did not return a complete translation" in got["error"]

    def test_validation_and_permissions(self, client, researcher_headers, viewer_headers, test_project, llm, db, user_factory):
        from app import security
        tid = _paste(client, researcher_headers, test_project.id)
        assert client.post(f"/transcripts/{tid}/translations", headers=researcher_headers,
                           json={"target": "fr"}).status_code == 422
        assert client.post(f"/transcripts/{tid}/translations", headers=viewer_headers,
                           json={"target": "en"}).status_code == 403
        assert client.get(f"/transcripts/{tid}/translations/en", headers=viewer_headers).status_code == 404
        outsider = {"Authorization": f"Bearer {security.create_token(user_factory.create(db, role='researcher').id)}"}
        assert client.get(f"/transcripts/{tid}/translations", headers=outsider).status_code == 404

    def test_free_text_without_turns_is_rejected(self, client, researcher_headers, test_project, llm):
        tid = _paste(client, researcher_headers, test_project.id, content="Ringkasan wawancara tanpa format.")
        r = client.post(f"/transcripts/{tid}/translations", headers=researcher_headers, json={"target": "en"})
        assert r.status_code == 400

    def test_delete_transcript_removes_translations(self, client, researcher_headers, test_project, eager_tasks, llm, db):
        from app.modules.transcripts.models import TranscriptTranslation
        tid = _paste(client, researcher_headers, test_project.id)
        client.post(f"/transcripts/{tid}/translations", headers=researcher_headers, json={"target": "en"})
        assert client.delete(f"/transcripts/{tid}", headers=researcher_headers).status_code == 200
        assert db.query(TranscriptTranslation).filter_by(transcript_id=tid).count() == 0
