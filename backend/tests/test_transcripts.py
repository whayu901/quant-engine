"""Transcripts module (app/modules/transcripts): ingest, viewer data, speaker roles, recording."""

import pytest

from app.modules.transcripts.dialogue import guess_role, parse_dialogue

FGD_TEXT = """MODERATOR: Selamat pagi, terima kasih sudah datang.
R1: Pagi! Saya biasanya beli teh botol di warung.
Kadang juga di minimarket.
R2: Kalau saya lebih suka yang kemasan kotak.
MODERATOR: Kenapa begitu?
R2: Lebih murah, Bu."""


# --- pure helpers -------------------------------------------------------------

class TestParseDialogue:
    def test_splits_speaker_turns_and_joins_continuation_lines(self):
        segs = parse_dialogue(FGD_TEXT)
        assert [s["speaker"] for s in segs] == ["MODERATOR", "R1", "R2", "MODERATOR", "R2"]
        assert segs[1]["text"] == "Pagi! Saya biasanya beli teh botol di warung. Kadang juga di minimarket."

    def test_reads_timestamps_and_derives_end_times(self):
        segs = parse_dialogue("[00:00:05] MOD: Halo semua\n[00:01:10] Ibu Sari: Halo juga")
        assert segs[0]["start"] == 5.0 and segs[0]["end"] == 70.0
        assert segs[1]["start"] == 70.0 and segs[1]["end"] is None

    def test_leaves_prose_alone(self):
        assert parse_dialogue("Catatan: wawancara ditunda karena hujan.") == []
        assert parse_dialogue("Just some notes without any speakers at all.") == []

    def test_long_prefix_is_not_a_speaker(self):
        text = "This is a long sentence that happens to contain: a colon\nR1: hi\nR2: hello"
        assert [s["speaker"] for s in parse_dialogue(text)] == ["R1", "R2"]


@pytest.mark.parametrize("name,role", [
    ("Moderator", "researcher"), ("MODERATOR 2", "researcher"), ("Pewawancara", "researcher"),
    ("Interviewer", "researcher"), ("R1", "participant"), ("Responden 3", "participant"),
    ("Speaker 0", "participant"), ("Ibu Sari", "participant"),
])
def test_guess_role(name, role):
    assert guess_role(name) == role


# --- API ------------------------------------------------------------------------

def _paste(client, headers, project_id, content=FGD_TEXT, title="FGD 1"):
    return client.post(f"/projects/{project_id}/transcripts", headers=headers,
                       json={"title": title, "method": "FGD", "content": content})


class TestTextTranscripts:
    def test_paste_creates_segments_and_speakers(self, client, researcher_headers, test_project):
        r = _paste(client, researcher_headers, test_project.id)
        assert r.status_code == 200
        detail = client.get(f"/transcripts/{r.json()['id']}", headers=researcher_headers).json()

        assert len(detail["segments"]) == 5
        speakers = {s["speaker"]: s for s in detail["speakers"]}
        assert speakers["MODERATOR"]["role"] == "researcher"
        assert speakers["MODERATOR"]["role_source"] == "guessed"
        assert speakers["R2"]["role"] == "participant" and speakers["R2"]["turns"] == 2
        assert detail["media"] is None

    def test_free_text_keeps_content_without_segments(self, client, researcher_headers, test_project):
        r = _paste(client, researcher_headers, test_project.id, content="Ringkasan wawancara tanpa format.")
        detail = client.get(f"/transcripts/{r.json()['id']}", headers=researcher_headers).json()
        assert detail["segments"] == [] and detail["content"].startswith("Ringkasan")

    def test_upload_txt_file(self, client, researcher_headers, test_project):
        r = client.post(f"/projects/{test_project.id}/transcripts/upload", headers=researcher_headers,
                        files={"file": ("fgd.txt", FGD_TEXT.encode(), "text/plain")})
        assert r.status_code == 200
        assert r.json()["title"] == "fgd.txt"

    def test_empty_transcript_rejected(self, client, researcher_headers, test_project):
        assert _paste(client, researcher_headers, test_project.id, content="   ").status_code == 400

    def test_list_is_newest_first(self, client, researcher_headers, test_project):
        _paste(client, researcher_headers, test_project.id, title="first")
        _paste(client, researcher_headers, test_project.id, title="second")
        titles = [t["title"] for t in client.get(
            f"/projects/{test_project.id}/transcripts", headers=researcher_headers).json()]
        assert titles.index("second") < titles.index("first")

    def test_viewer_cannot_add(self, client, viewer_headers, test_project):
        assert _paste(client, viewer_headers, test_project.id).status_code == 403


class TestSpeakerRoles:
    def test_set_role_and_label(self, client, researcher_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id).json()["id"]
        r = client.patch(f"/transcripts/{tid}/speakers", headers=researcher_headers,
                         json={"roles": {"R1": {"role": "researcher", "label": "Asisten moderator"}}})
        assert r.status_code == 200
        r1 = next(s for s in r.json()["speakers"] if s["speaker"] == "R1")
        assert r1 == {**r1, "role": "researcher", "role_source": "set", "label": "Asisten moderator"}

        # merges: a second update keeps the first one
        client.patch(f"/transcripts/{tid}/speakers", headers=researcher_headers,
                     json={"roles": {"R2": {"role": "participant", "label": "Ibu Rina"}}})
        speakers = {s["speaker"]: s for s in client.get(
            f"/transcripts/{tid}", headers=researcher_headers).json()["speakers"]}
        assert speakers["R1"]["role"] == "researcher"
        assert speakers["R2"]["label"] == "Ibu Rina"

    def test_unknown_speaker_rejected(self, client, researcher_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id).json()["id"]
        r = client.patch(f"/transcripts/{tid}/speakers", headers=researcher_headers,
                         json={"roles": {"Nobody": {"role": "participant"}}})
        assert r.status_code == 422

    def test_invalid_role_rejected(self, client, researcher_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id).json()["id"]
        r = client.patch(f"/transcripts/{tid}/speakers", headers=researcher_headers,
                         json={"roles": {"R1": {"role": "client"}}})
        assert r.status_code == 422


class TestRecordings:
    def _upload(self, client, headers, project_id, name="fgd1.mp3", ctype="audio/mpeg", data=b"ID3fake-audio"):
        return client.post(f"/projects/{project_id}/media", headers=headers,
                           params={"method": "FGD", "language": "id"},
                           files={"file": (name, data, ctype)})

    def test_recording_is_transcribed_with_speakers(self, client, researcher_headers, test_project, eager_tasks):
        r = self._upload(client, researcher_headers, test_project.id)
        assert r.status_code == 200
        detail = client.get(f"/transcripts/{r.json()['id']}", headers=researcher_headers).json()

        assert detail["transcription_status"] == "done"
        assert detail["language"] == "id"
        assert len(detail["segments"]) >= 2 and detail["segments"][0]["start_sec"] is not None
        assert detail["media"]["kind"] == "audio"
        assert {s["speaker"] for s in detail["speakers"]} >= {"Moderator"}

    def test_recording_can_be_streamed(self, client, researcher_headers, test_project, eager_tasks):
        tid = self._upload(client, researcher_headers, test_project.id).json()["id"]
        r = client.get(f"/transcripts/{tid}/media", headers=researcher_headers)
        assert r.status_code == 200
        assert r.content == b"ID3fake-audio"
        assert r.headers["content-type"].startswith("audio/")

    def test_video_detected_by_extension(self, client, researcher_headers, test_project, eager_tasks):
        r = self._upload(client, researcher_headers, test_project.id, name="idi.mp4", ctype="")
        detail = client.get(f"/transcripts/{r.json()['id']}", headers=researcher_headers).json()
        assert detail["media"]["kind"] == "video"

    def test_non_media_rejected(self, client, researcher_headers, test_project):
        r = self._upload(client, researcher_headers, test_project.id, name="notes.pdf", ctype="application/pdf")
        assert r.status_code == 400

    def test_empty_recording_rejected(self, client, researcher_headers, test_project):
        assert self._upload(client, researcher_headers, test_project.id, data=b"").status_code == 400

    def test_text_transcript_has_no_recording(self, client, researcher_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id).json()["id"]
        assert client.get(f"/transcripts/{tid}/media", headers=researcher_headers).status_code == 404

    def test_retry_only_for_recordings(self, client, researcher_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id).json()["id"]
        assert client.post(f"/transcripts/{tid}/retry", headers=researcher_headers).status_code == 400

    def test_retry_reruns_transcription(self, client, researcher_headers, test_project, eager_tasks, db):
        from app import models
        tid = self._upload(client, researcher_headers, test_project.id).json()["id"]
        t = db.get(models.Transcript, tid)
        t.transcription_status, t.transcription_error = "error", "provider timeout"
        db.commit()

        r = client.post(f"/transcripts/{tid}/retry", headers=researcher_headers)
        assert r.status_code == 200
        detail = client.get(f"/transcripts/{tid}", headers=researcher_headers).json()
        assert detail["transcription_status"] == "done"
        assert len(detail["segments"]) == 3   # replaced, not appended


class TestTenancyAndDelete:
    def test_other_org_cannot_read(self, client, researcher_headers, test_project, db, user_factory):
        from app import security
        tid = _paste(client, researcher_headers, test_project.id).json()["id"]
        outsider = user_factory.create(db)  # new org
        headers = {"Authorization": f"Bearer {security.create_token(outsider.id)}"}
        assert client.get(f"/transcripts/{tid}", headers=headers).status_code == 404
        assert client.get(f"/projects/{test_project.id}/transcripts", headers=headers).status_code == 404

    def test_delete(self, client, researcher_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id).json()["id"]
        assert client.delete(f"/transcripts/{tid}", headers=researcher_headers).json() == {"deleted": tid}
        assert client.get(f"/transcripts/{tid}", headers=researcher_headers).status_code == 404


def test_deepgram_uses_indonesian_capable_model(monkeypatch, tmp_path):
    """The Deepgram adapter must send the configured model (nova-2 handles Bahasa Indonesia)."""
    import httpx
    from app import transcription
    from app.config import settings

    seen = {}

    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"metadata": {"duration": 4.0}, "results": {"channels": [{"alternatives": [{
                "transcript": "halo apa kabar", "words": [
                    {"word": "halo", "start": 0.0, "end": 0.5, "speaker": 0},
                    {"word": "apa", "start": 1.0, "end": 1.3, "speaker": 1},
                    {"word": "kabar", "start": 1.3, "end": 1.8, "speaker": 1}]}]}]}}

    def fake_post(url, params=None, **kw):
        seen.update(params or {})
        return _Resp()

    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(settings, "deepgram_model", "nova-2")
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"x")

    out = transcription._deepgram(str(audio), "id")
    assert seen["model"] == "nova-2" and seen["language"] == "id" and seen["diarize"] == "true"
    assert [s["speaker"] for s in out["segments"]] == ["Speaker 0", "Speaker 1"]
    assert out["segments"][1]["text"] == "apa kabar"
