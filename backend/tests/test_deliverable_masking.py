"""Masked client deliverables (UU PDP): Word/PowerPoint exports and highlight reels."""

import io

import pytest
from docx import Document
from pptx import Presentation

from app import models
from app.modules.clips import media as ffmpeg
from app.modules.transcripts.pii import PiiContext, mask_text
from tests.test_analysis_grids import QUESTIONS, _grid, _paste, extractive  # noqa: F401

NAME, PHONE, NIK, EMAIL = "Sari Wulandari", "0812-3456-7890", "3171014509880001", "sari.w@gmail.com"
SECRETS = [NAME, "Wulandari", PHONE, NIK, EMAIL]

PII_FGD = f"""[00:00:04] MODERATOR: Biasanya beli teh kemasan di mana?
[00:00:12] {NAME}: Di warung dekat rumah, lebih praktis. Saya {NAME}, telepon {PHONE}, NIK {NIK}, email {EMAIL}.
[00:00:20] Budi Hartono: Saya di minimarket, soalnya ada promo.
[00:00:27] MODERATOR: Kalau soal harga, bagaimana?
[00:00:31] {NAME}: Selisih lima ratus perak saja sudah kerasa di kantong.
[00:00:40] Budi Hartono: Kemasannya bagus, warnanya menarik."""


def _pptx_text(prs):
    out = []
    for s in prs.slides:
        for sh in s.shapes:
            if sh.has_text_frame:
                out.append(sh.text_frame.text)
            if getattr(sh, "has_table", False) and sh.has_table:
                out += [c.text for r in sh.table.rows for c in r.cells]
    return "\n".join(out)


def _docx_text(data):
    return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)


@pytest.fixture
def gid(client, researcher_headers, test_project, eager_tasks, extractive):
    _paste(client, researcher_headers, test_project.id, content=PII_FGD)
    return _grid(client, researcher_headers, test_project.id).json()["id"]


class TestMaskedExports:
    def test_unmasked_default_is_unchanged(self, client, researcher_headers, gid):
        r = client.get(f"/grids/{gid}/report.docx", headers=researcher_headers)
        assert r.status_code == 200 and "-masked" not in r.headers["content-disposition"]
        assert NAME in _docx_text(r.content) or PHONE in _docx_text(r.content)
        assert "masked" not in _docx_text(r.content).lower()
        r = client.get(f"/grids/{gid}/report.pptx", headers=researcher_headers)
        assert "-masked" not in r.headers["content-disposition"]
        assert NAME in _pptx_text(Presentation(io.BytesIO(r.content)))

    def test_masked_docx(self, client, researcher_headers, gid):
        r = client.get(f"/grids/{gid}/report.docx?mask_pii=true", headers=researcher_headers)
        assert r.status_code == 200
        assert r.headers["content-disposition"].endswith('-masked.docx"')
        text = _docx_text(r.content)
        for secret in SECRETS:
            assert secret not in text, secret
        assert "[TELEPON]" in text and "[NAMA_1]" in text
        assert "Participant 1" in text and "Personal data masked (UU PDP)" in text

    def test_masked_pptx(self, client, researcher_headers, gid):
        r = client.get(f"/grids/{gid}/report.pptx?mask_pii=true", headers=researcher_headers)
        assert r.status_code == 200
        assert r.headers["content-disposition"].endswith('-masked.pptx"')
        text = _pptx_text(Presentation(io.BytesIO(r.content)))
        for secret in SECRETS + ["Budi Hartono", "Hartono"]:
            assert secret not in text, secret
        assert "[TELEPON]" in text and "[NIK]" in text and "[EMAIL]" in text and "[NAMA_1]" in text
        assert "Participant 1" in text and "Participant 2" in text
        assert text.count("Personal data masked (UU PDP)") >= 2     # title slide + method note/footer

    def test_placeholders_match_the_transcript_masked_view(self, client, researcher_headers, db, gid):
        t = db.query(models.Transcript).first()
        ctx = PiiContext.from_transcript(t)
        for seg in t.segments:
            ctx.discover(seg.text)
        view = {mask_text(s.text, ctx).text for s in t.segments}
        r = client.get(f"/grids/{gid}/report.pptx?mask_pii=true", headers=researcher_headers)
        text = _pptx_text(Presentation(io.BytesIO(r.content)))
        masked_quotes = [seg for seg in view if "[TELEPON]" in seg]
        assert masked_quotes and masked_quotes[0] in text.replace("“", "").replace("”", "")

    def test_ai_text_is_masked_too(self, client, researcher_headers, db, gid):
        """Researcher-edited / extractive summaries and synthesis pass through mask_text."""
        from app.models_phase2 import ContentAnalysisReport
        rep = db.query(ContentAnalysisReport).first()
        kf = [dict(f) for f in rep.key_findings]
        kf[0]["summary"] = f"Sintesis: {NAME} ({PHONE}) beli di warung."
        kf[0]["points"] = [{"text": f"Hubungi {EMAIL}", "citations": []}]
        rep.key_findings = kf
        db.commit()
        for ext, read in (("docx", _docx_text), ("pptx", lambda b: _pptx_text(Presentation(io.BytesIO(b))))):
            r = client.get(f"/grids/{gid}/report.{ext}?mask_pii=true", headers=researcher_headers)
            text = read(r.content)
            assert EMAIL not in text and PHONE not in text and NAME not in text
            assert "Sintesis:" in text


class _FakeFfmpeg:
    def __init__(self):
        self.segments = []

    def __call__(self, segments, title, out, workdir):
        self.segments = list(segments)
        open(out, "wb").write(b"mp4")
        return 3.0


def _reel_with_clip(client, headers, db, project):
    t = models.Transcript(org_id=project.org_id, project_id=project.id, title="FGD Bu Sari", method="FGD",
                          content="x", speaker_roles={})
    db.add(t)
    db.flush()
    t.segments.append(models.TranscriptSegment(
        idx=0, speaker=NAME, text=f"Saya {NAME}, telepon {PHONE}, email {EMAIL}."))
    db.commit()
    c = client.post(f"/transcripts/{t.id}/clips", headers=headers, json={"start_idx": 0, "end_idx": 0}).json()
    reel = client.post(f"/projects/{project.id}/reels", headers=headers,
                       json={"title": "Reel Teh", "clip_ids": [c["id"]]}).json()
    return reel


class TestMaskedReels:
    def test_masked_render_passes_masked_text_and_labels(self, client, researcher_headers, db, test_project,
                                                         eager_tasks, monkeypatch):
        fake = _FakeFfmpeg()
        monkeypatch.setattr(ffmpeg, "render_reel", fake)
        reel = _reel_with_clip(client, researcher_headers, db, test_project)

        r = client.post(f"/reels/{reel['id']}/render", headers=researcher_headers, json={"mask_pii": True})
        assert r.status_code == 200
        done = client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()
        assert done["status"] == "ready" and done["mask_pii"] is True
        seg = fake.segments[0]
        for secret in (NAME, "Wulandari", PHONE, EMAIL):
            assert secret not in seg.quote and secret not in seg.caption
        assert "[TELEPON]" in seg.quote and "[NAMA_1]" in seg.quote and "[EMAIL]" in seg.quote
        assert seg.caption.startswith("Participant 1")
        d = client.get(f"/reels/{reel['id']}/download", headers=researcher_headers)
        assert "Reel_Teh-masked.mp4" in d.headers["content-disposition"]

    def test_default_render_is_unmasked_and_rerender_replaces_choice(
            self, client, researcher_headers, db, test_project, eager_tasks, monkeypatch):
        fake = _FakeFfmpeg()
        monkeypatch.setattr(ffmpeg, "render_reel", fake)
        reel = _reel_with_clip(client, researcher_headers, db, test_project)

        client.post(f"/reels/{reel['id']}/render", headers=researcher_headers)      # no body at all
        assert NAME in fake.segments[0].quote and PHONE in fake.segments[0].quote
        assert fake.segments[0].caption.startswith(NAME)
        d = client.get(f"/reels/{reel['id']}/download", headers=researcher_headers)
        assert "Reel_Teh.mp4" in d.headers["content-disposition"] and "masked" not in d.headers["content-disposition"]

        client.post(f"/reels/{reel['id']}/render", headers=researcher_headers, json={"mask_pii": True})
        assert PHONE not in fake.segments[0].quote
        assert "Reel_Teh-masked.mp4" in client.get(f"/reels/{reel['id']}/download",
                                                    headers=researcher_headers).headers["content-disposition"]

        client.post(f"/reels/{reel['id']}/render", headers=researcher_headers, json={"mask_pii": False})
        assert PHONE in fake.segments[0].quote
        got = client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()
        assert got["mask_pii"] is False
