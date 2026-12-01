"""PII masking (UU PDP): detectors, placeholders, endpoints, and "mask before AI"."""

import pytest

from app.modules.analysis.engine import Turn
from app.modules.transcripts import pii
from app.modules.transcripts.pii import PiiContext, mask_text, mask_turns, mask_turns_for_ai


def m(text, names=(), terms=()):
    return mask_text(text, PiiContext(names, terms))


def types(text, **kw):
    return [f.type for f in m(text, **kw).findings]


# --- detectors ---------------------------------------------------------------------------

class TestDetectors:
    def test_email(self):
        r = m("Kirim ke sari.w+kerja@gmail.co.id ya")
        assert r.text == "Kirim ke [EMAIL] ya"

    @pytest.mark.parametrize("raw", [
        "0812-3456-7890", "0812 3456 7890", "081234567890", "+62 812 3456 7890", "+6281234567890",
        "62812.3456.7890", "0857-1234-5678", "(021) 555-1234", "021-555 1234"])
    def test_indonesian_phone_formats(self, raw):
        assert m(f"WA saya {raw} ya").text == "WA saya [TELEPON] ya"

    @pytest.mark.parametrize("text", [
        "Harganya Rp 15.000 per botol", "Rp 62.800.000 untuk sebulan", "Tahun 2023 sampai 2024",
        "Ada 12 orang, 3 kali seminggu", "Skor 0,85 dari 1", "sekitar 081 orang", "kode 62800"])
    def test_numbers_that_are_not_phones(self, text):
        assert m(text).findings == []

    def test_nik_needs_plausible_structure_or_keyword(self):
        assert m("NIK saya 3174012503900001").text == "NIK saya [NIK]"
        assert m("3174 0125 0390 0001").text == "[NIK]"
        # woman: day + 40
        assert m("3174016503900001").text == "[NIK]"
        # province 99 / month 13: not a NIK, not Luhn-valid either -> untouched
        assert m("9974012503900002").findings == []
        assert m("3174012513900001").findings == []
        # but an explicit KTP label is enough
        assert m("KTP: 9974012513900001").text == "KTP: [NIK]"

    def test_card_uses_luhn(self):
        assert m("kartu 4539 1488 0343 6467").text == "kartu [KARTU]"
        assert m("kartu 4539 1488 0343 6468").findings == []
        assert pii.luhn_ok("4539148803436467") and not pii.luhn_ok("4539148803436468")

    def test_npwp(self):
        assert m("NPWP 12.345.678.9-012.345").text == "NPWP [NPWP]"
        assert m("npwp: 123456789012345").text == "npwp: [NPWP]"

    def test_bank_account_only_with_a_cue(self):
        assert m("rekening BCA 1234567890").text == "rekening BCA [REKENING]"
        assert m("transfer ke Mandiri 123-456-7890").text == "transfer ke Mandiri [REKENING]"
        assert m("Saya punya 1234567890 hal").findings == []

    def test_street_address(self):
        r = m("Saya tinggal di Jl. Melati Raya No. 12, RT 03/RW 05, Kelurahan Menteng, Jakarta")
        assert r.text == "Saya tinggal di [ALAMAT], Jakarta"
        assert m("Jalan Kenanga Blok C3/12 Bandung").text == "[ALAMAT] Bandung"
        assert m("rumahnya RT 03 RW 05 deket situ").text == "rumahnya [ALAMAT] deket situ"

    def test_streets_without_house_details_and_cities_stay(self):
        for t in ("Macet banget di Jalan Sudirman", "Saya tinggal di Jakarta Selatan", "lewat jalan tol"):
            assert m(t).findings == [], t

    def test_plate_numbers(self):
        assert m("mobilnya B 1234 XYZ itu").text == "mobilnya [PLAT] itu"
        assert m("plat AB 12 CD").text == "plat [PLAT]"
        for t in ("isi 500 ML", "M 500 ML", "ukuran L 250 GR", "Q3 2024", "TV 4 K"):
            assert m(t).findings == [], t

    def test_date_of_birth_only_when_phrased_as_such(self):
        assert m("Saya lahir tanggal 12 Mei 1990").text == "Saya lahir tanggal [TGL_LAHIR]"
        assert m("Tgl lahir: 03/04/1985").text == "Tgl lahir: [TGL_LAHIR]"
        assert m("born on March 5, 1992").text == "born on [TGL_LAHIR]"
        assert m("Produk launching 12 Mei 1990 lalu").findings == []

    def test_precision_places_brands_and_bare_honorifics(self):
        text = "Bu, saya beli Teh Botol Sosro di Jakarta, Bandung dan Surabaya. Pak, terima kasih."
        assert m(text).findings == []
        assert m("Ibu Kota pindah ke Kalimantan").findings == []
        assert m("Terima kasih Bu. Kemarin saya ke pasar").findings == []


# --- names ---------------------------------------------------------------------------

class TestNames:
    def test_honorific_names_are_learned_and_numbered_consistently(self):
        ctx = PiiContext()
        a = mask_text("Menurut Bu Sari, harganya mahal. Pak Budi Santoso setuju.", ctx).text
        b = mask_text("Sari bilang ke Budi lagi, kata Bu Sari tadi.", ctx).text
        assert a == "Menurut Bu [NAMA_1], harganya mahal. Pak [NAMA_2] setuju."
        assert b == "[NAMA_1] bilang ke [NAMA_2] lagi, kata Bu [NAMA_1] tadi."

    def test_honorific_name_can_not_be_a_sentence_starter(self):
        assert m("Pak Terima kasih sudah datang").findings == []
        assert m("Mas Saya mau tanya").findings == []

    def test_speaker_names_and_project_terms(self):
        ctx = PiiContext(["Ibu Sari Wulandari", "Moderator", "R1"], ["PT Maju Jaya"])
        r = mask_text("Halo Sari Wulandari, kata Wulandari tadi dari pt maju jaya.", ctx)
        assert r.text == "Halo [NAMA_1], kata [NAMA_1] tadi dari [ISTILAH_1]."
        assert len(ctx.persons) == 1          # "Moderator"/"R1" are labels, not people

    def test_single_token_names_are_case_sensitive(self):
        assert m("budi daya ikan itu bagus", names=["Budi"]).findings == []
        assert m("Budi daya ikan", names=["Budi"]).text == "[NAMA_1] daya ikan"

    def test_pii_inside_an_address_is_one_finding(self):
        r = m("Jl. Budi Utomo No. 5", names=["Budi"])
        assert r.text == "[ALAMAT]" and [f.type for f in r.findings] == ["ALAMAT"]


# --- API shape ---------------------------------------------------------------------------

class TestMaskTurns:
    def test_same_turns_same_ids_masked_text(self):
        turns = [Turn("t1", 0, "MODERATOR", "researcher", "Halo Bu Sari", 0.0),
                 Turn("t1", 1, "Bu Sari", "participant", "WA saya 0812-1111-2222, Sari Wulandari", 5.0)]
        ctx = PiiContext(["Bu Sari"])
        out = mask_turns(turns, ctx)
        assert [t.key for t in out] == ["t1:0", "t1:1"]
        assert [t.speaker for t in out] == ["MODERATOR", "Bu Sari"]
        assert out[0].text == "Halo Bu [NAMA_1]"
        assert out[1].text == "WA saya [TELEPON], [NAMA_1] Wulandari"
        assert turns[1].text.startswith("WA saya 0812")          # input untouched (frozen dataclass)

    def test_findings_offsets_point_into_the_original(self):
        text = "Halo 0812-1111-2222 ok"
        f = m(text).findings[0]
        assert text[f.start:f.end] == f.original == "0812-1111-2222"

    def test_dict_turns(self):
        out = mask_turns([{"idx": 3, "text": "a@b.co"}], PiiContext())
        assert out == [{"idx": 3, "text": "[EMAIL]"}]


# --- endpoints ---------------------------------------------------------------------------

DIALOG = """MODERATOR: Selamat pagi Bu Sari, boleh perkenalan?
Ibu Sari: Saya Sari, tinggal di Jl. Melati No. 12, HP 0812-3456-7890.
R2: Kalau saya Budi, email budi@mail.com. Beli teh botol di Jakarta, Rp 15.000.
MODERATOR: Terima kasih Pak Budi."""


def _paste(client, headers, project_id, content=DIALOG):
    r = client.post(f"/projects/{project_id}/transcripts", headers=headers,
                    json={"title": "FGD", "method": "FGD", "content": content})
    assert r.status_code == 200
    return r.json()["id"]


class TestPiiEndpoints:
    def test_report_lists_findings_with_offsets_for_researchers(self, client, researcher_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id)
        rep = client.get(f"/transcripts/{tid}/pii", headers=researcher_headers).json()
        by = rep["summary"]["by_type"]
        assert by["TELEPON"] == 1 and by["EMAIL"] == 1 and by["ALAMAT"] == 1 and by["NAMA"] >= 4
        phone = next(f for f in rep["findings"] if f["type"] == "TELEPON")
        seg = client.get(f"/transcripts/{tid}", headers=researcher_headers).json()["segments"][phone["segment_idx"]]
        assert seg["text"][phone["start"]:phone["end"]] == phone["original"] == "0812-3456-7890"

    def test_report_is_not_for_viewers(self, client, researcher_headers, viewer_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id)
        assert client.get(f"/transcripts/{tid}/pii", headers=viewer_headers).status_code == 403

    def test_masked_view_anonymises_text_and_speakers(self, client, researcher_headers, viewer_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id)
        r = client.get(f"/transcripts/{tid}/masked", headers=viewer_headers)   # viewers may read masked
        assert r.status_code == 200
        body = r.json()
        assert [s["idx"] for s in body["segments"]] == [0, 1, 2, 3]
        assert [s["speaker"] for s in body["segments"]] == ["Moderator", "Participant 1", "Participant 2", "Moderator"]
        blob = " ".join(s["text"] for s in body["segments"])
        for leak in ("Sari", "Budi", "0812", "budi@mail.com", "Melati"):
            assert leak not in blob, leak
        assert "Jakarta" in blob and "Rp 15.000" in blob and "teh botol" in blob
        assert body["segments"][0]["text"] == "Selamat pagi Bu [NAMA_1], boleh perkenalan?"
        assert body["summary"]["total"] > 0

    def test_speaker_label_set_by_researcher_counts_as_name(self, client, researcher_headers, test_project):
        tid = _paste(client, researcher_headers, test_project.id,
                     content="MODERATOR: Halo\nR1: Aku Rina Putri dari Bandung\nMODERATOR: Oke")
        client.patch(f"/transcripts/{tid}/speakers", headers=researcher_headers,
                     json={"roles": {"R1": {"role": "participant", "label": "Rina Putri"}}})
        masked = client.get(f"/transcripts/{tid}/masked", headers=researcher_headers).json()
        assert masked["segments"][1]["text"] == "Aku [NAMA_1] dari Bandung"

    def test_project_terms_roundtrip_and_apply(self, client, researcher_headers, viewer_headers, test_project):
        pid = test_project.id
        assert client.get(f"/projects/{pid}/pii-terms", headers=researcher_headers).json()["terms"] == []
        r = client.put(f"/projects/{pid}/pii-terms", headers=researcher_headers,
                       json={"terms": [" Acme  Corp ", "acme corp", "", "X", "Proyek Garuda"]})
        assert r.json()["terms"] == ["Acme Corp", "Proyek Garuda"]
        assert client.put(f"/projects/{pid}/pii-terms", headers=viewer_headers,
                          json={"terms": ["a"]}).status_code == 403
        tid = _paste(client, researcher_headers, pid,
                     content="MODERATOR: Soal Proyek Garuda?\nR1: Acme Corp setuju\nMODERATOR: Oke")
        segs = client.get(f"/transcripts/{tid}/masked", headers=researcher_headers).json()["segments"]
        assert segs[0]["text"] == "Soal [ISTILAH_2]?" and segs[1]["text"] == "[ISTILAH_1] setuju"

    def test_other_org_cannot_read(self, client, researcher_headers, test_project, db, user_factory):
        from app import security
        tid = _paste(client, researcher_headers, test_project.id)
        outsider = {"Authorization": f"Bearer {security.create_token(user_factory.create(db, role='researcher').id)}"}
        assert client.get(f"/transcripts/{tid}/masked", headers=outsider).status_code == 404
        assert client.get(f"/projects/{test_project.id}/pii-terms", headers=outsider).status_code == 404


# --- mask before AI ---------------------------------------------------------------------------

class TestMaskForAi:
    @pytest.fixture
    def ai_on(self, monkeypatch):
        from app.config import settings
        monkeypatch.setattr(settings, "llm_provider", "gemini")
        monkeypatch.setattr(settings, "gemini_api_key", "dummy")
        monkeypatch.setattr(settings, "mask_pii_for_ai", True)

    def _transcript(self, client, headers, project_id, db):
        from app import models
        tid = _paste(client, headers, project_id)
        return db.get(models.Transcript, tid)

    def test_build_docs_wiring_masks_text_but_keeps_turn_ids(self, client, researcher_headers, test_project, db, ai_on):
        from app.modules.analysis.runner import build_docs
        t = self._transcript(client, researcher_headers, test_project.id, db)
        original = build_docs([t])[0].turns
        masked = mask_turns_for_ai(original, [t])
        assert [x.key for x in masked] == [x.key for x in original]
        assert [(x.speaker, x.role, x.start_sec) for x in masked] == [(x.speaker, x.role, x.start_sec) for x in original]
        blob = " ".join(x.text for x in masked)
        assert "0812" not in blob and "budi@mail.com" not in blob and "Sari" not in blob
        # quotes shown to users are read back by turn id from the stored transcript: still verbatim
        by_idx = {s.idx: s.text for s in t.segments}
        assert "0812-3456-7890" in by_idx[int(masked[1].key.split(":")[1])]

    def test_alias_speakers_is_opt_in(self, client, researcher_headers, test_project, db, ai_on):
        from app.modules.analysis.runner import build_docs
        t = self._transcript(client, researcher_headers, test_project.id, db)
        turns = build_docs([t])[0].turns
        assert [x.speaker for x in mask_turns_for_ai(turns, [t])] == [x.speaker for x in turns]
        aliased = mask_turns_for_ai(turns, [t], alias_speakers=True)
        assert [x.speaker for x in aliased] == ["Moderator", "Participant 1", "Participant 2", "Moderator"]

    def test_switched_off_or_no_ai_key_means_untouched(self, client, researcher_headers, test_project, db, monkeypatch, ai_on):
        from app.config import settings
        from app.modules.analysis.runner import build_docs
        t = self._transcript(client, researcher_headers, test_project.id, db)
        turns = build_docs([t])[0].turns
        monkeypatch.setattr(settings, "mask_pii_for_ai", False)
        assert mask_turns_for_ai(turns, [t]) == turns
        monkeypatch.setattr(settings, "mask_pii_for_ai", True)
        monkeypatch.setattr(settings, "gemini_api_key", "")
        assert mask_turns_for_ai(turns, [t]) == turns       # extractive mode: nothing leaves the server

    def test_project_terms_are_applied(self, client, researcher_headers, test_project, db, ai_on):
        from app.modules.analysis.runner import build_docs
        client.put(f"/projects/{test_project.id}/pii-terms", headers=researcher_headers, json={"terms": ["teh botol"]})
        t = self._transcript(client, researcher_headers, test_project.id, db)
        masked = mask_turns_for_ai(build_docs([t])[0].turns, [t])
        assert "teh botol" not in " ".join(x.text for x in masked)
