"""Phase 1b — Google Meet / Zoom import (app/modules/integrations). Fakes only: no real network."""

from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from jose import jwt

from app import security
from app.config import settings
from app.modules.integrations import providers
from app.modules.integrations.connections import store_tokens
from app.modules.integrations.crypto import decrypt
from app.modules.integrations.models import OAuthConnection
from app.modules.integrations.providers.base import (
    DownloadedMedia, ProviderError, RecordingInfo, RecordingProvider, TokenSet,
    TranscriptData, parse_vtt,
)
from app.modules.integrations.providers.google_meet import GoogleMeetProvider
from app.modules.integrations.providers.zoom import ZoomProvider
from app.modules.integrations.repository import ConnectionRepository


# --- fixtures ---------------------------------------------------------------------------

@pytest.fixture
def configured(monkeypatch):
    for k, v in dict(google_client_id="gid", google_client_secret="gsecret",
                     zoom_client_id="zid", zoom_client_secret="zsecret").items():
        monkeypatch.setattr(settings, k, v)


class FakeProvider(RecordingProvider):
    """Stands in for Google/Zoom in service-level tests."""
    label = "Google"

    def __init__(self, name="google"):
        super().__init__(http=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
        self.name = name
        self.calls = []
        self.refresh_calls = 0
        self.download_error = None
        self.download_data = b"ID3fake-audio"

    def is_configured(self): return True
    def auth_url(self, state): return f"https://fake/auth?state={state}"

    def exchange_code(self, code):
        assert code == "the-code"
        return TokenSet("raw-access-token", "raw-refresh-token", 3600,
                        ["scope-a"], "researcher@example.com", "Res Earcher")

    def refresh(self, refresh_token):
        self.refresh_calls += 1
        assert refresh_token == "raw-refresh-token"
        return TokenSet("fresh-access-token", None, 3600)

    def list_recordings(self, access_token, days):
        self.calls.append(("list", access_token, days))
        return [RecordingInfo(id="rec1", title="Kickoff", has_recording=True)]

    def download_recording(self, access_token, recording_id, max_bytes):
        self.calls.append(("download", access_token, recording_id))
        if self.download_error:
            raise self.download_error
        return DownloadedMedia("kickoff.m4a", "audio/mp4", self.download_data, title="Kickoff call")

    def fetch_transcript(self, access_token, recording_id):
        self.calls.append(("transcript", access_token, recording_id))
        return TranscriptData("Meet 1", [
            {"speaker": "Dewi (host)", "start": 0.0, "end": 4.0, "text": "Selamat pagi, ceritakan soal teh botol."},
            {"speaker": "Budi", "start": 4.0, "end": 9.0, "text": "Saya biasa beli di warung."},
        ], language="id")


@pytest.fixture
def fake(monkeypatch, configured):
    fp = FakeProvider()
    monkeypatch.setattr(providers, "build_provider", lambda name: fp)
    return fp


def connect_user(db, user, provider="google", expires_in=3600):
    repo = ConnectionRepository(db, user.org_id)
    return store_tokens(repo, user.id, provider,
                        TokenSet("raw-access-token", "raw-refresh-token", expires_in, [], "a@b.c", "A B"))


def headers_for(user):
    return {"Authorization": f"Bearer {security.create_token(user.id)}"}


# --- status / connect / callback ---------------------------------------------------------

class TestStatus:
    def test_not_configured_is_a_normal_state(self, client, researcher_headers, monkeypatch):
        for k in ("google_client_id", "google_client_secret", "zoom_client_id", "zoom_client_secret"):
            monkeypatch.setattr(settings, k, "")
        r = client.get("/integrations", headers=researcher_headers)
        assert r.status_code == 200
        assert {s["provider"]: (s["configured"], s["connected"]) for s in r.json()} == {
            "google": (False, False), "zoom": (False, False)}

    def test_configured_then_connected(self, client, researcher_headers, test_researcher_user, db, configured):
        s = {x["provider"]: x for x in client.get("/integrations", headers=researcher_headers).json()}
        assert s["google"]["configured"] and not s["google"]["connected"]
        connect_user(db, test_researcher_user, "zoom")
        s = {x["provider"]: x for x in client.get("/integrations", headers=researcher_headers).json()}
        assert s["zoom"]["connected"] and s["zoom"]["account"] == "a@b.c"
        assert not s["google"]["connected"]

    def test_requires_auth(self, client):
        assert client.get("/integrations").status_code == 401


class TestConnect:
    def test_google_auth_url(self, client, researcher_headers, test_researcher_user, configured):
        url = client.get("/integrations/google/connect", headers=researcher_headers).json()["auth_url"]
        u, q = urlparse(url), parse_qs(urlparse(url).query)
        assert u.netloc == "accounts.google.com"
        assert q["client_id"] == ["gid"] and q["access_type"] == ["offline"] and q["prompt"] == ["consent"]
        scopes = q["scope"][0].split()
        assert "https://www.googleapis.com/auth/meetings.space.readonly" in scopes
        assert "https://www.googleapis.com/auth/drive.readonly" in scopes
        assert q["redirect_uri"] == ["http://localhost:8000/integrations/google/callback"]
        claims = jwt.decode(q["state"][0], settings.secret_key, algorithms=["HS256"])
        assert claims["sub"] == test_researcher_user.id and "exp" in claims

    def test_zoom_auth_url(self, client, researcher_headers, configured):
        q = parse_qs(urlparse(client.get("/integrations/zoom/connect", headers=researcher_headers)
                              .json()["auth_url"]).query)
        assert q["client_id"] == ["zid"] and q["response_type"] == ["code"] and q["state"]

    def test_not_configured_is_a_readable_error(self, client, researcher_headers, monkeypatch):
        monkeypatch.setattr(settings, "google_client_id", "")
        r = client.get("/integrations/google/connect", headers=researcher_headers)
        assert r.status_code == 400 and "not set up" in r.json()["detail"]

    def test_unknown_provider(self, client, researcher_headers):
        assert client.get("/integrations/teams/connect", headers=researcher_headers).status_code == 422


class TestCallback:
    def test_stores_encrypted_tokens_and_redirects(self, client, researcher_headers, test_researcher_user,
                                                   db, fake):
        url = client.get("/integrations/google/connect", headers=researcher_headers).json()["auth_url"]
        state = parse_qs(urlparse(url).query)["state"][0]
        r = client.get("/integrations/google/callback", params={"code": "the-code", "state": state},
                       follow_redirects=False)
        assert r.status_code in (302, 307)
        assert r.headers["location"] == f"{settings.frontend_url}/settings?connected=google"

        conn = db.query(OAuthConnection).filter_by(user_id=test_researcher_user.id, provider="google").one()
        assert "raw-access-token" not in conn.access_token_enc
        assert "raw-refresh-token" not in conn.refresh_token_enc
        assert decrypt(conn.access_token_enc) == "raw-access-token"
        assert decrypt(conn.refresh_token_enc) == "raw-refresh-token"
        assert conn.account_email == "researcher@example.com" and conn.org_id == test_researcher_user.org_id
        assert conn.expires_at > datetime.utcnow()

    def test_bad_state_redirects_with_error(self, client, fake):
        r = client.get("/integrations/google/callback", params={"code": "x", "state": "garbage"},
                       follow_redirects=False)
        assert "integration_error=" in r.headers["location"]

    def test_denied_by_user(self, client, fake):
        r = client.get("/integrations/zoom/callback", params={"error": "access_denied"}, follow_redirects=False)
        assert "integration_error=" in r.headers["location"]

    def test_disconnect(self, client, researcher_headers, test_researcher_user, db, configured):
        connect_user(db, test_researcher_user)
        assert client.delete("/integrations/google", headers=researcher_headers).status_code == 200
        s = {x["provider"]: x for x in client.get("/integrations", headers=researcher_headers).json()}
        assert not s["google"]["connected"]


# --- token refresh -----------------------------------------------------------------------

class TestRefresh:
    def test_expired_token_is_refreshed_before_use(self, client, researcher_headers, test_researcher_user, db, fake):
        conn = connect_user(db, test_researcher_user, expires_in=-10)
        r = client.get("/integrations/google/recordings", headers=researcher_headers)
        assert r.status_code == 200
        assert fake.refresh_calls == 1
        assert fake.calls[-1][:2] == ("list", "fresh-access-token")
        db.refresh(conn)
        assert decrypt(conn.access_token_enc) == "fresh-access-token"
        assert decrypt(conn.refresh_token_enc) == "raw-refresh-token"   # kept: Google sends it once
        assert conn.expires_at > datetime.utcnow()

    def test_valid_token_is_not_refreshed(self, client, researcher_headers, test_researcher_user, db, fake):
        connect_user(db, test_researcher_user)
        client.get("/integrations/google/recordings?days=7", headers=researcher_headers)
        assert fake.refresh_calls == 0 and fake.calls[-1] == ("list", "raw-access-token", 7)

    def test_revoked_refresh_token_says_reconnect(self, client, researcher_headers, test_researcher_user,
                                                   db, fake):
        connect_user(db, test_researcher_user, expires_in=-10)

        def boom(_): raise ProviderError("reconnect", "Google access was revoked or expired. Reconnect Google.")
        fake.refresh = boom
        r = client.get("/integrations/google/recordings", headers=researcher_headers)
        assert r.status_code == 400 and "Reconnect Google" in r.json()["detail"]

    def test_not_connected(self, client, researcher_headers, fake):
        r = client.get("/integrations/google/recordings", headers=researcher_headers)
        assert r.status_code == 400 and "Connect" in r.json()["detail"]


# --- provider adapters over a mock HTTP transport ------------------------------------------

def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def _json(data, status=200):
    return httpx.Response(status, json=data)


class TestGoogleAdapter:
    def test_list_recordings_normalised(self, configured):
        def handler(req: httpx.Request):
            assert req.headers["authorization"] == "Bearer tok"
            p = req.url.path
            if p == "/v2/conferenceRecords":
                assert 'start_time>="' in req.url.params["filter"]
                return _json({"conferenceRecords": [
                    {"name": "conferenceRecords/old", "startTime": "2026-11-01T09:00:00Z",
                     "endTime": "2026-11-01T09:30:00Z"},
                    {"name": "conferenceRecords/new", "startTime": "2026-11-20T09:00:00Z",
                     "endTime": "2026-11-20T10:00:00Z"}]})
            if p == "/v2/conferenceRecords/new/recordings":
                return _json({"recordings": [{"state": "FILE_GENERATED",
                                              "driveDestination": {"file": "files/DRIVE123"}}]})
            if p == "/v2/conferenceRecords/new/transcripts":
                return _json({"transcripts": [{"name": "conferenceRecords/new/transcripts/t1",
                                               "state": "FILE_GENERATED"}]})
            if p == "/v2/conferenceRecords/old/recordings":
                return _json({"recordings": [{"state": "ENDED"}]})
            if p == "/v2/conferenceRecords/old/transcripts":
                return httpx.Response(403, json={})
            raise AssertionError(p)

        items = GoogleMeetProvider(_client(handler)).list_recordings("tok", 30)
        assert [i.id for i in items] == ["new", "old"]
        new, old = items
        assert new.has_recording and new.has_transcript and not new.processing
        assert new.duration_sec == 3600 and new.start_time == datetime(2026, 11, 20, 9, 0)
        assert not old.has_recording and old.processing and not old.has_transcript

    def test_download_uses_drive_file(self, configured):
        seen = []

        def handler(req: httpx.Request):
            seen.append(str(req.url))
            p = req.url.path
            if p.endswith("/recordings"):
                return _json({"recordings": [{"state": "FILE_GENERATED",
                                              "driveDestination": {"file": "DRIVE123"}}]})
            if p == "/drive/v3/files/DRIVE123" and req.url.params.get("alt") == "media":
                return httpx.Response(200, content=b"VIDEO", headers={"content-type": "video/mp4"})
            if p == "/drive/v3/files/DRIVE123":
                return _json({"name": "Standup (2026-11-20).mp4", "mimeType": "video/mp4", "size": "5"})
            raise AssertionError(p)

        dl = GoogleMeetProvider(_client(handler)).download_recording("tok", "new", 1000)
        assert dl.data == b"VIDEO" and dl.filename.endswith(".mp4") and dl.title == "Standup (2026-11-20)"

    def test_download_too_large(self, configured):
        def handler(req):
            if req.url.path.endswith("/recordings"):
                return _json({"recordings": [{"state": "FILE_GENERATED", "driveDestination": {"file": "D"}}]})
            return _json({"name": "x.mp4", "size": "999999"})
        with pytest.raises(ProviderError) as e:
            GoogleMeetProvider(_client(handler)).download_recording("tok", "new", 10)
        assert e.value.kind == "too_large"

    def test_still_processing(self, configured):
        def handler(req):
            return _json({"recordings": [{"state": "ENDED"}]})
        with pytest.raises(ProviderError) as e:
            GoogleMeetProvider(_client(handler)).download_recording("tok", "new", 10)
        assert e.value.kind == "not_ready"

    def test_revoked_token_maps_to_reconnect(self, configured):
        with pytest.raises(ProviderError) as e:
            GoogleMeetProvider(_client(lambda r: httpx.Response(401, json={}))).list_recordings("tok", 7)
        assert e.value.kind == "reconnect" and "Reconnect Google" in e.value.message

    def test_transcript_entries_use_participant_names(self, configured):
        def handler(req: httpx.Request):
            p = req.url.path
            if p == "/v2/conferenceRecords/c1":
                return _json({"name": "conferenceRecords/c1", "startTime": "2026-11-20T09:00:00Z"})
            if p == "/v2/conferenceRecords/c1/transcripts":
                return _json({"transcripts": [{"name": "conferenceRecords/c1/transcripts/t1",
                                               "state": "FILE_GENERATED"}]})
            if p == "/v2/conferenceRecords/c1/participants":
                return _json({"participants": [
                    {"name": "conferenceRecords/c1/participants/p1", "signedinUser": {"displayName": "Dewi"}},
                    {"name": "conferenceRecords/c1/participants/p2", "anonymousUser": {"displayName": "Budi"}}]})
            if p == "/v2/conferenceRecords/c1/transcripts/t1/entries":
                return _json({"transcriptEntries": [
                    {"participant": "conferenceRecords/c1/participants/p1", "text": "Halo.",
                     "startTime": "2026-11-20T09:00:05Z", "endTime": "2026-11-20T09:00:07Z", "languageCode": "id"},
                    {"participant": "conferenceRecords/c1/participants/p1", "text": "Apa kabar?",
                     "startTime": "2026-11-20T09:00:08Z", "endTime": "2026-11-20T09:00:10Z"},
                    {"participant": "conferenceRecords/c1/participants/p2", "text": "Baik.",
                     "startTime": "2026-11-20T09:00:11Z", "endTime": "2026-11-20T09:00:12Z"}]})
            raise AssertionError(p)

        t = GoogleMeetProvider(_client(handler)).fetch_transcript("tok", "c1")
        assert [(s["speaker"], s["text"]) for s in t.segments] == [
            ("Dewi", "Halo. Apa kabar?"), ("Budi", "Baik.")]
        assert t.segments[0]["start"] == 5.0 and t.segments[0]["end"] == 10.0 and t.language == "id"


ZOOM_MEETING = {
    "uuid": "abc==", "id": 123, "topic": "FGD Jakarta", "start_time": "2026-11-25T03:00:00Z",
    "duration": 45, "total_size": 5000,
    "recording_files": [
        {"id": "f1", "file_type": "MP4", "file_extension": "MP4", "file_size": 4000, "status": "completed",
         "download_url": "https://zoom.us/rec/download/mp4"},
        {"id": "f2", "file_type": "M4A", "file_extension": "M4A", "file_size": 900, "status": "completed",
         "download_url": "https://zoom.us/rec/download/m4a"},
        {"id": "f3", "file_type": "TRANSCRIPT", "file_extension": "VTT", "file_size": 100, "status": "completed",
         "download_url": "https://zoom.us/rec/download/vtt"},
    ],
}
VTT = """WEBVTT

1
00:00:01.000 --> 00:00:04.500
Dewi Moderator: Selamat pagi semuanya.

2
00:00:04.500 --> 00:00:06.000
Dewi Moderator: Kita mulai ya.

3
00:00:07.000 --> 00:00:12.000
Budi: Pagi, saya Budi.
"""


class TestZoomAdapter:
    def test_list_normalised_prefers_m4a(self, configured):
        def handler(req: httpx.Request):
            assert req.url.path == "/v2/users/me/recordings"
            assert "from" in req.url.params and "to" in req.url.params
            return _json({"meetings": [ZOOM_MEETING]})
        items = ZoomProvider(_client(handler)).list_recordings("tok", 30)
        assert len(items) == 1
        r = items[0]
        assert (r.id, r.title, r.duration_sec) == ("abc==", "FGD Jakarta", 2700)
        assert r.has_recording and r.has_transcript and not r.processing
        assert r.size_bytes == 900                   # the audio-only file is what gets downloaded
        assert r.start_time == datetime(2026, 11, 25, 3, 0)

    def test_list_windows_of_30_days(self, configured):
        calls = []
        def handler(req):
            calls.append(dict(req.url.params))
            return _json({"meetings": []})
        ZoomProvider(_client(handler)).list_recordings("tok", 70)
        assert len(calls) == 3

    def test_download_prefers_audio_with_bearer(self, configured):
        def handler(req: httpx.Request):
            if req.url.path.startswith("/v2/meetings/"):
                return _json(ZOOM_MEETING)
            assert str(req.url) == "https://zoom.us/rec/download/m4a"
            assert req.headers["authorization"] == "Bearer tok"
            return httpx.Response(200, content=b"M4ABYTES")
        dl = ZoomProvider(_client(handler)).download_recording("tok", "abc==", 10_000)
        assert dl.data == b"M4ABYTES" and dl.filename == "FGD Jakarta.m4a" and dl.content_type == "audio/mp4"

    def test_uuid_with_slash_is_double_encoded(self, configured):
        seen = []
        def handler(req):
            seen.append(req.url.raw_path.decode())
            return _json({"recording_files": []})
        with pytest.raises(ProviderError):
            ZoomProvider(_client(handler)).download_recording("tok", "/ab//c", 100)
        assert "%252F" in seen[0]

    def test_transcript_vtt_to_speaker_turns(self, configured):
        def handler(req):
            if req.url.path.startswith("/v2/meetings/"):
                return _json(ZOOM_MEETING)
            return httpx.Response(200, content=VTT.encode())
        t = ZoomProvider(_client(handler)).fetch_transcript("tok", "abc==")
        assert [(s["speaker"], s["text"]) for s in t.segments] == [
            ("Dewi Moderator", "Selamat pagi semuanya. Kita mulai ya."), ("Budi", "Pagi, saya Budi.")]
        assert t.segments[0]["start"] == 1.0 and t.segments[0]["end"] == 6.0

    def test_processing_recording(self, configured):
        meeting = {**ZOOM_MEETING, "recording_files": [
            {"file_type": "MP4", "status": "processing", "download_url": "u", "file_size": 1}]}
        with pytest.raises(ProviderError) as e:
            ZoomProvider(_client(lambda r: _json(meeting))).download_recording("tok", "abc==", 10)
        assert e.value.kind == "not_ready"

    def test_refresh_replaces_rotated_token(self, configured):
        def handler(req: httpx.Request):
            if req.url.path == "/oauth/token":
                assert req.headers["authorization"].startswith("Basic ")
                return _json({"access_token": "new-a", "refresh_token": "new-r", "expires_in": 3600})
            return _json({"email": "z@x.com", "display_name": "Zed"})
        t = ZoomProvider(_client(handler)).refresh("old-r")
        assert (t.access_token, t.refresh_token, t.account_email) == ("new-a", "new-r", "z@x.com")


def test_parse_vtt_without_speaker_prefix():
    segs = parse_vtt("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nhello there\n")
    assert segs[0]["speaker"] == "Speaker" and segs[0]["text"] == "hello there"


# --- import into a project ----------------------------------------------------------------

def _import(client, headers, project_id, **body):
    payload = {"provider": "google", "recording_id": "rec1", "source": "recording", "language": "id"}
    payload.update(body)
    return client.post(f"/projects/{project_id}/imports", headers=headers, json=payload)


class TestImport:
    def test_recording_is_downloaded_and_transcribed(self, client, researcher_headers, test_researcher_user,
                                                     test_project, db, fake, eager_tasks):
        connect_user(db, test_researcher_user)
        r = _import(client, researcher_headers, test_project.id)
        assert r.status_code == 200, r.text
        detail = client.get(f"/transcripts/{r.json()['id']}", headers=researcher_headers).json()
        assert detail["transcription_status"] == "done"            # mock ASR ran on the downloaded file
        assert detail["title"] == "Kickoff call" and detail["language"] == "id"
        assert detail["media"]["kind"] == "audio" and detail["media"]["filename"] == "kickoff.m4a"
        assert len(detail["segments"]) >= 2
        assert fake.calls[0] == ("download", "raw-access-token", "rec1")
        assert client.get(f"/transcripts/{detail['id']}/media", headers=researcher_headers).content == b"ID3fake-audio"

    def test_explicit_title_wins(self, client, researcher_headers, test_researcher_user, test_project, db,
                                fake, eager_tasks):
        connect_user(db, test_researcher_user)
        r = _import(client, researcher_headers, test_project.id, title="My own title")
        assert client.get(f"/transcripts/{r.json()['id']}", headers=researcher_headers).json()["title"] == "My own title"

    def test_recording_is_queued(self, client, researcher_headers, test_researcher_user, test_project, db,
                                 fake, monkeypatch):
        """Without a worker the interview shows as queued, not failed."""
        from app.modules.integrations import tasks
        queued = []
        monkeypatch.setattr(tasks.import_meeting_recording, "delay", lambda *a: queued.append(a))
        connect_user(db, test_researcher_user)
        r = _import(client, researcher_headers, test_project.id)
        assert r.status_code == 200 and r.json()["transcription_status"] == "pending"
        assert queued and queued[0][0] == r.json()["id"]

    def test_download_failure_is_shown_on_the_interview(self, client, researcher_headers, test_researcher_user,
                                                        test_project, db, fake, eager_tasks):
        connect_user(db, test_researcher_user)
        fake.download_error = ProviderError("not_ready", "Google is still processing this recording. Try again in a few minutes.")
        r = _import(client, researcher_headers, test_project.id)
        t = client.get(f"/transcripts/{r.json()['id']}", headers=researcher_headers).json()
        assert t["transcription_status"] == "error" and "still processing" in t["transcription_error"]
        assert t["media"] is None

    def test_transcript_creates_speaker_turns(self, client, researcher_headers, test_researcher_user,
                                              test_project, db, fake):
        connect_user(db, test_researcher_user)
        r = _import(client, researcher_headers, test_project.id, source="transcript", title="Meet FGD")
        assert r.status_code == 200, r.text
        d = client.get(f"/transcripts/{r.json()['id']}", headers=researcher_headers).json()
        assert d["title"] == "Meet FGD" and d["language"] == "id"
        assert [(s["speaker"], s["start_sec"]) for s in d["segments"]] == [("Dewi (host)", 0.0), ("Budi", 4.0)]
        assert {s["speaker"] for s in d["speakers"]} == {"Dewi (host)", "Budi"}
        assert "Budi: Saya biasa beli di warung." in d["content"]

    def test_provider_errors_are_readable(self, client, researcher_headers, test_researcher_user, test_project,
                                          db, fake):
        connect_user(db, test_researcher_user)

        def revoked(*a): raise ProviderError("reconnect", "Your Google connection expired. Reconnect Google.")
        fake.fetch_transcript = revoked
        r = _import(client, researcher_headers, test_project.id, source="transcript")
        assert r.status_code == 400 and "Reconnect Google" in r.json()["detail"]

        def big(*a): raise ProviderError("too_large", "The recording is larger than 500 MB.")
        fake.fetch_transcript = big
        assert _import(client, researcher_headers, test_project.id, source="transcript").status_code == 413

    def test_requires_connection(self, client, researcher_headers, test_project, fake):
        r = _import(client, researcher_headers, test_project.id)
        assert r.status_code == 400 and "Connect" in r.json()["detail"]

    def test_viewer_cannot_import(self, client, viewer_headers, test_project, fake):
        assert _import(client, viewer_headers, test_project.id).status_code == 403


class TestTenancy:
    def test_other_org_cannot_use_a_connection_or_project(self, client, researcher_headers, test_researcher_user,
                                                          test_project, db, fake, user_factory, org_factory):
        connect_user(db, test_researcher_user)
        outsider = user_factory.create(db, org=org_factory.create(db), role="researcher")
        h = headers_for(outsider)

        status = {x["provider"]: x for x in client.get("/integrations", headers=h).json()}
        assert not status["google"]["connected"]
        assert client.get("/integrations/google/recordings", headers=h).status_code == 400   # not connected
        assert _import(client, h, test_project.id).status_code == 404                        # not their project

    def test_same_org_colleague_does_not_share_the_connection(self, client, test_researcher_user, test_admin_user,
                                                              db, fake, test_project, admin_headers):
        connect_user(db, test_researcher_user)
        assert client.get("/integrations/google/recordings", headers=admin_headers).status_code == 400
        assert _import(client, admin_headers, test_project.id).status_code == 400

    def test_state_for_another_provider_is_rejected(self, client, researcher_headers, fake):
        url = client.get("/integrations/google/connect", headers=researcher_headers).json()["auth_url"]
        state = parse_qs(urlparse(url).query)["state"][0]
        r = client.get("/integrations/zoom/callback", params={"code": "the-code", "state": state},
                       follow_redirects=False)
        assert "integration_error=" in r.headers["location"]
