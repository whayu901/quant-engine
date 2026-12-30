# Bab 7 · Uji, menjalankan, dan lab belajar
> Bab ini menjelaskan cara menyalakan Quant Engine dari nol, cara membuktikan bahwa kodenya masih benar lewat uji otomatis, dan apa isi folder `backend/labs/` (latihan FDE yang terpisah dari produk). Pentingnya: kamu tidak mengubah kode, jadi satu-satunya cara tahu sebuah bagian masih sehat adalah menjalankan uji dan membaca hasilnya. Semua perintah di bab ini **disarankan**, bukan dijalankan oleh penulis bab ini.

Bab terkait: arsitektur backend di [Bab 1](01-arsitektur.md) (daftar semua bab ada di [00-mulai-di-sini.md](00-mulai-di-sini.md)), modul QC di [Bab 2](02-fieldwork-qc.md). Gambar: [peta jalur produk dan lab](../fde-gambar/01-peta-besar.png), [peta lab L0 sampai L9](../fde-gambar/07-peta-lab.png).

## 1. Untuk apa

Ada tiga hal yang dibahas, dan ketiganya menjawab pertanyaan yang berbeda.

1. **Menjalankan** (README, `local_setup.sh`, `docker-compose.yml`, `.env`): bagaimana aplikasi hidup di laptopmu.
2. **Menguji** (`backend/tests/`): bagaimana kamu tahu perubahan tidak merusak yang sudah ada. Ini juga dokumentasi paling jujur, karena uji menjelaskan apa yang *dijanjikan* tiap modul.
3. **Belajar** (`backend/labs/`): latihan membuat ulang pola LLM, RAG, agent, dan evals dengan data sintetis. Lab bukan bagian produk. Aturan di `context/fde-learning.md`: lab hanya hidup di branch `learn/fde` dan folder `backend/labs/`.

Satu fakta yang menentukan cara kerja semuanya: **tanpa API key, aplikasi tetap jalan** karena memakai LLM "extractive" (tanpa AI, hanya mengutip) dan transkripsi mock (`backend/app/config.py`: `transcription_provider = "mock"`, dan komentar "No key for the chosen provider -> extractive"). Itu sebabnya uji bisa jalan di laptop tanpa biaya.

## 2. Peta file

### 2a. Uji

Semua ada di `backend/tests/` (25 file `test_*.py`, ditambah `conftest.py`, `smoke.py`, `fixtures/`, `requirements-test.txt`).

| File | Tugasnya | Prioritas | Status |
|---|---|---|---|
| `backend/tests/conftest.py` (757 baris) | SQLite di memori, `db` per uji dengan rollback, `client` (TestClient), pabrik data (`OrgFactory`, `UserFactory`, ...), token admin/researcher/viewer, `eager_tasks` | 1 | jalan |
| `backend/pytest.ini` | Aturan pytest: `asyncio_mode = auto`, daftar marker, `--strict-markers`, ambang cakupan 80 | 1 | jalan |
| `backend/tests/fixtures/` | `fieldwork_qc_sample.csv` (52 wawancara sintetis), `fieldwork_qc_expected.csv` (kunci jawaban flag), `capi/` (export gaya SurveyToGo + `make_fixtures.py`) | 1 | jalan |
| `backend/tests/smoke.py` | Skrip satu-jalur: register, login, proyek, transkrip, analisis, usage, upload media | 3 | **usang** (lihat bagian 8) |
| `backend/tests/requirements-test.txt` | Paket uji: pytest, pytest-asyncio, pytest-cov, xdist, httpx, factory-boy, faker, dll. | 2 | jalan (dugaan: sebagian paket tidak dipakai) |
| `backend/run_tests.sh` | Pembungkus pytest dengan opsi `--fast`, `-m`, coverage | 3 | jalan sebagian (ada cacat, bagian 8) |

### 2b. Menjalankan

| File | Tugasnya | Prioritas | Status |
|---|---|---|---|
| `README.md` | Cara lokal, tabel port, perintah harian, peta repo | 1 | jalan, tapi ada bagian usang |
| `docker-compose.yml` (root) | Enam servis: `db`, `redis`, `minio`, `backend`, `worker`, `frontend` + volume | 1 | jalan kecuali `frontend` |
| `.env.example` (root) | Daftar NAMA variabel lingkungan | 1 | jalan |
| `backend/app/config.py` | Sumber kebenaran nama variabel dan nilai bawaannya (pydantic `Settings`) | 1 | jalan |
| `backend/Dockerfile` + `backend/.dockerignore` | Image backend dua tahap (builder lalu runtime), pengguna non-root, `HEALTHCHECK` ke `/health` | 2 | jalan |
| `backend/seed.py` | Data demo: org, 3 pengguna, proyek `demo-project-001`, transkrip contoh | 1 | jalan |
| `backend/alembic/` + `alembic.ini` | Migrasi skema database | 2 | jalan (dibahas di bab database) |
| `local_setup.sh` | Setup tanpa Docker: venv, pip, migrasi, seed | 3 | jalan sebagian (label "Phase 0") |
| `backend/run_backend.sh` | venv, pip, migrasi, seed, lalu `uvicorn --reload` | 3 | jalan |
| `test_api.sh` | 7 panggilan `curl` ke API lokal | 3 | usang sebagian |
| `backend/docker-compose.yml`, `backend/docker-compose.prod.yml`, `backend/nginx/`, `backend/scripts/` | Varian produksi: Postgres 14, Redis berpassword, Celery beat, Flower, nginx, skrip deploy | 3 | tidak dipakai di jalur lokal (tidak ditinjau mendalam) |
| `backend/.github/workflows/ci.yml`, `cd.yml` | Pipeline CI/CD yang ditulis tapi **di tempat salah** | 2 | **tidak terpasang** (bagian 3) |
| `n8n/` | Demo: pipeline 3 tahap Claude sebagai workflow n8n | 3 | demo saja, bukan produk |
| skrip bantu di `backend/`: `direct_seed.py`, `simple_seed.py`, `create_test_users.py`, `create_team_users.py`, `fix_user.py`, `generate_massive_data.py`, `apply_indexes.py` | Sisa skrip sekali pakai (dari docstring-nya) | 3 | tidak dipakai (dugaan) |

### 2c. Lab

| File | Tugasnya | Prioritas | Status |
|---|---|---|---|
| `context/fde-learning.md` | Buku kerja lab: prompt tutor, jadwal, tutorial L0 sampai L9 | 1 | jalan |
| `backend/labs/fde/data.py` | Memuat 52 wawancara sintetis + kunci dari `tests/fixtures/` | 1 | jalan |
| `backend/labs/fde/l1_llm.py` sampai `l8_api.py` | Satu file per lab (peta di Lampiran D) | 2 | jalan |
| `backend/labs/fde/uji_labs.py` | Uji semua lab tanpa API key, model diganti "aktor naskah" | 1 | jalan |
| `backend/labs/ts/` | L9: TypeScript, LangGraph JS, webhook Twilio tiruan | 3 | jalan (hanya dibaca, bukan dijalankan) |
| `backend/labs/requirements.txt`, `.env.example` | Paket lab (venv terpisah) dan nama setelan LangSmith | 2 | jalan |

## 3. Cara kerjanya, langkah demi langkah

### 3a. Dari clone sampai jalan (jalur Docker, yang dianjurkan README)

Prasyarat yang ditulis README: Docker Desktop, Node 20+, Python 3.12 (Python hanya untuk menjalankan uji di luar Docker).

1. Clone repo dan masuk ke foldernya.
2. Salin contoh lingkungan: `cp .env.example .env` (di root). File `.env` masuk `.gitignore`, jadi aman dari commit.
3. Edit `.env`. Minimal isi `SECRET_KEY`. Untuk AI sungguhan isi `LLM_PROVIDER` dan kuncinya (`GEMINI_API_KEY` atau `ANTHROPIC_API_KEY`), serta `TRANSCRIPTION_PROVIDER=deepgram` dan `DEEPGRAM_API_KEY`. Kalau dikosongkan, aplikasi jalan dengan mode mock/extractive.
4. Nyalakan backend: `docker compose up -d db redis minio backend worker`. Perhatikan **frontend sengaja tidak ikut** (alasannya di bagian 8).
5. Saat servis `backend` start, perintahnya (di `docker-compose.yml`) berurutan: `alembic upgrade head`, lalu `python seed.py`, lalu `uvicorn app.main:app --reload`. Servis ini baru mulai setelah `db`, `redis`, dan `minio` lolos healthcheck.
6. Cek hidup: `curl localhost:8000/health`. Bentuk jawaban sehat: `"status": "healthy"` (kode 200). Dokumentasi API: `http://localhost:8000/docs`.
7. Nyalakan frontend secara native: `cd frontend && npm install && npm run dev`, lalu buka `http://localhost:3000`. Frontend membaca alamat API dari `NEXT_PUBLIC_API_URL`, bawaannya `http://localhost:8000` (`frontend/lib/api-client.ts`, `frontend/next.config.js`).
8. Masuk dengan akun demo dari seed: `researcher@demo.com`. Dua akun lain (admin, viewer) juga dibuat `seed.py`. Kata sandinya tertulis di README dan `seed.py`; sengaja tidak diulang di sini.
9. Lanjut ke demo: [context/demo-runbook.md](../demo-runbook.md).

Jalur tanpa Docker (`local_setup.sh`): venv di `backend/`, `pip install -r requirements.txt`, salin `.env.example` jadi `backend/.env`, `alembic upgrade head`, `python seed.py`, lalu jalankan `uvicorn app.main:app --reload` dan worker Celery di terminal lain (`celery -A app.celery_app worker --loglevel=info`). Database bawaan di `config.py` adalah SQLite (`sqlite:///./qualengine.db`), jadi jalur ini tidak butuh Postgres. Kalau tidak mau menyalakan Redis, set `CELERY_TASK_ALWAYS_EAGER=true` supaya tugas latar belakang jalan langsung di proses yang sama.

### 3b. Satu uji, dari awal sampai akhir

Contoh: sebuah uji API di `test_api_auth.py` memanggil `client.post("/auth/register", ...)`.

1. `pytest` dijalankan dari `backend/`. `pytest.ini` dibaca; `conftest.py` ditemukan otomatis.
2. Fixture `_isolated_media_dir` (otomatis, sekali per sesi) mengalihkan folder upload ke direktori sementara, supaya uji tidak menulis ke `media/`.
3. Fixture `db_engine` membuat database SQLite **di memori** dan `Base.metadata.create_all`, jadi tabel dibuat dari model, **bukan** dari migrasi Alembic. (Konsekuensinya di bagian 8.)
4. Fixture `db` membuka satu transaksi besar per uji dan membatalkannya di akhir (`rollback`). `commit()` dari aplikasi diubah jadi savepoint, jadi data satu uji tidak bocor ke uji lain.
5. Fixture `client` menimpa dependency `get_db` supaya FastAPI memakai sesi `db` tadi, dan **mematikan rate limiter** (batas registrasi produksi 5 per menit akan menggagalkan suite).
6. Pabrik (`UserFactory.create(db, ...)`) menyiapkan org, pengguna, proyek; token dibuat langsung lewat `security.create_token`, tanpa login.
7. Uji memanggil API lewat `TestClient`, lalu memeriksa kode status dan isi. Jalur penuh router, service, repository, dan model ikut berjalan.
8. Kalau uji butuh Celery, fixture `eager_tasks` menjalankan tugas inline terhadap sesi uji yang sama.
9. LLM tidak pernah dipanggil sungguhan: uji memakai `ExtractiveAnalyst` atau kelas palsu (`FakeLLM` di `test_translation.py`), atau mengosongkan kunci lewat `monkeypatch.setattr(settings, "gemini_api_key", "")`.

### 3c. Peta uji per modul: apa yang dilindungi

Jumlah fungsi `test_*` dihitung dengan `grep` (bukan hasil menjalankan). Total 596 fungsi di 25 file.

| File uji | Fungsi | Yang dilindungi |
|---|---|---|
| `test_unit_security.py` | 26 | Hash kata sandi, pembuatan dan verifikasi token JWT |
| `test_unit_deps.py` | 37 | `get_current_user`, `require_role`, `owned_or_404`: izin per peran dan isolasi tenant |
| `test_api_auth.py` | 41 | Register, login, `/auth/me`, kebijakan kata sandi, kode status |
| `test_api_projects.py` | 36 | CRUD proyek, paginasi (`skip`, `limit`, `has_more`), akses lintas org |
| `test_integration_repos.py` | 53 | Repository dan relasi database, integritas data |
| `test_transcripts.py` | 25 | Ingest transkrip, parser dialog, peran pembicara, rekaman |
| `test_translation.py` | 15 | Terjemahan ID dan EN: batching, validasi, job, endpoint |
| `test_pii_masking.py` | 30 | Penyamaran data pribadi (UU PDP) sebelum dikirim ke AI |
| `test_deliverable_masking.py` | 7 | Ekspor Word/PowerPoint dan reel yang tersamar |
| `test_analysis_grids.py` | 18 | Grid analisis dan laporan content analysis |
| `test_grid_pptx.py` | 6 | Ekspor grid ke PowerPoint |
| `test_project_chat.py` | 12 | Chat proyek dengan kutipan bernomor |
| `test_concept_tests_module.py` | 18 | Uji konsep kualitatif (`app/modules/concepts`) |
| `test_llm_providers.py` | 11 | Sakelar Gemini/Claude dan pesan galat ramah |
| `test_clips_module.py` | 31 | Klip, media, highlight reel; sebagian butuh `ffmpeg` |
| `test_integrations.py` | 40 | Meet/Zoom: OAuth dan impor, hanya dengan objek palsu, tanpa jaringan |
| `test_fieldwork_qc.py` | 45 | Batch QC, impor CSV/XLSX, detektor, skor, tugas |
| `test_qc_setup.py` | 13 | QC pada kuesioner lain tanpa tuduhan palsu |
| `test_qc_audit.py` | 13 | Jejak audit review dan laporan ISO 20252 |
| `test_capi_import.py` | 21 | Adaptor impor SurveyToGo; hasilnya harus sama dengan fixture kanonik (70 flag) |
| `test_phase0.py` | 8 | Kerangka: Alembic, bawaan SEA, keberadaan `seed.py` |
| `test_phase1.py` | 26 | Ingest dan transkripsi (era Phase 1) |
| `test_phase2.py` | 26 | Grid, content analysis, evidence (model `models_phase2`) |
| `test_phase3.py` | 21 | Chat/RAG era lama (embedding, pencarian semantik) |
| `test_phase5.py` | 17 | Klip dan reel era lama; membuat engine SQLite sendiri |

Dua kelompok berbeda gaya: berkas bernama modul (`test_fieldwork_qc.py`, `test_clips_module.py`, ...) mengikuti arsitektur baru `app/modules/`; berkas `test_phase*.py` mengikuti kode "legacy" (`app/routers/`, `app/models_phase*.py`). Hanya lima file memakai marker `unit/api/integration` (`test_api_auth`, `test_api_projects`, `test_integration_repos`, `test_unit_deps`, `test_unit_security`).

## 4. Diagram

Diagram 1 menunjukkan urutan dari clone sampai aplikasi jalan di jalur Docker.

```mermaid
flowchart TD
    A["Clone repo"] --> B["Salin env.example jadi env"]
    B --> C["Isi SECRET_KEY dan kunci AI opsional"]
    C --> D["docker compose up db redis minio backend worker"]
    D --> E["db redis minio lolos healthcheck"]
    E --> F["backend menjalankan alembic upgrade head"]
    F --> G["backend menjalankan seed.py"]
    G --> H["uvicorn melayani port 8000"]
    H --> I["curl health harus healthy"]
    I --> J["npm install lalu npm run dev di folder frontend"]
    J --> K["Buka localhost 3000 dan login akun demo"]
```

Diagram 2 menunjukkan bagaimana satu uji API memakai fixture di `conftest.py` tanpa menyentuh Postgres, Redis, atau LLM sungguhan.

```mermaid
sequenceDiagram
    participant U as Uji
    participant F as conftest
    participant DB as SQLite memori
    participant API as FastAPI app
    U->>F: minta fixture client
    F->>DB: create_all dari model, sekali per sesi
    F->>DB: buka transaksi dan savepoint
    F->>API: timpa get_db dan matikan rate limit
    U->>API: POST auth register lewat TestClient
    API->>DB: simpan org dan pengguna
    API-->>U: kode 201 dan token
    U->>U: assert isi jawaban
    F->>DB: rollback, data hilang
```

Diagram 3 menunjukkan tiga lapis jaminan yang ada: uji otomatis, dan dua hal yang **tidak** ada.

```mermaid
flowchart LR
    P["Perubahan kode"] --> T["pytest di backend, dijalankan manual"]
    P --> TS["tsc noEmit di frontend, dijalankan manual"]
    T --> OK["Hijau di laptop"]
    TS --> OK
    P -.-> CI["CI GitHub, tidak aktif"]
    P -.-> FT["Uji frontend, tidak ada"]
    OK --> R["Review manusia"]
```

Diagram 4 menunjukkan peta lab L0 sampai L9 beserta tempat LLM, RAG, dan LangSmith bekerja.

```mermaid
flowchart TD
    D0["L0 data.py: 52 wawancara dan kunci"] --> L1["L1 LLM dan JSON"]
    L1 --> L2["L2 LangChain"]
    L1 --> L4["L4 agent manual"]
    L2 --> L3["L3 RAG, belum tersambung ke LLM"]
    L4 --> L5["L5 LangGraph, jeda untuk manusia"]
    L5 --> L6["L6 evals"]
    L5 --> L7["L7 jejak OpenTelemetry dan LangSmith"]
    L6 --> L8["L8 API FastAPI"]
    L7 --> L8
    L8 --> L9["L9 TypeScript dan Twilio tiruan"]
    LS["LangSmith cloud"] -.-> L7
```

## 5. Istilah penting

| Istilah | Artinya di proyek ini |
|---|---|
| pytest, fixture | Pustaka uji Python. Fixture = fungsi penyiap (database, klien, pengguna) yang dipasang otomatis ke uji lewat nama parameter. |
| factory | Kelas kecil di `conftest.py` yang membuat baris data siap pakai (`UserFactory.create(db, ...)`). |
| TestClient | Klien dari FastAPI yang memanggil aplikasi di dalam proses yang sama, tanpa server dan tanpa jaringan. |
| rollback per uji | Tiap uji dibungkus transaksi yang dibatalkan, supaya uji saling terisolasi. |
| eager (Celery) | Mode tugas latar belakang dijalankan langsung, tanpa Redis dan worker (`CELERY_TASK_ALWAYS_EAGER`). |
| extractive / mock | Mode tanpa AI: LLM digantikan pengutip sederhana, transkripsi digantikan naskah tiruan. Jalan tanpa API key. |
| fixture data | Berkas CSV/XLSX sintetis di `tests/fixtures/`. Satu-satunya data yang boleh dipakai uji dan lab. |
| `.env` / `.env.example` | `.env` berisi nilai rahasia lokal (tidak di git). `.env.example` hanya daftar nama variabel. |
| healthcheck | Pemeriksaan otomatis "apakah servis hidup", dipakai Docker dan endpoint `/health`. |
| seed | Skrip yang mengisi database dengan data demo (`backend/seed.py`). Berhenti sendiri kalau sudah ada org. |
| venv lab | Lingkungan Python terpisah (`backend/labs/venv`) karena paket lab lebih baru dari aplikasi. |
| LangSmith | Layanan cloud yang merekam jejak panggilan LLM dan agent. Di proyek ini hanya dipakai di lab. |
| RAG | Retrieval-Augmented Generation: cari potongan dokumen dulu, baru jawab. Di lab L3 baru tahap pencarian. |
| `interrupt` (LangGraph) | Jeda graph sampai manusia menjawab, lalu dilanjutkan dengan checkpoint. |

## 6. Daftar yang harus dipelajari

- [ ] (±30 mnt) Baca `backend/app/config.py` dan `.env.example` sampai bisa menjawab: variabel mana yang menentukan apakah aplikasi memakai AI sungguhan atau mode tiruan, dan di mana nilai bawaannya didefinisikan?
- [ ] (±30 mnt) Baca `docker-compose.yml` sampai bisa menjawab: servis mana yang mengubah `DATABASE_URL` dari nilai di `.env`, dan mengapa port Postgres di host adalah 5433?
- [ ] (±30 mnt) Baca `backend/Dockerfile` dan `backend/.dockerignore` sampai bisa menjawab: apa beda tahap builder dan runtime, siapa pengguna yang menjalankan aplikasi, dan apa yang dicek `HEALTHCHECK`?
- [ ] (±30 mnt) Baca `backend/app/main.py` bagian `/health` sampai bisa menjawab: kapan jawabannya 200, kapan 503, dan apa hubungannya dengan mode eager?
- [ ] (±30 mnt) Baca `backend/seed.py` sampai bisa menjawab: apa yang dibuat, dan kapan skrip ini melewatkan semuanya?
- [ ] (±30 mnt) Baca `backend/tests/conftest.py` dari `db_engine` sampai `client` sampai bisa menjawab: mengapa data satu uji tidak bocor ke uji berikutnya, dan mengapa rate limiter dimatikan?
- [ ] (±30 mnt) Baca `backend/tests/test_api_auth.py` kelas pertama sampai bisa menjawab: bagaimana sebuah uji API menyiapkan pengguna dan token tanpa login lewat HTTP?
- [ ] (±30 mnt) Baca `backend/tests/test_fieldwork_qc.py` dan `fixtures/fieldwork_qc_expected.csv` sampai bisa menjawab: bagaimana uji membuktikan bahwa 70 flag yang direncanakan memang muncul?
- [ ] (±30 mnt) Baca `backend/tests/test_pii_masking.py` sampai bisa menjawab: apa yang dijamin sebelum teks dikirim ke LLM?
- [ ] (±30 mnt) Baca `backend/labs/fde/data.py`, `l1_llm.py`, dan uji L1 di `uji_labs.py` sampai bisa menjawab: mengapa skema JSON saja tidak cukup dan `periksa()` masih perlu?
- [ ] (±30 mnt) Baca `backend/labs/fde/l7_langsmith.py` sampai bisa menjawab: apa yang disamarkan sebelum jejak dikirim, dan mengapa LLM harus dibungkus `LLMTerekam`?
- [ ] (±30 mnt) Baca `context/fde-learning.md` bagian L0 sampai L3 sampai bisa menjawab: mengapa lab memakai venv terpisah dan container pgvector sendiri?

## 7. Cek pemahaman

1. Uji memakai tabel yang dibuat dari model (`create_all`), sedangkan aplikasi sungguhan memakai migrasi Alembic. Sebutkan satu jenis bug yang lolos uji tetapi gagal di Postgres, dan file mana yang kamu periksa untuk mencarinya.
2. `seed.py` berhenti kalau sudah ada org. Kamu mengubah data demo di `seed.py` lalu menjalankan ulang `docker compose up`, tetapi tidak ada yang berubah. Mengapa, dan apa dua cara menyelesaikannya tanpa kehilangan data penting?
3. Sebuah uji lulus di laptop, tetapi untuk modul klip beberapa uji dilewati. Apa penyebabnya, dan mengapa angka "lulus" di laptop bisa berbeda dari angka di mesin lain?
4. Kamu mengisi `LANGSMITH_API_KEY` di `.env` utama dan bukan di `backend/labs/.env`. Apa yang dilanggar menurut `backend/labs/.env.example`, dan apa yang terjadi pada data di container aplikasi?
5. Lab L3 menghasilkan potongan teks dan skor kemiripan. Apakah jawaban akhir pengguna pernah dibuat dari potongan itu di kode lab? Tunjukkan file dan fungsi yang menjadi buktinya.

## 8. Jebakan dan hal yang belum beres

**Bertentangan antara dokumen dan kode (kode yang benar):**

- **Jumlah uji.** `README.md` menulis "344 passed, 1 skipped". `context/build-status.md` (verifikasi 2026-12-29) menulis 631 lulus dan 1 dilewati. Hitungan `grep` di kode: 596 fungsi `test_*` di 25 file; selisih ke 631 kemungkinan dari `@pytest.mark.parametrize` (dugaan). README usang. Angka yang bisa kamu percaya adalah yang kamu hasilkan sendiri.
- **Penyebab 1 uji dilewati.** `build-status.md` menyebut "needs seed data". Di kode ada dua `pytest.skip` di `test_phase0.py` (tabel belum dibuat, seed belum dimuat) dan satu `skipif` untuk `ffmpeg` di `test_clips_module.py`. Mana yang aktif tergantung mesinmu.
- **Batch demo QC.** README dan `demo-runbook.md` bilang batch "Jakarta Fieldwork QC — Demo" (52 wawancara, 70 flag) ada setelah seed. `backend/seed.py` tidak membuat batch QC sama sekali (grep: tidak ada kata fieldwork selain impor model), dan tidak ada skrip lain di `backend/` yang membuatnya. Batch itu dibuat dengan mengunggah `tests/fixtures/fieldwork_qc_sample.csv` lewat UI (runbook baris "New batch, upload CSV"), atau sudah ada di database lokal seseorang (dugaan).
- **"Tidak ada CI".** `context/fde-learning.md` menulis tidak ada CI. Sebenarnya ada `backend/.github/workflows/ci.yml` dan `cd.yml` yang masuk git, tetapi GitHub hanya membaca `.github/` di **root repo**, jadi keduanya tidak pernah berjalan. Isinya juga tidak cocok dengan repo: memanggil `requirements-dev.txt` (tidak ada), `tests/integration/` dan `tests/load/` (tidak ada), memakai `JWT_SECRET_KEY` (di kode namanya `SECRET_KEY`), Postgres 14 padahal compose pakai 16, dan langkah Slack/Codecov/Trivy. Anggap CI **tidak terpasang**. Di root repo tidak ada folder `.github`.
- **Frontend di Docker.** `docker-compose.yml` punya servis `frontend` dengan port 5173 dan `VITE_API_URL`, dan `frontend/Dockerfile` menjalankan `npm run dev --host`. Frontend sebenarnya Next.js (port 3000, `NEXT_PUBLIC_API_URL`). `frontend/.env.example` juga masih memuat `VITE_API_URL`. README sudah memperingatkan ("the frontend Dockerfile is outdated"), jadi **jangan** menyalakan servis `frontend` dari compose.
- **Nama modul Celery.** Compose root menjalankan `celery -A app.celery_app worker`; `backend/docker-compose.yml` memakai `app.tasks`. `tasks.py` mengimpor `celery_app`, jadi keduanya kemungkinan menunjuk instance yang sama (dugaan).

**Alat bantu yang usang atau berisiko:**

- **`backend/tests/smoke.py` tidak sehat.** Ia mengharapkan `/health` mengembalikan `"ok"` (kode mengembalikan `"healthy"`) dan mengharapkan register berstatus 200 (router mengembalikan 201). Ia juga menimpa fungsi `llm.code_themes` di `app/llm.py` (jalur legacy). Namanya bukan `test_*`, jadi pytest tidak mengambilnya. Anggap usang.
- **`test_api.sh`** memakai `curl` ke ID seed (`demo-project-001`, `demo-transcript-001`), yang memang ada di `seed.py`, tetapi teksnya masih "Phase 0". Ia butuh server hidup dan seed dimuat.
- **`run_tests.sh`** menambahkan `-m 'not slow'` di akhir, dan opsi `-t unit` menambahkan `-m unit` juga. Dua `-m` di satu perintah pytest: yang terakhir yang dipakai (dugaan), jadi filter `unit` bisa hilang. Skrip ini juga memakai `--cov`, yang butuh `pytest-cov`. Lebih aman memanggil `pytest` langsung.
- **`pytest.ini` memuat ambang `fail_under = 80`** dan opsi coverage; ambang itu hanya berlaku bila memakai `--cov`. Jangan simpulkan cakupan 80 persen dari file ini.
- **Dua file `.env`.** Compose membaca `.env` di root (`env_file`), sedangkan `Settings` membaca `.env` relatif ke folder tempat proses berjalan, yaitu `backend/.env` untuk jalur native. Variabel proses yang sudah di-export menang atas file. Kalau perilaku di Docker dan di native berbeda, bandingkan keduanya (isinya tidak ditinjau di bab ini).
- **Uji tidak menguji migrasi.** Skema uji dari `create_all`. Migrasi yang rusak, atau SQL khusus Postgres, tidak tertangkap uji. Catatan memori proyek juga mencatat migrasi dan seed pernah hanya cocok SQLite.
- **Tidak ada uji frontend** (tidak ada berkas `*.test.*`, `*.spec.*`, jest, atau playwright di `frontend/`). `npm run lint` memanggil `next lint`, tetapi tidak ada konfigurasi ESLint (README: "ESLint isn't configured yet"). Satu-satunya pemeriksa otomatis frontend adalah `npx tsc --noEmit` (skrip `type-check`) dan `next build`.
- **Imej `postgres:16-alpine` tidak membawa pgvector.** CLAUDE.md menulis "pgvector RAG", tetapi `requirements.txt` menandai `pgvector` sebagai komentar. Lab L3 memakai container `pgvector/pgvector:pg16` sendiri.
- **Folder tak jelas di `backend/`**: `qualengine.db` (SQLite lokal), `media/`, `venv/`, `labs/venv/`, dan `labs.zip` di root. Jangan dibuka, dan jangan dikirim ke siapa pun.

**Aturan lab yang harus kamu pegang:** data lab hanya `tests/fixtures/` (sintetis). Jangan arahkan lab ke export Kadence. LangSmith cloud menerima isi prompt, jadi hanya data sintetis.

---

## Lampiran A. Perintah yang disarankan (jalankan sendiri, di terminalmu)

Perintah di bawah **tidak dijalankan** saat bab ini ditulis. Hasilnya belum diuji oleh penulis.

**Backend**

```bash
cd backend
python -m pytest                              # semua uji (SQLite, tanpa servis lain)
python -m pytest tests/test_fieldwork_qc.py   # satu modul
python -m pytest -k "masking"                 # uji yang namanya mengandung kata itu
python -m pytest -m unit                      # hanya yang bermarker unit (5 file)
python -m pytest --collect-only -q | tail -3  # hitung uji tanpa menjalankannya
python -m pytest --cov=app --cov-report=term  # cakupan (butuh pytest-cov)
```

Kalau paket uji belum terpasang: `pip install -r tests/requirements-test.txt` (perlu `pytest-asyncio`, karena `asyncio_mode = auto`).

**Frontend**

```bash
cd frontend
npx tsc --noEmit        # atau: npm run type-check
npm run build           # build produksi sekaligus type-check
```

**Aplikasi**

```bash
docker compose up -d db redis minio backend worker
docker compose logs -f backend worker
docker compose exec backend alembic upgrade head
curl localhost:8000/health
```

**Lab (dari `backend/`, venv terpisah)**

```bash
python3.12 -m venv labs/venv && source labs/venv/bin/activate
pip install -r labs/requirements.txt
python -m labs.fde.data                       # cek 52 wawancara dan kunci
python -m pytest labs/fde/uji_labs.py -q      # semua lab tanpa API key
python -m labs.fde.l7_langsmith --tiruan      # tes sambungan LangSmith tanpa LLM
```

## Lampiran B. `.env`: hanya nama variabel

Sumber: `.env.example` (root) dan `backend/app/config.py`. Nilai tidak ditulis di sini dan `.env` asli tidak dibuka.

| Kelompok | Nama variabel |
|---|---|
| Infrastruktur | `DATABASE_URL`, `REDIS_URL`, `CORS_ORIGINS` |
| Auth | `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES` |
| LLM | `LLM_PROVIDER`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `ANTHROPIC_API_KEY`, `ANALYSIS_MODEL`, `ANALYSIS_EFFORT`, `CHAT_MODEL`, `CHAT_EFFORT`, `MODEL_NAME`, `STAGE_MAX_TOKENS`, `MASK_PII_FOR_AI` |
| Batas paket | `FREE_PLAN_MONTHLY_LIMIT` |
| Latar belakang | `CELERY_TASK_ALWAYS_EAGER` |
| Penyimpanan | `STORAGE_BACKEND`, `MEDIA_DIR`, `S3_BUCKET`, `S3_REGION`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_ENDPOINT_URL` |
| Transkripsi | `TRANSCRIPTION_PROVIDER`, `DEEPGRAM_API_KEY`, `DEEPGRAM_MODEL`, `ASSEMBLYAI_API_KEY`, `DEFAULT_LANGUAGE`, `TRANSLATE_TO_ENGLISH` |
| Meeting (ada di `config.py`, tidak di `.env.example`) | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `ZOOM_CLIENT_ID`, `ZOOM_CLIENT_SECRET`, `ZOOM_REDIRECT_URI`, `FRONTEND_URL` |
| Frontend (`frontend/lib/api-client.ts`) | `NEXT_PUBLIC_API_URL` |
| Lab LangSmith (`backend/labs/.env.example`) | `LANGSMITH_TRACING`, `LANGSMITH_ENDPOINT`, `LANGSMITH_AGENT_ID`, `LANGSMITH_AGENT_ENVIRONMENT`, `LANGSMITH_API_KEY` |

Cara kerjanya: `Settings` (pydantic-settings) membaca variabel proses lebih dulu, lalu berkas `.env`, lalu nilai bawaan di kelas. Nama variabel sama dengan nama field dalam huruf besar. Tambahan di `config.py` yang tidak bisa diisi lewat env sederhana (daftar bahasa, mata uang, rute ASR) hanya bawaan kode.

## Lampiran C. `n8n/` (demo saja)

`n8n/qual-engine-pipeline.json` adalah workflow n8n yang mengulang tiga tahap analisis (tema, verbatim, topline) di kanvas: node Webhook, tiga node HTTP ke Claude, kode "Build/Parse/Merge", lalu Respond (11 node). Nilai: bahan peraga saat demo. Ia **tidak dipanggil** oleh backend; README n8n sendiri menyebut jalur produk tetap FastAPI + Celery, dan modelnya di-hardcode ke satu nama model di node HTTP. Status: demo saja.

## Lampiran D. Peta lab `backend/labs` (L0 sampai L9)

Buku kerjanya `context/fde-learning.md`. Gambar: [peta lab](../fde-gambar/07-peta-lab.png), [LLM](../fde-gambar/03-llm.png), [RAG](../fde-gambar/04-rag.png), [agent](../fde-gambar/05-agent.png), [LangSmith](../fde-gambar/06-langsmith.png), [R1042](../fde-gambar/02-perjalanan-R1042.png). Semua contoh memakai wawancara sintetis **R1042**.

| Lab | File | Isi singkat | Pakai LLM? |
|---|---|---|---|
| L0 | `data.py`, pemasangan | Memuat 52 wawancara + 70 flag dari `tests/fixtures/` lewat `engine` QC produk | tidak |
| L1 | `l1_llm.py` | Panggil LLM tanpa framework: keluaran JSON ber-skema, lalu `periksa()` menolak bukti karangan | ya, lewat `llm_for()` produk |
| L2 | `l2_langchain.py` | Tugas L1 lewat LangChain: `with_structured_output`, `@tool`, `create_agent` dengan batas 5 panggilan | ya, hanya Gemini (`init_chat_model`) |
| L3 | `l3_rag.py` | RAG manual di atas vault `context/`: potong per heading, embedding, cari 4 terdekat; varian pgvector dan LlamaIndex | embedding saja, tidak ada jawaban LLM |
| L4 | `l4_agent.py` | Agent rakitan manual: model memilih, kode menjalankan; batas 5 langkah, larangan mengulang | ya, via `llm_for()` |
| L5 | `l5_langgraph.py` | Agent L4 jadi graph: state, cabang, checkpoint, `interrupt` untuk manusia | ya, via `llm_for()` |
| L6 | `l6_evals.py` | Akurasi, precision, recall terhadap kunci jawaban | tidak |
| L7 | `l7_jejak.py`, `l7_langsmith.py` | Jejak OpenTelemetry (daftar putih atribut) dan perekaman LangSmith | tidak sendiri |
| L8 | `l8_api.py` | Endpoint `POST /labs/ringkasan/{external_id}`: 404, 502 ramah, 503 bila LLM belum diatur | ya, via `llm_for()` |
| L9 | `labs/ts/` | TypeScript: baca jawaban responden, webhook bertanda tangan, graph JS | tidak (dugaan) |

**Di mana LLM, RAG, dan LangSmith bekerja**

- **LLM.** Lab L1, L4, L5, L8 memanggil `llm_for(settings, "analysis")` dari `backend/app/core/llm_providers.py`, kode produk yang sama, jadi Gemini dan Claude bisa ditukar lewat `LLM_PROVIDER`. L2 memakai LangChain langsung ke Gemini, terpisah dari `llm_for()`. Uji lab tidak butuh kunci: `uji_labs.py` memakai aktor palsu yang membaca naskah.
- **RAG.** Hanya L3. Alurnya berhenti pada pencarian: `potong()` lalu `embed_*()` lalu `cari()` mengembalikan `(skor, potongan)`. **Tidak ada langkah yang menempelkan potongan ke prompt dan meminta LLM menjawab**, jadi RAG L3 belum tersambung ke LLM. `embed_kata` adalah pengganti offline yang menghitung kata, bukan makna; `embed_gemini` memakai model embedding Gemini dan butuh kunci. Project chat produk (`app/modules/chat`) sengaja tidak memakai embedding.
- **LangSmith.** Hanya di lab, tidak ada di `backend/app/` (grep tidak menemukan `langsmith`, `langchain`, atau `langgraph` di sana). `l7_langsmith.py` merekam graph L5 pada R1042: node LangGraph terekam otomatis, dan LLM dibungkus `LLMTerekam` supaya isi prompt dan jawaban ikut tercatat, karena LLM dipanggil lewat `llm_for()` dan bukan lewat LangChain. Path laptop disamarkan sebelum dikirim. L2 memang tidak punya kode pelacakan sendiri. Karena memakai LangChain, ia terekam otomatis begitu `LANGSMITH_TRACING=true` dan kuncinya ada (susunan jejaknya sudah ditangkap di laptop pada 29 Desember 2026 dengan model tiruan; belum pernah dikirim dengan LLM asli).
- **Tiga pagar yang sama di semua lab agent:** batas langkah (`MAKS_LANGKAH = 5`), larangan mengulang aksi yang sama, dan keputusan akhir selalu di manusia (agent hanya `siap_direview`, API punya `perlu_manusia = True`).

Uji lab: `backend/labs/fde/uji_labs.py` berisi 13 fungsi uji (satu berparameter). Namanya sengaja bukan `test_*.py` supaya `python -m pytest` utama tidak ikut mengambilnya. Satu uji (pgvector) dilewati kecuali `LAB_PG_URL` diisi. `fde-learning.md` menulis "17 lulus, 1 dilewati": itu jumlah per kasus setelah parametrisasi (dugaan) dan bisa sudah berubah karena file ini masih ada perubahan yang belum di-commit.

## Lampiran E. Gejala, kemungkinan sebab, file yang dicek

| # | Gejala | Kemungkinan sebab | File yang dicek |
|---|---|---|---|
| 1 | `docker compose up` gagal: port sudah dipakai | Postgres native di mesinmu memakai 5432/5433, atau Redis/8000/9000 sudah terpakai | `docker-compose.yml` (bagian `ports`), README tabel port |
| 2 | `curl /health` mengembalikan 503 dengan `degraded` | Redis mati (dan eager tidak aktif), atau disk kurang dari 1 GB | `backend/app/main.py` (fungsi `health`), `docker-compose.yml` servis `redis` |
| 3 | Backend berhenti waktu start, galat migrasi | `alembic upgrade head` gagal: banyak head revisi, SQL khusus SQLite di Postgres, atau database sisa lama | `backend/alembic/versions/`, `backend/alembic/env.py`, volume `pgdata` |
| 4 | Login demo ditolak atau data demo tidak berubah | `seed.py` melewati semuanya bila sudah ada org; kata sandi demo beda | `backend/seed.py` (cek `db.query(Org).first()`), `backend/app/modules/auth/router.py` |
| 5 | Frontend tampil tetapi "Network Error" atau galat CORS | `NEXT_PUBLIC_API_URL` salah, API belum jalan, atau origin tidak ada di `CORS_ORIGINS` | `frontend/lib/api-client.ts`, `frontend/next.config.js`, `backend/app/main.py` (CORSMiddleware), `backend/app/config.py` |
| 6 | Analisis, transkripsi, atau QC macet di status menunggu | Worker Celery tidak jalan atau Redis mati; atau tidak memakai mode eager | `docker-compose.yml` servis `worker`, `backend/app/celery_app.py`, `backend/app/tasks.py`, `CELERY_TASK_ALWAYS_EAGER` |
| 7 | Hasil AI terasa kaku atau berupa kutipan, transkrip selalu naskah tiruan | Kunci kosong, jadi mode extractive dan mock; atau `LLM_PROVIDER` tidak cocok dengan kunci yang diisi | `backend/app/config.py`, `backend/app/core/llm_providers.py`, `.env` (hanya cek apakah variabelnya ada, jangan dibagikan) |
| 8 | Galat 429 atau "overloaded" dari Gemini/Claude | Kuota habis atau penyedia sibuk; pesan sudah dibuat ramah | `backend/app/core/llm_providers.py` (`friendly_llm_error`), `backend/tests/test_llm_providers.py` |
| 9 | Upload media gagal, atau file tak ditemukan, atau klip tidak bisa dirender | `STORAGE_BACKEND` lokal vs s3 tidak sesuai, MinIO belum siap, `MEDIA_DIR` salah, atau `ffmpeg` tidak terpasang | `backend/app/config.py`, `backend/app/storage.py`, `backend/app/modules/clips/media.py`, `backend/Dockerfile` (memasang ffmpeg) |
| 10 | `pytest` gagal: `ModuleNotFoundError`, marker tak dikenal, atau `async def` tidak jalan | Dijalankan bukan dari `backend/`, paket uji belum terpasang (`pytest-asyncio`), atau marker tidak ada di `pytest.ini` (`--strict-markers`) | `backend/pytest.ini`, `backend/tests/conftest.py` (`sys.path`), `backend/tests/requirements-test.txt` |

Masalah lab yang sering: `ModuleNotFoundError: app` berarti `python -m labs.fde...` tidak dijalankan dari `backend/`; jejak LangSmith tidak muncul berarti cek `backend/labs/.env` (tracing, kunci, region endpoint, dan jangan isi `LANGSMITH_PROJECT` bersama `LANGSMITH_AGENT_ID`) dan baca pesan "BELUM MASUK" dari `l7_langsmith.py`.
