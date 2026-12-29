"""L7, bagian LangSmith: rekam agent L5 di R1042, lengkap dengan isi prompt-nya.

    python -m labs.fde.l7_langsmith --tiruan     # tes sambungan saja, LLM-nya pura-pura
    python -m labs.fde.l7_langsmith              # LLM asli (Gemini atau Claude)

Setelannya di labs/.env. Isi prompt KELUAR dari laptop, jadi data sintetis saja.
"""
import json
import logging
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client, traceable
from langsmith.anonymizer import create_anonymizer
from langsmith.run_trees import get_cached_client

from app.config import settings
from app.core.llm_providers import JsonReply, llm_for

from . import l5_langgraph

REPO = Path(__file__).resolve().parents[3]
SETELAN = REPO / "backend" / "labs" / ".env"
PENYEDIA = {"gemini": "google_genai", "claude": "anthropic"}       # nama yang dikenal LangSmith


def nyalakan() -> Client:
    load_dotenv(SETELAN)                                           # yang sudah di-export di terminal menang
    if os.getenv("LANGSMITH_TRACING", "").lower() != "true" or not os.getenv("LANGSMITH_API_KEY"):
        raise SystemExit(f"LangSmith belum menyala. Isi LANGSMITH_API_KEY di {SETELAN}")
    # Saat agent berhenti menunggu manusia, LangGraph mencatat traceback berisi path lengkap: nama akun dan nama folder.
    # Client ini dipakai bersama oleh LangGraph dan @traceable, jadi cukup disamarkan di satu tempat.
    return get_cached_client(anonymizer=create_anonymizer([
        {"pattern": re.compile(re.escape(str(REPO))), "replace": "<repo>"},
        {"pattern": re.compile(re.escape(str(Path.home()))), "replace": "<home>"}]))


class LLMTerekam:
    """Kembaran LLMTercatat di l7_jejak.py. Bedanya, di sini ISI prompt dan jawaban ikut terekam.

    LangGraph hanya merekam node. LLM di L5 dipanggil lewat llm_for(), jadi perlu dibungkus sendiri.
    """
    def __init__(self, llm):
        self.mode, self.model = llm.mode, llm.model
        self.complete = traceable(
            run_type="llm", name="llm.complete", process_inputs=_masuk, process_outputs=_keluar,
            metadata={"ls_provider": PENYEDIA.get(llm.mode, llm.mode), "ls_model_name": llm.model},
        )(lambda system, messages, schema: llm.complete(system, messages, schema))


def _masuk(x: dict) -> dict:
    return {"messages": [{"role": "system", "content": b.text} for b in x["system"]] + x["messages"], "schema": x["schema"]}


def _keluar(r: JsonReply) -> dict:                                 # JsonReply hanya punya token total
    return {"messages": [{"role": "assistant", "content": json.dumps(r.data, ensure_ascii=False)}],
            "usage_metadata": {"total_tokens": r.tokens}}


class Tiruan:
    """LLM pura-pura untuk mengetes sambungan. Jawabannya naskah tetap, tokennya nol."""
    mode = model = "tiruan"

    def __init__(self):
        self.naskah = [("cek_durasi", "cek lama wawancara", ""), ("cek_gps", "cek lokasi", ""),
                       ("selesai", "bukti cukup", "Durasi terlalu pendek dan GPS sama dengan wawancara lain.")]

    def complete(self, system, messages, schema):
        return JsonReply(dict(zip(("aksi", "alasan", "ringkasan"), self.naskah.pop(0))), 0)


class Keluhan(logging.Handler):
    """SDK mengirim di latar belakang dan tidak melempar error. Tampung keluhannya, supaya gagal tidak dikira berhasil."""
    def __init__(self):
        super().__init__(logging.WARNING)
        self.pesan: list[str] = []

    def emit(self, record):
        teks = record.getMessage()
        if re.search("fail|error|dropped|not tracing", teks, re.I):    # peringatan lain dari SDK tidak berarti gagal
            self.pesan.append(teks[:300])


def main() -> None:
    client = nyalakan()
    llm = Tiruan() if "--tiruan" in sys.argv else llm_for(settings, "analysis")
    if llm is None:
        raise SystemExit("Belum ada kunci LLM. Jalankan: set -a; source ../.env; set +a   (atau pakai --tiruan)")
    keluhan = Keluhan()
    logging.getLogger("langsmith").addHandler(keluhan)
    graf = l5_langgraph.bangun(LLMTerekam(llm))
    try:
        cfg, jeda = l5_langgraph.mulai(graf, "R1042")
        print("Sudah dicek :", ", ".join(jeda["aksi_dijalankan"]))
        print("Ringkasan   :", jeda["ringkasan"])
        jawab = input(f"{jeda['tanya']} [konfirmasi/tolak] ").strip() or "konfirmasi"
        l5_langgraph.lanjut(graf, cfg, jawab, "latihan L7", "latihan")
    finally:
        client.flush()                                             # tanpa ini, jejak terakhir bisa hilang saat program selesai
    if keluhan.pesan:
        raise SystemExit("BELUM MASUK ke LangSmith:\n- " + "\n- ".join(dict.fromkeys(keluhan.pesan))
                         + "\nCek kuncinya, region di LANGSMITH_ENDPOINT, dan apakah agent-nya sudah dibuat di LangSmith.")
    print(f"Terkirim. Buka {os.getenv('LANGSMITH_AGENT_ID') or os.getenv('LANGSMITH_PROJECT')} di LangSmith, thread {cfg['configurable']['thread_id']}.")


if __name__ == "__main__":
    main()
