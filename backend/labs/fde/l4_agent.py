"""L4: tools + agent loop, rakit manual. Robo MEMILIH, kode kita MENJALANKAN."""
import json

from app.core.llm_providers import SystemBlock

from .data import flags, wawancara

KELOMPOK = {"cek_durasi": {"speeder", "too_long"}, "cek_gps": {"gps_out_of_area", "gps_identical"},
            "cek_jawaban": {"straightlining", "duplicate_openend", "eligibility"},
            "cek_jadwal": {"cadence_impossible"}, "cek_audio": {"audio_presence"}}
MAKS_LANGKAH = 5
AKSI = {
    "type": "object",
    "properties": {"aksi": {"type": "string", "enum": [*KELOMPOK, "selesai"]},
                   "alasan": {"type": "string"}, "ringkasan": {"type": "string"}},
    "required": ["aksi", "alasan", "ringkasan"], "additionalProperties": False,
}
SISTEM = ("Kamu asisten QC survei. Pilih SATU aksi berikutnya. Jangan ulangi aksi yang sudah ada di log. "
          "Kalau bukti cukup, pilih 'selesai' dan isi ringkasan untuk reviewer. Kamu tidak memutuskan tolak atau terima.")


def jalankan(aksi: str, external_id: str) -> dict:
    """Tool = kode biasa: pasti, murah, bisa dites. Tidak ada LLM di sini."""
    iv = next(w for w in wawancara() if w.external_id == external_id)
    kena = [f for f in flags()[external_id] if f["check"] in KELOMPOK[aksi]]
    dasar = {"cek_durasi": {"durasi_detik": iv.duration_sec}, "cek_gps": {"gps": [iv.gps_lat, iv.gps_lng]},
             "cek_audio": {"ada_audio": bool(iv.audio_ref)}}.get(aksi, {})
    return {**dasar, "flag": [{"check": f["check"], "severity": f["severity"], "detail": f["detail"]} for f in kena]}


def pilih(llm, external_id: str, log: list[dict]) -> dict:
    isi = json.dumps({"wawancara": external_id, "log": log}, ensure_ascii=False, default=str)
    return llm.complete([SystemBlock(SISTEM)], [{"role": "user", "content": isi}], AKSI).data


def agen(llm, external_id: str) -> dict:
    log: list[dict] = []
    for langkah in range(1, MAKS_LANGKAH + 1):
        p = pilih(llm, external_id, log)
        if p["aksi"] == "selesai":
            return {"status": "siap_direview", "ringkasan": p["ringkasan"], "log": log}
        if p["aksi"] not in KELOMPOK or p["aksi"] in {x["aksi"] for x in log}:
            return {"status": "berhenti_macet", "ringkasan": "", "log": log}
        log.append({"langkah": langkah, "aksi": p["aksi"], "alasan": p["alasan"], "hasil": jalankan(p["aksi"], external_id)})
    return {"status": "berhenti_batas_langkah", "ringkasan": "", "log": log}
