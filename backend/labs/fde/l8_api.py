"""L8: bungkus agent jadi API. Yang diuji di sini: batas, error, dan izin, bukan kepintaran model."""
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.core.llm_providers import friendly_llm_error, llm_for

from .data import flags
from .l4_agent import agen

app = FastAPI(title="Lab FDE")


class Ringkasan(BaseModel):
    external_id: str
    status: str
    ringkasan: str
    langkah: int
    perlu_manusia: bool = True          # kontrak: API ini tidak pernah memutuskan tolak atau terima


def get_llm():
    llm = llm_for(settings, "analysis")
    if llm is None:
        raise HTTPException(503, "LLM belum dikonfigurasi")
    return llm


@app.post("/labs/ringkasan/{external_id}", response_model=Ringkasan)
def ringkasan(external_id: str, llm=Depends(get_llm)) -> Ringkasan:
    if external_id not in flags():
        raise HTTPException(404, "wawancara tidak ditemukan")
    try:
        h = agen(llm, external_id)
    except Exception as e:              # provider mati tidak boleh jadi 500 tanpa penjelasan
        raise HTTPException(502, friendly_llm_error(e)) from e
    return Ringkasan(external_id=external_id, status=h["status"], ringkasan=h["ringkasan"], langkah=len(h["log"]))
