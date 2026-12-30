# Bab 5 · Kode lama: RAG, kuantitatif, enterprise
> Bab ini adalah peta kebenaran untuk kode "generasi lama" di `backend/app/routers/*` dan file-file pendukungnya (RAG, kuantitatif, enterprise, visualisasi, websocket). Sebagian besar kode ini terpasang di server tetapi tidak dipanggil satu pun layar frontend, sebagian berisi data mock, dan sebagian bahkan tidak bisa di-import. Tujuannya supaya kamu tahu mana yang aman diabaikan, mana yang perlu dipelajari, dan mana yang kandidat dihapus.

Semua klaim di bab ini dibaca dari kode (bukan dari dokumen konteks). Tidak ada yang dijalankan. Hal yang disimpulkan tanpa melihat langsung diberi tanda "(dugaan)".

## 1. Untuk apa

Repo ini dibangun dalam fase-fase (Phase 1 sampai 7). Fase awal menulis banyak endpoint di folder `backend/app/routers/` dengan model `models_phaseN.py` dan skema `schemas_phaseN.py`. Lalu arah proyek berubah (Direction B, lihat `CLAUDE.md`): backend dipecah per domain di `backend/app/modules/*` dengan pola MVVM, dan frontend dibangun ulang mengikuti pola `views` + `logic` hook. Modul baru (auth, projects, transcripts, analysis, chat, clips, concepts, fieldwork_qc, integrations) menggantikan sebagian router lama.

Akibatnya ada dua lapisan kode yang hidup berdampingan:

- Lapisan baru di `backend/app/modules/*`. Inilah yang dipakai layar frontend.
- Lapisan lama di `backend/app/routers/*`. Ada yang masih ter-mount di API, tapi frontend tidak memanggilnya.

Bab ini memetakan lapisan lama itu satu per satu dan menjawab tiga hal: apakah di-mount, apakah ada layar yang memakainya, dan apakah ada uji. Bab ini juga menjelaskan RAG lama (pencarian semantik dengan embedding) secara rinci karena itu bagian paling rumit dan paling sering disalahpahami.

Cara membaca status (dipakai di seluruh bab):

| Status | Arti |
|---|---|
| JALAN SUNGGUHAN | Ter-mount, kodenya nyata, dan dipakai layar frontend atau diuji lewat HTTP |
| JALAN TAPI MOCK | Ter-mount dan bisa dipanggil, tapi isinya data tiruan atau jalur tiruan kalau kunci API tidak ada |
| TERPASANG TAPI TIDAK DIPAKAI | Ter-mount di `main.py`, tapi tidak ada layar frontend yang memanggil path-nya |
| TIDAK TERPASANG | Tidak di-mount, atau gagal di-import sehingga tidak pernah aktif |

Catatan penting: untuk router lama, tidak ada satu pun yang berstatus "JALAN SUNGGUHAN" dalam arti dipakai layar. Yang paling dekat adalah router clips lama, yang lolos uji HTTP tapi UI memakai modul clips yang baru.

## 2. Peta file

### 2a. Peta kebenaran router

Cara memeriksa: (1) `backend/app/main.py` bagian `routers = [...]` dan blok `try/except ImportError`; (2) pencarian path API di `frontend/` (semua panggilan API frontend ada di `frontend/store/requests/*.ts` dan `frontend/lib/services/auth-service.ts`); (3) pencarian path di `backend/tests`.

| Router (file) | Prefix | Jumlah endpoint | Di-mount di main.py | Dipanggil frontend | Uji di backend/tests | Status |
|---|---|---|---|---|---|---|
| `routers/analyses.py` | tanpa prefix (`/transcripts/{id}/analyses`) | 3 | Ya | Tidak | Hanya `tests/smoke.py` (skrip manual, bukan `test_*.py`) | TERPASANG TAPI TIDAK DIPAKAI. Ini pipeline analisis MVP awal, lewat `tasks.run_analysis` dan `llm.py` yang punya jalur mock |
| `routers/usage.py` | `/usage` | 1 | Ya | Tidak | Hanya `tests/smoke.py` | TERPASANG TAPI TIDAK DIPAKAI |
| `routers/analysis.py` | `/api/v1/analysis` | 21 | Ya | Tidak (UI memakai `/grids` dari `modules/analysis`) | Tidak ada uji HTTP. `test_phase2.py` hanya menguji service-nya | JALAN TAPI MOCK. `analysis_grid.py` memuat ekstraksi tema "mock implementation" (baris sekitar 227 dan 265) |
| `routers/chat.py` | `/api/v1/chat` | 17 | Ya | Tidak (UI memakai `/projects/{id}/chats` dari `modules/chat`) | Tidak ada uji HTTP. `test_phase3.py` menguji service RAG-nya | JALAN TAPI MOCK. Embedding selalu mock (lihat bagian 3) |
| `routers/admin.py` | `/api/v1/admin` | 11 | Ya | Tidak. `frontend/app/admin/page.tsx` hanya kartu "Coming Soon" | Tidak ada | TERPASANG TAPI TIDAK DIPAKAI. Kodenya membaca tabel nyata |
| `routers/quantitative.py` | `/api/v1/quant` | 12 | Ya | Tidak | 2 panggilan di `test_concept_tests_module.py` (hanya endpoint concept-tests) | JALAN TAPI MOCK. `open_ends.py` memakai coding mock kalau `ANTHROPIC_API_KEY` kosong |
| `routers/rag_config.py` | `/api/v1/rag-config` | 4 | Ya | Tidak | Tidak ada | TERPASANG TAPI TIDAK DIPAKAI. Hanya alat diagnosa untuk admin |
| `routers/collaboration.py` | `/api/v1/collaboration` | 7 | Ya | Tidak. Hanya ada `frontend/types/collaboration.ts` (tipe saja) | Tidak ada | TERPASANG TAPI TIDAK DIPAKAI |
| `routers/websocket.py` | `/ws` | 3 (websocket) | Ya | Tidak. `frontend/lib/hooks/useWebSocket.ts` ada, tapi tidak di-import file lain | Tidak ada | JALAN TAPI MOCK. Endpoint stream chat mengirim teks "simulated streaming response" (baris sekitar 197) |
| `routers/clips.py` (lama) | `/api/v1` | 19 | Ya, lewat `has_clips` (impor berhasil) | Tidak. UI memanggil `/projects/{id}/clips` dari `modules/clips` | `test_phase5.py` menguji path `/api/v1/...` lewat HTTP | JALAN SUNGGUHAN di level API, tapi TERPASANG TAPI TIDAK DIPAKAI oleh UI. Dipakai tes lama |
| `routers/multimodal.py` | `/api/v1/multimodal` | 12 | Tidak. Impor gagal, `has_multimodal = False` | Tidak | Tidak ada | TIDAK TERPASANG. Mengimpor `app.utils` yang tidak ada, dan `process_media_file` serta `generate_highlights` yang tidak ada di `tasks.py` |
| `routers/enterprise.py` | `/api/v1/enterprise` | 16 | Tidak. Baris impor dan daftarnya di-komentari | Tidak | Tidak ada | TIDAK TERPASANG. Kalau diaktifkan, impor gagal: `services/export_import_service.py` mengimpor `AnalysisInsight` dari `models_phase3`, dan kelas itu tidak ada di mana pun |
| `routers/visualization.py` | `/api/v1/visualization` | 14 | Tidak. Tidak pernah diimpor di `main.py` | Tidak | Tidak ada | TIDAK TERPASANG. Juga akan gagal impor karena memakai `from ..auth import get_current_user` padahal `app/auth.py` tidak ada. Servicenya menghasilkan data mock |
| `routers/ingestion.py` | `/api/v1/ingestion` | 5 | Tidak. Tidak pernah diimpor di `main.py` | Tidak | Tidak (yang diuji `test_phase1.py` adalah `app/ingestion.py`, bukan routernya) | TIDAK TERPASANG |

Total endpoint di router lama: sekitar 145. Yang ter-mount: sekitar 98. Yang dipanggil UI: 0.

### 2b. Peta file pendukung (non-router)

Prioritas: 1 = baca dulu, 3 = boleh nanti. Status memakai istilah di bagian 1.

| File | Tugasnya | Prioritas | Status |
|---|---|---|---|
| `backend/app/embeddings.py` | `EmbeddingService` (membuat vektor), `ChunkingService` (memotong teks), `VectorStoreService` (simpan dan cari) | 1 | mock (selalu, lihat bagian 3) |
| `backend/app/rag.py` | `RAGService`: sesi chat, ambil konteks, panggil Claude atau jawaban mock | 1 | mock |
| `backend/app/models_phase3.py` | Tabel `vector_stores`, `chat_sessions`, `chat_messages`, template, prompt tersimpan | 1 | jalan (tabel `chat_sessions` dan `chat_messages` juga dipakai modul chat baru) |
| `backend/app/auto_indexing.py` | Mengindeks transkrip atau evidence yang belum punya vektor | 2 | tidak dipakai (hanya dipanggil 3 endpoint admin di `routers/chat.py`) |
| `backend/app/routers/rag_config.py` | Cek status kunci OpenAI dan Anthropic, dan mode (mock atau nyata) | 2 | tidak dipakai |
| `backend/app/open_ends.py` | Coding jawaban terbuka survei (code frame, auto-code) | 2 | mock tanpa kunci |
| `backend/app/concept_testing.py` | Layanan concept test kuantitatif (dipakai `routers/quantitative.py`) | 3 | mock tanpa kunci (dugaan, polanya sama dengan `open_ends.py`) |
| `backend/app/statistical_analysis.py` | `StatisticalAnalyzer`: reliabilitas antar-coder, frekuensi kode, sentimen | 3 | tidak dipakai. Tidak ada file lain yang mengimpornya |
| `backend/app/redis_cache.py` | `RedisCache` dan `CacheKeys` | 3 | tidak dipakai. Tidak ada yang mengimpornya |
| `backend/app/query_optimizations.py` | Kumpulan query teroptimasi (`OptimizedQueries`) | 3 | tidak dipakai. Tidak ada yang mengimpornya |
| `backend/app/database_optimized.py` | Engine dan `get_db` alternatif dengan pool tuning | 3 | tidak dipakai. `main.py` memakai `app/database.py` |
| `backend/app/websocket_manager.py` | `ConnectionManager` in-memory (ruang per project, presence, typing) | 2 | dipakai oleh `routers/websocket.py` dan `routers/collaboration.py`, tapi UI tidak memakai |
| `backend/app/models_enterprise.py` | 9 tabel enterprise: white label, audit log, export dan import job, kuota, custom field | 3 | tabelnya terdaftar (diimpor di `main.py`, `celery_app.py`, `seed.py`), routernya mati |
| `backend/app/schemas_phase5.py` | Skema Pydantic untuk router clips lama | 3 | jalan (dipakai `routers/clips.py`) |
| `backend/app/schemas_phase6.py` | Skema untuk multimodal | 3 | tidak dipakai (hanya oleh router yang tidak terpasang) |
| `backend/app/schemas_phase7.py` | Skema untuk visualisasi | 3 | tidak dipakai (hanya oleh router yang tidak terpasang) |
| `backend/app/models_phase6.py` | Tabel media_files, video_highlights, custom_ai_models | 3 | tidak dipakai. Impor di `main.py` di-komentari karena "duplicate table issue" (tabel `media_processing_jobs` juga ada di `models_phase5.py`) |
| `backend/app/services/aggregation_service.py` | Agregasi untuk visualisasi (word cloud, network graph, heatmap), banyak fungsi `_generate_mock_*` | 3 | mock, tidak dipakai |
| `backend/app/services/metrics_service.py` | Metrik pembicara dan engagement, sebagian mock | 3 | mock, tidak dipakai |
| `backend/app/services/cache_service.py` | Cache bertingkat; punya salinan sendiri `RedisCache` (kembar dengan `redis_cache.py`) | 3 | tidak dipakai |
| `backend/app/services/audit_service.py` | `AuditService` untuk audit log enterprise | 3 | tidak dipakai. Jangan dicampur dengan audit QC di `modules/fieldwork_qc/audit` |
| `backend/app/services/export_import_service.py` | Ekspor dan impor data satu project dalam zip | 3 | tidak terpasang, tidak bisa diimpor (`AnalysisInsight` tidak ada) |
| `backend/app/services/media_processor.py` | Pembungkus ffmpeg untuk potong klip dan gabung reel | 3 | dipakai router clips lama dan `tasks.py`; jatuh ke mock kalau `ffmpeg` tidak ada |
| `backend/app/services/video_sync_service.py`, `waveform_service.py` | Pendukung multimodal (sinkron video, gelombang audio) | 3 | tidak dipakai |

## 3. Cara kerjanya, langkah demi langkah

Kita ikuti satu kejadian nyata di RAG lama: seorang admin ingin bertanya "apa tema harga di proyek ini?" lewat `POST /api/v1/chat/sessions/{id}/messages`. Ingat: tidak ada layar yang melakukan ini. Ini hanya bisa dicoba lewat alat seperti Swagger (`/docs`) atau skrip. Rangkaian ini membuktikan bagaimana kode itu berperilaku.

**Langkah 0 (prasyarat): mengisi indeks.** Pencarian hanya bisa menemukan teks yang sudah dipotong dan diberi vektor. Tidak ada kode yang otomatis melakukannya. Pencarian di seluruh `backend/app` menunjukkan `VectorStoreService` hanya dipanggil dari `routers/chat.py`, `auto_indexing.py`, dan `rag.py`. Jadi seseorang harus memanggil `POST /api/v1/chat/index` (satu transkrip), atau `POST /api/v1/chat/index/auto` dan `/index/all` (admin saja), atau menjalankan `run_auto_indexing` sendiri. Saat transkrip baru diunggah lewat UI, tidak ada pengindeksan.

**Langkah 1: memotong teks jadi chunk.** `VectorStoreService.index_transcript` (`backend/app/embeddings.py`) mengambil semua `TranscriptSegment` urut `idx`, lalu `ChunkingService.chunk_transcript` menggabungkannya. Aturannya sederhana:

- Tiap segmen ditulis sebagai `"<pembicara>: <teks>"`.
- Segmen ditumpuk ke chunk yang sama sampai panjang teks lewat `chunk_size = 500` karakter, lalu mulai chunk baru.
- Tidak ada overlap antar chunk pada jalur transkrip. Parameter `chunk_overlap = 50` hanya dipakai mode `_chunk_by_characters`, yang tidak dipanggil dari `index_transcript`.
- Setiap chunk membawa metadata: daftar pembicara, `segment_ids`, waktu mulai dan selesai.
- Kalau satu segmen sendiri lebih panjang dari 500 karakter, dia tetap jadi satu chunk utuh (tidak dipecah lagi). Chunk bisa melebihi 500 karakter.

**Langkah 2: membuat embedding.** Embedding adalah daftar 1536 angka yang mewakili "makna" teks, supaya teks yang mirip punya angka yang mirip. `EmbeddingService` memilih mode di `__init__`:

- Ia mengecek `settings.openai_api_key`. Tapi `backend/app/config.py` tidak punya field `openai_api_key` (yang ada hanya `anthropic_api_key`, `llm_provider`, `redis_url`, dan lain-lain), dan config memakai `extra="ignore"`. Jadi variabel lingkungan `OPENAI_API_KEY` diabaikan, `hasattr(settings, 'openai_api_key')` bernilai salah, dan `use_mock` menjadi benar.
- Kesimpulannya (dari kode, tanpa dijalankan): dengan konfigurasi sekarang, embedding selalu mock. Jalur OpenAI baru bisa aktif kalau seseorang menambah field `openai_api_key` di `config.py` (dan itu perubahan kode, di luar tugas kamu sekarang).
- Mock bukan acak murni. `_mock_embedding` memakai hash SHA-256 teks sebagai seed, membuat 1536 angka acak, lalu menambah sedikit "struktur": panjang teks, kata kunci (`price`, `quality`, `harga`, `kualitas`, dan 8 lainnya), dan petunjuk bahasa Indonesia atau Inggris. Hasilnya deterministik (teks sama, vektor sama) tapi maknanya palsu. Kalimat "harganya mahal" dan "biayanya terlalu tinggi" tidak akan terdeteksi mirip.
- Sekalipun kunci OpenAI ada, kalau panggilan API gagal, kode diam-diam kembali ke mock (`except` di `generate_embedding`). Vektor asli dan vektor mock bisa bercampur di tabel yang sama tanpa penanda. Kolom `embedding_model` di `models_phase3.py` bawaannya `text-embedding-ada-002` walau kode memakai `text-embedding-3-small`.
- Efek samping: `_mock_embedding` memanggil `np.random.seed(...)` global, yang mengubah state acak seluruh proses.

**Langkah 3: menyimpan.** Tiap chunk menjadi satu baris di tabel `vector_stores` (`models_phase3.VectorStore`): `org_id`, `project_id`, `source_type`, `source_id`, `content`, `chunk_index`, `embedding`, `meta_data`. Kolom `embedding` bertipe `JSON` (daftar angka biasa), bukan tipe `vector` milik pgvector. Ada constraint unik `(source_type, source_id, chunk_index)`, jadi mengindeks ulang transkrip yang sama kemungkinan besar gagal karena bentrok (dugaan, `index_transcript` tidak menghapus baris lama; hanya `AutoIndexingService` yang mengecek "sudah terindeks" lebih dulu).

**Langkah 4: pencarian.** `VectorStoreService.semantic_search` membuat embedding pertanyaan, lalu memuat semua baris `vector_stores` milik project (`candidates_query.all()`), menghitung cosine similarity satu per satu di Python dengan numpy, mengurutkan, dan mengambil `top_k`. Database tidak ikut menghitung kemiripan. Jadi pencarian ini O(jumlah chunk) per pertanyaan dan semua vektor ditarik ke memori. Untuk proyek kecil tidak terasa, untuk proyek besar akan lambat.

**Langkah 5: menjawab.** Kembali ke `RAGService.chat` (`backend/app/rag.py`): simpan pesan user, cari konteks dengan `threshold=0.5`, lalu:

- Kalau `ANTHROPIC_API_KEY` ada, panggil Claude dengan konteks ditempel di system prompt, memakai `session.model` atau bawaan `claude-3-sonnet-20240229` (model lama, status "retired" menurut `context/architecture.md`).
- Kalau tidak ada, `_generate_mock_response` mengembalikan teks tetap (misalnya paragraf tentang "Price Sensitivity" dan "Trust and Security") yang disusun dari kata kunci pertanyaan, bukan dari data.
- Pesan assistant disimpan di `chat_messages`, statistik sesi diperbarui, dan pencarian dicatat di `semantic_search_logs`.

Karena embedding mock tidak punya makna dan ambang `0.5` cukup tinggi, untuk teks yang tidak identik hampir pasti tidak ada chunk yang lolos (dugaan, dari sifat vektor acak berdimensi 1536: kemiripan cosine antar vektor tak berhubungan mendekati 0). Jadi mode mock cenderung menjawab "tanpa konteks".

**Mengapa belum ada layar yang memakainya.** Tiga alasan yang terlihat di kode:

1. UI chat memakai modul baru `backend/app/modules/chat` (path `/projects/{id}/chats`, lihat `frontend/store/requests/chat.ts`). Modul ini sengaja tanpa embedding: seluruh korpus proyek dikirim ke Claude dalam blok sistem yang di-cache, dan jawaban memuat kutipan (lihat docstring `modules/chat/__init__.py` dan `engine.py`).
2. Router lama tidak punya jalur pengindeksan otomatis. Tanpa baris di `vector_stores`, pencarian selalu kosong.
3. Embedding selalu mock dan model chat sudah usang, jadi hasilnya tidak layak ditunjukkan ke klien.

Tabel `chat_sessions` dan `chat_messages` dari `models_phase3.py` tetap dipakai modul chat baru (`modules/chat/service.py` mengimpornya). Jadi jangan menghapus `models_phase3.py`.

## 4. Diagram

Diagram 1: kedua lapisan backend hidup berdampingan, dan hanya lapisan baru yang dihubungi frontend.

```mermaid
flowchart LR
    FE["Frontend Next.js"]
    subgraph Baru["Lapisan baru modules"]
        MCH["modules chat"]
        MAN["modules analysis"]
        MCL["modules clips"]
        MOT["auth projects transcripts concepts fieldwork integrations"]
    end
    subgraph Lama["Lapisan lama routers"]
        LCH["routers chat"]
        LAN["routers analysis"]
        LQU["routers quantitative"]
        LCL["routers clips"]
        LOT["admin collaboration websocket usage analyses rag_config"]
    end
    FE --> MCH
    FE --> MAN
    FE --> MCL
    FE --> MOT
    FE -. "tidak ada panggilan" .-> LCH
    FE -. "tidak ada panggilan" .-> LAN
    FE -. "tidak ada panggilan" .-> LQU
    FE -. "tidak ada panggilan" .-> LOT
    LCL -. "dipakai tes lama saja" .-> FE
```

Diagram 2: satu pertanyaan lewat RAG lama, dari indeks sampai jawaban (jalur yang hanya bisa dicoba lewat Swagger).

```mermaid
sequenceDiagram
    participant Admin
    participant Router as routers chat
    participant Rag as RAGService
    participant Vec as VectorStoreService
    participant Emb as EmbeddingService
    participant DB as vector_stores
    participant LLM as Claude atau mock
    Admin->>Router: POST index transkrip
    Router->>Vec: index_transcript
    Vec->>Vec: potong jadi chunk 500 karakter
    Vec->>Emb: buat embedding tiap chunk
    Emb-->>Vec: vektor 1536 angka, mock tanpa field openai_api_key
    Vec->>DB: simpan baris dengan kolom JSON
    Admin->>Router: POST sessions id messages
    Router->>Rag: chat
    Rag->>Vec: semantic_search threshold 0.5
    Vec->>DB: ambil semua chunk project
    Vec->>Vec: cosine similarity di Python
    Vec-->>Rag: top k chunk
    Rag->>LLM: konteks dan pertanyaan
    LLM-->>Admin: jawaban, mock kalau tanpa kunci
```

Diagram 3: dari mana status sebuah router diputuskan di `main.py`.

```mermaid
flowchart TD
    A["Router ada di folder routers"] --> B{"Diimpor di main.py"}
    B -->|"Tidak"| X1["TIDAK TERPASANG: ingestion visualization"]
    B -->|"Ya, impor biasa"| C["Masuk daftar routers"]
    B -->|"Ya, lewat try except"| D{"Impor berhasil"}
    B -->|"Dikomentari"| X2["TIDAK TERPASANG: enterprise"]
    D -->|"Gagal"| X3["TIDAK TERPASANG: multimodal"]
    D -->|"Berhasil"| C
    C --> E{"Dipanggil frontend"}
    E -->|"Tidak"| F["TERPASANG TAPI TIDAK DIPAKAI"]
    E -->|"Ya"| G["JALAN SUNGGUHAN"]
    F --> H{"Isi data tiruan"}
    H -->|"Ya"| I["JALAN TAPI MOCK"]
    H -->|"Tidak"| F
```

## 5. Istilah penting

| Istilah | Artinya di proyek ini |
|---|---|
| RAG (Retrieval-Augmented Generation) | Cara menjawab pertanyaan dengan mencari potongan teks relevan dulu, lalu menempelkannya ke prompt LLM. Versi lama di `rag.py`. Versi baru (modul chat) tidak memakai pencarian, tapi mengirim seluruh korpus |
| Chunk | Potongan teks (sekitar 500 karakter) hasil `ChunkingService`, satuan yang disimpan dan dicari |
| Embedding | Daftar 1536 angka yang mewakili makna teks. Di proyek ini selalu versi mock (lihat bagian 3) |
| Mock embedding | Vektor palsu yang deterministik dari hash teks plus beberapa kata kunci, supaya kode jalan tanpa kunci API |
| Cosine similarity | Ukuran kemiripan dua vektor, dari 0 (tak berhubungan) sampai 1 (sama arah) |
| pgvector | Ekstensi Postgres untuk menyimpan vektor dan mencari lewat SQL. Di sini hanya disebut di komentar. Kolom nyata bertipe JSON |
| `vector_stores` | Tabel tempat chunk dan vektornya disimpan (`models_phase3.VectorStore`) |
| Router | File FastAPI yang berisi sekumpulan endpoint (`@router.get/post`) |
| Mount | Mendaftarkan router ke aplikasi lewat `app.include_router`. Router yang tidak di-mount tidak punya URL |
| Modul (`modules/*`) | Lapisan baru per domain: router (View), service dan schema (ViewModel), model dan repository (Model) |
| Phase N | Penomoran fase kerja lama. File `models_phaseN.py` dan `schemas_phaseN.py` dinamai menurut fase, bukan menurut domain |
| Open ends | Jawaban terbuka dalam survei kuantitatif yang perlu di-"coding" jadi kategori |
| Code frame | Daftar kode kategori untuk mengelompokkan jawaban open ends |
| Concept test (lama) | Pengujian konsep dengan rating angka di `routers/quantitative.py`. Berbeda dengan concept test kualitatif di `modules/concepts` |
| White label, audit log, kuota | Fitur "enterprise" di `models_enterprise.py` dan `routers/enterprise.py` (tidak terpasang) |
| ConnectionManager | Kelas in-memory di `websocket_manager.py` yang mencatat koneksi websocket per project |
| Dead code | Kode yang tidak dipanggil siapa pun. Di bab ini: `statistical_analysis.py`, `redis_cache.py`, `query_optimizations.py`, `database_optimized.py` |

## 6. Daftar yang harus dipelajari

- [ ] (±30 mnt) Baca `backend/app/main.py` bagian `routers = [...]` dan blok `try/except ImportError` sampai bisa menjawab: router mana yang punya URL, dan mengapa `multimodal` gagal sementara `clips` lama berhasil?
- [ ] (±30 mnt) Baca `frontend/store/requests/*.ts` dan cari semua path yang dipanggil, sampai bisa menjawab: apakah ada path yang cocok dengan router di bawah `backend/app/routers/` selain yang dibuat ulang di `modules/*`?
- [ ] (±30 mnt) Baca `backend/app/embeddings.py` bagian `EmbeddingService.__init__` dan `_mock_embedding` sampai bisa menjawab: mengapa jalur OpenAI tidak aktif, dan apa bedanya vektor mock dengan vektor acak murni?
- [ ] (±30 mnt) Baca `ChunkingService.chunk_transcript` dan `VectorStoreService.semantic_search` sampai bisa menjawab: berapa panjang chunk, apakah ada overlap, dan siapa yang menghitung kemiripan (database atau Python)?
- [ ] (±30 mnt) Baca `backend/app/models_phase3.py` bagian `VectorStore` dan `backend/requirements.txt` baris pgvector sampai bisa menjawab: apakah proyek ini benar-benar memakai pgvector?
- [ ] (±30 mnt) Baca `backend/app/rag.py` fungsi `chat` sampai bisa menjawab: apa yang terjadi kalau tidak ada kunci Anthropic, dan mengapa `threshold=0.5` penting?
- [ ] (±30 mnt) Baca `backend/app/modules/chat/__init__.py` dan `engine.py` sampai bisa menjawab: bagaimana modul chat baru menjawab tanpa embedding?
- [ ] (±30 mnt) Baca `backend/app/routers/quantitative.py` dan `backend/app/open_ends.py` sampai bisa menjawab: apa yang dilakukan "auto-code" kalau kunci Anthropic kosong?
- [ ] (±30 mnt) Baca `backend/app/routers/websocket.py` dan `websocket_manager.py` sampai bisa menjawab: apa yang dikirim endpoint stream chat, dan mengapa `ConnectionManager` tidak cocok untuk lebih dari satu proses server?
- [ ] (±30 mnt) Baca `backend/app/services/export_import_service.py` baris impor dan `models_phase3.py` sampai bisa menjawab: mengapa `routers/enterprise.py` tidak bisa diaktifkan begitu saja?
- [ ] (±30 mnt) Baca `backend/tests/test_phase3.py` dan `backend/tests/test_phase5.py` sampai bisa menjawab: bagian lama mana yang punya uji, dan apa yang sebenarnya diuji (service atau HTTP)?

## 7. Cek pemahaman

1. Sebutkan dua alasan berbeda mengapa pencarian semantik lewat `/api/v1/chat/search/{project_id}` hampir pasti mengembalikan hasil kosong atau tak bermakna di instalasi sekarang.
2. Sebuah klien mengunggah transkrip lewat UI lalu bertanya lewat UI chat. Apakah data transkrip itu pernah masuk tabel `vector_stores`? Jelaskan jalur yang terjadi.
3. Router `visualization`, `ingestion`, dan `enterprise` sama-sama tidak terpasang. Apa penyebab yang berbeda untuk masing-masing, dan apa yang harus dibenahi (secara garis besar) kalau salah satunya ingin dihidupkan?
4. Router clips lama punya uji HTTP yang lulus, tapi UI tidak memakainya. Bagaimana kedua router clips (lama dan baru) bisa hidup bersamaan tanpa bentrok path, dan tabel mana yang mereka bagi?
5. Kalau kamu ingin menghapus `routers/chat.py`, `rag.py`, `embeddings.py`, dan `auto_indexing.py`, file atau tabel apa yang tidak boleh ikut terhapus dan mengapa?

## 8. Jebakan dan hal yang belum beres

Kategori ini sebagian besar adalah temuan dari membaca kode. Tidak ada yang dijalankan atau diperbaiki.

**Pertentangan antar dokumen dan kode**

- `context/build-status.md` (baris sekitar 134) dan `CLAUDE.md` menyebut "chat/RAG (pgvector)". Di kode, pgvector tidak dipakai: kolom `embedding` bertipe `JSON` (`models_phase3.py`), `pgvector` di-komentari di `backend/requirements.txt`, dan image Postgres di docker-compose adalah `postgres:14-alpine` dan `postgres:16-alpine` (bukan image pgvector). Pencarian dihitung di Python. Yang benar adalah kodenya.
- Pesan bawaan dan dokumen menyebut embedding OpenAI. Di kode, field `openai_api_key` tidak ada di `config.py`, jadi jalur OpenAI tidak pernah aktif lewat `.env` biasa.
- Dokumen menyebut "Multimodal router still unmounted (known)". Kode mengonfirmasi, dan menambah penyebab: `app.utils` tidak ada dan dua fungsi task tidak ada. Tabel `models_phase6.py` juga bentrok nama (`media_processing_jobs`) dengan `models_phase5.py`.
- Komentar di `main.py` menulis "enterprise router temporarily disabled due to import issue". Penyebab yang bisa dilihat di kode: `AnalysisInsight` tidak ada di `models_phase3.py`. Mengaktifkan lagi butuh perubahan kode.

**Masih mock atau menyesatkan**

- `routers/websocket.py`: endpoint stream chat mengirim teks tiruan. `routers/analysis.py` bergantung pada `analysis_grid.py` yang ekstraksi temanya mock. `routers/quantitative.py` memakai coding mock tanpa kunci.
- `RAGService` memakai nama model Claude lama (`claude-3-sonnet-20240229`, dan `claude-3-haiku-20240307` untuk tes kunci). Kalau suatu hari dipakai dengan kunci nyata, panggilan bisa gagal karena model sudah tidak tersedia (dugaan, `context/architecture.md` menyebutnya "retired").
- Konstruktor `RAGService` dan `EmbeddingService` mencetak ke stdout dan, kalau kunci ada, melakukan panggilan API uji setiap kali dibuat. `routers/chat.py` membuat `RAGService(db)` di setiap request, jadi kalau kunci diaktifkan, setiap request memakai satu panggilan uji tambahan (dugaan dari kode, belum dijalankan).

**Bug yang terlihat dari membaca**

- `routers/chat.py`: `POST /search/{project_id}` didefinisikan sebelum `POST /search/cross-project`. FastAPI mencocokkan urutan definisi, jadi "cross-project" kemungkinan besar dibaca sebagai `project_id` dan menghasilkan 404 "Project not found" (dugaan, perlu dicoba).
- `routers/chat.py` `get_index_status` memakai `db.func.count(...)`. `Session` SQLAlchemy tidak punya atribut `func`, jadi endpoint itu kemungkinan error (dugaan).
- `semantic_search` memuat seluruh chunk project ke memori. Aman untuk demo, bukan untuk korpus besar.
- `routers/collaboration.py` dan `websocket_manager.py` menyimpan koneksi di memori satu proses. Dengan beberapa worker atau instance, pesan tidak akan sampai ke pengguna di proses lain.

**Kode mati dan duplikasi**

- Tidak ada yang mengimpor `statistical_analysis.py`, `redis_cache.py`, `query_optimizations.py`, dan `database_optimized.py` (dicari di `backend/app`, `backend/tests`, skrip di `backend/`). `RedisCache` ada dua kali (`redis_cache.py` dan `services/cache_service.py`).
- `schemas_phase6.py`, `schemas_phase7.py`, `models_phase6.py`, dan `services/aggregation_service.py`, `metrics_service.py`, `cache_service.py`, `video_sync_service.py`, `waveform_service.py` hanya dipakai router yang tidak terpasang.
- `app/ingestion.py` (layanan) diuji `test_phase1.py` tapi routernya tidak terpasang, jadi pengunggahan XLSX dan WhatsApp lewat API ini tidak punya URL (dugaan: fiturnya dipindah ke modul transkrip).

**Risiko**

- Router lama yang ter-mount masih menerima request. Karena tidak dipakai UI dan tidak diuji, perilaku keamanannya (misalnya otorisasi per project di `admin.py` dan `collaboration.py`) belum diverifikasi siapa pun. Permukaan serangan lebih luas dari yang dibutuhkan produk.
- `models_enterprise.py` ikut membuat 9 tabel lewat impor di `main.py`, `celery_app.py`, dan `seed.py`, walaupun routernya mati. Menghapusnya perlu migrasi Alembic.

**Rekomendasi netral per kelompok (tanpa mengubah apa pun)**

| Kelompok | Rekomendasi | Alasan |
|---|---|---|
| RAG lama (`rag.py`, `embeddings.py`, `routers/chat.py`, `rag_config.py`) | Pelajari | Pola chunk, embedding, dan pencarian berguna kalau suatu hari korpus terlalu besar untuk dikirim penuh. Tapi pahami bahwa saat ini mock dan tidak dipakai |
| `auto_indexing.py` | Abaikan dulu | Hanya berguna kalau RAG lama dihidupkan lagi |
| `models_phase3.py` | Pelajari | `chat_sessions` dan `chat_messages` dipakai modul chat baru. `vector_stores` bisa diabaikan |
| `routers/quantitative.py`, `open_ends.py`, `concept_testing.py` | Abaikan dulu | Di luar prioritas Direction B (Indonesia dulu, kualitatif lengkap). Dua panggilan uji bergantung padanya, jadi hati-hati bila dihapus |
| `routers/analysis.py`, `analysis_grid.py`, `routers/analyses.py`, `routers/usage.py` | Kandidat dihapus (nanti) | `context/architecture.md` sendiri menulis "remove once nothing calls them". Cek dulu `tests/smoke.py` dan `test_phase2.py` |
| `routers/clips.py` (lama), `schemas_phase5.py`, `services/media_processor.py` | Abaikan dulu | Dipakai `test_phase5.py` dan `tasks.py`. Hapus hanya setelah uji lama dipindah ke modul clips baru |
| `routers/admin.py`, `routers/collaboration.py`, `routers/websocket.py`, `websocket_manager.py` | Abaikan dulu, tinjau keamanan | Tidak dipakai UI. Perlu keputusan produk sebelum dibangun layar |
| `routers/enterprise.py`, `models_enterprise.py`, `services/audit_service.py`, `services/export_import_service.py` | Abaikan dulu | Tidak terpasang dan tidak bisa diimpor. Fitur enterprise bukan prioritas saat ini (lihat `CLAUDE.md`) |
| `routers/multimodal.py`, `models_phase6.py`, `schemas_phase6.py`, `services/video_sync_service.py`, `waveform_service.py` | Kandidat dihapus | Tidak terpasang, tidak bisa diimpor, dan fungsinya sebagian sudah dicakup modul clips dan integrations |
| `routers/visualization.py`, `schemas_phase7.py`, `services/aggregation_service.py`, `metrics_service.py`, `cache_service.py` | Kandidat dihapus | Tidak terpasang, tidak bisa diimpor, datanya mock |
| `routers/ingestion.py` | Abaikan dulu | Tidak terpasang. Layanan `app/ingestion.py` masih diuji |
| `statistical_analysis.py`, `redis_cache.py`, `query_optimizations.py`, `database_optimized.py` | Kandidat dihapus | Tidak ada yang mengimpor, dan sebagian duplikat (`RedisCache` ada dua) |

Untuk gambaran besar produk dan jalur lab, lihat `../fde-gambar/01-peta-besar.png` dan [pengantar manual](00-mulai-di-sini.md).
