"""L5: agent L4 yang sama di LangGraph: state, cabang, batas langkah, dan jeda untuk manusia."""
import operator
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .l4_agent import MAKS_LANGKAH, jalankan, pilih


class State(TypedDict, total=False):
    external_id: str
    log: Annotated[list[dict], operator.add]     # tiap node MENAMBAH log, bukan menimpa
    aksi: str
    alasan: str
    ringkasan: str
    keputusan: dict


def bangun(llm, simpanan=None):
    def n_pilih(s: State) -> dict:
        p = pilih(llm, s["external_id"], s.get("log", []))
        return {"aksi": p["aksi"], "alasan": p["alasan"], "ringkasan": p["ringkasan"]}

    def n_jalankan(s: State) -> dict:
        return {"log": [{"aksi": s["aksi"], "alasan": s["alasan"], "hasil": jalankan(s["aksi"], s["external_id"])}]}

    def n_manusia(s: State) -> dict:
        # Node ini DIULANG dari atas saat dilanjutkan. Jangan taruh efek samping sebelum interrupt().
        jawab = interrupt({"tanya": f"Konfirmasi flag {s['external_id']}?", "ringkasan": s.get("ringkasan", ""),
                           "aksi_dijalankan": [x["aksi"] for x in s.get("log", [])]})
        return {"keputusan": jawab}

    def arah(s: State) -> Literal["jalankan", "manusia"]:
        log = s.get("log", [])
        macet = s["aksi"] in {x["aksi"] for x in log}
        return "manusia" if s["aksi"] == "selesai" or macet or len(log) >= MAKS_LANGKAH else "jalankan"

    g = StateGraph(State)
    g.add_node("pilih", n_pilih); g.add_node("jalankan", n_jalankan); g.add_node("manusia", n_manusia)
    g.add_edge(START, "pilih"); g.add_conditional_edges("pilih", arah); g.add_edge("jalankan", "pilih"); g.add_edge("manusia", END)
    return g.compile(checkpointer=simpanan or InMemorySaver())


def mulai(graf, external_id: str):
    cfg = {"configurable": {"thread_id": f"qc-{external_id}"}}
    return cfg, graf.invoke({"external_id": external_id}, cfg)["__interrupt__"][0].value


def lanjut(graf, cfg, keputusan: str, alasan: str, oleh: str) -> State:
    return graf.invoke(Command(resume={"keputusan": keputusan, "alasan": alasan, "oleh": oleh}), cfg)
