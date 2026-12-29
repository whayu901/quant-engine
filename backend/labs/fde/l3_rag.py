"""L3: RAG manual -> pgvector -> LlamaIndex. Korpus: vault context/ milik proyek ini."""
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

VAULT = Path(__file__).resolve().parents[3] / "context"
DIM = 768


@dataclass
class Potongan:
    sumber: str
    judul: str
    teks: str


def potong(maks: int = 1200) -> list[Potongan]:
    """Chunking per heading. Potongan yang kepanjangan dibelah per paragraf."""
    out = []
    for f in sorted(VAULT.glob("**/*.md")):
        for bagian in re.split(r"(?m)^(?=#{1,3} )", f.read_text(encoding="utf-8")):
            judul, buf = bagian.strip().split("\n")[0].lstrip("# ")[:80], ""
            for p in bagian.strip().split("\n\n"):
                if buf and len(buf) + len(p) > maks:
                    out.append(Potongan(f.name, judul, buf)); buf = ""
                buf = f"{buf}\n\n{p}".strip()
            if len(buf) > 40:
                out.append(Potongan(f.name, judul, buf))
    return out


def embed_gemini(teks: list[str], tanya: bool = False) -> np.ndarray:
    from google import genai
    from google.genai import types
    from app.config import settings
    c = genai.Client(api_key=settings.gemini_api_key)
    isi = [f"task: search result | query: {t}" if tanya else f"title: none | text: {t}" for t in teks]
    # JEBAKAN gemini-embedding-2: list string biasa digabung jadi SATU vektor. Bungkus tiap teks dalam Content.
    r = c.models.embed_content(
        model="gemini-embedding-2", contents=[types.Content(parts=[types.Part(text=t)]) for t in isi],
        config=types.EmbedContentConfig(output_dimensionality=DIM))
    v = np.array([e.values for e in r.embeddings], dtype=np.float32)
    assert len(v) == len(teks), "jumlah vektor tidak sama dengan jumlah teks"
    return v


def embed_kata(teks: list[str], tanya: bool = False) -> np.ndarray:
    """Pengganti offline: hitung kata, BUKAN makna. Cukup untuk menguji pipa tanpa API key."""
    import zlib
    v = np.zeros((len(teks), DIM), dtype=np.float32)
    for i, t in enumerate(teks):
        for w in re.findall(r"\w{3,}", t.lower()):
            v[i, zlib.crc32(w.encode()) % DIM] += 1
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def cari(q: str, ps: list[Potongan], V: np.ndarray, embed, k: int = 4) -> list[tuple[float, Potongan]]:
    skor = V @ embed([q], tanya=True)[0]          # vektor sudah ternormalisasi: dot = cosine
    return [(float(skor[i]), ps[i]) for i in np.argsort(-skor)[:k]]


# --- versi pgvector: hitungan yang sama, dikerjakan Postgres ---
def simpan_pg(url: str, ps: list[Potongan], V: np.ndarray) -> None:
    import psycopg
    from pgvector.psycopg import register_vector
    with psycopg.connect(url) as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(db)
        db.execute(f"DROP TABLE IF EXISTS lab_potongan; "
                   f"CREATE TABLE lab_potongan (id serial PRIMARY KEY, sumber text, judul text, teks text, v vector({DIM}))")
        with db.cursor() as cur:
            cur.executemany("INSERT INTO lab_potongan (sumber, judul, teks, v) VALUES (%s, %s, %s, %s)",
                            [(p.sumber, p.judul, p.teks, v) for p, v in zip(ps, V)])
        db.execute("CREATE INDEX ON lab_potongan USING hnsw (v vector_cosine_ops)")


def cari_pg(url: str, q: str, embed, k: int = 4):
    import psycopg
    from pgvector.psycopg import register_vector
    with psycopg.connect(url) as db:
        register_vector(db)
        qv = embed([q], tanya=True)[0]
        return db.execute("SELECT 1 - (v <=> %s) AS skor, sumber, judul FROM lab_potongan ORDER BY v <=> %s LIMIT %s",
                          (qv, qv, k)).fetchall()


# --- versi LlamaIndex: embedding tetap punya kita, framework mengurus indeks dan retrieval ---
def indeks_llama(ps: list[Potongan], embed):
    from llama_index.core import VectorStoreIndex
    from llama_index.core.embeddings import BaseEmbedding
    from llama_index.core.schema import TextNode

    class EmbedKita(BaseEmbedding):
        def _get_text_embedding(self, t): return embed([t])[0].tolist()
        def _get_query_embedding(self, q): return embed([q], tanya=True)[0].tolist()
        async def _aget_query_embedding(self, q): return self._get_query_embedding(q)

    nodes = [TextNode(text=p.teks, metadata={"sumber": p.sumber, "judul": p.judul}) for p in ps]
    return VectorStoreIndex(nodes, embed_model=EmbedKita())


if __name__ == "__main__":
    embed = embed_gemini if "--gemini" in sys.argv else embed_kata
    ps = potong(); V = np.vstack([embed([p.teks for p in ps[i:i + 50]]) for i in range(0, len(ps), 50)])
    print(len(ps), "potongan, sekitar", sum(len(p.teks) for p in ps) // 4, "token")
    for s, p in cari("kapan detektor speeder menandai wawancara?", ps, V, embed):
        print(round(s, 2), p.sumber, "|", p.judul)
