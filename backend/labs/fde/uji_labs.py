"""Uji semua lab TANPA API key: model diganti aktor yang membaca naskah.

Namanya sengaja bukan test_*.py, supaya suite utama (python -m pytest) tidak ikut mengambilnya.
"""
import os

import numpy as np
import pytest

from app.core.llm_providers import JsonReply

from . import l1_llm, l3_rag, l4_agent, l5_langgraph, l6_evals
from .data import flags, kunci, wawancara

R1042 = next(w for w in wawancara() if w.external_id == "R1042")


class Aktor:
    mode, model = "gemini", "aktor"

    def __init__(self, *naskah): self.naskah, self.n = list(naskah), 0
    def complete(self, system, messages, schema):
        self.n += 1
        x = self.naskah.pop(0) if len(self.naskah) > 1 else self.naskah[0]
        if isinstance(x, Exception): raise x
        return JsonReply(x, 10)


def aksi(a, ringkasan=""): return {"aksi": a, "alasan": "uji", "ringkasan": ringkasan}


def test_detektor_cocok_kunci():
    f = flags(); assert {i: {x["check"] for x in f[i]} for i in f} == kunci()


def test_l1_bukti_ngarang_ditolak():
    ok = {"status": "curiga", "alasan": ["pendek"], "bukti": [{"kolom": "durasi_detik", "nilai": "102"}]}
    assert l1_llm.nilai(Aktor(ok), R1042)[0]["status"] == "curiga"
    with pytest.raises(ValueError, match="ngarang"):
        l1_llm.nilai(Aktor({**ok, "bukti": [{"kolom": "durasi_detik", "nilai": "900"}]}), R1042)


@pytest.mark.parametrize("kolom, nilai, jujur", [
    ("ada_audio", "false", True), ("ada_audio", "true", False),
    ("durasi_detik", "102", True), ("durasi_detik", "90", False),
    ("q9_brand_word", "bagus", True), ("q9_brand_word", "BAGUS", False)])
def test_l1_bukti_dicocokkan_dengan_tulisan_yang_dilihat_llm(kolom, nilai, jujur):
    hasil = {"status": "curiga", "alasan": ["uji"], "bukti": [{"kolom": kolom, "nilai": nilai}]}
    if jujur:
        assert l1_llm.periksa(hasil, R1042) == hasil
    else:
        with pytest.raises(ValueError, match="ngarang"):
            l1_llm.periksa(hasil, R1042)


def test_l3_vektor_dan_pencarian():
    ps = l3_rag.potong(); V = l3_rag.embed_kata([p.teks for p in ps])
    assert np.allclose(np.linalg.norm(V, axis=1), 1, atol=1e-4)
    manual = [p.teks for _, p in l3_rag.cari("ISO 20252 audit report reason", ps, V, l3_rag.embed_kata)]
    llama = l3_rag.indeks_llama(ps, l3_rag.embed_kata).as_retriever(similarity_top_k=4).retrieve("ISO 20252 audit report reason")
    assert [n.node.get_content(metadata_mode="none") for n in llama][0] == manual[0]


@pytest.mark.skipif(not os.getenv("LAB_PG_URL"), reason="set LAB_PG_URL untuk uji pgvector")
def test_l3_pgvector_sama_dengan_manual():
    url = os.environ["LAB_PG_URL"]; ps = l3_rag.potong(); V = l3_rag.embed_kata([p.teks for p in ps]); q = "speeder threshold duration"
    l3_rag.simpan_pg(url, ps, V)
    assert l3_rag.cari_pg(url, q, l3_rag.embed_kata)[0][2] == l3_rag.cari(q, ps, V, l3_rag.embed_kata)[0][1].judul


def test_l4_jalan_normal_dan_pagar():
    h = l4_agent.agen(Aktor(aksi("cek_durasi"), aksi("cek_gps"), aksi("selesai", "3 bukti")), "R1042")
    assert h["status"] == "siap_direview" and [x["aksi"] for x in h["log"]] == ["cek_durasi", "cek_gps"]
    assert h["log"][1]["hasil"]["flag"][0]["check"] == "gps_identical"
    assert l4_agent.agen(Aktor(aksi("cek_gps")), "R1042")["status"] == "berhenti_macet"
    semua = Aktor(*[aksi(a) for a in l4_agent.KELOMPOK])
    assert l4_agent.agen(semua, "R1042")["status"] == "berhenti_batas_langkah" and semua.n == 5


def test_l5_jeda_lalu_lanjut():
    g = l5_langgraph.bangun(Aktor(aksi("cek_durasi"), aksi("selesai", "durasi 102 detik")))
    cfg, jeda = l5_langgraph.mulai(g, "R1042")
    assert jeda["aksi_dijalankan"] == ["cek_durasi"] and g.get_state(cfg).next == ("manusia",)
    akhir = l5_langgraph.lanjut(g, cfg, "konfirmasi", "GPS dan jawaban identik", "qc.officer")
    assert akhir["keputusan"]["oleh"] == "qc.officer" and g.get_state(cfg).next == ()


def test_l5_model_bandel_tetap_berhenti():
    g = l5_langgraph.bangun(Aktor(aksi("cek_gps"))); _, jeda = l5_langgraph.mulai(g, "R1042")
    assert jeda["aksi_dijalankan"] == ["cek_gps"]


def test_l6_robot_malas_ketahuan():
    m = l6_evals.nilai_ujian({i: False for i in l6_evals.PALSU}, l6_evals.PALSU)
    assert m["akurasi"] > .7 and m["recall"] == 0


def test_l7_trace_tidak_bocor():
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from . import l7_jejak
    ex = InMemorySpanExporter(); l7_jejak.pasang(ex)
    l4_agent.agen(l7_jejak.LLMTercatat(Aktor(aksi("cek_gps"), aksi("selesai", "ok"))), "R1042")
    assert [s.attributes["token"] for s in ex.get_finished_spans()] == [10, 10]
    with pytest.raises(ValueError):
        with l7_jejak.jejak("x", jawaban="terjangkau"): pass


def test_l7_langsmith_prompt_terekam_dan_path_disamarkan(monkeypatch):
    """Tanpa internet: client-nya memakai sesi HTTP palsu, lalu isi kirimannya diperiksa."""
    from unittest.mock import MagicMock
    from langsmith import run_trees, tracing_context, utils
    from . import l7_langsmith
    monkeypatch.setattr(l7_langsmith, "load_dotenv", lambda *_: None)          # jangan pernah membaca labs/.env asli
    for k in ("PROJECT", "WORKSPACE_ID", "HIDE_INPUTS", "HIDE_OUTPUTS"): monkeypatch.delenv(f"LANGSMITH_{k}", raising=False)
    for k, v in {"TRACING": "true", "API_KEY": "palsu", "ENDPOINT": "https://langsmith.test", "AGENT_ID": "my-agent",
                 "AGENT_ENVIRONMENT": "local"}.items(): monkeypatch.setenv(f"LANGSMITH_{k}", v)
    monkeypatch.setattr(run_trees, "_CLIENT", None); utils.get_env_var.cache_clear()
    sesi = MagicMock(); asli = l7_langsmith.get_cached_client
    monkeypatch.setattr(l7_langsmith, "get_cached_client", lambda **kw: asli(session=sesi, auto_batch_tracing=False, info={}, **kw))
    try:
        l7_langsmith.nyalakan()
        with tracing_context(enabled=True):
            g = l5_langgraph.bangun(l7_langsmith.LLMTerekam(Aktor(aksi("cek_gps"), aksi("selesai", "ok"))))
            l5_langgraph.lanjut(g, l5_langgraph.mulai(g, "R1042")[0], "konfirmasi", "uji", "latihan")
    finally:
        utils.get_env_var.cache_clear()
    kirim = b"\n".join(c.kwargs["data"] for c in sesi.request.call_args_list if c.kwargs.get("data")).decode()
    assert '"run_type":"llm"' in kirim and "Kamu asisten QC survei" in kirim and '"total_tokens":10' in kirim
    assert "<repo>" in kirim and str(l7_langsmith.REPO) not in kirim and str(l7_langsmith.Path.home()) not in kirim


def test_l8_api():
    from fastapi.testclient import TestClient
    from app.core.llm_providers import LLMError
    from . import l8_api
    c = TestClient(l8_api.app); pakai = lambda *n: l8_api.app.dependency_overrides.update({l8_api.get_llm: lambda: Aktor(*n)})
    pakai(aksi("cek_gps"), aksi("selesai", "GPS sama di 8 wawancara")); r = c.post("/labs/ringkasan/R1042")
    assert r.status_code == 200 and r.json()["perlu_manusia"] is True and r.json()["langkah"] == 1
    assert c.post("/labs/ringkasan/R9999").status_code == 404
    pakai(LLMError("jawaban terpotong")); assert c.post("/labs/ringkasan/R1042").status_code == 502


def test_l2_langchain():
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage
    from . import l2_langchain

    class Palsu(GenericFakeChatModel):
        def bind_tools(self, tools, **kw): return self
    p = {"status": "curiga", "alasan": ["pendek"], "bukti": [{"kolom": "durasi_detik", "nilai": "102"}]}
    m = Palsu(messages=iter([AIMessage("", tool_calls=[{"name": "Penilaian", "args": p, "id": "1"}])]))
    assert l2_langchain.nilai(m, R1042)["status"] == "curiga"
    m = Palsu(messages=iter([AIMessage("", tool_calls=[{"name": "lihat_flag", "args": {"external_id": "R1042"}, "id": "1"}]), AIMessage("Karena GPS identik.")]))
    pesan = l2_langchain.agen(m).invoke({"messages": [("human", "Kenapa R1042?")]})["messages"]
    assert "gps_identical" in pesan[-2].text and pesan[-1].text == "Karena GPS identik."
    bandel = Palsu(messages=(AIMessage("", tool_calls=[{"name": "lihat_flag", "args": {"external_id": "R1042"}, "id": str(i)}]) for i in range(99)))
    assert sum(x.type == "ai" for x in l2_langchain.agen(bandel).invoke({"messages": [("human", "x")]})["messages"]) <= 6
