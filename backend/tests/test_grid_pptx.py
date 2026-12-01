"""Grid -> PowerPoint export (GET /grids/{id}/report.pptx)."""

import io

import pytest
from pptx import Presentation

from tests.test_analysis_grids import FGD, QUESTIONS, _grid, _paste, extractive  # noqa: F401

PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def _texts(slide):
    out = []
    for sh in slide.shapes:
        if sh.has_text_frame:
            out.append(sh.text_frame.text)
        if getattr(sh, "has_table", False) and sh.has_table:
            out += [c.text for r in sh.table.rows for c in r.cells]
    return out


def _deck(client, headers, gid):
    r = client.get(f"/grids/{gid}/report.pptx", headers=headers)
    assert r.status_code == 200, r.text
    return r, Presentation(io.BytesIO(r.content))


def _make(client, headers, project_id, content=FGD):
    _paste(client, headers, project_id, content=content)
    return _grid(client, headers, project_id).json()["id"]


class TestPptx:
    def test_deck_structure_and_headers(self, client, researcher_headers, test_project, eager_tasks, extractive):
        gid = _make(client, researcher_headers, test_project.id)
        r, prs = _deck(client, researcher_headers, gid)
        assert r.headers["content-type"].startswith(PPTX)
        assert r.headers["content-disposition"].endswith('.pptx"')
        assert "Perilaku_beli_teh" in r.headers["content-disposition"]
        assert prs.slide_width > prs.slide_height * 1.7          # 16:9

        titles = [" ".join(_texts(s)) for s in prs.slides]
        assert "Perilaku beli teh" in titles[0] and "1 interview" in titles[0] and "2 participants" in titles[0]
        assert "AI: Extractive" in titles[0]
        assert "Research questions" in titles[1] and QUESTIONS[0] in titles[1]
        assert sum("QUESTION 1 OF 2" in t for t in titles) >= 1 and sum("QUESTION 2 OF 2" in t for t in titles) >= 1
        assert any("1 of 2 participants" in t for t in titles)
        assert any("Participant overview" in t and "Not discussed" in t for t in titles)
        assert "Method note" in titles[-1] and "verbatim" in titles[-1]

    def test_every_quote_is_verbatim_from_transcript(self, client, researcher_headers, test_project,
                                                     eager_tasks, extractive):
        gid = _make(client, researcher_headers, test_project.id)
        _, prs = _deck(client, researcher_headers, gid)
        turns = [ln.split(": ", 1)[1] for ln in FGD.splitlines()]
        quotes = [t[1:-1] for s in prs.slides for t in _texts(s) if t.startswith("“") and t.endswith("”")]
        assert quotes
        for q in quotes:
            assert any(q == turn for turn in turns), q

    def test_not_done_is_readable_error(self, client, researcher_headers, test_project, eager_tasks, extractive, db):
        from app.models_phase2 import AnalysisGrid
        gid = _make(client, researcher_headers, test_project.id)
        g = db.get(AnalysisGrid, gid)
        g.config = {**g.config, "status": "running"}
        db.commit()
        r = client.get(f"/grids/{gid}/report.pptx", headers=researcher_headers)
        assert r.status_code == 400 and "isn't finished" in r.json()["detail"]

    def test_other_org_gets_404(self, client, researcher_headers, test_project, eager_tasks, extractive,
                                db, user_factory):
        from app import security
        gid = _make(client, researcher_headers, test_project.id)
        outsider = {"Authorization": f"Bearer {security.create_token(user_factory.create(db).id)}"}
        assert client.get(f"/grids/{gid}/report.pptx", headers=outsider).status_code == 404

    def test_single_participant(self, client, researcher_headers, test_project, eager_tasks, extractive):
        content = ("[00:00:04] MODERATOR: Biasanya beli teh kemasan di mana?\n"
                   "[00:00:12] R1: Di warung dekat rumah, lebih praktis.")
        gid = _make(client, researcher_headers, test_project.id, content)
        _, prs = _deck(client, researcher_headers, gid)
        first = " ".join(_texts(prs.slides[0]))
        assert "1 interview · 1 participant" in first and "1 participants" not in first

    def test_many_participants_split_table_and_nothing_overflows(
            self, client, researcher_headers, test_project, eager_tasks, extractive):
        lines = ["[00:00:01] MODERATOR: Biasanya beli teh kemasan di mana? Bagaimana soal harga?"]
        for i in range(1, 31):
            lines.append(f"[00:{i // 60:02d}:{i % 60:02d}] R{i}: Saya beli teh di warung dekat rumah, soal harga "
                         + "sangat murah dan terjangkau sekali " * 6)
        gid = _make(client, researcher_headers, test_project.id, "\n".join(lines))
        _, prs = _deck(client, researcher_headers, gid)
        tables = [s for s in prs.slides if any("Participant overview" in t for t in _texts(s))]
        assert len(tables) >= 4
        for s in tables:
            for sh in s.shapes:
                if getattr(sh, "has_table", False) and sh.has_table:
                    for row in list(sh.table.rows)[1:]:
                        for c in list(row.cells)[1:]:
                            assert len(c.text) <= 96
        for s in prs.slides:
            for sh in s.shapes:
                assert sh.left + sh.width <= prs.slide_width + 10
                assert sh.top + sh.height <= prs.slide_height + 10
