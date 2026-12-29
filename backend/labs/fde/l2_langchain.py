"""L2: pekerjaan yang sama dengan L1, sekarang lewat LangChain."""
import json
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.chat_models import init_chat_model
from langchain.tools import tool
from pydantic import BaseModel

from app.config import settings

from .data import flags, wawancara
from .l1_llm import SISTEM, fakta, periksa


class Bukti(BaseModel):
    kolom: str
    nilai: str


class Penilaian(BaseModel):
    status: Literal["aman", "curiga"]
    alasan: list[str]
    bukti: list[Bukti]


def model():
    return init_chat_model(settings.gemini_model, model_provider="google_genai", api_key=settings.gemini_api_key)


def nilai(m, iv) -> dict:                       # 1) structured output
    p = m.with_structured_output(Penilaian).invoke(
        [("system", SISTEM), ("human", json.dumps(fakta(iv), ensure_ascii=False))])
    return periksa(p.model_dump(), iv)


@tool                                            # 2) tool: docstring-nya dibaca model
def lihat_flag(external_id: str) -> str:
    """Ambil hasil detektor QC untuk satu wawancara, misalnya R1042."""
    f = flags().get(external_id)
    return json.dumps([x["check"] for x in f]) if f is not None else "wawancara tidak ditemukan"


def agen(m):                                     # 3) agent siap pakai, dengan pagar
    return create_agent(m, tools=[lihat_flag], system_prompt="Jawab hanya dari hasil tool.",
                        middleware=[ModelCallLimitMiddleware(run_limit=5)])


if __name__ == "__main__":
    m = model()
    print(nilai(m, next(w for w in wawancara() if w.external_id == "R1042")))
    print(agen(m).invoke({"messages": [("human", "Kenapa R1042 ditandai?")]})["messages"][-1].text)
