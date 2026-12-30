# Bab 1 · Arsitektur dan fondasi
> Bab ini menjelaskan kerangka yang menopang semua fitur lain: cara aplikasi FastAPI hidup (`main.py`), cara konfigurasi dan database dipasang, cara login dan pembatasan per organisasi bekerja, pola tiga lapis per modul (MVVM), peta tabel, rantai migrasi, Celery + Redis, dan Docker Compose. Kalau bab ini sudah dipahami, membaca bab fitur (QC, analisis, chat, dst.) jadi jauh lebih mudah karena semuanya memakai kerangka yang sama.

Peta besar produk dan lab bisa dilihat di `../fde-gambar/01-peta-besar.png`. Bab ini hanya membahas lantai dasarnya, bukan isi fiturnya.

## 1. Untuk apa

Quant Engine adalah satu aplikasi backend (FastAPI, Python) yang melayani frontend Next.js. Backend itu harus menjawab beberapa pertanyaan dasar sebelum fitur apa pun bisa jalan:

1. **Siapa yang memanggil?** (login, token JWT, role)
2. **Milik organisasi mana datanya?** (multi-tenant: satu database dipakai banyak organisasi, tiap baris punya `org_id`)
3. **Di mana kodenya diletakkan?** (pola `router -> service -> repository` per modul)
4. **Bagaimana data disimpan dan berubah bentuk?** (SQLAlchemy model + Alembic migrasi)
5. **Pekerjaan berat dikerjakan siapa?** (Celery worker + Redis, supaya request HTTP tidak menggantung)
6. **Bagaimana semuanya dinyalakan bersamaan?** (`docker-compose.yml`)

Analogi untuk pembaca yang datang dari React Native: `main.py` itu seperti `App.tsx` yang memasang semua provider dan navigator. `deps.py` mirip hook auth yang dipanggil di tiap layar. `models.py` mirip definisi tipe + skema storage. Alembic mirip riwayat versi skema (seperti migrasi Realm/SQLite di aplikasi mobile).

Satu hal yang perlu diketahui sejak awal: repo ini punya **dua generasi kode** yang hidup berdampingan.

- **Generasi lama ("legacy")**: `backend/app/routers/*.py`, `models_phaseN.py`, `schemas_phaseN.py`. Ditulis cepat per "phase" (lihat bagian 3.9).
- **Generasi baru (Direction B)**: `backend/app/modules/<domain>/` dengan pola MVVM. Semua fitur baru ditulis di sini.

`main.py` memasang keduanya. Itu sebabnya banyak nama yang terlihat mirip tapi beda lokasi (misalnya `routers/chat.py` dan `modules/chat/`).

## 2. Peta file

Semua path relatif terhadap `backend/` kecuali disebut lain. Prioritas: 1 = baca dulu, 3 = boleh nanti.

| file | tugasnya | prioritas | status |
|---|---|---|---|
| `app/main.py` | Membuat objek `FastAPI`, memasang middleware, mendaftarkan semua router, endpoint `/health` | 1 | jalan |
| `app/config.py` | Kelas `Settings` (pydantic-settings), membaca `.env`; semua pengaturan (DB, Redis, LLM, ASR, S3, OAuth) | 1 | jalan |
| `app/database.py` | `engine`, `SessionLocal`, `Base`, dan dependency `get_db()` | 1 | jalan |
| `app/deps.py` | `get_current_user`, `require_role`, `owned_or_404`, `get_current_user_ws` | 1 | jalan |
| `app/security.py` | Hash password (bcrypt), buat dan baca token JWT | 1 | jalan |
| `app/security_simple.py` | Versi demo: password di-hash SHA-256 polos | 3 | tidak dipakai (tidak ada yang meng-import) |
| `app/core/exceptions.py` | Kumpulan exception domain (`ResourceNotFoundException`, dst.) | 1 | jalan |
| `app/core/http_errors.py` | Menerjemahkan exception domain menjadi status HTTP | 1 | jalan |
| `app/core/llm_providers.py` | Saklar LLM Gemini atau Claude (dibahas di bab analisis) | 3 | jalan (bab lain) |
| `app/modules/auth/` | `router.py`, `service.py`, `repository.py`: register, login, `/auth/me` | 1 | jalan |
| `app/modules/projects/` | Contoh modul paling kecil dan paling bersih | 1 | jalan |
| `app/models.py` | Tabel inti: Org, User, Project, Transcript, MediaAsset, TranscriptSegment, Analysis, Theme, Verbatim, Implication, UsageRecord | 1 | jalan |
| `app/models_phase1.py` | Sesi rekaman, integrasi, import job, market, community thread | 2 | jalan (dipakai fitur integrasi dan QC) |
| `app/models_phase2.py` | Analysis grid, evidence, laporan content analysis, insight | 2 | jalan |
| `app/models_phase3.py` | Chat, vector store, saved prompt, knowledge base | 2 | sebagian (lihat Jebakan) |
| `app/models_phase4.py` | Open ends, concept test, kolaborasi, notifikasi, anggota project | 2 | sebagian |
| `app/models_phase5.py` | Clips, reels, template, job media, share link | 2 | jalan |
| `app/models_phase6.py` | Media file, highlight, custom AI model | 3 | tidak terpasang (sengaja dimatikan di `main.py`) |
| `app/models_phase7.py` | Cache visualisasi, co-occurrence tema, metrik | 3 | tidak terpasang (tidak di-import `main.py`, `env.py`, atau `celery_app.py`; dugaan: tabelnya hanya ada lewat migrasi) |
| `app/models_enterprise.py` | White label, audit log, export/import job, quota, custom field | 3 | terpasang; routernya tidak dipasang |
| `app/usage.py` | Hitung pemakaian bulanan dan batas paket | 2 | jalan (hanya untuk analisis legacy) |
| `app/celery_app.py` | Membuat objek Celery, broker dan backend = Redis | 1 | jalan |
| `app/tasks.py` | Daftar task Celery (QC, transkripsi, analisis, reel, dst.) | 2 | jalan (isi di bab lain) |
| `app/storage.py` | Penyimpanan media: lokal atau S3/MinIO | 2 | jalan |
| `alembic/env.py` | Konfigurasi Alembic: mengimpor semua model agar autogenerate lengkap | 1 | jalan |
| `alembic/versions/*.py` | 22 file migrasi, termasuk 4 merge | 1 | jalan |
| `../docker-compose.yml` | Stack lokal: db, redis, minio, backend, worker, frontend | 1 | jalan (frontend basi) |
| `docker-compose.yml`, `docker-compose.prod.yml` (di `backend/`) | Compose lain: nginx, flower, pgadmin, prometheus, grafana | 3 | tidak dipakai README (dugaan: sisa awal) |
| `Dockerfile` (di `backend/`) | Image Python 3.12 + ffmpeg + font, user non-root | 2 | jalan |
| `app/routers/*.py` | Router generasi lama | 2 | campuran (lihat tabel di 3.2) |
| `app/redis_cache.py`, `app/database_optimized.py`, `app/query_optimizations.py` | Cache dan optimasi query | 3 | tidak dipakai (tidak ada yang meng-import) |
| `app/auto_indexing.py` | Layanan indexing otomatis RAG | 3 | hanya dipanggil dari `routers/chat.py` legacy |

## 3. Cara kerjanya, langkah demi langkah

### 3.1 Urutan startup `main.py`

Urutan di file ini penting, karena Python menjalankan baris dari atas ke bawah saat modul di-import oleh `uvicorn app.main:app`.

1. **Import konfigurasi dan database**: `settings` dibuat dari `.env`, lalu `get_db`.
2. **Import model satu per satu** (`models`, `models_phase2`...`models_phase5`, `models_enterprise`, `models_phase1`). Tujuannya bukan memakai kelasnya, tetapi **mendaftarkan tabel** ke `Base.metadata` supaya relasi SQLAlchemy bisa diselesaikan. `models_phase6` sengaja dikomentari karena mendefinisikan ulang tabel `media_processing_jobs` yang sudah ada di `models_phase5` (komentar di kode: "duplicate table issue").
3. **Import `register_exception_handlers`** dari `core/http_errors.py`.
4. **Import router legacy**: `analyses, usage, chat, admin, quantitative, rag_config, analysis, collaboration, websocket`.
5. **Import router modul baru**: `auth, projects, transcripts, analysis_grids, concept_studies, project_chat, fieldwork_qc` (tiga router: utama, import, audit), `clips_reels, integrations`. Meng-import router modul juga ikut mendaftarkan model milik modul itu.
6. **Dua import berpagar `try/except ImportError`**: `routers.multimodal` dan `routers.clips`. Kalau gagal di-import, aplikasi tetap hidup dan router itu dilewati diam-diam.
7. **Buat `limiter`** (slowapi, pembatas laju berdasarkan IP) dan objek `app = FastAPI(...)`.
8. **Daftarkan handler error**: handler `RateLimitExceeded` dan handler domain exception.
9. **Pasang middleware**: `SecurityHeadersMiddleware` (header keamanan seperti `X-Frame-Options`) dan `CORSMiddleware` (daftar origin dari `settings.cors_origins`). Di Starlette, middleware yang ditambahkan terakhir berada paling luar, jadi CORS membungkus yang lain.
10. **Susun daftar `routers`** lalu `app.include_router(r.router)` untuk tiap item. Router `clips` legacy ditambahkan hanya kalau `has_clips`, `multimodal` hanya kalau `has_multimodal`.
11. **Endpoint `/health`**: mengecek database (`SELECT 1`), Redis (`ping`), dan sisa disk. Mengembalikan 200 kalau sehat, 503 kalau tidak. Kegagalan Redis hanya menurunkan status menjadi `degraded` kalau `celery_task_always_eager` mati.

Perhatikan komentar di file: tabel **tidak** dibuat saat startup. Skema dikelola Alembic (`alembic upgrade head`).

Status tiap router, berdasarkan `main.py`:

| router | prefix | status |
|---|---|---|
| `modules/auth` | `/auth` | JALAN SUNGGUHAN |
| `modules/projects` | `/projects` | JALAN SUNGGUHAN |
| `modules/transcripts`, `analysis`, `chat`, `concepts`, `clips`, `integrations` | tanpa prefix tetap (path lengkap di tiap router) | JALAN SUNGGUHAN (isi: bab lain) |
| `modules/fieldwork_qc` (3 router) | `/api/v1/fieldwork-qc` | JALAN SUNGGUHAN (isi: [Bab 2](02-fieldwork-qc.md)) |
| `routers/analyses.py` | tanpa prefix (`/transcripts/{id}/analyses`) | JALAN, pipeline lama, LLM mock kalau tanpa key |
| `routers/usage.py` | `/usage` | JALAN |
| `routers/analysis.py`, `chat.py`, `admin.py`, `quantitative.py`, `rag_config.py`, `collaboration.py`, `websocket.py` | `/api/v1/...`, `/ws` | TERPASANG, generasi lama; sebagian besar tidak dipakai UI |
| `routers/clips.py` (legacy) | `/api/v1` | TERPASANG (share link, template) |
| `routers/multimodal.py` | `/api/v1/multimodal` | TIDAK TERPASANG: meng-import `get_current_active_user` dari `deps.py`, padahal fungsi itu tidak ada, jadi `ImportError` ditelan |
| `routers/enterprise.py`, `ingestion.py`, `visualization.py` | `/api/v1/...` | TIDAK TERPASANG (tidak di-import `main.py`) |

### 3.2 Konfigurasi dan database

- `config.py`: kelas `Settings` membaca `.env` (`extra="ignore"`, variabel tak dikenal diabaikan). Objek tunggal `settings` di-import di mana-mana. Nilai default sengaja ramah dev: `database_url` default ke SQLite `./qualengine.db`, `redis_url` ke `localhost`, `transcription_provider` default `mock`, `celery_task_always_eager` default `False`. Kelompok pengaturan: infra, auth, LLM (`llm_provider`, `analysis_model`, `chat_model`), `mask_pii_for_ai`, OAuth Google dan Zoom, batas paket gratis, storage (`storage_backend`: `local` atau `s3`), ASR, dan daftar bahasa/mata uang Asia Tenggara.
- `database.py`: 16 baris. `create_engine` memakai `check_same_thread=False` hanya untuk SQLite. `get_db()` adalah generator: membuka `Session`, menyerahkannya ke endpoint (lewat `Depends`), lalu menutupnya di `finally`. Satu request = satu session. `autocommit=False`, jadi kode yang menulis harus memanggil `commit()` sendiri (repository yang melakukannya).
- Database dev/test bisa SQLite, produksi dan Docker memakai Postgres. Karena itu migrasi dan model harus netral terhadap keduanya (pernah ada bug SQLite-only, tercatat di `context/build-status.md`).

### 3.3 Satu permintaan nyata: `GET /projects`

Ikuti satu request dari browser sampai balasan (lihat diagram urutan di bagian 4):

1. Frontend mengirim `GET /projects?limit=20` dengan header `Authorization: Bearer <JWT>`.
2. Request melewati middleware: CORS (cek origin), lalu `SecurityHeadersMiddleware` yang menambah header di balasan.
3. FastAPI mencocokkan route ke `list_projects` di `modules/projects/router.py`. Fungsi ini punya parameter `svc = Depends(reader_service)`.
4. `reader_service` membutuhkan dua dependency: `get_current_user` dan `get_db`.
5. `get_current_user` (`deps.py`) mengambil token lewat `OAuth2PasswordBearer(tokenUrl="auth/login")`, lalu `security.decode_token` membaca klaim `sub` (id user). Token rusak atau kedaluwarsa: HTTP 401 "Invalid or expired token". User tidak ditemukan di DB: 401 "User not found".
6. `reader_service` membuat `ProjectService(ProjectRepository(db, user.org_id), user)`. **Di sinilah `org_id` pengguna dimasukkan ke repository.** Service tidak pernah menerima `org_id` dari request body atau URL.
7. Router memanggil `svc.list(skip, limit)`. Service meminta repository: `list()` menjalankan query dengan `filter(Project.org_id == self.org_id)`, menghitung `total`, mengurutkan `created_at` menurun.
8. Service membungkus hasil ke DTO `PaginatedResponse[ProjectOut]` (berisi `items, total, skip, limit, has_more`). FastAPI memvalidasi dengan `response_model` lalu mengirim JSON.

Jalur gagal yang layak diingat:

- `GET /projects/{id}` untuk project milik organisasi lain: `repo.get` mengembalikan `None`, service melempar `ResourceNotFoundException`, handler di `http_errors.py` mengubahnya menjadi **404** (bukan 403, supaya keberadaan data organisasi lain tidak bocor).
- `POST /projects` oleh user ber-role `viewer`: `require_role("admin", "researcher")` menolak dengan 403 "Insufficient role". Perhatikan ini `HTTPException` gaya lama dari `deps.py`, jadi bodinya `{"detail": "..."}` tanpa field `code`.
- `DELETE /projects/{id}` hanya `admin` (`admin_service`).

### 3.4 Pola MVVM per modul

Aturan (dari `context/architecture.md`, dicocokkan dengan kode modul `auth` dan `projects`):

| lapis | file | boleh | tidak boleh |
|---|---|---|---|
| View | `router.py` | parse request, pilih service lewat `Depends`, kembalikan DTO, pasang rate limit | query DB, aturan bisnis |
| ViewModel | `service.py` + DTO di `schemas.py` | aturan bisnis, cek tenant, ubah status, kirim task Celery, lempar exception domain | meng-import FastAPI, mengembalikan objek ORM |
| Model | `models.py` + `repository.py` | entitas SQLAlchemy, query terbatas per tenant | keputusan bisnis |

Contoh `modules/projects` (hanya empat file kecil):

- `router.py`: tiga fungsi pembangun service (`reader_service`, `writer_service`, `admin_service`) yang berbeda hanya pada dependency role. Endpoint tinggal satu baris.
- `service.py`: `ProjectService` dengan `create/list/get/delete`. Mengubah ORM menjadi `schemas.ProjectOut.model_validate(p)`.
- `repository.py`: `ProjectRepository(db, org_id)`. Semua query menyaring `org_id`.
- Entitas `Project` **tidak** ada di modul; tetap di `app/models.py` karena dipakai banyak modul. Skema DTO (`ProjectIn`, `ProjectOut`, `PaginatedResponse`) juga masih di `app/schemas.py` bersama.

Contoh `modules/auth` menambah dua hal: `AuthService.register` membuat Org lalu User dalam satu transaksi (rollback kalau gagal) dan user pertama otomatis `admin`; `limiter` slowapi dipasang di router (5 per menit untuk register, 10 per menit untuk login) karena rate limit adalah urusan HTTP.

Penanganan error ada di dua file `core/`: service melempar `ConflictException`, `ResourceNotFoundException`, dst. (`core/exceptions.py`), lalu `core/http_errors.py` memetakannya: Authentication 401, Authorization 403, NotFound 404, Validation 422, AlreadyExists dan Conflict dan InvalidState 409, PayloadTooLarge 413, Quota dan RateLimit 429, ExternalService 502, BusinessRule 400, sisanya 400. Kalau `details` berisi `field`, balasannya `{"detail": {"message", "field"}, "code": ...}` agar form frontend bisa menandai kolom yang salah.

### 3.5 Model data: peta per kelompok

Semua ID berupa string 32 karakter (`uuid4().hex`, fungsi `_uid` di `models.py`). Hampir semua tabel milik tenant punya `org_id` ber-index.

| kelompok | file | tabel utama | catatan |
|---|---|---|---|
| Inti | `models.py` | `orgs`, `users`, `projects`, `transcripts`, `media_assets`, `transcript_segments`, `analyses`, `themes`, `verbatims`, `implications`, `usage_records` | Dipakai semua modul |
| Ingestion dan integrasi (phase 1) | `models_phase1.py` | `recording_sessions`, `integrations`, `import_jobs`, `markets`, `community_threads` | `import_jobs` juga dipakai impor QC |
| Analisis kualitatif (phase 2) | `models_phase2.py` | `analysis_grids`, `grid_cells`, `evidence`, `content_analysis_reports`, `analysis_themes`, `insights` | Dipakai modul `analysis` |
| Chat dan RAG (phase 3) | `models_phase3.py` | `vector_stores`, `chat_sessions`, `chat_messages`, `saved_prompts`, `semantic_search_logs`, `knowledge_bases`, `chat_templates` | Embedding disimpan sebagai JSON |
| Open ends, konsep, kolaborasi (phase 4) | `models_phase4.py` | `open_end_questions`, `open_end_responses`, `code_frames`, `concept_tests`, `concept_evaluations`, `comments`, `activity_logs`, `notifications`, `project_members`, dst. | `concept_tests` dipakai modul `concepts` |
| Clips dan reels (phase 5) | `models_phase5.py` | `clips`, `reels`, `reel_items`, `clip_templates`, `media_processing_jobs`, `share_links` | Dipakai modul `clips` lewat re-export |
| Media dan AI kustom (phase 6) | `models_phase6.py` | `media_files`, `media_processing_jobs` (duplikat), `video_highlights`, `highlight_reels`, `custom_ai_models`, ... | Tidak di-import `main.py` |
| Visualisasi (phase 7) | `models_phase7.py` | `project_visualization_cache`, `theme_cooccurrences`, `timeseries_metrics`, `word_frequencies`, ... | Router visualisasi tidak dipasang |
| Enterprise | `models_enterprise.py` | `white_label_configs`, `audit_logs`, `data_export_jobs`, `data_import_jobs`, `usage_quotas`, `custom_fields`, ... | `Org` punya relasi ke `WhiteLabelConfig` dan `UsageQuota`, makanya file ini wajib di-import |
| Modul transkrip | `modules/transcripts/models.py` | `project_pii_terms`, `transcript_translations` | Masking PII dan terjemahan |
| Modul integrasi | `modules/integrations/models.py` | `oauth_connections` | Token OAuth Google/Zoom per user |
| Modul fieldwork QC | `modules/fieldwork_qc/models.py`, `capi/models.py` | `fieldwork_batches`, `interviews`, `qc_flags`, `interviewer_scores`, `qc_review_events`, `fieldwork_import_profiles` | Isi: [Bab 2](02-fieldwork-qc.md) |

Hubungan inti ada di ERD bagian 4. Dua catatan: (1) `modules/clips/models.py` tidak mendefinisikan tabel, hanya mengekspor ulang kelas dari `models_phase5.py`; (2) `fieldwork_batches.market_id` dan `integration_id` adalah rujukan lunak tanpa foreign key (komentar di kodenya: tabel itu belum tentu ada di setiap deployment).

### 3.6 Migrasi Alembic

- `alembic/env.py` meng-import semua modul model supaya `target_metadata = Base.metadata` lengkap. Komentarnya jelas: tanpa itu autogenerate akan mengusulkan menghapus tabel asli. **Kalau menambah file model baru, `env.py` (dan `main.py`, `celery_app.py`) harus ikut di-import**, kalau tidak model itu tak terlihat.
- Rantai migrasi (urutan berdasarkan `down_revision`, bukan tanggal file):
  1. `095ba3220dbd` initial, lalu `3c5ea1470132` (phase 1), `bd383c996227` (phase 3 chat/RAG), `f6160569f89c` (phase 4), `manual_001` (kolom name dan is_active pada user, status pada project), `a4ed82f6ee87` (phase 5 enterprise), `b7e9f3d2a1c8` (phase 6), `c3f8a9d5e2b7` (phase 7).
  2. `d1a2b3c4e5f6` (tabel Fieldwork QC), `e2b3c4d5f6a7` (perbaikan impor QC), `0c2580351b01` ("reconcile": membuat tabel yang model-nya ada tapi migrasinya terlewat).
  3. `b1a0c0d1e2f3` (`transcripts.speaker_roles`) lalu **bercabang tiga**: `c1a1b2c3d4e5` (oauth_connections), `c3c3d4e5f6a7` (kolom kutipan clips), `c4d4e5f6a7b8` (PII dan terjemahan). Digabung oleh **merge** `c5e5f6a7b8c9`.
  4. Bercabang dua: `c6f6a7b8c9d0` (concept tests kualitatif) dan `c7a7b8c9d0e1` (reels mask_pii). Digabung `c8b8c9d0e1f2`.
  5. Bercabang dua: `d1a1b2c3d4e5` (profil impor CAPI) dan `d2b2c3d4e5f6` (audit trail QC). Digabung `d3c3d4e5f6a7`, yang menjadi **head** tunggal.
- **Merge migration** adalah migrasi kosong yang `down_revision`-nya berupa tuple dua atau lebih revisi. Penyebabnya: beberapa agent paralel masing-masing membuat migrasi dari induk yang sama sehingga muncul beberapa "head". Alembic menolak `upgrade head` bila head-nya lebih dari satu, jadi dibuat satu migrasi penggabung.
- Perhatikan nama `b7e9f3d2a1c8` (phase 6) ada di rantai walau model phase 6 dimatikan di aplikasi: tabelnya tetap dibuat di database lewat migrasi. Tanggal "Create Date" di dua migrasi itu 2024-12-24 padahal lainnya 2026, artinya header tanggalnya tidak bisa dipercaya sebagai urutan.
- Docker menjalankan `alembic upgrade head` lalu `python seed.py` saat container backend naik (lihat `command` di compose).

### 3.7 Multi-tenant, JWT, RBAC

- **Tenant** = `Org`. Tiap `User`, `Project`, `Transcript`, dst. punya `org_id`. Dua mekanisme penjaga:
  - Gaya baru: repository dibuat dengan `org_id` dan semua query menyaringnya (contoh `ProjectRepository`).
  - Gaya lama: `owned_or_404(db, Model, id, org_id)` di `deps.py`, dipakai di `routers/analyses.py`, dst.
  - Tidak ada penjaga otomatis di level database (tidak ada row-level security). Keamanannya bergantung pada disiplin tiap query. Itu risiko, lihat bagian 8.
- **JWT**: `security.create_token(user_id)` menandatangani `{"sub", "exp"}` dengan HS256 memakai `settings.secret_key`. Masa berlaku `access_token_expire_minutes` (default 24 jam). `decode_token` mengembalikan `sub` atau `None`.
- **Password**: `security.hash_pw` memakai bcrypt. `verify_pw` punya jalur cadangan untuk hash SHA-256 lama (panjang 64 karakter) agar akun lama masih bisa masuk.
- **Mana yang dipakai**: `app/security.py`. `app/security_simple.py` tidak di-import oleh siapa pun (dicek dengan grep di seluruh `backend/`). `deps.py`, modul auth, `routers/clips.py`, `conftest.py`, dan test semuanya memakai `security.py`.
- **RBAC**: kolom `users.role` bertipe string. Nilai yang benar-benar dipakai kode: `admin`, `researcher`, `viewer`. `require_role("admin")` dipakai 9 kali dan `require_role("admin", "researcher")` 11 kali di seluruh `app/`. Endpoint yang hanya pakai `get_current_user` terbuka untuk semua role termasuk `viewer`.
- **WebSocket**: `get_current_user_ws(token, db)` menerima token sebagai argumen biasa dan memeriksa `is_active`.
- **Register** membuat Org baru dengan `plan="free"` dan user pertamanya `admin`.

### 3.8 Usage metering (`usage.py`)

Fitur ini kecil dan sempit:

- `month_count(db, org_id)`: jumlah baris `Analysis` milik organisasi sejak tanggal 1 bulan ini.
- `plan_limit(plan)`: paket `free` memakai `settings.free_plan_monthly_limit` (default 20); paket lain dianggap tanpa batas (`10 ** 9`).
- `record_usage(db, org_id, analysis_id, in_tok, out_tok)`: menambah baris `UsageRecord` berisi jumlah token.
- Penggunaan nyata: `routers/analyses.py` menolak dengan **HTTP 402** bila kuota habis sebelum membuat `Analysis` baru; `tasks.run_analysis` memanggil `record_usage` setelah pipeline selesai; `routers/usage.py` menampilkan ringkasannya di `GET /usage`.
- **Hanya pipeline analisis lama (tiga tahap, `app/llm.py`) yang diukur.** Grid analisis, content analysis, chat, dan QC di modul baru tidak memanggil `record_usage` (grep hanya menemukan satu pemanggil, di `tasks.py`). Tabel `usage_quotas` di `models_enterprise.py` adalah sistem kuota terpisah yang hanya disentuh router enterprise yang tidak terpasang.

### 3.9 Kenapa banyak file berawalan `phase`

Proyek dibangun dalam urutan "Phase 0 sampai 7" sebagai rencana fitur CoLoop-parity: phase 1 ingestion, 2 analisis grid, 3 chat/RAG, 4 open ends dan konsep dan kolaborasi, 5 clips dan enterprise, 6 media multimodal, 7 visualisasi (sumber: judul migrasi dan docstring tiap `models_phaseN.py`). Setiap phase ditulis (sebagian besar oleh agent) sebagai satu paket baru: `models_phaseN.py` + `schemas_phaseN.py` + `routers/xxx.py`, tanpa merapikan paket sebelumnya. Akibatnya:

- Nama file mencerminkan **kapan** kode ditulis, bukan **apa** domainnya. `models_phase4.py` memuat open ends, concept test, komentar, notifikasi, dan anggota project sekaligus.
- Bagian "phase" di `context/build-status.md` juga memakai penomoran lain ("Phase 1a-1e", "Phase 2a-2f", "Phase Q") yang berasal dari roadmap Direction B, **bukan** dari nomor `models_phaseN`. Dua sistem penomoran itu berbeda dan mudah tertukar.
- Direction B (2026-11-30) menghentikan pola ini: logika dipindah ke `modules/<domain>/` per domain dan penamaan `phaseN` ditinggalkan untuk kode baru. Migrasi dilakukan bertahap, satu modul per perubahan, dengan path API tidak berubah.

### 3.10 Celery dan Redis

- `celery_app.py` membuat `Celery("qual_engine", broker=settings.redis_url, backend=settings.redis_url)`. Redis berperan ganda: antrean pesan (broker) dan penyimpan hasil (backend).
- `include=["app.tasks", "app.modules.integrations.tasks"]` memberi tahu worker file mana yang berisi task. Di `app/tasks.py` ada 9 task bernama (antara lain `run_fieldwork_qc`, `import_fieldwork_batch`, `verify_interview_audio`, `transcribe_media`, `run_analysis_grid`, `run_analysis`, `render_reel`, `translate_transcript`, `run_concept_test`); modul integrasi menambah satu.
- File ini meng-import semua model karena worker adalah proses terpisah yang tidak lewat `main.py`; tanpa itu relasi seperti `Org -> WhiteLabelConfig` gagal dikonfigurasi (komentar di kode).
- `celery_task_always_eager=True` membuat `task.delay()` berjalan langsung di proses yang sama tanpa broker. Dipakai untuk test dan dev tanpa Redis (komentar di `config.py`). Dengan `task_eager_propagates=True`, error task ikut muncul ke pemanggil.
- Alur umum: endpoint membuat baris berstatus `pending`, memanggil `task.delay(id)`, langsung membalas; worker mengambil pesan dari Redis, mengubah status menjadi `running`, lalu `done` atau `error`. Contoh jelas ada di `routers/analyses.py` + `tasks.run_analysis`.
- Redis juga dicek oleh `/health`. File `redis_cache.py` yang berisi cache aplikasi tidak di-import siapa pun.

### 3.11 Docker Compose (`docker-compose.yml` di root)

Tidak dijalankan di bab ini; ini hasil membaca file. Enam layanan:

| layanan | image atau build | port host | catatan |
|---|---|---|---|
| `db` | `postgres:16-alpine` | 5433 -> 5432 | Punya healthcheck `pg_isready`. Volume `pgdata`. Image Postgres biasa, bukan image dengan pgvector |
| `redis` | `redis:7-alpine` | 6379 | Healthcheck `redis-cli ping` |
| `minio` | `minio/minio` | 9000, 9001 | Pengganti S3 lokal; healthcheck memakai `curl` |
| `backend` | build `./backend` | 8000 | Perintah: `alembic upgrade head && python seed.py && uvicorn ... --reload` |
| `worker` | build `./backend` | tanpa | Perintah: `celery -A app.celery_app worker --loglevel=info` |
| `frontend` | build `./frontend` | 5173 | Dockerfile Vite, **basi**; README menyuruh menjalankan frontend secara native di port 3000 |

Ketergantungan: `backend` menunggu `db`, `redis`, dan `minio` sehat (`condition: service_healthy`); `worker` menunggu `db` dan `redis` saja; `frontend` hanya `depends_on: backend` tanpa syarat sehat. `backend` dan `worker` memakai image yang sama, `env_file: .env`, dan bind-mount `./backend` ke `/app` (kode langsung terlihat tanpa build ulang), lalu menimpa `DATABASE_URL`, `REDIS_URL`, `S3_ENDPOINT_URL` ke nama layanan di jaringan Docker (`db`, `redis`, `minio`). Tidak ada layanan `celery beat` di compose root. Folder `backend/` memuat dua compose lain (`docker-compose.yml` dengan nginx, flower, pgadmin, beat; dan `docker-compose.prod.yml` dengan prometheus dan grafana) yang tidak disebut di README.

## 4. Diagram

Diagram 1: urutan startup `main.py`, dari import sampai aplikasi siap menerima request.

```mermaid
flowchart TD
  A["uvicorn memuat app.main"] --> B["config.py membaca env menjadi settings"]
  B --> C["import models inti dan phase 1 sampai 5 dan enterprise"]
  C --> D["models_phase6 DIKOMENTARI karena tabel dobel"]
  C --> E["import router legacy dan router modules"]
  E --> F{"routers.multimodal dan routers.clips bisa di-import?"}
  F -->|"clips ya"| G["has_clips True"]
  F -->|"multimodal ImportError"| H["has_multimodal False dilewati"]
  G --> I["buat limiter dan FastAPI app"]
  H --> I
  I --> J["register_exception_handlers"]
  J --> K["middleware SecurityHeaders lalu CORS"]
  K --> L["include_router untuk setiap router di daftar"]
  L --> M["endpoint health siap"]
```

Diagram 2: perjalanan satu request `GET /projects` melewati tiga lapis MVVM dan penjaga tenant.

```mermaid
sequenceDiagram
  participant FE as Frontend
  participant MW as Middleware
  participant RT as router projects
  participant DP as deps get_current_user
  participant SV as ProjectService
  participant RP as ProjectRepository
  participant DB as Database
  FE->>MW: GET /projects dengan Bearer token
  MW->>RT: lanjutkan request
  RT->>DP: Depends reader_service
  DP->>DB: db.get User dari sub token
  DB-->>DP: User beserta org_id
  DP-->>RT: user valid atau 401
  RT->>SV: ProjectService dibuat dengan org_id user
  RT->>SV: svc.list skip limit
  SV->>RP: list skip limit
  RP->>DB: SELECT projects WHERE org_id sama
  DB-->>RP: baris project dan total
  RP-->>SV: items dan total
  SV-->>RT: PaginatedResponse ProjectOut
  RT-->>FE: JSON 200
```

Diagram 3: tiga lapis MVVM dan jalur error dari service ke HTTP.

```mermaid
flowchart LR
  V["router.py View"] -->|"memanggil"| S["service.py dan schemas ViewModel"]
  S -->|"memanggil"| R["repository.py Model"]
  R -->|"membaca menulis"| M["models SQLAlchemy"]
  S -.->|"melempar"| X["core exceptions DomainException"]
  X -->|"ditangkap oleh"| H["core http_errors handler"]
  H -->|"balasan 404 409 422 dst"| V
```

Diagram 4: relasi tabel inti di `models.py` (kunci utama dan `org_id` sebagai pagar tenant).

```mermaid
erDiagram
  ORGS ||--o{ USERS : "punya"
  ORGS ||--o{ PROJECTS : "punya"
  USERS ||--o{ PROJECTS : "created_by"
  PROJECTS ||--o{ TRANSCRIPTS : "berisi"
  PROJECTS ||--o{ MEDIA_ASSETS : "berisi"
  MEDIA_ASSETS ||--o{ TRANSCRIPTS : "source_media_id"
  TRANSCRIPTS ||--o{ TRANSCRIPT_SEGMENTS : "dipecah"
  TRANSCRIPTS ||--o{ ANALYSES : "dianalisis"
  ANALYSES ||--o{ THEMES : "hasil"
  THEMES ||--o{ VERBATIMS : "kutipan"
  ANALYSES ||--o{ IMPLICATIONS : "hasil"
  ORGS ||--o{ USAGE_RECORDS : "dihitung"
  ANALYSES ||--o{ USAGE_RECORDS : "token"
  ORGS {
    string id PK
    string plan
  }
  USERS {
    string id PK
    string org_id FK
    string role
  }
  PROJECTS {
    string id PK
    string org_id FK
    string status
  }
  TRANSCRIPTS {
    string id PK
    string org_id FK
    string project_id FK
    string transcription_status
  }
```

Diagram 5: rantai migrasi Alembic dengan tiga titik cabang dan merge (bagian awal diringkas jadi satu kotak).

```mermaid
flowchart TD
  A["095ba3220dbd sampai c3f8a9d5e2b7 phase 1 sampai 7 dan manual_001"] --> B["d1a2b3c4e5f6 tabel fieldwork QC"]
  B --> C["e2b3c4d5f6a7 perbaikan impor QC"]
  C --> D["0c2580351b01 reconcile tabel yang terlewat"]
  D --> E["b1a0c0d1e2f3 speaker_roles"]
  E --> F1["c1a1b2c3d4e5 oauth_connections"]
  E --> F2["c3c3d4e5f6a7 kolom kutipan clips"]
  E --> F3["c4d4e5f6a7b8 PII dan terjemahan"]
  F1 --> M1["c5e5f6a7b8c9 MERGE"]
  F2 --> M1
  F3 --> M1
  M1 --> G1["c6f6a7b8c9d0 concept tests kualitatif"]
  M1 --> G2["c7a7b8c9d0e1 reels mask_pii"]
  G1 --> M2["c8b8c9d0e1f2 MERGE"]
  G2 --> M2
  M2 --> H1["d1a1b2c3d4e5 profil impor CAPI"]
  M2 --> H2["d2b2c3d4e5f6 audit trail QC"]
  H1 --> M3["d3c3d4e5f6a7 MERGE head"]
  H2 --> M3
```

Diagram 6: ketergantungan layanan di `docker-compose.yml` root.

```mermaid
flowchart TD
  DB["db Postgres 16 host 5433"] --> BE["backend uvicorn host 8000"]
  RD["redis host 6379"] --> BE
  MN["minio host 9000 dan 9001"] --> BE
  DB --> WK["worker celery"]
  RD --> WK
  BE --> FE["frontend Vite basi host 5173"]
  BE -.->|"alembic upgrade head lalu seed.py"| DB
  BE -.->|"task delay lewat Redis"| RD
  RD -.->|"pesan diambil"| WK
  WK -.->|"menulis hasil"| DB
```

## 5. Istilah penting

| istilah | artinya di proyek ini |
|---|---|
| Tenant / multi-tenant | Satu database dipakai banyak organisasi. Pemisahnya kolom `org_id` di hampir semua tabel |
| Org | Organisasi pelanggan (misalnya Kadence). Tabel `orgs`, punya `plan` (`free` atau selain itu) |
| MVVM (versi API) | View = `router.py`, ViewModel = `service.py` + DTO, Model = `models.py` + `repository.py` |
| DTO | Data Transfer Object: kelas Pydantic di `schemas.py` yang menjadi bentuk data masuk dan keluar API |
| ORM entity | Kelas SQLAlchemy yang mewakili satu tabel (`models.Project`) |
| Repository | Kelas yang membungkus query; di modul baru ia diinisialisasi dengan `org_id` |
| Dependency (`Depends`) | Mekanisme FastAPI untuk menyuntikkan sesuatu ke fungsi endpoint (session DB, user saat ini, service) |
| Domain exception | Exception milik aturan bisnis (`core/exceptions.py`); belum tahu apa-apa soal HTTP |
| JWT | Token bertanda tangan berisi id user (`sub`) dan waktu kedaluwarsa; dikirim sebagai `Authorization: Bearer` |
| RBAC | Pembatasan akses berdasarkan role: `admin`, `researcher`, `viewer` |
| Legacy | Kode generasi lama: `app/routers/*`, `models_phaseN.py`, `schemas_phaseN.py` |
| Phase (di nama file) | Nomor paket fitur lama (1 sampai 7), bukan nomor roadmap Direction B |
| Alembic / head | Alat migrasi skema; "head" adalah migrasi terbaru; harus tepat satu |
| Merge migration | Migrasi kosong yang menggabungkan dua atau lebih head menjadi satu |
| Celery worker | Proses terpisah yang mengerjakan task berat dari antrean Redis |
| Eager mode | `celery_task_always_eager`: task dijalankan langsung di proses pemanggil, tanpa Redis |
| Rate limit | Pembatasan jumlah request per menit per IP (slowapi), mis. 10 per menit untuk login |
| MinIO | Server penyimpanan kompatibel S3 untuk dev; dipilih lewat `storage_backend=s3` dan `S3_ENDPOINT_URL` |
| Usage metering | Penghitungan analisis per bulan dan token per organisasi (`usage.py`) |

## 6. Daftar yang harus dipelajari

- [ ] (±30 mnt) Baca `backend/app/config.py` dan `backend/app/database.py` sampai bisa menjawab: pengaturan mana yang menentukan apakah aplikasi berjalan di SQLite atau Postgres, dan apa yang terjadi pada session DB setelah request selesai?
- [ ] (±30 mnt) Baca `backend/app/main.py` dari atas ke bawah sampai bisa menjawab: router mana yang benar-benar terpasang, mana yang dilewati diam-diam, dan kenapa `models_phase6` dikomentari?
- [ ] (±30 mnt) Baca `backend/app/security.py`, `backend/app/deps.py` lalu `modules/auth/service.py` sampai bisa menjawab: apa isi token, siapa yang memeriksanya, dan di titik mana role dicek?
- [ ] (±30 mnt) Baca ketiga file `modules/projects/` (router, service, repository) sampai bisa menjawab: di baris mana `org_id` masuk, dan kenapa project milik organisasi lain menghasilkan 404?
- [ ] (±30 mnt) Baca `core/exceptions.py` dan `core/http_errors.py` sampai bisa menjawab: exception apa menjadi status berapa, dan kapan bodi balasan memuat `field`?
- [ ] (±30 mnt) Baca `backend/app/models.py` dan gambar sendiri ERD-nya di kertas sampai bisa menjawab: tabel mana yang membawa `org_id`, dan tabel mana yang tidak (ingat `themes`)?
- [ ] (±30 mnt) Lihat daftar `__tablename__` di `models_phase1` sampai `models_enterprise` (grep) sampai bisa menjawab: kelompok tabel mana yang dipakai modul baru, mana yang hanya dipakai router lama?
- [ ] (±30 mnt) Baca `alembic/env.py` dan telusuri `down_revision` di `alembic/versions/` sampai bisa menjawab: mengapa ada empat migrasi merge, dan apa yang terjadi bila dua agent membuat migrasi dari induk yang sama?
- [ ] (±30 mnt) Baca `celery_app.py`, lalu `routers/analyses.py` bersama `tasks.run_analysis` sampai bisa menjawab: apa beda mode eager dan mode worker, dan di mana status `pending` berubah menjadi `done`?
- [ ] (±30 mnt) Baca `usage.py` dan tiga pemanggilnya sampai bisa menjawab: fitur mana yang terkena batas paket gratis dan fitur mana yang lolos tanpa dihitung?
- [ ] (±30 mnt) Baca `docker-compose.yml` sampai bisa menjawab: urutan layanan naik, siapa menunggu siapa, dan apa yang dijalankan container `backend` sebelum uvicorn?
- [ ] (±30 mnt) Baca `context/architecture.md` bagian "Backend conventions" sampai bisa menjawab: modul mana yang sudah dimigrasi ke MVVM dan mana yang masih legacy?

## 7. Cek pemahaman

1. Seorang user dengan role `viewer` memanggil `POST /projects` dan `GET /projects/{id}` milik organisasi lain. Apa status dan bentuk balasan kedua panggilan itu, dan file mana yang menghasilkan masing-masing?
2. Jika kamu menambah file `models_phase8.py` dengan satu tabel baru dan hanya meng-import-nya di `main.py`, apa yang bisa salah di Alembic dan di Celery worker, dan mengapa?
3. Menurut `alembic upgrade head`, apa yang akan terjadi bila dua cabang migrasi baru dibuat dari `d3c3d4e5f6a7` tanpa merge? Bagaimana cara memperbaikinya tanpa mengubah migrasi yang sudah diterapkan?
4. Seorang pelanggan paket `free` sudah membuat 20 analisis bulan ini lewat pipeline lama. Lalu ia menjalankan analysis grid dan chat proyek di modul baru. Mana yang ditolak, mana yang lolos, dan apa buktinya di kode?
5. Backend di Docker memakai `DATABASE_URL` yang menunjuk `db:5432`, tetapi kamu membuka Postgres dari laptop. Port berapa yang dipakai dan di bagian compose mana kamu melihatnya? Apa yang terjadi pada worker kalau Redis belum sehat?

## 8. Jebakan dan hal yang belum beres

- **Dua generasi kode, nama kembar.** `routers/chat.py` (legacy, `/api/v1/chat`) dan `modules/chat/` (baru) sama-sama terpasang; begitu pula `routers/clips.py` dan `modules/clips/`, `routers/analysis.py` dan `modules/analysis/`. Di `main.py` nama variabel diberi alias (`analysis_grids`, `project_chat`, `clips_reels`) untuk membedakan. `context/architecture.md` menyebut router chat dan analysis legacy tidak dipakai UI; itu klaim dokumen, tidak saya verifikasi di frontend.
- **`multimodal` rusak dan tersembunyi.** `main.py` menelan `ImportError`, jadi tidak ada peringatan. Penyebab yang terlihat di kode: `routers/multimodal.py` meng-import `get_current_active_user` yang tidak ada di `deps.py`. `context/architecture.md` juga menyebut `settings.STORAGE_PATH` dan tabrakan tabel `media_processing_jobs` (sengaja tidak diverifikasi ulang di bab ini). Tabel phase 6 tetap dibuat oleh migrasi `b7e9f3d2a1c8` walau tidak ada model aktifnya.
- **Direktori kosong yang menyesatkan.** `backend/app/core/exceptions/` dan `core/security/` adalah folder kosong, berdampingan dengan `exceptions.py`. Import tetap menunjuk ke `exceptions.py` (folder tanpa `__init__.py` tidak mengalahkan file modul, dugaan berdasar aturan import Python). `context/architecture.md` bahkan menulis bahwa `core/security` sudah dihapus.
- **`security_simple.py` hidup tapi mati.** Isinya hash SHA-256 tanpa garam dan berlabel "NOT for production". Tidak ada yang meng-import, tapi bila suatu hari tertukar, akun lama dan baru tidak akan cocok. `security.verify_pw` juga masih menerima hash SHA-256 sebagai cadangan, sehingga akun dengan hash lemah bisa masuk dan tidak otomatis di-upgrade ke bcrypt (dugaan: tidak ada kode re-hash yang saya temukan).
- **`refresh_token` sama dengan `access_token`.** `AuthService._tokens_for` membuat dua token identik; ada `TODO(auth)` di kodenya. Tidak ada endpoint refresh yang saya lihat di modul auth.
- **`SECRET_KEY` punya nilai bawaan** (`dev-secret-change-me`) di `config.py`. Kalau `.env` produksi lupa mengisinya, semua token bisa dipalsukan. Nilainya tidak saya baca dari `.env`.
- **`get_current_user` tidak memeriksa `is_active`.** Pengecekan hanya ada saat login (`AuthService.login`) dan di jalur WebSocket. Token yang masih berlaku milik akun yang dinonaktifkan tetap diterima HTTP sampai kedaluwarsa (24 jam).
- **Role: enum dan kenyataan berbeda.** `models_phase4.UserRole` mendefinisikan tujuh role (`super_admin`, `org_admin`, `team_lead`, ...), sedangkan kode otorisasi hanya memakai `admin`, `researcher`, `viewer` sebagai string. Role enum itu tidak menjadi dasar `require_role`.
- **Tenant isolation tergantung disiplin.** Tidak ada row-level security. Modul baru aman karena repository memfilter `org_id`; router legacy bergantung pada `owned_or_404` yang harus diingat di tiap endpoint. Kolom `themes` dan `verbatims` tidak punya `org_id` (aman hanya lewat induknya, `analyses`).
- **Metering sempit.** Lihat 3.8: hanya pipeline analisis lama yang dihitung dan dibatasi. Biaya LLM dari grid dan chat tidak tercatat di `usage_records`. Kalau ada rencana penagihan per organisasi, ini celah.
- **CLAUDE.md bilang "pgvector RAG", kode bilang JSON.** `models_phase3.py` menyimpan embedding sebagai kolom JSON (komentar: pgvector hanya "would be"), dan compose memakai `postgres:16-alpine` biasa. Jadi pencarian vektor yang sungguhan di Postgres belum ada; apa yang dilakukan RAG sebenarnya dibahas di bab chat.
- **Compose root: frontend basi.** `frontend/Dockerfile` masih Vite (port 5173), padahal frontend sekarang Next.js di 3000. `context/build-status.md` dan README sudah mengakui ini. `CORS_ORIGINS` di compose sudah mencakup 3000 dan 5173.
- **Compose ganda.** `backend/docker-compose.yml` dan `.prod.yml` memuat layanan lain (nginx, flower, pgadmin, prometheus, grafana, beat) dan nama layanan berbeda (`postgres` vs `db`). Tidak ada dokumen yang menyuruh memakainya; jangan mengira keduanya sama dengan compose root.
- **Merge migration dan header tanggal.** Dua migrasi phase 6 dan 7 memiliki tanggal 2024 padahal berada di tengah rantai 2026. Jangan mengurutkan migrasi berdasarkan tanggal atau nama file; urutannya hanya `down_revision`. Nama revisi `manual_001` juga berbeda gaya dari yang lain.
- **File performa yang tidak dipakai.** `redis_cache.py`, `database_optimized.py`, `query_optimizations.py` tidak di-import siapa pun. `auto_indexing.py` hanya dipakai router chat legacy. Jangan menganggap sistem punya cache aplikasi atau optimasi query otomatis.
- **Angka tes di dokumen berbeda-beda.** README dan `architecture.md` menyebut 344 lulus; `build-status.md` terbaru menyebut 631 lulus. Bab ini tidak menjalankan tes; angka terbaru ada di `build-status.md` (tanggal 2026-12-29).
- **Bab ini tidak menjalankan apa pun.** Semua isi berasal dari membaca kode. Hal yang ditandai "dugaan" belum dibuktikan dengan eksekusi.

Lanjut ke bab fitur: Fieldwork QC di [Bab 2](02-fieldwork-qc.md). Bab lain tentang analisis, chat, konsep, transkrip, clips, dan integrasi mengikuti daftar isi manual.
