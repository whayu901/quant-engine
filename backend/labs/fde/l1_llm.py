"""L1: panggil LLM TANPA framework. Keluarannya JSON, lalu kode kita yang memeriksa."""
import json
import sys

from app.config import settings
from app.core.llm_providers import SystemBlock, llm_for

from .data import wawancara

SKEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["aman", "curiga"]},
        "alasan": {"type": "array", "items": {"type": "string"}},
        "bukti": {"type": "array", "items": {
            "type": "object",
            "properties": {"kolom": {"type": "string"}, "nilai": {"type": "string"}},
            "required": ["kolom", "nilai"], "additionalProperties": False}},
    },
    "required": ["status", "alasan", "bukti"], "additionalProperties": False,
}
SISTEM = ("Kamu pemeriksa kualitas survei tatap muka. Nilai SATU wawancara, hanya dari data yang diberikan. "
          "Tiap alasan wajib punya bukti: nama kolom dan nilainya, disalin persis. Kalau data tidak cukup, tulis itu.")


def fakta(iv) -> dict:
    return {"external_id": iv.external_id, "durasi_detik": iv.duration_sec, "gps": f"{iv.gps_lat},{iv.gps_lng}",
            "ada_audio": bool(iv.audio_ref), **iv.answers}


def tulisan(v) -> str:
    """Nilai seperti yang DILIHAT LLM di JSON: False tertulis false. str() akan menulisnya False."""
    return v if isinstance(v, str) else json.dumps(v)


def periksa(hasil: dict, iv) -> dict:
    """Skema menjamin BENTUK. Fungsi ini menjaga ISI: bukti yang tidak ada di data ditolak."""
    f = fakta(iv)
    for b in hasil["bukti"]:
        if b["kolom"] not in f or tulisan(f[b["kolom"]]) != b["nilai"]:
            raise ValueError(f"bukti ngarang di {iv.external_id}: {b}")
    return hasil


def nilai(llm, iv) -> tuple[dict, int]:
    r = llm.complete([SystemBlock(SISTEM)],
                     [{"role": "user", "content": json.dumps(fakta(iv), ensure_ascii=False)}], SKEMA)
    return periksa(r.data, iv), r.tokens


if __name__ == "__main__":
    llm = llm_for(settings, "analysis") or sys.exit("Isi LLM_PROVIDER dan API key di .env dulu.")
    for iv in [w for w in wawancara() if w.external_id in {"R1001", "R1042"}]:
        print(iv.external_id, *nilai(llm, iv))
