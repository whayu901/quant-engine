"""Qualitative concept testing (app/modules/concepts)."""

import re

import pytest

from app.core.llm_providers import JsonReply
from app.modules.analysis.engine import InterviewDoc, Turn, participants_of
from app.modules.concepts import engine
from app.modules.concepts.engine import (
    Concept, ExtractiveConceptAnalyst, LLMConceptAnalyst, aggregate,
)

FGD = """[00:00:04] MODERATOR: Saya tunjukkan Konsep A, teh dengan kemasan pouch. Bagaimana menurut kalian?
[00:00:12] R1: Menarik, praktis dibawa. Tapi menurut saya harganya kemahalan.
[00:00:20] R2: Saya kurang suka, terlalu mirip produk lain.
[00:00:27] MODERATOR: Sekarang Konsep B, yang botol hijau.
[00:00:31] R1: Yang hijau lebih menarik, saya pilih itu karena terlihat sehat.
[00:00:40] R2: Botolnya bagus, rasanya pasti segar. Saya juga pilih yang hijau."""

CONCEPTS = [
    {"label": "Konsep A", "description": "Teh kemasan pouch", "aliases": ["pouch"]},
    {"label": "Konsep B", "description": "Teh botol hijau", "aliases": ["yang hijau", "botol hijau"]},
]


def _doc():
    rows = [("MODERATOR", "researcher", "Saya tunjukkan Konsep A, teh dengan kemasan pouch."),
            ("R1", "participant", "Menarik, praktis dibawa. Tapi menurut saya harganya kemahalan."),
            ("R2", "participant", "Saya kurang suka, terlalu mirip produk lain."),
            ("MODERATOR", "researcher", "Sekarang Konsep B, yang botol hijau."),
            ("R1", "participant", "Yang hijau lebih menarik, saya pilih itu."),
            ("R2", "participant", "Botolnya bagus. Saya juga pilih yang hijau.")]
    turns = [Turn("t1", i, s, r, x) for i, (s, r, x) in enumerate(rows)]
    return InterviewDoc("t1", "FGD 1", turns, participants_of("t1", turns, {}))


C = [Concept("c1", "Konsep A", "", ("pouch",)), Concept("c2", "Konsep B", "", ("yang hijau", "botol hijau"))]
DIMS = [{"id": "appeal", "label": "Appeal"}, {"id": "purchase_intent", "label": "Purchase intent"}]


class FakeLLM:
    """Stands in for a JsonLLM; answers by schema and records prompts."""
    mode, model = "gemini", "fake-model"

    def __init__(self, interview, synthesis):
        self.interview, self.synthesis, self.calls = interview, synthesis, []

    def complete(self, system, messages, schema):
        self.calls.append(messages[0]["content"])
        return JsonReply(self.interview if "cells" in schema["properties"] else self.synthesis)


def _tid(transcript_id, idx):
    return f"{transcript_id}:{idx}"


def interview_payload(t="t1"):
    k = lambda i: _tid(t, i)  # noqa: E731
    return {
        "cells": [
            {"participant": "R1", "concept_id": "c1", "discussed": True, "summary": "Praktis tapi mahal.",
             "sentiment": "mixed", "turn_ids": [k(1), k(0), k(2), k(99)],     # moderator, R2's, invented
             "likes": [{"text": "Praktis dibawa", "turn_ids": [k(1)]},
                       {"text": "Dikutip dari moderator", "turn_ids": [k(0)]}],     # dropped: foreign
             "dislikes": [{"text": "Harga mahal", "turn_ids": [k(1)]}],
             "ratings": [{"dimension": "appeal", "score": 4}, {"dimension": "purchase_intent", "score": 0},
                         {"dimension": "bogus", "score": 5}]},
            {"participant": "R2", "concept_id": "c1", "discussed": True, "summary": "Kurang suka.",
             "sentiment": "negative", "turn_ids": [k(2)], "likes": [],
             "dislikes": [{"text": "Mirip produk lain", "turn_ids": [k(2)]}],
             "ratings": [{"dimension": "appeal", "score": 2}]},
            {"participant": "R1", "concept_id": "c2", "discussed": True, "summary": "Lebih menarik, sehat.",
             "sentiment": "positive", "turn_ids": [k(4)],
             "likes": [{"text": "Terlihat sehat", "turn_ids": [k(4)]}], "dislikes": [],
             "ratings": [{"dimension": "appeal", "score": 5}]},
            # discussed but only cites a moderator turn -> no evidence -> not discussed
            {"participant": "R2", "concept_id": "c2", "discussed": True, "summary": "?",
             "sentiment": "positive", "turn_ids": [k(3)], "likes": [], "dislikes": [], "ratings": []},
        ],
        "preferences": [
            {"participant": "R1", "concept_id": "c2", "reason": "Terlihat sehat", "turn_ids": [k(4)]},
            {"participant": "R2", "concept_id": "c2", "reason": "x", "turn_ids": [k(0)]},   # foreign cite -> dropped
        ],
    }


def synthesis_payload(t="t1"):
    k = lambda i: _tid(t, i)  # noqa: E731
    return {
        "concepts": [
            {"concept_id": "c1", "summary": "Pendapat terbelah.",
             "top_likes": [{"text": "Praktis", "participants": ["p1"], "turn_ids": [k(1)]}],
             "top_dislikes": [{"text": "Harga & mirip produk lain", "participants": ["p1", "p2", "zz"],
                               "turn_ids": [k(1), k(2), k(0), k(50)]},
                              {"text": "Tanpa bukti", "participants": ["p1"], "turn_ids": [k(77)]}]},
            {"concept_id": "c2", "summary": "Disukai.", "top_likes": [], "top_dislikes": []},
        ],
        "overall": {"preferred_concept_id": "c2", "summary": "B unggul.",
                    "reasons": [{"text": "Terlihat sehat", "turn_ids": [k(4), k(88)]}]},
    }


# --- engine ---------------------------------------------------------------------------

class TestLLMConceptAnalyst:
    def test_cells_citations_and_ratings_are_validated(self):
        llm = FakeLLM(interview_payload(), synthesis_payload())
        res = LLMConceptAnalyst(llm).analyze_interview(_doc(), C, DIMS)
        cells = {(c.participant_id, c.concept_id): c for c in res.cells}
        assert len(cells) == 4

        r1a = cells[("t1::R1", "c1")]
        assert r1a.discussed and r1a.citations == ["t1:1"]                 # moderator / foreign / invented dropped
        assert [c.text for c in r1a.likes] == ["Praktis dibawa"]
        assert r1a.ratings == {"appeal": 4}                                # 0 = not evidenced, unknown dim dropped
        assert not cells[("t1::R2", "c2")].discussed                       # only a moderator citation -> no evidence
        assert not any(k == "t1:0" for c in res.cells for k in c.all_citations())   # researcher never cited

        assert [(p.participant_id, p.concept_id) for p in res.preferences] == [("t1::R1", "c2")]
        assert "[t1:1] R1 (participant)" in llm.calls[0] and "pouch" in llm.calls[0]

    def test_synthesis_themes_counts_and_validation(self):
        llm = FakeLLM(interview_payload(), synthesis_payload())
        a = LLMConceptAnalyst(llm)
        doc = _doc()
        res = a.analyze_interview(doc, C, DIMS)
        turns = {t.key: t for t in doc.turns}
        parts = {p.id: p for p in doc.participants}
        syn = a.synthesize(C, DIMS, res.cells, res.preferences, turns, parts)

        c1 = syn.concepts[0]
        assert [t.text for t in c1.top_likes] == ["Praktis"]
        assert len(c1.top_dislikes) == 1                                   # theme without valid evidence dropped
        assert c1.top_dislikes[0].count == 2 and c1.top_dislikes[0].citations == ["t1:1", "t1:2"]
        assert syn.overall.preferred_concept_id == "c2"
        assert syn.overall.reasons[0].citations == ["t1:4"]

    def test_participant_codes_never_leak_into_prose(self):
        s = synthesis_payload()
        s["concepts"][0]["summary"] = "Terbelah: p1 suka (p1, p2) tapi harga jadi isu. Tahun 2026 tetap."
        s["overall"]["summary"] = "P2 lebih memilih B."
        a = LLMConceptAnalyst(FakeLLM(interview_payload(), s))
        doc = _doc()
        res = a.analyze_interview(doc, C, DIMS)
        parts = {p.id: p for p in doc.participants}
        syn = a.synthesize(C, DIMS, res.cells, res.preferences, {t.key: t for t in doc.turns}, parts)
        text = syn.concepts[0].summary + " " + syn.overall.summary
        assert not re.search(r"\b[pP]\d+\b", text)
        labels = [p.label for p in parts.values()]
        assert any(lbl in text for lbl in labels) and "2026" in text

    def test_unknown_preferred_concept_becomes_none(self):
        s = synthesis_payload()
        s["overall"]["preferred_concept_id"] = "c9"
        a = LLMConceptAnalyst(FakeLLM(interview_payload(), s))
        doc = _doc()
        res = a.analyze_interview(doc, C, DIMS)
        syn = a.synthesize(C, DIMS, res.cells, res.preferences, {t.key: t for t in doc.turns},
                           {p.id: p for p in doc.participants})
        assert syn.overall.preferred_concept_id is None


class TestAggregate:
    def test_percentages_and_rating_averages(self):
        llm = FakeLLM(interview_payload(), synthesis_payload())
        res = LLMConceptAnalyst(llm).analyze_interview(_doc(), C, DIMS)
        agg = aggregate(C, DIMS, res.cells)
        a = agg["c1"]
        assert a["discussed"] == 2 and a["total"] == 2
        assert a["sentiment_counts"] == {"positive": 0, "mixed": 1, "negative": 1, "neutral": 0}
        assert a["sentiment_pct"]["mixed"] == 50.0 and a["sentiment_pct"]["negative"] == 50.0
        assert a["ratings"]["appeal"] == {"avg": 3.0, "n": 2}
        assert a["ratings"]["purchase_intent"] == {"avg": None, "n": 0}
        b = agg["c2"]
        assert b["discussed"] == 1 and b["sentiment_pct"]["positive"] == 100.0


class TestExtractive:
    def test_matches_labels_aliases_and_first_replies(self):
        res = ExtractiveConceptAnalyst().analyze_interview(_doc(), C, DIMS)
        cells = {(c.participant_id, c.concept_id): c for c in res.cells}
        a1 = cells[("t1::R1", "c1")]
        assert a1.discussed and a1.sentiment is None and a1.citations[0] == "t1:1"
        assert a1.summary.startswith("Menarik, praktis")
        b2 = cells[("t1::R2", "c2")]
        assert b2.discussed and "t1:5" in b2.citations                     # "yang hijau" alias
        assert all(t != "t1:0" and t != "t1:3" for c in res.cells for t in c.citations)   # no moderator turns

    def test_unmentioned_concept_not_discussed(self):
        res = ExtractiveConceptAnalyst().analyze_interview(_doc(), [Concept("c9", "Konsep Z")], DIMS)
        assert all(not c.discussed for c in res.cells)


# --- API -----------------------------------------------------------------------------------

def _paste(client, headers, project_id, content=FGD, title="FGD 1"):
    r = client.post(f"/projects/{project_id}/transcripts", headers=headers,
                    json={"title": title, "method": "FGD", "content": content})
    assert r.status_code == 200
    return r.json()["id"]


def _study(client, headers, project_id, **extra):
    return client.post(f"/projects/{project_id}/concept-tests", headers=headers,
                       json={"name": "Tes konsep teh", "concepts": CONCEPTS, **extra})


@pytest.fixture
def extractive(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")


@pytest.fixture
def fake_llm(monkeypatch):
    """The concepts engine gets a fake JsonLLM whose ids follow the real transcript id."""
    holder = {}

    def install(transcript_id):
        llm = FakeLLM(interview_payload(transcript_id), synthesis_payload(transcript_id))
        holder["llm"] = llm
        monkeypatch.setattr(engine, "llm_for", lambda settings, purpose: llm)
        return llm
    return install


class TestApi:
    def test_ai_run_end_to_end(self, client, researcher_headers, test_project, eager_tasks, fake_llm):
        tid = _paste(client, researcher_headers, test_project.id)
        llm = fake_llm(tid)
        r = _study(client, researcher_headers, test_project.id)
        assert r.status_code == 200
        sid = r.json()["id"]

        res = client.get(f"/concept-tests/{sid}/results", headers=researcher_headers).json()
        assert res["status"] == "done" and res["mode"] == "gemini" and res["model"] == "fake-model"
        assert [c["id"] for c in res["concepts"]] == ["c1", "c2"]
        assert [d["id"] for d in res["dimensions"]][0] == "appeal"        # defaults
        assert len(llm.calls) == 2                                          # one interview + one synthesis

        cell = next(c for c in res["cells"] if c["participant_id"] == f"{tid}::R1" and c["concept_id"] == "c1")
        assert cell["sentiment"] == "mixed" and cell["ratings"] == {"appeal": 4}
        assert {q["text"] for q in cell["citations"]} == {"Menarik, praktis dibawa. Tapi menurut saya harganya kemahalan."}
        assert cell["citations"][0]["start_sec"] == 12.0
        assert all(q["speaker"] != "MODERATOR" for c in res["cells"] for q in c["citations"])
        undiscussed = next(c for c in res["cells"] if c["participant_id"] == f"{tid}::R2" and c["concept_id"] == "c2")
        assert undiscussed["discussed"] is False and undiscussed["citations"] == []

        a, b = res["scorecards"]
        assert a["label"] == "Konsep A" and a["sentiment_pct"]["mixed"] == 50.0 and a["discussed"] == 2
        assert next(x for x in a["ratings"] if x["dimension_id"] == "appeal") == {
            "dimension_id": "appeal", "label": "Appeal", "avg": 3.0, "n": 2}
        assert a["top_dislikes"][0]["count"] == 2
        assert res["overall"]["preferred_concept_id"] == "c2" and res["overall"]["preferred_label"] == "Konsep B"
        assert res["overall"]["preferences"][0]["concept_label"] == "Konsep B"
        assert res["overall"]["preferences"][0]["citations"][0]["speaker"] == "R1"

    def test_pii_masked_before_llm(self, client, researcher_headers, test_project, eager_tasks, fake_llm, monkeypatch):
        from app.config import settings
        monkeypatch.setattr(settings, "mask_pii_for_ai", True)
        monkeypatch.setattr(settings, "gemini_api_key", "k")
        monkeypatch.setattr(settings, "llm_provider", "gemini")
        tid = _paste(client, researcher_headers, test_project.id,
                     content=FGD.replace("R1: Menarik", "R1: Hubungi saya di 081234567890. Menarik"))
        llm = fake_llm(tid)
        _study(client, researcher_headers, test_project.id)
        assert "081234567890" not in llm.calls[0]

    def test_extractive_mode(self, client, researcher_headers, test_project, eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        sid = _study(client, researcher_headers, test_project.id).json()["id"]
        res = client.get(f"/concept-tests/{sid}/results", headers=researcher_headers).json()
        assert res["status"] == "done" and res["mode"] == "extractive"
        assert all(c["sentiment"] is None for c in res["cells"])
        assert res["overall"]["preferred_concept_id"] is None
        assert res["scorecards"][0]["sentiment_n"] == 0 and res["scorecards"][0]["discussed"] == 2
        assert any(c["discussed"] and c["citations"] for c in res["cells"])

    def test_not_ready_transcripts_excluded_and_rejected(self, client, researcher_headers, test_project,
                                                         eager_tasks, extractive, db):
        from app import models
        good = _paste(client, researcher_headers, test_project.id)
        bad = _paste(client, researcher_headers, test_project.id, title="Pending")
        t = db.get(models.Transcript, bad)
        t.transcription_status = "processing"
        db.commit()

        r = _study(client, researcher_headers, test_project.id, transcript_ids=[good, bad])
        assert r.status_code == 400
        sid = _study(client, researcher_headers, test_project.id).json()["id"]    # default = ready ones only
        d = client.get(f"/concept-tests/{sid}", headers=researcher_headers).json()
        assert d["transcript_ids"] == [good] and d["interviews"][0]["title"] == "FGD 1"

    def test_no_ready_interviews_and_validation(self, client, researcher_headers, test_project):
        r = _study(client, researcher_headers, test_project.id)
        assert r.status_code == 400 and "no ready interviews" in r.json()["detail"]
        assert client.post(f"/projects/{test_project.id}/concept-tests", headers=researcher_headers,
                           json={"name": "x", "concepts": []}).status_code == 422
        dup = [{"label": "A"}, {"label": "a"}]
        assert client.post(f"/projects/{test_project.id}/concept-tests", headers=researcher_headers,
                           json={"name": "x", "concepts": dup}).status_code == 422

    def test_edit_clears_results_then_rerun(self, client, researcher_headers, test_project, eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        sid = _study(client, researcher_headers, test_project.id).json()["id"]

        r = client.patch(f"/concept-tests/{sid}", headers=researcher_headers, json={"name": "Baru"})
        assert r.json()["name"] == "Baru" and r.json()["status"] == "done"       # rename keeps results

        r = client.patch(f"/concept-tests/{sid}", headers=researcher_headers,
                         json={"concepts": [CONCEPTS[0]], "dimensions": ["Rasa"]})
        d = r.json()
        assert d["status"] == "pending" and [c["id"] for c in d["concepts"]] == ["c1"]
        assert d["dimensions"] == [{"id": "rasa", "label": "Rasa"}]
        assert client.get(f"/concept-tests/{sid}/results", headers=researcher_headers).json()["cells"] == []

        assert client.post(f"/concept-tests/{sid}/run", headers=researcher_headers).status_code == 200
        res = client.get(f"/concept-tests/{sid}/results", headers=researcher_headers).json()
        assert res["status"] == "done" and len(res["scorecards"]) == 1

    def test_failure_is_reported(self, client, researcher_headers, test_project, eager_tasks, monkeypatch):
        class Boom(ExtractiveConceptAnalyst):
            def analyze_interview(self, *a):
                from app.core.llm_providers import LLMError
                raise LLMError("The model declined to analyse this content.")

        monkeypatch.setattr(engine, "analyst_for", lambda *a: Boom())
        _paste(client, researcher_headers, test_project.id)
        sid = _study(client, researcher_headers, test_project.id).json()["id"]
        d = client.get(f"/concept-tests/{sid}", headers=researcher_headers).json()
        assert d["status"] == "error" and "declined" in d["error"]

    def test_roles(self, client, researcher_headers, viewer_headers, test_project, eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        assert _study(client, viewer_headers, test_project.id).status_code == 403
        sid = _study(client, researcher_headers, test_project.id).json()["id"]
        assert client.get(f"/concept-tests/{sid}/results", headers=viewer_headers).status_code == 200
        assert len(client.get(f"/projects/{test_project.id}/concept-tests", headers=viewer_headers).json()) == 1
        assert client.patch(f"/concept-tests/{sid}", headers=viewer_headers, json={"name": "x"}).status_code == 403
        assert client.post(f"/concept-tests/{sid}/run", headers=viewer_headers).status_code == 403
        assert client.delete(f"/concept-tests/{sid}", headers=viewer_headers).status_code == 403

    def test_other_org_cannot_see(self, client, researcher_headers, test_project, eager_tasks, extractive,
                                  db, user_factory):
        from app import security
        _paste(client, researcher_headers, test_project.id)
        sid = _study(client, researcher_headers, test_project.id).json()["id"]
        outsider = {"Authorization": f"Bearer {security.create_token(user_factory.create(db).id)}"}
        assert client.get(f"/concept-tests/{sid}/results", headers=outsider).status_code == 404
        assert client.get(f"/projects/{test_project.id}/concept-tests", headers=outsider).status_code == 404
        assert client.delete(f"/concept-tests/{sid}", headers=outsider).status_code == 404

    def test_delete(self, client, researcher_headers, test_project, eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        sid = _study(client, researcher_headers, test_project.id).json()["id"]
        assert client.delete(f"/concept-tests/{sid}", headers=researcher_headers).json() == {"deleted": sid}
        assert client.get(f"/projects/{test_project.id}/concept-tests", headers=researcher_headers).json() == []

    def test_legacy_endpoints_unaffected(self, client, researcher_headers, test_project, eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        _study(client, researcher_headers, test_project.id)
        r = client.get(f"/api/v1/quant/projects/{test_project.id}/concept-tests", headers=researcher_headers)
        assert r.status_code == 200
        r = client.post(f"/api/v1/quant/projects/{test_project.id}/concept-tests", headers=researcher_headers,
                        json={"name": "Legacy", "concepts": [{"id": "x", "name": "X"}], "metrics": ["appeal"]})
        assert r.status_code == 200 and r.json()["name"] == "Legacy"
