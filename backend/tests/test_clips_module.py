"""Clips module (app/modules/clips): clips from turns, clip media, highlight reels, render."""

import os
import shutil
import subprocess

import pytest

from app import models, security
from app.models_phase5 import Clip
from app.modules.clips import media as ffmpeg
from app.storage import storage

needs_ffmpeg = pytest.mark.skipif(not ffmpeg.ffmpeg_path(), reason="ffmpeg not installed")

TURNS = [  # (speaker, start, end, text)
    ("MODERATOR", 0.0, 4.0, "Biasanya beli teh kemasan di mana?"),
    ("R1", 4.0, 9.0, "Di warung dekat rumah, lebih praktis."),
    ("R2", 9.0, 14.0, "Saya di minimarket, soalnya ada promo."),
    ("MODERATOR", 14.0, 18.0, "Kalau soal harga, bagaimana?"),
    ("R1", 18.0, 24.0, "Selisih lima ratus perak saja sudah kerasa di kantong."),
]


def _headers(user):
    return {"Authorization": f"Bearer {security.create_token(user.id)}"}


def _transcript(db, project, timed=True, media=None, title="FGD Jakarta", roles=None):
    t = models.Transcript(org_id=project.org_id, project_id=project.id, title=title, method="FGD",
                          content="x", source_media_id=media.id if media else None,
                          speaker_roles=roles or {})
    db.add(t)
    db.flush()
    for i, (spk, a, b, text) in enumerate(TURNS):
        t.segments.append(models.TranscriptSegment(
            idx=i, speaker=spk, start_sec=a if timed else None, end_sec=b if timed else None, text=text))
    db.commit()
    return t


def _ffmpeg(*args):
    subprocess.run([ffmpeg.ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def _recording(db, project, tmp_path, kind="audio", seconds=26):
    """A real (tiny) recording in storage + its MediaAsset."""
    ext = "mp4" if kind == "video" else "wav"
    src = tmp_path / f"rec.{ext}"
    if kind == "video":
        _ffmpeg("-f", "lavfi", "-i", f"testsrc=size=160x90:rate=10:duration={seconds}",
                "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-shortest",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(src))
    else:
        _ffmpeg("-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", str(src))
    key = storage.save(f"{project.org_id}/test-{kind}/{src.name}", src.read_bytes())
    m = models.MediaAsset(org_id=project.org_id, project_id=project.id, filename=src.name,
                          content_type="video/mp4" if kind == "video" else "audio/wav",
                          kind=kind, storage_key=key, duration_sec=float(seconds))
    db.add(m)
    db.commit()
    return m


def _duration(path):
    return ffmpeg.probe(str(path))["duration"]


def _save(client, headers, tid, **body):
    r = client.post(f"/transcripts/{tid}/clips", headers=headers, json=body)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def audio_transcript(db, test_project, tmp_path):
    return _transcript(db, test_project, media=_recording(db, test_project, tmp_path))


@pytest.fixture
def text_transcript(db, test_project):
    return _transcript(db, test_project, timed=False)


# --- create ----------------------------------------------------------------------------

class TestCreateClip:
    @needs_ffmpeg
    def test_from_turns_keeps_quote_verbatim_and_times_come_from_segments(
            self, client, researcher_headers, audio_transcript):
        c = _save(client, researcher_headers, audio_transcript.id, start_idx=1, end_idx=2, tags=["harga", "Harga", " "])
        assert c["quote_text"] == "Di warung dekat rumah, lebih praktis.\nSaya di minimarket, soalnya ada promo."
        assert c["speakers"] == ["R1", "R2"]
        assert (c["start_idx"], c["end_idx"]) == (1, 2)
        assert (c["start_sec"], c["end_sec"]) == (3.5, 14.5)          # 0.5 s padding either side
        assert c["duration_sec"] == 11.0
        assert c["has_media"] and c["media_kind"] == "audio"
        assert c["title"] == "Di warung dekat rumah, lebih praktis. Saya di…"
        assert c["tags"] == ["harga"]

    @needs_ffmpeg
    def test_padding_is_clamped_to_the_recording(self, client, researcher_headers, audio_transcript):
        first = _save(client, researcher_headers, audio_transcript.id, start_idx=0, end_idx=0)
        last = _save(client, researcher_headers, audio_transcript.id, start_idx=4, end_idx=4)
        assert first["start_sec"] == 0.0
        assert last["end_sec"] == 24.5 and last["start_sec"] == 17.5

    @needs_ffmpeg
    def test_from_evidence_citation_key(self, client, researcher_headers, audio_transcript):
        """Grid/chat citations are "<transcript_id>:<idx>" -> a single-turn clip."""
        tid, idx = f"{audio_transcript.id}:4".split(":")
        c = _save(client, researcher_headers, tid, start_idx=int(idx), end_idx=int(idx),
                  title="Harga", note="Soal harga")
        assert c["title"] == "Harga" and c["note"] == "Soal harga"
        assert c["quote_text"].startswith("Selisih lima ratus")

    @needs_ffmpeg
    def test_from_seconds(self, client, researcher_headers, audio_transcript):
        c = _save(client, researcher_headers, audio_transcript.id, start_sec=4, end_sec=9, title="Cut")
        assert (c["start_sec"], c["end_sec"]) == (4, 9)               # explicit times: no padding
        assert c["quote_text"].startswith("Di warung")
        assert c["speakers"] == ["R1"]

    @needs_ffmpeg
    def test_seconds_clamped_to_media_length(self, client, researcher_headers, audio_transcript):
        c = _save(client, researcher_headers, audio_transcript.id, start_sec=20, end_sec=99)
        assert c["end_sec"] == 26.0

    def test_text_transcript_gives_a_quote_clip(self, client, researcher_headers, text_transcript):
        c = _save(client, researcher_headers, text_transcript.id, start_idx=1, end_idx=1)
        assert c["has_media"] is False and c["media_kind"] is None
        assert c["quote_text"] == "Di warung dekat rumah, lebih praktis."
        assert c["duration_sec"] >= 3                                  # on-screen reading time in a reel
        assert client.get(f"/clips/{c['id']}/media", headers=researcher_headers).status_code == 404

    def test_seconds_need_a_recording(self, client, researcher_headers, text_transcript):
        r = client.post(f"/transcripts/{text_transcript.id}/clips", headers=researcher_headers,
                        json={"start_sec": 1, "end_sec": 5})
        assert r.status_code == 400

    @pytest.mark.parametrize("body", [
        {}, {"start_idx": 1, "start_sec": 2}, {"start_sec": 2}, {"start_idx": 3, "end_idx": 1},
        {"start_idx": 2, "end_idx": 99}])
    def test_bad_selection_rejected(self, client, researcher_headers, text_transcript, body):
        r = client.post(f"/transcripts/{text_transcript.id}/clips", headers=researcher_headers, json=body)
        assert r.status_code == 422

    def test_end_must_follow_start(self, client, researcher_headers, audio_transcript):
        r = client.post(f"/transcripts/{audio_transcript.id}/clips", headers=researcher_headers,
                        json={"start_sec": 9, "end_sec": 3})
        assert r.status_code == 422

    def test_speaker_labels_follow_the_speaker_panel(self, client, researcher_headers, db, test_project):
        t = _transcript(db, test_project, timed=False,
                        roles={"R1": {"role": "participant", "label": "Ibu Dewi"}})
        c = _save(client, researcher_headers, t.id, start_idx=1, end_idx=1)
        assert c["speakers"] == ["R1"] and c["speaker_labels"] == ["Ibu Dewi"]


# --- permissions ----------------------------------------------------------------------------

class TestPermissions:
    def test_viewer_reads_but_cannot_write(self, client, researcher_headers, viewer_headers, text_transcript, test_project):
        c = _save(client, researcher_headers, text_transcript.id, start_idx=1, end_idx=1)
        assert client.post(f"/transcripts/{text_transcript.id}/clips", headers=viewer_headers,
                           json={"start_idx": 0, "end_idx": 0}).status_code == 403
        assert client.patch(f"/clips/{c['id']}", headers=viewer_headers, json={"title": "x"}).status_code == 403
        assert client.delete(f"/clips/{c['id']}", headers=viewer_headers).status_code == 403
        assert client.post(f"/projects/{test_project.id}/reels", headers=viewer_headers,
                           json={"title": "r", "clip_ids": []}).status_code == 403
        listed = client.get(f"/projects/{test_project.id}/clips", headers=viewer_headers)
        assert listed.status_code == 200 and len(listed.json()) == 1
        assert client.get(f"/clips/{c['id']}", headers=viewer_headers).status_code == 200

    def test_other_org_sees_nothing(self, client, db, user_factory, researcher_headers, text_transcript, test_project):
        c = _save(client, researcher_headers, text_transcript.id, start_idx=1, end_idx=1)
        reel = client.post(f"/projects/{test_project.id}/reels", headers=researcher_headers,
                           json={"title": "R", "clip_ids": [c["id"]]}).json()
        h = _headers(user_factory.create(db))   # fresh org
        assert client.post(f"/transcripts/{text_transcript.id}/clips", headers=h,
                           json={"start_idx": 0, "end_idx": 0}).status_code == 404
        assert client.get(f"/projects/{test_project.id}/clips", headers=h).status_code == 404
        for method, url in [("get", f"/clips/{c['id']}"), ("get", f"/clips/{c['id']}/media"),
                            ("patch", f"/clips/{c['id']}"), ("delete", f"/clips/{c['id']}"),
                            ("get", f"/projects/{test_project.id}/reels"), ("get", f"/reels/{reel['id']}"),
                            ("patch", f"/reels/{reel['id']}"), ("delete", f"/reels/{reel['id']}"),
                            ("post", f"/reels/{reel['id']}/render"), ("get", f"/reels/{reel['id']}/download")]:
            r = getattr(client, method)(url, headers=h, **({"json": {}} if method == "patch" else {}))
            assert r.status_code == 404, (method, url, r.status_code)

    def test_reel_cannot_use_another_orgs_clip(self, client, db, user_factory, project_factory,
                                               researcher_headers, text_transcript, test_project):
        c = _save(client, researcher_headers, text_transcript.id, start_idx=1, end_idx=1)
        other_user = user_factory.create(db)
        other_project = project_factory.create(db, org=db.get(models.Org, other_user.org_id))
        r = client.post(f"/projects/{other_project.id}/reels", headers=_headers(other_user),
                        json={"title": "Steal", "clip_ids": [c["id"]]})
        assert r.status_code == 404

    def test_unauthenticated(self, client, text_transcript):
        assert client.post(f"/transcripts/{text_transcript.id}/clips", json={"start_idx": 0}).status_code in (401, 403)


# --- list / edit / delete ----------------------------------------------------------------------

class TestListEditDelete:
    def test_filters_and_newest_first(self, client, researcher_headers, text_transcript, db, test_project):
        other = _transcript(db, test_project, timed=False, title="IDI Bandung")
        a = _save(client, researcher_headers, text_transcript.id, start_idx=1, end_idx=1, tags=["harga"])
        b = _save(client, researcher_headers, text_transcript.id, start_idx=2, end_idx=2, tags=["promo"])
        c = _save(client, researcher_headers, other.id, start_idx=1, end_idx=1, tags=["harga"])
        url = f"/projects/{test_project.id}/clips"
        ids = lambda **p: [x["id"] for x in client.get(url, headers=researcher_headers, params=p).json()]  # noqa
        assert ids() == [c["id"], b["id"], a["id"]]
        assert ids(transcript_id=text_transcript.id) == [b["id"], a["id"]]
        assert sorted(ids(tag="HARGA")) == sorted([a["id"], c["id"]])
        assert ids(speaker="R2") == [b["id"]]
        assert ids(tag="harga", speaker="R2") == []

    def test_patch_title_note_tags(self, client, researcher_headers, text_transcript):
        c = _save(client, researcher_headers, text_transcript.id, start_idx=1, end_idx=1)
        r = client.patch(f"/clips/{c['id']}", headers=researcher_headers,
                         json={"title": "Warung", "note": "kunci", "tags": ["a", "b"]}).json()
        assert (r["title"], r["note"], r["tags"]) == ("Warung", "kunci", ["a", "b"])
        assert client.patch(f"/clips/{c['id']}", headers=researcher_headers, json={"title": "  "}).status_code in (400, 422)

    def test_delete_and_transcript_guard(self, client, researcher_headers, text_transcript, test_project):
        c = _save(client, researcher_headers, text_transcript.id, start_idx=1, end_idx=1)
        assert client.delete(f"/transcripts/{text_transcript.id}", headers=researcher_headers).status_code == 400
        assert client.delete(f"/clips/{c['id']}", headers=researcher_headers).json() == {"deleted": c["id"]}
        assert client.get(f"/projects/{test_project.id}/clips", headers=researcher_headers).json() == []
        assert client.delete(f"/clips/{c['id']}", headers=researcher_headers).status_code == 404


# --- clip media -----------------------------------------------------------------------------------

@needs_ffmpeg
class TestClipMedia:
    def test_audio_clip_is_cut_to_length_and_cached(self, client, researcher_headers, audio_transcript, db, tmp_path):
        c = _save(client, researcher_headers, audio_transcript.id, start_idx=1, end_idx=2)   # 3.5 .. 14.5
        r = client.get(f"/clips/{c['id']}/media", headers=researcher_headers)
        assert r.status_code == 200 and r.headers["content-type"].startswith("audio/")
        out = tmp_path / "out.m4a"
        out.write_bytes(r.content)
        assert _duration(out) == pytest.approx(11.0, abs=0.3)
        first = db.get(Clip, c["id"]).clip_media_id
        assert first
        client.get(f"/clips/{c['id']}/media", headers=researcher_headers)
        assert db.get(Clip, c["id"]).clip_media_id == first       # cached, not re-cut

    def test_range_requests_work(self, client, researcher_headers, audio_transcript):
        c = _save(client, researcher_headers, audio_transcript.id, start_idx=1, end_idx=1)
        r = client.get(f"/clips/{c['id']}/media", headers={**researcher_headers, "Range": "bytes=0-99"})
        assert r.status_code == 206 and len(r.content) == 100

    def test_viewer_can_watch(self, client, researcher_headers, viewer_headers, audio_transcript):
        c = _save(client, researcher_headers, audio_transcript.id, start_idx=1, end_idx=1)
        assert client.get(f"/clips/{c['id']}/media", headers=viewer_headers).status_code == 200

    def test_video_clip(self, client, researcher_headers, db, test_project, tmp_path):
        t = _transcript(db, test_project, media=_recording(db, test_project, tmp_path, kind="video"))
        c = _save(client, researcher_headers, t.id, start_sec=4, end_sec=9)
        r = client.get(f"/clips/{c['id']}/media", headers=researcher_headers)
        out = tmp_path / "out.mp4"
        out.write_bytes(r.content)
        info = ffmpeg.probe(str(out))
        assert r.headers["content-type"] == "video/mp4"
        assert info["has_video"] and info["has_audio"]
        assert info["duration"] == pytest.approx(5.0, abs=0.3)

    def test_missing_recording_is_a_readable_404(self, client, researcher_headers, audio_transcript, db):
        c = _save(client, researcher_headers, audio_transcript.id, start_idx=1, end_idx=1)
        media = db.get(models.MediaAsset, audio_transcript.source_media_id)
        os.remove(storage.local_path(media.storage_key))
        assert client.get(f"/clips/{c['id']}/media", headers=researcher_headers).status_code == 404


# --- reels ----------------------------------------------------------------------------------------------

def _reel(client, headers, project_id, clip_ids, title="Highlights"):
    r = client.post(f"/projects/{project_id}/reels", headers=headers, json={"title": title, "clip_ids": clip_ids})
    assert r.status_code == 200, r.text
    return r.json()


class TestReels:
    def _clips(self, client, headers, tid, n=3):
        return [_save(client, headers, tid, start_idx=i, end_idx=i)["id"] for i in range(n)]

    def test_order_is_kept_and_editable(self, client, researcher_headers, text_transcript, test_project):
        a, b, c = self._clips(client, researcher_headers, text_transcript.id)
        reel = _reel(client, researcher_headers, test_project.id, [c, a, b])
        assert [i["clip"]["id"] for i in reel["items"]] == [c, a, b]
        assert [i["position"] for i in reel["items"]] == [0, 1, 2]
        assert reel["status"] == "draft" and reel["clip_count"] == 3 and reel["duration_sec"] > 0

        moved = client.patch(f"/reels/{reel['id']}", headers=researcher_headers,
                             json={"clip_ids": [a, b, c]}).json()
        assert [i["clip"]["id"] for i in moved["items"]] == [a, b, c]
        shrunk = client.patch(f"/reels/{reel['id']}", headers=researcher_headers,
                              json={"title": "Final", "clip_ids": [b, a]}).json()
        assert shrunk["title"] == "Final" and [i["clip"]["id"] for i in shrunk["items"]] == [b, a]
        got = client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()
        assert [i["clip"]["id"] for i in got["items"]] == [b, a]
        listed = client.get(f"/projects/{test_project.id}/reels", headers=researcher_headers).json()
        assert listed[0]["clip_count"] == 2 and "items" not in listed[0]

    def test_unknown_clip_rejected(self, client, researcher_headers, text_transcript, test_project):
        a = self._clips(client, researcher_headers, text_transcript.id, 1)[0]
        r = client.post(f"/projects/{test_project.id}/reels", headers=researcher_headers,
                        json={"title": "x", "clip_ids": [a, "nope"]})
        assert r.status_code == 404

    def test_deleting_a_clip_removes_it_from_reels(self, client, researcher_headers, text_transcript, test_project):
        a, b = self._clips(client, researcher_headers, text_transcript.id, 2)
        reel = _reel(client, researcher_headers, test_project.id, [a, b])
        client.delete(f"/clips/{a}", headers=researcher_headers)
        got = client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()
        assert [i["clip"]["id"] for i in got["items"]] == [b]

    def test_delete_reel_keeps_clips(self, client, researcher_headers, text_transcript, test_project):
        a = self._clips(client, researcher_headers, text_transcript.id, 1)[0]
        reel = _reel(client, researcher_headers, test_project.id, [a])
        assert client.delete(f"/reels/{reel['id']}", headers=researcher_headers).json() == {"deleted": reel["id"]}
        assert client.get(f"/reels/{reel['id']}", headers=researcher_headers).status_code == 404
        assert len(client.get(f"/projects/{test_project.id}/clips", headers=researcher_headers).json()) == 1

    def test_render_needs_clips_and_download_needs_render(self, client, researcher_headers, test_project):
        reel = _reel(client, researcher_headers, test_project.id, [])
        assert client.post(f"/reels/{reel['id']}/render", headers=researcher_headers).status_code == 400
        assert client.get(f"/reels/{reel['id']}/download", headers=researcher_headers).status_code == 409


@needs_ffmpeg
class TestRender:
    def test_render_audio_and_quote_clips_into_one_mp4(self, client, researcher_headers, viewer_headers, audio_transcript,
                                                       text_transcript, test_project, eager_tasks, tmp_path):
        a = _save(client, researcher_headers, audio_transcript.id, start_idx=1, end_idx=1)    # 5 + 1 s
        b = _save(client, researcher_headers, audio_transcript.id, start_sec=10, end_sec=14)  # 4 s
        q = _save(client, researcher_headers, text_transcript.id, start_idx=2, end_idx=2)     # quote clip
        reel = _reel(client, researcher_headers, test_project.id, [a["id"], q["id"], b["id"]], title="Reel Teh")

        r = client.post(f"/reels/{reel['id']}/render", headers=researcher_headers)
        assert r.status_code == 200
        done = client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()
        assert done["status"] == "ready" and done["error"] is None and done["download_ready"]

        d = client.get(f"/reels/{reel['id']}/download", headers=viewer_headers)
        assert d.status_code == 200 and d.headers["content-type"] == "video/mp4"
        assert "Reel_Teh.mp4" in d.headers["content-disposition"]
        out = tmp_path / "reel.mp4"
        out.write_bytes(d.content)
        info = ffmpeg.probe(str(out))
        expected = 2.5 + a["duration_sec"] + q["duration_sec"] + b["duration_sec"]   # title card + clips
        assert info["has_video"] and info["has_audio"]
        assert info["duration"] == pytest.approx(expected, abs=1.0)

    def test_render_video_clip(self, client, researcher_headers, db, test_project, tmp_path, eager_tasks):
        t = _transcript(db, test_project, media=_recording(db, test_project, tmp_path, kind="video"))
        c = _save(client, researcher_headers, t.id, start_sec=2, end_sec=5)
        reel = _reel(client, researcher_headers, test_project.id, [c["id"]])
        client.post(f"/reels/{reel['id']}/render", headers=researcher_headers)
        assert client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()["status"] == "ready"

    def test_failure_is_readable_and_editing_resets_a_ready_reel(
            self, client, researcher_headers, audio_transcript, test_project, db, eager_tasks):
        c = _save(client, researcher_headers, audio_transcript.id, start_idx=1, end_idx=1)
        reel = _reel(client, researcher_headers, test_project.id, [c["id"]])
        media = db.get(models.MediaAsset, audio_transcript.source_media_id)
        backup = storage.local_path(media.storage_key) + ".bak"
        shutil.move(storage.local_path(media.storage_key), backup)
        try:
            client.post(f"/reels/{reel['id']}/render", headers=researcher_headers)
            got = client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()
            assert got["status"] == "failed" and "recording" in got["error"] and not got["download_ready"]
        finally:
            shutil.move(backup, storage.local_path(media.storage_key))

        client.post(f"/reels/{reel['id']}/render", headers=researcher_headers)
        assert client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()["status"] == "ready"
        client.patch(f"/reels/{reel['id']}", headers=researcher_headers, json={"title": "Renamed"})
        again = client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()
        assert again["status"] == "ready"                   # renaming keeps the render
        client.patch(f"/reels/{reel['id']}", headers=researcher_headers, json={"clip_ids": []})
        assert client.get(f"/reels/{reel['id']}", headers=researcher_headers).json()["status"] == "draft"

    def test_cannot_render_twice_at_once(self, client, researcher_headers, text_transcript, test_project, db, monkeypatch):
        from app import tasks
        monkeypatch.setattr(tasks.render_reel, "delay", lambda *_: None)   # stays "processing"
        c = _save(client, researcher_headers, text_transcript.id, start_idx=1, end_idx=1)
        reel = _reel(client, researcher_headers, test_project.id, [c["id"]])
        assert client.post(f"/reels/{reel['id']}/render", headers=researcher_headers).json()["status"] == "processing"
        assert client.post(f"/reels/{reel['id']}/render", headers=researcher_headers).status_code == 409
        assert client.patch(f"/reels/{reel['id']}", headers=researcher_headers, json={"title": "x"}).status_code == 409
