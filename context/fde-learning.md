---
tags: [learning, fde]
date: 2026-12-29
---
# Belajar FDE lewat Quant Engine

Simpan file ini di `context/fde-learning.md`, lalu tautkan dari `context/00-START-HERE.md`.
Kode contohnya ada di `labs.zip`: ekstrak ke `backend/`, jadinya `backend/labs/`.

**Aturan yang mengalahkan semua isi file ini:** pilot Fieldwork QC jalan duluan
([[2026-12-29-pilot-first-fieldwork-qc]]). Begitu export asli dari Kadence datang, lab berhenti dan pilot jadi pelajarannya.

```
   VIDEO              LAB                      PILOT
   tahu istilah  ->   bisa bikin sendiri  ->   dipakai orang lain
   (sudah)            (file ini)               (ini yang dibayar)
```

---

## Gambar proses

Semua gambar ada di `context/fde-gambar/` (PNG untuk dilihat, `svg/` untuk diperbesar atau diedit).
Dicocokkan dengan kode per 29 Desember 2026. Kalau kodenya berubah, gambarnya perlu diperbarui.

1. Peta besar, dari wawancara sampai laporan
   ![Peta besar](fde-gambar/01-peta-besar.png)
2. Perjalanan R1042, langkah demi langkah
   ![Perjalanan R1042](fde-gambar/02-perjalanan-R1042.png)
3. LLM (L1)
   ![LLM](fde-gambar/03-llm.png)
4. RAG (L3)
   ![RAG](fde-gambar/04-rag.png)
5. Agent (L4, L5)
   ![Agent](fde-gambar/05-agent.png)
6. LangSmith (L7)
   ![LangSmith](fde-gambar/06-langsmith.png)
7. Peta lab L0 sampai L9
   ![Peta lab](fde-gambar/07-peta-lab.png)

---

## 1. Prompt untuk Claude Code

Tempel ini di sesi baru, dari root repo:

```text
Baca CLAUDE.md, context/goals.md, context/build-status.md, dan context/fde-learning.md.

SIAPA AKU
Software engineer 7+ tahun (TypeScript, React Native, Python). Aku sedang belajar jadi Forward
Deployed Engineer (FDE). Aku belum paham LLM, RAG, LangChain, LangGraph, dan evals sampai bisa
membuatnya sendiri. Quant Engine adalah bahan latihannya. Banyak bagian repo ini ditulis agent,
jadi jangan anggap aku paham sebuah file hanya karena file itu ada.

PERANMU, TIGA TOPI
1. Tutor: jelaskan pakai bahasa bayi.
2. Reviewer: cari salahnya, jangan memuji.
3. Pelanggan: saat roleplay, kamu jadi QC lead atau direktur yang sibuk dan ragu.
Kamu BUKAN pelaksana untuk folder backend/labs/.

ATURAN KERAS
1. Pilot dulu. Kalau permintaanku menggeser pilot Fieldwork QC, bilang, lalu tanya.
2. Lab hanya di branch learn/fde dan folder backend/labs/. Jangan sentuh backend/app/, migrasi,
   atau requirements.txt utama demi lab. Hasil lab masuk produk hanya lewat catatan di
   context/decisions/.
3. Aku mengetik duluan. Kalau aku macet, naik SATU anak tangga per permintaan:
   pertanyaan pancingan -> petunjuk -> pseudocode -> contoh di kasus lain -> solusi.
   Solusi hanya kalau aku menulis persis: TUNJUKKAN SOLUSI. Catat itu di tabel kemajuan.
4. Satu konsep per sesi. Urutannya: analogi, nama aslinya, contoh di R1042, kode contoh, tugasku,
   satu kuis. Tunggu jawabanku sebelum memberi jawabanmu.
5. Data lab hanya tests/fixtures/ (sintetis). Jangan pernah membaca, menyalin, atau mengirim export
   Kadence, isi .env, atau data responden ke LLM, LangSmith, Langfuse, maupun Twilio.
6. Angka harus dari perintah yang benar-benar dijalankan. Tempel output-nya. Belum dijalankan
   berarti tulis "belum diuji".
7. LangChain, LangGraph, dan LlamaIndex sering berubah. Sebelum mengajar API-nya, cek versi
   terpasang dan dokumentasi resminya. Jangan mengandalkan ingatan.
8. Kalau aku salah, bilang salah dan tunjukkan buktinya. Kalau tool yang kuminta tidak perlu,
   bilang tidak perlu.

BENTUK SESI (maks 90 menit)
 5  kuis dari sesi lalu, tanpa melihat catatan
10  konsep baru
45  aku ngoding, kamu mengawasi
15  review: 3 masalah terbesar, urut dari yang paling merusak
10  roleplay pelanggan, 2 pertanyaan yang tidak enak
 5  perbarui tabel kemajuan di context/fde-learning.md

SATU LAB SELESAI KALAU
a. ujinya hijau, dan
b. "Tugasmu" di lab itu selesai dan aku yang mengetik, dan
c. aku bisa menjelaskan dalam 5 kalimat tanpa membuka kode, dan
d. aku menjawab: kapan tool ini TIDAK dipakai?

PERINTAH SINGKAT
MULAI L<n> | MACET | REVIEW | TUNJUKKAN SOLUSI | ROLEPLAY <qc lead|direktur|IT> | STATUS

Sekarang: cek git status, bandingkan dengan tabel kemajuan, sebutkan satu hal yang paling
menghambat, lalu mulai lab pertama yang belum selesai.
```

---

## 2. Syarat lowongan -> bukti di repo

Kolom tengah dibaca dari repo per 29 Desember 2026.

| Diminta | Keadaan sekarang | Yang menutup |
|---|---|---|
| POC sampai produksi, bersama pelanggan | Demo 7 Des sukses. Belum ada pengguna produksi | **Pilot**, L8 |
| Salah satu: CPaaS, conversational AI, identity, CDP | Project chat dengan kutipan tervalidasi | L9 |
| 5+ tahun kode produksi Python/TypeScript | Ada. Tapi Phase 1b sampai 2f di repo ini "built by 4 parallel agents" | Aturan 3 di prompt |
| API, arsitektur, testing, CI/CD | 631 uji lulus (`build-status.md`). **Tidak ada CI** | L8 |
| Paham LLM, context engineering, conversational AI | Kodenya ada, kamu belum bisa menjelaskannya | L1 sampai L4 |
| Lolos security review perusahaan besar | Masking PII dan jejak audit ada. Hosting dan UU PDP belum | L7, lembar 5C |
| Dipercaya engineer dan eksekutif | Satu demo ke president director | Roleplay, pilot |
| Kerja teknis terikat ke hasil bisnis | Belum ada angka baseline | Lembar 5B |
| Blueprint yang bisa dipakai orang lain | `demo-runbook.md` saja | L8, lembar 5D |
| Masukan rapi ke Product/R&D | Belum ada | Lembar 5D |
| LangChain/LangGraph/CrewAI, multi-agent | Belum dipakai | L2, L5, bagian 4K |
| IaC, cloud, observability | Docker Compose saja | L7, L8 |
| Produk Twilio | Belum | L9 |
| **Bahasa Jepang level bisnis** | Tidak tercakup | **Rencana ini tidak menutupnya** |

---

## 3. Jadwal

Maksimal 90 menit sehari. Jalur kanan sama wajibnya dengan jalur kiri.

| Kapan | Kode | FDE (tanpa kode) |
|---|---|---|
| 29 Des - 3 Jan | Commit kerjaan pilot, L0, **L1** | Kirim permintaan pilot: export, fakta QC, kontak |
| 4 - 10 Jan | **L2**, **L3** | Lembar 5A: discovery dengan QC lead |
| 11 - 17 Jan | **L4**, **L5** | Lembar 5B: baseline menit per file |
| 18 - 24 Jan | **L6**, **L7** | Lembar 5C: security review |
| 25 - 31 Jan | **L8**, **L9** | Lembar 5D, demo 10 menit ke satu orang |

**Tanda harus ganti arah**

- 3 Januari L1 belum jalan: potong ke L1, L4, L6 saja. Tiga itu intinya.
- "TUNJUKKAN SOLUSI" dipakai di lebih dari 2 lab: berhenti maju, ulang L1 dari file kosong.
- 10 Januari belum ada balasan soal pilot: masalahmu akses pelanggan, bukan LangGraph. Cari pengguna kedua.

---

## 4. Tutorial tool

Semua contoh memakai **R1042**: durasi 102 detik, GPS dan jawaban identik dengan 7 wawancara lain, tanpa audio.

```
          L1 LLM + JSON
               |
      +--------+---------+
      v                  v
  L2 LangChain       L4 tools + agent manual
      |                  |
  L3 RAG             L5 LangGraph
      +--------+---------+
               v
        L6 evals -> L7 jejak -> L8 API + CI -> L9 TypeScript + Twilio
```

### L0. Pasang

```bash
git status                                   # 34 perubahan pilot belum di-commit: periksa, lalu commit dulu
git switch -c learn/fde
cd backend && python3.12 -m venv labs/venv && source labs/venv/bin/activate
pip install -r labs/requirements.txt

python -m labs.fde.data                      # 52 wawancara, 70 flag, cocok kunci: True
python -m pytest labs/fde/uji_labs.py -q     # tanpa API key: 17 lulus, 1 dilewati (pgvector)

set -a; source ../.env; set +a               # baru setelah ini lab boleh memanggil Gemini
```

Venv-nya sengaja terpisah. Paket di lab lebih baru dari aplikasi, dan mencampurnya bisa merusak pilot.

### L1. LLM + structured output, tanpa framework

**Analogi.** Karyawan baru yang pintar bicara. Kasih formulir, jangan minta esai. Lalu cek kutipannya.
**Kapan TIDAK dipakai.** Kalau aturannya bisa ditulis sebagai `if`. Detektor `speeder` itu satu baris; LLM lebih mahal dan bisa salah.

```python
# labs/fde/l1_llm.py
def periksa(hasil: dict, iv) -> dict:
    """Skema menjamin BENTUK. Fungsi ini menjaga ISI: bukti yang tidak ada di data ditolak."""
    f = fakta(iv)
    for b in hasil["bukti"]:
        if b["kolom"] not in f or tulisan(f[b["kolom"]]) != b["nilai"]:
            raise ValueError(f"bukti ngarang di {iv.external_id}: {b}")
    return hasil
```

```python
# labs/fde/l1_llm.py
def nilai(llm, iv) -> tuple[dict, int]:
    r = llm.complete([SystemBlock(SISTEM)],
                     [{"role": "user", "content": json.dumps(fakta(iv), ensure_ascii=False)}], SKEMA)
    return periksa(r.data, iv), r.tokens
```

`llm_for()` sudah ada di `app/core/llm_providers.py`. Baca file itu sampai kamu bisa menjawab: kenapa
Gemini dan Claude bisa ditukar lewat `.env` saja?

- **Jalankan:** `python -m labs.fde.l1_llm`
- **Tugasmu:** nilai 20 wawancara, simpan ke JSONL, bandingkan dengan `flags()`. Di mana LLM salah, dan kenapa?
- **Kuis:** skema sudah menjamin JSON-nya sah. Kenapa `periksa()` masih perlu?

### L2. LangChain

**Analogi.** Colokan universal. Alatnya sama, stopkontaknya beda-beda.
**Kapan TIDAK dipakai.** Satu provider, satu panggilan. `llm_for()` milikmu sudah cukup, jadi jangan migrasikan kode produk demi gaya.

```python
m = init_chat_model(settings.gemini_model, model_provider="google_genai", api_key=settings.gemini_api_key)

m.with_structured_output(Penilaian).invoke(pesan)      # L1 dalam satu baris; Penilaian = model Pydantic

@tool
def lihat_flag(external_id: str) -> str:
    """Ambil hasil detektor QC untuk satu wawancara, misalnya R1042."""   # docstring ini dibaca model

create_agent(m, tools=[lihat_flag], middleware=[ModelCallLimitMiddleware(run_limit=5)])
```

| Istilah | Artinya |
|---|---|
| Chat model | colokan ke provider |
| Tool | fungsi yang boleh diminta model |
| `create_agent` | loop siap pakai, berjalan di atas LangGraph |
| Middleware | satpam di tiap putaran: batas panggilan, sensor PII, izin manusia |

- **Jalankan:** `python -m labs.fde.l2_langchain`
- **Tugasmu:** tambah tool `lihat_petugas(interviewer_id)`. Rusak docstring-nya dengan sengaja, lalu lihat apa yang terjadi pada pilihan model.
- **Kuis:** `run_limit=5` habis sebelum selesai. Apa yang dilihat pengguna?

### L3. RAG: manual, pgvector, LlamaIndex

**Analogi.** Ujian buka buku: cari halamannya dulu, baru jawab.
**Kapan TIDAK dipakai.** Saat bukunya muat di meja. Vault `context/` sekitar 71.000 huruf, kira-kira 18.000 token, jadi **muat langsung di prompt**. Project chat-mu juga sengaja tanpa embedding. Di sini RAG murni latihan.

```
 dokumen -> potong -> embedding -> simpan        (sekali di awal)
 pertanyaan -> embedding -> cari 4 terdekat -> tempel ke prompt -> jawab + sumber
```

```python
# labs/fde/l3_rag.py
def cari(q: str, ps: list[Potongan], V: np.ndarray, embed, k: int = 4) -> list[tuple[float, Potongan]]:
    skor = V @ embed([q], tanya=True)[0]          # vektor sudah ternormalisasi: dot = cosine
    return [(float(skor[i]), ps[i]) for i in np.argsort(-skor)[:k]]
```

Hitungan yang sama di Postgres. `<=>` artinya jarak cosine:

```sql
SELECT 1 - (v <=> %s) AS skor, sumber, judul FROM lab_potongan ORDER BY v <=> %s LIMIT 4;
```

Di LlamaIndex: `VectorStoreIndex(nodes, embed_model=...).as_retriever(similarity_top_k=4)`.

**Tiga jebakan nyata**

1. `gemini-embedding-2` menggabungkan list string biasa jadi **satu** vektor. Bungkus tiap teks dengan `types.Content`. Lihat `embed_gemini()`.
2. `docker-compose.yml` memakai `postgres:16-alpine`, yang tidak membawa pgvector, dan kolom `vector_stores.embedding` bertipe JSON. Padahal `CLAUDE.md` menulis "pgvector RAG". Lab memakai container sendiri:
   `docker run -d --name lab-pg -e POSTGRES_PASSWORD=lab -p 5434:5432 pgvector/pgvector:pg16`
3. Jangan pasang `llama-index-embeddings-google-genai` di venv ini. Ia menurunkan `google-genai` ke 2.x dan merusak LangChain. LlamaIndex pakai versi **Python**; versi TypeScript-nya sudah diarsipkan.

- **Jalankan:** `python -m labs.fde.l3_rag --gemini`
- **Tugasmu:** tulis 15 pertanyaan beserta file jawabannya. Ukur berapa kali file yang benar masuk 4 besar, untuk `embed_kata` dan `embed_gemini`. Bandingkan dengan menempel seluruh vault.
- **Kuis:** jawaban salah padahal aturannya ada di buku. Apa yang kamu cek pertama?

### L4. Tools + agent, rakit manual

**Analogi.** Pelanggan memesan, dapur yang memasak. Robo memilih, kode kita menjalankan.
**Kapan TIDAK dipakai.** Kalau urutannya selalu sama. Menjalankan 5 cek berurutan itu `for`, bukan agent.

```python
# labs/fde/l4_agent.py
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
```

Tiga pagar terlihat di situ: batas langkah, larangan mengulang, dan log. Yang keempat: agent hanya
mengembalikan `siap_direview`, tidak pernah "tolak".

- **Jalankan:** baca `test_l4_jalan_normal_dan_pagar` di `uji_labs.py`, lalu coba dengan Gemini
- **Tugasmu:** tambah tool `cek_petugas` dari `engine.compute_interviewer_scores`. Tulis ujinya **sebelum** kodenya.
- **Kuis:** kenapa `jalankan()` tidak boleh memanggil LLM?

### L5. LangGraph

**Analogi.** Papan permainan. Kotak = langkah, panah = aturan pindah, dan permainannya bisa disimpan lalu dilanjutkan besok.
**Kapan TIDAK dipakai.** Alur pendek yang tidak perlu jeda atau dilanjutkan. L4 cukup.

```
 START -> pilih --(belum cukup)--> jalankan --+
            ^                                  |
            +----------------------------------+
            |
            +--(selesai / macet / 5 langkah)--> manusia (jeda) -> END
```

```python
def n_manusia(s: State) -> dict:
    jawab = interrupt({"tanya": f"Konfirmasi flag {s['external_id']}?", ...})   # berhenti di sini
    return {"keputusan": jawab}

graf.invoke({"external_id": "R1042"}, cfg)                          # jalan sampai jeda
graf.invoke(Command(resume={"keputusan": "konfirmasi", ...}), cfg)  # lanjut, thread_id harus sama
```

| Istilah | Artinya |
|---|---|
| State | papan tulis bersama |
| Node, edge | langkah, panah |
| Checkpointer | tombol simpan |
| `interrupt` | tunggu manusia |

**Jebakan.** Saat dilanjutkan, node diulang **dari atas**. Kirim email sebelum `interrupt()` berarti email terkirim dua kali.

- **Tugasmu:** ganti `InMemorySaver` dengan `PostgresSaver`, matikan prosesnya saat jeda, lalu lanjutkan dari proses baru.
- **Kuis:** Sari baru menjawab besok, dan server sempat restart. Bagian mana yang menyelamatkanmu?

### L6. Evals

**Analogi.** Ujian SIM. Jangan bilang "bagus", bilang berapa yang lulus.
**Kapan TIDAK dipakai.** Selalu dipakai. Yang bisa berubah hanya ukurannya.

Hasil asli di data latihanmu, 12 wawancara fabrikasi dari 52:

| Penilai | Akurasi | Precision | Recall |
|---|---|---|---|
| Robot malas, semua "asli" | 0,77 | tidak ada | **0,00** |
| Cuma detektor `speeder` | 0,81 | 0,57 | 0,67 |
| Tiga detektor fabrikasi | 1,00 | 1,00 | 1,00 |

**Jangan pernah memamerkan baris terakhir ke pelanggan.** Datanya dibuat dari aturan yang sama dengan
detektornya. Angka yang berarti hanya: berapa flag yang disetujui reviewer Kadence, dan berapa yang terlewat.

- **Jalankan:** `python -m labs.fde.l6_evals`
- **Tugasmu:** nilai hasil L1 dengan `nilai_ujian()`, lalu tulis uji yang gagal kalau recall turun di bawah batas pilihanmu. Batasnya harus punya alasan bisnis.
- **Kuis:** untuk pilot, mana yang lebih merusak kepercayaan: petugas jujur kena tuduh, atau yang palsu lolos?

### L7. Observability: OpenTelemetry, LangSmith, Langfuse

**Analogi.** Kamera di dapur. Kalau makanan salah, putar ulang, jangan menebak.
**Kapan TIDAK dipakai.** Trace ke cloud untuk data pelanggan tanpa izin tertulis.

```python
# labs/fde/l7_jejak.py
@contextmanager
def jejak(nama: str, **atr):
    haram = set(atr) - BOLEH
    if haram:
        raise ValueError(f"atribut tidak diizinkan di trace: {haram}")
    with trace.get_tracer("quant-engine.labs").start_as_current_span(nama) as s:
        for k, v in atr.items():
            s.set_attribute(k, v)
        yield s
```

Pakai daftar putih. Daftar hitam selalu lupa satu kolom.

| Tool | Pakai saat | Cara menyalakan |
|---|---|---|
| OpenTelemetry | produksi, vendor bebas | `l7_jejak.pasang()` |
| LangSmith | men-debug LangChain/LangGraph | `python -m labs.fde.l7_langsmith`, setelan di `labs/.env` |
| Langfuse | butuh yang bisa di-host sendiri | `CallbackHandler` dari `langfuse.langchain` |

LangSmith dan Langfuse cloud mengirim isi prompt keluar dari laptopmu: **data sintetis saja**.

**Menyambungkan LangSmith (sekali saja)**

1. Masuk ke <https://aws.smith.langchain.com>. Harus alamat ini, karena endpoint kita region AWS US. Kunci dari region lain ditolak.
2. **+ New agent**, lalu **Connect an existing agent**. Isi Agent ID `my-agent`. ID tidak bisa diganti setelah dibuat.
3. **Settings > API Keys > API Key**, pilih **Tracing Only**. Kuncinya hanya tampil sekali.
4. Buka `backend/labs/.env`, isi `LANGSMITH_API_KEY`. File ini tidak ikut git. Kalau belum ada, salin dari `.env.example`.
5. Dari `backend/`, tes sambungannya tanpa LLM: `python -m labs.fde.l7_langsmith --tiruan`
6. Kalau jejaknya muncul, ulangi dengan LLM asli: `set -a; source ../.env; set +a`, lalu perintah yang sama tanpa `--tiruan`.

Menu **+ New agent** tidak ada? Berarti workspace-nya masih memakai project (fitur agent masih beta).
Hapus dua baris `LANGSMITH_AGENT_*` di `labs/.env`, ganti dengan `LANGSMITH_PROJECT=my-agent`. Jangan isi dua-duanya.

`l7_langsmith.py` menyamarkan path laptop, karena LangGraph mencatat traceback lengkap saat berhenti menunggu manusia.

- **Tugasmu:** beri span untuk tiap tool, lalu hitung token dan detik per wawancara. Itu bahan lembar 5B.
- **Kuis:** QC lead bertanya "kenapa R1042 ditandai?" tiga minggu kemudian. Apa yang kamu buka?

### L8. Produksi: API, CI, container

**Analogi.** Resep yang enak di rumah belum tentu bisa dimasak 600 porsi per hari.

```python
# labs/fde/l8_api.py
@app.post("/labs/ringkasan/{external_id}", response_model=Ringkasan)
def ringkasan(external_id: str, llm=Depends(get_llm)) -> Ringkasan:
    if external_id not in flags():
        raise HTTPException(404, "wawancara tidak ditemukan")
    try:
        h = agen(llm, external_id)
    except Exception as e:              # provider mati tidak boleh jadi 500 tanpa penjelasan
        raise HTTPException(502, friendly_llm_error(e)) from e
    return Ringkasan(external_id=external_id, status=h["status"], ringkasan=h["ringkasan"], langkah=len(h["log"]))
```

CI yang belum kamu punya, simpan di `.github/workflows/ci.yml`. **Belum pernah dijalankan:**

```yaml
name: ci
on: [push, pull_request]
jobs:
  backend:
    runs-on: ubuntu-latest
    defaults: { run: { working-directory: backend } }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements.txt -r tests/requirements-test.txt
      - run: python -m pytest
  frontend:
    runs-on: ubuntu-latest
    defaults: { run: { working-directory: frontend } }
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 20 }
      - run: npm ci
      - run: npx tsc --noEmit
```

**Tugasmu, urut:**

1. `requirements.txt` berisi `whisper==1.*`. Di PyPI itu **database milik Graphite**, bukan Whisper dari OpenAI (`openai-whisper`). Buktikan sendiri, lalu perbaiki.
2. `torch`, `transformers`, `datasets`, `mlflow`, dan `pyannote.audio` tidak di-import di `backend/app`. Ukur besar image sebelum dan sesudah dibuang.
3. Buat CI hijau, lalu rusak satu uji dengan sengaja dan pastikan CI merah.
4. Tulis satu file Terraform untuk **satu** resource, misalnya bucket di region Jakarta. Cukup `terraform plan`.

Nomor 1 dan 2 menyentuh aplikasi: kerjakan di PR terpisah, setelah pilot aman.

- **Kuis:** Gemini mati saat demo. Pengguna melihat apa, dan kamu tahu dari mana?

### L9. TypeScript + Twilio: back-check lewat WhatsApp

**Analogi.** Kurir bilang paket sudah sampai. Kamu telepon penerimanya.

Back-check = menghubungi lagi responden untuk memastikan wawancaranya benar terjadi. Ini titik temu paling
alami antara Quant Engine dan CPaaS.

```
 flag kritis -> kirim WhatsApp -> responden balas -> webhook -> YA / TIDAK / ragu
                                                                        |
                                                             ragu = ditelepon manusia
```

```ts
const sah = twilio.validateRequest(cfg.token, signature, cfg.url, p);
if (!sah) return void res.writeHead(403).end();                          // siapa pun bisa POST ke URL-mu
if (!(await cfg.simpan.sudahAda(id))) await cfg.simpan.catat(id, baca(p.Body));   // webhook bisa dikirim ulang
```

`graf.ts` berisi agent L5 dalam LangGraph.js. Bentuknya sama, jadi yang kamu pelajari konsepnya, bukan bahasanya.

- **Jalankan:** `cd labs/ts && npm ci && npm test` (3 uji, tanpa akun Twilio)
- **Tugasmu:** daftar akun trial, hubungkan webhook lewat tunnel, kirim ke **nomormu sendiri**. Trial berlaku 30 hari, maksimal 5 nomor terverifikasi, dan pesan pertama memakai template dari Twilio.
- **Jangan:** mengirim apa pun ke responden asli. Itu butuh persetujuan mereka dan izin Kadence.
- **Kuis:** URL webhook-mu bocor. Apa yang mencegah orang memalsukan jawaban "YA"?

### 4K. CrewAI dan multi-agent

Tim robot dengan jabatan: peneliti, penulis, pemeriksa. Baca konsepnya 30 menit saja. Belum ada masalah di
Quant Engine yang butuh lebih dari satu agent, dan tiap agent tambahan menambah biaya serta titik gagal.
Kalau mau mencoba, buat venv sendiri. Jawaban wawancara yang bagus: "aku mulai dari satu agent, dan ini
angka yang membuatku menambah yang kedua".

---

## 5. Lembar kerja FDE

Salin ke catatan baru saat dipakai. Angka diisi pelanggan, bukan kamu.

**5A. Discovery (30 menit, 80% mendengar)**

1. Ceritakan file terakhir yang ketahuan palsu. Ketahuannya bagaimana, dan kapan?
2. Tunjukkan caramu mengecek satu file. Aku lihat saja.
3. Bagian mana yang paling lama? Mana yang paling sering dilewati saat buru-buru?
4. Kalau sistem salah menuduh, siapa yang marah?
5. Siapa yang harus setuju supaya ini dipakai bulan depan?

Hasil: satu kalimat masalah, satu use case, satu angka sukses. Lebih dari satu berarti belum selesai.

**5B. Baseline dan ROI**

```
jam hemat per hari = file per hari x (menit manual - menit dengan alat) / 60
nilai per bulan    = jam hemat x hari kerja x biaya per jam QC
```

Ukur `menit manual` dengan stopwatch pada 20 file. Tanpa baseline, klaim ROI-mu cuma cerita.

**5C. Security review, satu halaman**

Data apa yang masuk? Disimpan di negara mana? Siapa bisa melihat? Dikirim ke vendor AI mana, dan dipakai
melatih model atau tidak? Berapa lama disimpan? Bagaimana menghapusnya? Siapa ditelepon kalau bocor?
Gemini free tier otomatis gagal di pertanyaan keempat.

**5D. Blueprint dan masukan produk**

- Blueprint: prasyarat, langkah pasang, cara tahu berhasil, 3 kegagalan tersering. Lulus kalau orang lain memasangnya **tanpa bertanya kepadamu**.
- Masukan produk: apa yang terjadi, berapa kali, dampaknya, bukti, usulan. Satu baris satu masalah.

---

## 6. Tabel kemajuan

| Lab | Uji hijau | Tugas kuketik sendiri | 5 kalimat | TUNJUKKAN SOLUSI | Tanggal |
|---|---|---|---|---|---|
| L1 | | | | | |
| L2 | | | | | |
| L3 | | | | | |
| L4 | | | | | |
| L5 | | | | | |
| L6 | | | | | |
| L7 | | | | | |
| L8 | | | | | |
| L9 | | | | | |

| FDE | Selesai | Bukti |
|---|---|---|
| Permintaan pilot terkirim | | |
| 5A discovery | | |
| 5B baseline | | |
| 5C security | | |
| 5D blueprint dipasang orang lain | | |

---

## 7. Apa yang sudah dan belum diuji

- **Sudah, 29 Desember 2026:** 11 uji Python (3.12) dengan `engine.py`, `llm_providers.py`, `config.py`, dan data latihan asli dari repo ini, termasuk pgvector dan jeda LangGraph yang dilanjutkan dari proses lain. 3 uji TypeScript.
- **LangSmith, 29 Desember 2026:** `l7_langsmith.py` diuji dengan pengiriman yang dicegat di laptop. Alamat, susunan jejak, dan isi prompt sudah benar. Setelah kuncinya diisi, jejaknya juga sudah muncul di LangSmith sungguhan.
- **Belum:** panggilan ke Gemini, Claude, Langfuse, dan Twilio sungguhan, karena butuh kuncimu. Workflow CI juga belum pernah jalan.
- **Versi:** langchain 1.7.1, langgraph 1.3.6, llama-index-core 0.14.26, @langchain/langgraph 1.8.2, twilio (npm) 6.4.1.

Sumber: [LangGraph interrupts](https://docs.langchain.com/oss/langgraph/interrupts) ·
[Gemini embeddings](https://ai.google.dev/gemini-api/docs/embeddings) ·
[Twilio trial](https://www.twilio.com/docs/usage/trials) ·
[LlamaIndex.TS diarsipkan](https://github.com/run-llama/LlamaIndexTS)
