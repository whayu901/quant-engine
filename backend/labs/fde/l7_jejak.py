"""L7: observability. Catat siapa, berapa lama, berapa token. JANGAN catat jawaban responden."""
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

BOLEH = {"external_id", "langkah", "aksi", "model", "token", "status"}     # daftar putih, bukan daftar hitam


def pasang(exporter=None) -> None:
    p = TracerProvider(); p.add_span_processor(SimpleSpanProcessor(exporter or ConsoleSpanExporter())); trace.set_tracer_provider(p)


@contextmanager
def jejak(nama: str, **atr):
    haram = set(atr) - BOLEH
    if haram:
        raise ValueError(f"atribut tidak diizinkan di trace: {haram}")
    with trace.get_tracer("quant-engine.labs").start_as_current_span(nama) as s:
        for k, v in atr.items():
            s.set_attribute(k, v)
        yield s


class LLMTercatat:
    """Bungkus provider yang sudah ada (llm_for) tanpa mengubah kode pemanggilnya."""
    def __init__(self, llm):
        self.llm, self.mode, self.model = llm, llm.mode, llm.model

    def complete(self, system, messages, schema):
        with jejak("llm.complete", model=self.model) as s:
            r = self.llm.complete(system, messages, schema)
            s.set_attribute("token", r.tokens)
            return r
