"""Analysis module (app/modules/analysis): grids (1c) + content analysis report (1d)."""

import json

import pytest

from app.modules.analysis.engine import (
    ANSWERED, NOT_DISCUSSED, AnalystError, ClaudeAnalyst, ExtractiveAnalyst, InterviewDoc,
    Question, Turn, participants_of,
)

FGD = """[00:00:04] MODERATOR: Biasanya beli teh kemasan di mana?
[00:00:12] R1: Di warung dekat rumah, lebih praktis.
[00:00:20] R2: Saya di minimarket, soalnya ada promo.
[00:00:27] MODERATOR: Kalau soal harga, bagaimana?
[00:00:31] R1: Selisih lima ratus perak saja sudah kerasa di kantong.
[00:00:40] R2: Kemasannya bagus, warnanya menarik."""

QUESTIONS = ["Di mana responden biasanya beli teh kemasan?", "Bagaimana persepsi soal harga?"]


def _doc():
    rows = [("MODERATOR", "researcher", "Biasanya beli teh kemasan di mana?"),
            ("R1", "participant", "Di warung dekat rumah, lebih praktis."),
            ("R2", "participant", "Saya di minimarket, soalnya ada promo."),
            ("MODERATOR", "researcher", "Kalau soal harga, bagaimana?"),
            ("R1", "participant", "Selisih lima ratus perak saja sudah kerasa di kantong."),
            ("R2", "participant", "Kemasannya bagus, warnanya menarik.")]
    turns = [Turn("t1", i, spk, role, text) for i, (spk, role, text) in enumerate(rows)]
    return InterviewDoc("t1", "FGD 1", turns, participants_of("t1", turns, {}))


# --- engine ---------------------------------------------------------------------

class TestExtractiveAnalyst:
    def test_cites_the_participant_turns_that_match(self):
        qs = [Question("q1", QUESTIONS[0]), Question("q2", QUESTIONS[1])]
        cells = {(c.participant_id, c.question_id): c for c in ExtractiveAnalyst().analyze_interview(_doc(), qs)}

        where_r1 = cells[("t1::R1", "q1")]
        assert where_r1.status == ANSWERED and where_r1.citations[0] == "t1:1"   # matched via the moderator's question
        price_r1 = cells[("t1::R1", "q2")]
        assert price_r1.status == ANSWERED and "t1:4" in price_r1.citations
        assert price_r1.summary.startswith("Selisih lima ratus")                 # participant's own words

    def test_moderator_is_never_a_participant(self):
        assert {p.speaker for p in _doc().participants} == {"R1", "R2"}

    def test_unrelated_question_is_not_discussed(self):
        cells = ExtractiveAnalyst().analyze_interview(_doc(), [Question("q9", "Pendapat tentang iklan televisi")])
        assert all(c.status == NOT_DISCUSSED and not c.citations for c in cells)


class _FakeBlock:
    def __init__(self, text):
        self.type, self.text = "text", text


class _FakeResp:
    def __init__(self, payload, stop="end_turn"):
        self.stop_reason = stop
        self.content = [_FakeBlock(json.dumps(payload))]


class _FakeClient:
    """Stands in for anthropic.Anthropic(); records each request."""

    def __init__(self, *payloads, stop="end_turn"):
        self.calls, self._payloads, self._stop = [], list(payloads), stop
        self.beta = type("B", (), {"messages": self})()

    def create(self, **kw):
        self.calls.append(kw)
        return _FakeResp(self._payloads.pop(0), self._stop)


class TestClaudeAnalyst:
    def test_request_shape(self):
        fake = _FakeClient({"answers": []})
        ClaudeAnalyst("k", "claude-opus-5-5", "high", client=fake).analyze_interview(_doc(), [Question("q1", "x")])
        req = fake.calls[0]
        assert req["model"] == "claude-opus-5-5"
        assert req["output_config"]["effort"] == "high"
        assert req["output_config"]["format"]["type"] == "json_schema"
        assert req["fallbacks"] == "default" and req["betas"] == ["server-side-fallback-2026-07-01"]
        assert "thinking" not in req          # always-on adaptive thinking on this model family
        assert "[t1:4] R1 (participant)" in req["messages"][0]["content"]

    def test_invented_or_foreign_citations_are_dropped(self):
        fake = _FakeClient({"answers": [
            # cites the moderator and R2's turn -> nothing valid left -> not_discussed
            {"participant": "R1", "question_id": "q1", "status": "answered", "summary": "Warung",
             "turn_ids": ["t1:0", "t1:2", "t1:99"]},
            {"participant": "R2", "question_id": "q1", "status": "answered", "summary": "Minimarket karena promo",
             "turn_ids": ["t1:2"]},
            {"participant": "Nobody", "question_id": "q1", "status": "answered", "summary": "?", "turn_ids": []},
        ]})
        cells = {(c.participant_id, c.question_id): c for c in
                 ClaudeAnalyst("k", "m", client=fake).analyze_interview(_doc(), [Question("q1", "Di mana beli?")])}
        assert cells[("t1::R1", "q1")].status == NOT_DISCUSSED and cells[("t1::R1", "q1")].citations == []
        assert cells[("t1::R2", "q1")].citations == ["t1:2"]
        assert len(cells) == 2

    def test_refusal_raises(self):
        fake = _FakeClient({"answers": []}, stop="refusal")
        with pytest.raises(AnalystError):
            ClaudeAnalyst("k", "m", client=fake).analyze_interview(_doc(), [Question("q1", "x")])


# --- API --------------------------------------------------------------------------

def _paste(client, headers, project_id, content=FGD, title="FGD 1"):
    r = client.post(f"/projects/{project_id}/transcripts", headers=headers,
                    json={"title": title, "method": "FGD", "content": content})
    assert r.status_code == 200
    return r.json()["id"]


def _grid(client, headers, project_id, **extra):
    return client.post(f"/projects/{project_id}/grids", headers=headers,
                       json={"name": "Perilaku beli teh", "questions": QUESTIONS, **extra})


@pytest.fixture
def extractive(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")


class TestGridsApi:
    def test_create_runs_and_returns_cells_with_verbatim_citations(
            self, client, researcher_headers, test_project, eager_tasks, extractive):
        tid = _paste(client, researcher_headers, test_project.id)
        r = _grid(client, researcher_headers, test_project.id)
        assert r.status_code == 200
        gid = r.json()["id"]

        g = client.get(f"/grids/{gid}", headers=researcher_headers).json()
        assert g["status"] == "done" and g["mode"] == "extractive"
        assert [q["text"] for q in g["questions"]] == QUESTIONS
        assert {p["speaker"] for p in g["participants"]} == {"R1", "R2"}
        assert len(g["cells"]) == 4

        cell = next(c for c in g["cells"] if c["participant_id"] == f"{tid}::R1" and c["question_id"] == "q2")
        quote = cell["citations"][0]
        assert quote["text"] == "Selisih lima ratus perak saja sudah kerasa di kantong."
        assert quote["start_sec"] == 31.0 and quote["transcript_title"] == "FGD 1"

    def test_speaker_rename_shows_up_in_grid(self, client, researcher_headers, test_project, eager_tasks, extractive):
        tid = _paste(client, researcher_headers, test_project.id)
        gid = _grid(client, researcher_headers, test_project.id).json()["id"]
        client.patch(f"/transcripts/{tid}/speakers", headers=researcher_headers,
                     json={"roles": {"R1": {"role": "participant", "label": "Ibu Sari"}}})
        g = client.get(f"/grids/{gid}", headers=researcher_headers).json()
        assert "Ibu Sari" in {p["label"] for p in g["participants"]}

    def test_report_and_docx(self, client, researcher_headers, test_project, eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        gid = _grid(client, researcher_headers, test_project.id).json()["id"]

        rep = client.get(f"/grids/{gid}/report", headers=researcher_headers).json()
        assert rep["interviews"] == 1 and rep["participants"] == 2
        price = rep["questions"][1]
        assert price["coverage"] == {"discussed": 1, "total": 2}
        assert price["points"][0]["citations"][0]["speaker"] == "R1"

        d = client.get(f"/grids/{gid}/report.docx", headers=researcher_headers)
        assert d.status_code == 200 and d.content[:2] == b"PK"
        assert "attachment" in d.headers["content-disposition"]

    def test_no_ready_interviews(self, client, researcher_headers, test_project):
        r = _grid(client, researcher_headers, test_project.id)
        assert r.status_code == 400 and "no ready interviews" in r.json()["detail"]

    def test_transcript_from_another_project_rejected(self, client, researcher_headers, test_project,
                                                      project_factory, db, test_org):
        other = project_factory.create(db, org=test_org)
        foreign = _paste(client, researcher_headers, other.id)
        _paste(client, researcher_headers, test_project.id)
        r = _grid(client, researcher_headers, test_project.id, transcript_ids=[foreign])
        assert r.status_code == 400

    def test_questions_validated(self, client, researcher_headers, test_project):
        r = client.post(f"/projects/{test_project.id}/grids", headers=researcher_headers,
                        json={"name": "x", "questions": ["  ", ""]})
        assert r.status_code == 422

    def test_changing_questions_clears_results_then_rerun(
            self, client, researcher_headers, test_project, eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        gid = _grid(client, researcher_headers, test_project.id).json()["id"]

        r = client.patch(f"/grids/{gid}", headers=researcher_headers, json={"questions": [QUESTIONS[1]]})
        assert r.json()["status"] == "pending"
        assert client.get(f"/grids/{gid}", headers=researcher_headers).json()["cells"] == []

        assert client.post(f"/grids/{gid}/run", headers=researcher_headers).status_code == 200
        g = client.get(f"/grids/{gid}", headers=researcher_headers).json()
        assert g["status"] == "done" and len(g["cells"]) == 2

    def test_analyst_failure_is_reported_on_the_grid(
            self, client, researcher_headers, test_project, eager_tasks, monkeypatch):
        from app.modules.analysis import engine

        class Boom(engine.ExtractiveAnalyst):
            def analyze_interview(self, doc, questions):
                raise engine.AnalystError("The model declined to analyse this content.")

        monkeypatch.setattr(engine, "analyst_for", lambda *a: Boom())
        _paste(client, researcher_headers, test_project.id)
        gid = _grid(client, researcher_headers, test_project.id).json()["id"]
        g = client.get(f"/grids/{gid}", headers=researcher_headers).json()
        assert g["status"] == "error" and "declined" in g["error"]

    def test_no_credits_error_is_readable(self, client, researcher_headers, test_project, eager_tasks, monkeypatch):
        import anthropic
        import httpx
        from app.modules.analysis import engine

        req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
        body = {"type": "error", "error": {"type": "invalid_request_error",
                "message": "Your credit balance is too low to access the Anthropic API."}}
        err = anthropic.BadRequestError("Error code: 400", response=httpx.Response(400, request=req, json=body),
                                        body=body)

        class Broke(engine.ExtractiveAnalyst):
            def analyze_interview(self, doc, questions):
                raise err

        monkeypatch.setattr(engine, "analyst_for", lambda *a: Broke())
        _paste(client, researcher_headers, test_project.id)
        gid = _grid(client, researcher_headers, test_project.id).json()["id"]
        g = client.get(f"/grids/{gid}", headers=researcher_headers).json()
        assert g["status"] == "error" and "no credits left" in g["error"]

    def test_viewer_reads_but_cannot_create(self, client, researcher_headers, viewer_headers, test_project,
                                            eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        assert _grid(client, viewer_headers, test_project.id).status_code == 403
        gid = _grid(client, researcher_headers, test_project.id).json()["id"]
        assert client.get(f"/grids/{gid}", headers=viewer_headers).status_code == 200

    def test_other_org_cannot_see(self, client, researcher_headers, test_project, eager_tasks, extractive,
                                  db, user_factory):
        from app import security
        _paste(client, researcher_headers, test_project.id)
        gid = _grid(client, researcher_headers, test_project.id).json()["id"]
        outsider = {"Authorization": f"Bearer {security.create_token(user_factory.create(db).id)}"}
        assert client.get(f"/grids/{gid}", headers=outsider).status_code == 404

    def test_delete(self, client, researcher_headers, test_project, eager_tasks, extractive):
        _paste(client, researcher_headers, test_project.id)
        gid = _grid(client, researcher_headers, test_project.id).json()["id"]
        assert client.delete(f"/grids/{gid}", headers=researcher_headers).json() == {"deleted": gid}
        assert client.get(f"/projects/{test_project.id}/grids", headers=researcher_headers).json() == []
