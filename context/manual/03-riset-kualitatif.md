# Bab 3 · Riset kualitatif dan LLM
> Bab ini menjelaskan "otak" riset kualitatif: transkrip wawancara masuk, lalu dianalisis menjadi grid
> (peserta x pertanyaan), laporan content analysis, chat, dan concept test, dengan kutipan yang selalu
> bisa dilacak ke kalimat asli. Ini inti produk yang dibandingkan dengan CoLoop, dan juga tempat data
> pribadi responden paling berisiko keluar dari server, jadi cara kerja citation, masking PII, dan mode
> tanpa kunci AI wajib dipahami.

Semua jalur di bab ini ada di modul baru (gaya MVVM: `router.py` = View, `service.py` + `schemas.py` =
ViewModel, `repository.py` + `engine.py` = Model). Peta besar produk ada di
[peta besar](../fde-gambar/01-peta-besar.png). Hal yang bukan cakupan bab ini: upload rekaman via
Google Meet/Zoom ([Bab integrasi](../00-START-HERE.md)), Fieldwork QC ([Bab 2](02-fieldwork-qc.md)),
clips/reel (hanya disinggung saat memakai ulang masking).

## 1. Untuk apa

Seorang peneliti Kadence punya belasan wawancara (IDI) atau diskusi kelompok (FGD). Pekerjaan manual:
membaca semuanya, mengisi tabel "siapa bilang apa soal pertanyaan riset X", lalu menulis laporan dengan
kutipan. Modul-modul ini mengotomatisasi pekerjaan itu dengan tiga aturan yang tidak boleh dilanggar:

1. **Setiap klaim harus menunjuk ke "turn" (satu giliran bicara) di transkrip.** Model AI hanya boleh
   mengembalikan id turn, bukan kutipan. Teks kutipan yang tampil di layar selalu dibaca ulang dari
   database, sehingga tidak mungkin dikarang model (`backend/app/modules/analysis/engine.py`).
2. **Jawaban dihitung untuk peserta, bukan moderator.** Turn moderator hanya konteks.
3. **Tanpa kunci AI tetap jalan**, dalam mode "extractive" (tanpa AI) yang jujur dan diberi label.

Modul yang dibahas dan fungsinya:

| Modul | Fungsi |
|---|---|
| `projects` | Wadah: satu proyek riset berisi banyak transkrip, grid, concept test, chat |
| `transcripts` | Memasukkan wawancara (rekaman, file teks, tempel), pembicara, PII, terjemahan |
| `analysis` | Grid peserta x pertanyaan, laporan content analysis, ekspor Word/PowerPoint |
| `chat` | Tanya-jawab bebas atas seluruh wawancara satu proyek, jawaban bersitasi |
| `concepts` | Concept test kualitatif: reaksi tiap peserta terhadap tiap konsep |
| `core/llm_providers.py` | Satu antarmuka untuk Claude dan Gemini |

## 2. Peta file

### 2.1 Backend, modul baru (semua di-mount di `backend/app/main.py`)

Status "jalan" artinya kode dipakai dan terpasang. Untuk jalur yang memanggil AI, "jalan" berlaku bila
kunci AI diisi; tanpa kunci jalurnya jatuh ke extractive (lihat bagian 3.6).

| File | Tugasnya | Prioritas | Status |
|---|---|---|---|
| `backend/app/core/llm_providers.py` | `JsonLLM`, `ClaudeJSON`, `GeminiJSON`, `llm_for`, pesan error ramah | 1 | jalan |
| `backend/app/modules/analysis/engine.py` | Tipe data (Turn, Question...), `ExtractiveAnalyst`, `LLMAnalyst`, `clean_citations`, `analyst_for` | 1 | jalan |
| `backend/app/modules/analysis/runner.py` | Menjalankan grid dari awal sampai akhir, `build_docs` (di sini PII dimasker) | 1 | jalan |
| `backend/app/modules/analysis/service.py` | Buat/ubah/jalankan grid; kelas `Citations` yang membaca ulang kutipan; ekspor .docx | 1 | jalan |
| `backend/app/modules/analysis/router.py` | Endpoint `/projects/{id}/grids`, `/grids/{id}`, `/report`, `.docx`, `.pptx` | 2 | jalan |
| `backend/app/modules/analysis/schemas.py` | DTO (CellOut, CitationOut, ReportOut) | 2 | jalan |
| `backend/app/modules/analysis/repository.py` | Query grid, sel, laporan; pakai tabel lama `analysis_grids`, `grid_cells`, `content_analysis_reports` | 2 | jalan |
| `backend/app/modules/analysis/masking.py` | `DeliverableMasker`: masking untuk ekspor klien | 2 | jalan |
| `backend/app/modules/analysis/pptx_export.py` | Merender deck 16:9 | 3 | jalan |
| `backend/app/modules/transcripts/pii.py` | Deteksi dan masking data pribadi (UU PDP), tanpa LLM | 1 | jalan |
| `backend/app/modules/transcripts/service.py` | Upload, speaker role, laporan PII, tampilan masked, minta terjemahan | 1 | jalan |
| `backend/app/modules/transcripts/dialogue.py` | Memecah teks "NAMA: ucapan" jadi segmen; tebakan peran | 2 | jalan |
| `backend/app/modules/transcripts/translation.py` | Terjemahan ID <-> EN per batch, validasi `idx` | 2 | jalan (butuh kunci AI) |
| `backend/app/modules/transcripts/router.py`, `schemas.py`, `repository.py`, `models.py` | Endpoint, DTO, query, tabel `project_pii_terms` dan `transcript_translations` | 2 | jalan |
| `backend/app/modules/chat/engine.py` | `LLMChat`, `ExtractiveChat`, `renumber` untuk penanda [n] | 1 | jalan |
| `backend/app/modules/chat/service.py`, `router.py`, `repository.py`, `schemas.py` | Sesi chat, kirim pesan, simpan jawaban | 2 | jalan |
| `backend/app/modules/concepts/engine.py` | `ExtractiveConceptAnalyst`, `LLMConceptAnalyst`, `aggregate` | 1 | jalan |
| `backend/app/modules/concepts/runner.py`, `service.py` | Jalankan study, susun hasil (scorecard, matriks, preferensi) | 2 | jalan |
| `backend/app/modules/concepts/router.py`, `schemas.py`, `repository.py` | Endpoint `/concept-tests`, DTO, query | 3 | jalan |
| `backend/app/modules/projects/*` | CRUD proyek (create, list, get, delete) | 3 | jalan |
| `backend/app/transcription.py` + task `transcribe_media` di `backend/app/tasks.py` | ASR (speech-to-text) pluggable | 1 | **mock** secara default |
| `backend/app/tasks.py` (`run_analysis_grid`, `translate_transcript`, `run_concept_test`) | Pintu masuk Celery untuk tiga pekerjaan panjang | 2 | jalan |

### 2.2 Backend, file lama di `backend/app/` (jangan tertukar dengan modul baru)

Folder `backend/app/` masih menyimpan file dari fase awal (dibangun terhadap LLM palsu). Beberapa masih
di-mount lewat `backend/app/routers/`, tetapi **frontend tidak memakainya** (diperiksa: request frontend
semuanya ke path modul baru, mis. `frontend/store/requests/analysis.ts`).

| File lama | Dipakai oleh | Status |
|---|---|---|
| `backend/app/analysis_grid.py` | `routers/analysis.py` (prefix `/api/v1/analysis`); kode berkomentar "mock implementation" untuk ekstraksi tema | terpasang, mock, tidak dipakai UI. Digantikan `modules/analysis` |
| `backend/app/content_analysis.py` | `routers/analysis.py` yang sama | terpasang, tidak dipakai UI. Digantikan `modules/analysis` (laporan) |
| `backend/app/llm.py` | `tasks.run_analysis` (analisis satu transkrip, router `analyses`) | terpasang. Jatuh ke `llm_mock` kalau `ANTHROPIC_API_KEY` kosong |
| `backend/app/llm_mock.py` | `llm.py` | mock; tema dipilih acak (`random.randint(3, 5)`) |
| `backend/app/concept_testing.py` | `routers/quantitative.py` (prefix `/api/v1/quant`) | terpasang; ini concept test **kuantitatif**, bukan `modules/concepts` |
| `backend/app/open_ends.py` | `routers/quantitative.py` | terpasang; coding jawaban terbuka survei, topik lain; pakai mock bila kunci kosong |
| `backend/app/rag.py`, `embeddings.py` | `routers/chat.py` (prefix `/api/v1/chat`, memakai RAG) | terpasang, bukan chat yang dipakai UI |

### 2.3 Frontend (Next.js; pola: halaman tipis -> View -> hook logika)

| File | Tugasnya | Prioritas | Status |
|---|---|---|---|
| `frontend/app/projects/[projectId]/grids/[gridId]/page.tsx` | Halaman tipis, hanya membungkus `GridView` | 3 | jalan |
| `frontend/views/analysis/GridView.tsx` dan `logic/useGridView.ts` | Tabel grid, tab "Content analysis", ekspor, drawer bukti | 1 | jalan |
| `frontend/components/moleculs/analysis/EvidenceDrawer.tsx`, `QuoteCard.tsx` | Panel bukti; kutipan menaut ke `.../transcripts/{id}?turn={idx}` | 1 | jalan |
| `frontend/components/moleculs/ai/AiModeChip.tsx` | Label "AI · Claude / Gemini / Extractive" dan peringatan Gemini | 2 | jalan |
| `frontend/views/chat/ChatView.tsx` dan `logic/useChatView.ts` | Chat per proyek, daftar sesi, penanda sumber [n] | 2 | jalan |
| `frontend/views/concepts/ConceptResultsView.tsx`, `ConceptsTab.tsx`, `logic/useConceptResults.ts` | Scorecard, matriks, preferensi | 2 | jalan |
| `frontend/views/transcripts/TranscriptView.tsx`, `logic/useTranscriptView.ts` | Pemutar rekaman, pembicara, pencarian, klip | 2 | jalan |
| `frontend/views/transcripts/logic/useTranscriptVariants.ts` | Tombol Original / Masked / Translation | 2 | jalan |
| `frontend/views/transcripts/logic/useImportFromMeeting.ts` | Impor dari Meet/Zoom (bab lain) | 3 | jalan |
| `frontend/views/projects/ProjectListView.tsx`, `ProjectDetailView.tsx`, `logic/useProjectDetail.ts` | Daftar proyek; detail dengan tab Interviews, Analysis, Concepts, Clips, Chat | 2 | jalan |
| `frontend/app/analysis/page.tsx` | Halaman "Analysis Tools Coming Soon" | 3 | placeholder, tidak dipakai |
| `frontend/store/requests/*.ts`, `store/queries/*.ts`, `types/*.ts` | Pemanggil API, React Query (polling saat status berjalan), tipe | 2 | jalan |

## 3. Cara kerjanya, langkah demi langkah

Skenario ilustrasi (bukan data nyata): proyek berisi 3 transkrip berstatus siap; peneliti membuat grid
bernama "Persepsi kemasan" dengan 2 pertanyaan: "Bagaimana kesan kemasan?" dan "Bagaimana persepsi harga?".

### 3.1 Dari rekaman sampai transkrip siap

1. Peneliti menambah wawancara di tab Interviews (`useProjectDetail.ts`). Ada tiga jalan masuk di
   `transcripts/router.py`: unggah rekaman (`POST /projects/{id}/media`), unggah `.txt`/`.docx`
   (`/transcripts/upload`), atau tempel teks (`/transcripts`).
2. Teks "MODERATOR: ..." dipecah jadi segmen oleh `parse_dialogue` (`dialogue.py`). Kalau kurang dari
   dua giliran bicara, hasilnya kosong supaya catatan bebas tidak rusak.
3. Rekaman disimpan, lalu task Celery `transcribe_media` (`backend/app/tasks.py`) memanggil
   `transcription.transcribe()`. Hasilnya segmen berisi pembicara, waktu mulai/akhir, dan teks. Lihat 3.7
   untuk bagian ASR yang masih mock.
4. Peran pembicara: `guess_role` menebak dari nama ("moderator", "fasilitator", "interviewer" = peneliti;
   lainnya = peserta). Peneliti bisa menimpa lewat `PATCH /transcripts/{id}/speakers`; tebakan dan
   pengaturan dibedakan (`role_source`: "guessed" atau "set").
5. Transkrip dianggap **siap** bila `transcription_status` bernilai `ready`, `done`, atau `completed` dan
   punya segmen (`READY_STATUSES` di `analysis/repository.py`; "completed" untuk data seed dan impor lama).

### 3.2 Membuat dan menjalankan grid analisis

1. UI memanggil `POST /projects/{id}/grids` (`analysis/router.py`). Validasi di `schemas.py`: 1 sampai 20
   pertanyaan, maksimal 500 karakter per pertanyaan.
2. `AnalysisService.create` (`analysis/service.py`) memilih transkrip siap (semua, atau yang dipilih),
   menyimpan grid dengan status `pending`, lalu memanggil `run_analysis_grid.delay(grid_id)`. Id
   pertanyaan dibuat `q1`, `q2`, dan seterusnya.
3. Worker Celery menjalankan `run_grid` (`analysis/runner.py`):
   - `build_docs` mengubah tiap transkrip jadi daftar `Turn` (id = `"<id transkrip>:<idx>"`), menempelkan
     peran, **lalu memasker teks untuk AI** (3.4).
   - Untuk **tiap wawancara satu panggilan** `analyst.analyze_interview`: hasilnya sel untuk setiap
     pasangan peserta x pertanyaan.
   - Satu panggilan terakhir `analyst.synthesize` untuk sintesis per pertanyaan.
   - Progres ditulis ke `grid.config` (selesai/total = jumlah wawancara + 1) supaya UI bisa polling
     (`refetchInterval` di `frontend/store/queries/analysis.ts`).
4. Hasil disimpan: tiap sel di tabel `grid_cells` (`meta_data` berisi `status` dan `citations`), laporan
   di `content_analysis_reports` (`key_findings`, `statistics.coverage`). Status akhir `done`, atau `error`
   dengan pesan ramah dari `friendly_llm_error`.

### 3.3 Citation: divalidasi dengan id turn, dibaca balik

Ini aturan terpenting di bab ini.

1. Prompt ke model berisi seluruh transkrip, satu baris per turn: `[<transcript_id>:<idx>] Pembicara
   (peran): teks`. Model diminta mengembalikan `turn_ids` (maksimal 3 per sel).
2. `clean_citations(keys, allowed, limit)` (`analysis/engine.py`) membuang id yang tidak ada di himpunan
   `allowed`. Untuk sel, `allowed` = **hanya turn milik peserta itu sendiri**. Id karangan, id moderator,
   dan id milik peserta lain otomatis hilang.
3. Kalau setelah dibersihkan tidak ada bukti, sel dipaksa menjadi `not_discussed` dengan ringkasan
   kosong ("no evidence, not counted"). Pasangan yang dilewatkan model diisi `not_discussed`.
4. Yang disimpan di database hanya **id** (`"abc:12"`), bukan teks kutipan.
5. Saat peneliti membuka grid, `Citations` (`analysis/service.py`) memuat segmen transkrip dan
   `resolve()` mengubah id menjadi `CitationOut` berisi teks asli, label pembicara terkini, dan waktu.
   Turn yang sudah dihapus diam-diam hilang. Karena dibaca ulang, kalau label pembicara diganti peneliti,
   tampilan ikut berubah tanpa menjalankan ulang AI.
6. Di UI, klik sel membuka `EvidenceDrawer`; tiap `QuoteCard` menaut ke halaman transkrip dengan
   `?turn=<idx>`, yang menggulung dan menyorot turn itu (`useTranscriptView.ts`).

Catatan jujur: validasi **sintesis** lebih longgar. Untuk poin kunci, `allowed` adalah semua turn di
korpus (`allowed = set(turns)`), bukan hanya turn yang sudah dikutip di sel; prompt memang meminta model
hanya memakai id yang ditampilkan, tetapi kode tidak memaksanya. Id tetap harus nyata, jadi kutipan tidak
bisa dikarang, namun bisa berasal dari turn yang tidak tampil di prompt (dugaan, dari membaca `synthesize`).

### 3.4 Kapan PII dimasker sebelum ke LLM

Aturan di `mask_turns_for_ai` (`transcripts/pii.py`): turn dimasker hanya bila **dua syarat** terpenuhi:
`settings.mask_pii_for_ai` benar (default `True` di `backend/app/config.py`) **dan** ada kunci untuk
provider terpilih (`ai_configured`). Tanpa kunci AI, tidak ada data yang keluar dari server, jadi tidak
perlu dimasker.

1. `build_docs` dipanggil oleh grid, concept test, dan chat; ketiganya otomatis dapat masking.
2. Satu `PiiContext` dibuat per transkrip: nama pembicara, istilah proyek (tabel `project_pii_terms`,
   diatur peneliti di `PUT /projects/{id}/pii-terms`), dan nama berawalan sapaan ("Bu Sari") yang
   "dipelajari" dari seluruh wawancara supaya penomoran stabil (`[NAMA_1]`).
3. Detektor deterministik tanpa LLM: EMAIL, NPWP, NIK, KARTU (cek Luhn), TELEPON, TGL_LAHIR, REKENING,
   ALAMAT, PLAT, ISTILAH, NAMA. Pilihan desainnya "precision di atas recall": nama kota, merek, harga
   ("Rp 15.000"), tahun tidak disentuh. Artinya ada data pribadi yang **bisa lolos** (lihat bagian 8).
4. `Turn.transcript_id` dan `idx` tidak berubah, jadi citation tetap valid. Kutipan yang ditampilkan ke
   peneliti dibaca dari transkrip asli dan **tetap tidak dimasker**.
5. Untuk file yang dikirim ke klien: `?mask_pii=true` pada `report.docx` / `report.pptx` memakai
   `DeliverableMasker` (`analysis/masking.py`) yang memasang placeholder yang sama dengan tab "Masked".
6. Terjemahan (`transcripts/translation.py`) memasker bila `mask_pii_for_ai` benar, **tanpa** memeriksa
   kunci (tapi terjemahan memang mustahil tanpa kunci AI).

### 3.5 Provider AI: `JsonLLM`, `ClaudeJSON`, `GeminiJSON`, `llm_for`

Semua pemanggil (grid, chat, concept, terjemahan) butuh hal yang sama: kirim teks sistem + percakapan +
JSON schema, terima JSON. Antarmukanya `JsonLLM` (`core/llm_providers.py`) dengan satu metode
`complete(system, messages, schema) -> JsonReply(data, tokens)`.

- `ClaudeJSON` memakai SDK Anthropic dengan `output_config` JSON schema. `SystemBlock(cache=True)` menandai
  awalan yang boleh di-cache (dipakai chat untuk korpus). Penolakan model atau jawaban terpotong menjadi
  `LLMError`.
- `GeminiJSON` memakai SDK Google (`v1beta`), membuang `additionalProperties` dari schema (Gemini hanya
  mendukung subset), dan mengulang saat 429 atau 5xx.
- `llm_for(settings, purpose)`: membaca `LLM_PROVIDER`; "gemini" + `GEMINI_API_KEY` ada -> `GeminiJSON`
  (model dari `GEMINI_MODEL`); "anthropic" + `ANTHROPIC_API_KEY` ada -> `ClaudeJSON` (model dari
  `ANALYSIS_MODEL` untuk purpose "analysis", `CHAT_MODEL` untuk "chat"; tingkat usaha dari
  `ANALYSIS_EFFORT` / `CHAT_EFFORT`). Selain itu mengembalikan `None`, yang berarti mode extractive.
- **Cara ganti provider:** ubah variabel `LLM_PROVIDER` di `.env` (`anthropic` atau `gemini`) dan isi kunci
  pasangannya. Tidak ada kode yang berubah. Default di `config.py` adalah `anthropic`.

### 3.6 Mode tanpa kunci AI (extractive)

`analyst_for`, `chatbot_for`, dan `analyst_for` milik concepts memilih analis extractive bila `llm_for`
menghasilkan `None`. UI menandainya (chip "Extractive" dan banner kuning di `GridView.tsx`).

- **Grid** (`ExtractiveAnalyst`): tidak merangkum. Tiap sel menampilkan potongan kata-kata peserta sendiri
  (maksimal 220 karakter). Skor = tumpang-tindih kata kunci antara pertanyaan dan turn peserta, dengan
  stemming ringan bahasa Indonesia dan daftar stop word; kata yang muncul di banyak pertanyaan bobotnya
  lebih kecil; balasan pertama setelah moderator mewarisi kata-kata pertanyaan moderator. Skor di bawah 1.0 =
  `not_discussed`.
- **Chat** (`ExtractiveChat`): mengembalikan daftar 5 turn paling relevan sebagai [1]..[5], bukan jawaban.
- **Concept** (`ExtractiveConceptAnalyst`): mencocokkan nama atau alias konsep di turn peserta; tanpa
  sentimen, tanpa rating, tanpa konsep terpilih.
- **Terjemahan**: tidak ada versi extractive; endpoint menolak dengan pesan "butuh provider AI".

### 3.7 ASR: bagian yang masih mock

`backend/app/transcription.py` punya empat provider: `mock`, `deepgram`, `assemblyai`, `whisper_local`.
Pemilihan lewat `TRANSCRIPTION_PROVIDER` (default `mock` di `config.py` dan `.env.example`). Provider
mock **tidak membaca file rekaman**: ia selalu mengembalikan tiga turn tetap (moderator + dua responden
tentang kemasan dan harga). Jadi mengunggah rekaman apa pun di lingkungan default menghasilkan transkrip
yang sama. Transkripsi nyata butuh `DEEPGRAM_API_KEY` (model default `nova-2`) atau kunci AssemblyAI.
`whisper_local` memberi satu label pembicara "Speaker" untuk semua turn (tidak ada pemisahan pembicara,
terbaca di kode), sehingga grid akan menganggap semuanya satu peserta kecuali peneliti menyunting.
`context/build-status.md` mengakui hal ini ("transcription is still the mock provider").

### 3.8 Korpus masuk utuh ke prompt, tanpa RAG

Penting dipahami dengan jujur: **modul-modul baru tidak memakai RAG atau embedding.**

- Grid dan concept: prompt per wawancara berisi **seluruh turn wawancara itu**. Tidak ada pencarian.
- Chat: "tidak ada embedding" (komentar di `chat/engine.py`). Seluruh korpus proyek (semua turn dengan id)
  ditaruh di blok sistem yang di-cache. Hanya bila total karakter melebihi `MAX_CORPUS_CHARS` (1.600.000,
  sekitar 400 ribu token menurut komentar kode) korpus dipotong ke 1.500 turn terbaik menurut tumpang-tindih
  kata kunci. Jadi untuk korpus sangat besar, jawaban chat bisa melewatkan turn relevan tanpa peringatan di UI
  (dugaan: tidak ada pesan ke pengguna; yang terlihat hanya di kode).
- RAG/pgvector tetap ada di `backend/app/rag.py`, `embeddings.py`, dan router lama `/api/v1/chat`, tetapi UI
  tidak memakainya.

Konsekuensi: biaya token naik linier terhadap jumlah wawancara, dan konteks maksimum model menjadi batas
keras untuk satu wawancara besar (tidak ada pemecahan satu wawancara).

### 3.9 Concept test, ringkas

Mirip grid. `POST /projects/{id}/concept-tests` membuat study (maks 8 konsep, 8 dimensi; default dimensi:
Appeal, Clarity, Believability, Uniqueness, Purchase intent), lalu task `run_concept_test`. Per wawancara
satu panggilan menghasilkan sel peserta x konsep (discussed, ringkasan, sentimen, likes, dislikes, rating
1-5) dan preferensi eksplisit; lalu satu sintesis. Citation divalidasi dengan `clean_citations` yang sama,
dan sel tanpa bukti dibuang. **Persentase sentimen dan rata-rata rating dihitung di kode** (`aggregate`),
bukan oleh model. Rating adalah tebakan model dari ucapan (nilai 1-5), bukan skor yang diberikan responden;
ini perlu diingat saat menyajikan ke klien. Hasil disimpan di kolom JSON `qual_config` dan `qual_results`
pada tabel `concept_tests` yang sudah ada.

## 4. Diagram

Alur satu kali menjalankan grid, dari klik sampai status selesai.

```mermaid
sequenceDiagram
    participant UI as "Browser"
    participant API as "analysis router dan service"
    participant Q as "Celery task run_analysis_grid"
    participant R as "runner build_docs"
    participant A as "Analyst LLM atau extractive"
    participant DB as "Database"
    UI->>API: "POST /projects/id/grids"
    API->>DB: "simpan grid status pending"
    API->>Q: "delay grid_id"
    API-->>UI: "ringkasan grid"
    Q->>R: "muat transkrip, bentuk Turn, masker PII"
    loop "tiap wawancara"
        R->>A: "analyze_interview"
        A-->>R: "sel dengan turn_ids"
        R->>DB: "simpan GridCell berisi id saja"
        UI->>API: "polling progres"
    end
    R->>A: "synthesize per pertanyaan"
    R->>DB: "simpan ContentAnalysisReport, status done"
    UI->>API: "GET /grids/id"
    API->>DB: "baca sel dan segmen transkrip"
    API-->>UI: "sel dengan kutipan dibaca ulang"
```

Bagaimana id turn dari model divalidasi dan diubah menjadi kutipan.

```mermaid
flowchart TD
    A["Model mengembalikan turn_ids"] --> B{"id ada di himpunan allowed"}
    B -->|"tidak"| C["id dibuang"]
    B -->|"ya"| D["dedupe, maksimal 3"]
    D --> E{"masih ada bukti"}
    E -->|"tidak"| F["sel jadi not_discussed"]
    E -->|"ya"| G["simpan id di grid_cells"]
    G --> H["saat dibuka Citations resolve"]
    H --> I["ambil teks asli dari segmen transkrip"]
    I --> J["QuoteCard menaut ke transkrip dengan turn idx"]
```

Keputusan masking PII dan ke mana teks pergi.

```mermaid
flowchart TD
    A["build_docs menyusun Turn"] --> B{"mask_pii_for_ai aktif"}
    B -->|"tidak"| E["teks asli ke LLM"]
    B -->|"ya"| C{"kunci untuk LLM_PROVIDER ada"}
    C -->|"tidak"| D["mode extractive, tidak ada data keluar, tidak dimasker"]
    C -->|"ya"| F["mask_text per transkrip dengan PiiContext"]
    F --> G["LLM melihat placeholder seperti NAMA_1"]
    G --> H["kutipan ke layar dibaca dari transkrip asli"]
    H --> I{"ekspor dengan mask_pii"}
    I -->|"ya"| J["DeliverableMasker pasang placeholder"]
    I -->|"tidak"| K["kutipan asli"]
```

Pemilihan provider oleh `llm_for`.

```mermaid
flowchart LR
    S["settings LLM_PROVIDER"] --> P{"nilai"}
    P -->|"gemini"| G{"GEMINI_API_KEY ada"}
    P -->|"anthropic"| N{"ANTHROPIC_API_KEY ada"}
    P -->|"lainnya"| X["None"]
    G -->|"ya"| GJ["GeminiJSON"]
    G -->|"tidak"| X
    N -->|"ya"| CJ["ClaudeJSON"]
    N -->|"tidak"| X
    X --> E["mode extractive tanpa AI"]
```

Tabel yang dipakai grid dan laporan (tabel lama dipakai ulang oleh modul baru).

```mermaid
erDiagram
    PROJECT ||--o{ TRANSCRIPT : "berisi"
    TRANSCRIPT ||--o{ SEGMENT : "punya turn idx"
    PROJECT ||--o{ ANALYSISGRID : "berisi"
    ANALYSISGRID ||--o{ GRIDCELL : "punya sel"
    ANALYSISGRID ||--o| CONTENTREPORT : "menghasilkan"
    GRIDCELL }o..o{ SEGMENT : "menunjuk lewat id turn"
```

## 5. Istilah penting

| Istilah | Artinya di proyek ini |
|---|---|
| Transkrip / segmen / turn | Satu wawancara; satu giliran bicara dengan `idx` urut. Id turn = `"<id transkrip>:<idx>"` |
| IDI / FGD | Wawancara mendalam satu orang / diskusi kelompok; keduanya jadi transkrip |
| Peserta vs peneliti | Peran per pembicara. Hanya peserta yang dianalisis; moderator = konteks |
| Grid analisis | Tabel peserta (baris) x pertanyaan riset (kolom); tiap sel = ringkasan + kutipan |
| Sel `answered` / `not_discussed` | Ada bukti turn peserta / tidak dibahas atau tanpa bukti valid |
| Content analysis | Laporan per pertanyaan: ringkasan pola, cakupan (berapa peserta membahas), poin kunci + kutipan |
| Citation | Daftar id turn, bukan teks. Teks dibaca ulang dari transkrip |
| Verbatim | Kutipan persis kata responden; tidak dibuat model |
| `JsonLLM` | Antarmuka tunggal provider AI dengan `complete(system, messages, schema)` |
| `LLM_PROVIDER` | Variabel lingkungan pemilih provider: `anthropic` atau `gemini` |
| Extractive / no-AI | Mode tanpa kunci AI: menampilkan turn peserta paling relevan menurut kata kunci |
| PII / UU PDP | Data pribadi / undang-undang perlindungan data pribadi Indonesia; alasan masking |
| Placeholder | Pengganti data pribadi, mis. `[NAMA_1]`, `[TELEPON]`, `[NIK]` |
| Masked view | Tab transkrip yang menampilkan teks bertanda placeholder dan pembicara anonim |
| Terjemahan | Hasil terjemahan per turn (`idx` sama) di tabel `transcript_translations`, ID <-> EN |
| ASR / diarization | Speech-to-text / pemisahan pembicara; ada di `transcription.py` |
| Concept test | Penilaian kualitatif reaksi peserta terhadap konsep (bukan survei kuantitatif lama) |
| Dimensi | Aspek penilaian (Appeal, Clarity, ...) dengan rating 1-5 yang ditebak model |
| Korpus | Seluruh teks wawancara satu proyek yang dimasukkan ke prompt |
| Prompt caching | `SystemBlock(cache=True)`: awalan prompt yang dipakai ulang agar murah (Claude) |

## 6. Daftar yang harus dipelajari

- [ ] (±30 mnt) Baca `backend/app/modules/analysis/engine.py` bagian tipe data (`Turn`, `Question`, `CellResult`) dan `clean_citations` sampai bisa menjawab: apa bentuk id turn, dan mengapa sel tanpa bukti valid dijadikan `not_discussed`?
- [ ] (±30 mnt) Baca `backend/app/core/llm_providers.py` sampai bisa menjawab: bagaimana `llm_for` memutuskan antara Claude, Gemini, atau `None`, dan apa yang terjadi bila kunci kosong?
- [ ] (±30 mnt) Baca `backend/app/modules/analysis/runner.py` (`build_docs`, `run_grid`) sampai bisa menjawab: di baris mana PII dimasker dan bagaimana progres ditulis?
- [ ] (±30 mnt) Baca kelas `Citations` di `backend/app/modules/analysis/service.py` sampai bisa menjawab: mengapa kutipan di layar tidak bisa dikarang model, dan apa yang terjadi bila turn dihapus?
- [ ] (±30 mnt) Baca `ExtractiveAnalyst` di `engine.py` sampai bisa menjawab: bagaimana skor sebuah turn dihitung tanpa AI, dan kenapa ambangnya 1.0?
- [ ] (±30 mnt) Baca bagian atas `backend/app/modules/transcripts/pii.py` dan `mask_turns_for_ai` sampai bisa menjawab: dua syarat apa agar teks dimasker sebelum ke LLM, dan jenis data apa yang sengaja tidak dimasker?
- [ ] (±30 mnt) Baca `backend/app/modules/chat/engine.py` sampai bisa menjawab: bagaimana korpus dibangun, kapan dipotong, dan bagaimana penanda [n] divalidasi lewat `renumber`?
- [ ] (±30 mnt) Baca `backend/app/modules/concepts/engine.py` (`aggregate` dan `LLMConceptAnalyst.analyze_interview`) sampai bisa menjawab: angka mana yang dihitung kode dan mana yang ditebak model?
- [ ] (±30 mnt) Baca `backend/app/modules/transcripts/translation.py` sampai bisa menjawab: bagaimana batch dibuat dan bagaimana `idx` yang hilang dideteksi lalu diulang?
- [ ] (±30 mnt) Baca `backend/app/transcription.py` dan `transcribe_media` di `backend/app/tasks.py` sampai bisa menjawab: apa yang dikembalikan provider mock, dan di mana pilihan provider dibaca?
- [ ] (±30 mnt) Baca `frontend/views/analysis/logic/useGridView.ts`, lalu `GridView.tsx`, sampai bisa menjawab: dari mana UI tahu mode extractive dan bagaimana ia melakukan polling?
- [ ] (±30 mnt) Bandingkan `backend/app/analysis_grid.py` dengan `modules/analysis/` sampai bisa menjawab: mengapa file lama masih ada, dan jalur API mana yang dipakai UI?

## 7. Cek pemahaman

1. Sebuah model mengembalikan `turn_ids` yang salah satunya milik moderator dan satu lagi id yang tidak ada di transkrip, untuk sel peserta A. Apa yang tersimpan di database dan apa yang akhirnya dilihat peneliti?
2. `ANTHROPIC_API_KEY` kosong tetapi `LLM_PROVIDER=anthropic`. Jelaskan perilaku grid, chat, terjemahan, dan masking PII pada kondisi ini, satu per satu.
3. Peneliti mengganti label pembicara "Responden 1" menjadi "Bu Sari" setelah grid selesai. Apakah AI perlu dijalankan ulang agar label baru muncul di kutipan? Mengapa?
4. Ringkasan sel dibuat dari teks yang sudah dimasker, sedangkan kutipan dibaca dari transkrip asli. Kombinasi apa yang bisa muncul di layar peneliti, dan apa bedanya dengan file yang diekspor dengan `mask_pii=true`?
5. Proyek punya 200 wawancara panjang dan peneliti memakai chat. Apa yang terjadi pada korpus, apa risikonya terhadap jawaban, dan mengapa solusi RAG lama tidak dipakai di sini?

## 8. Jebakan dan hal yang belum beres

- **ASR masih mock.** Default `TRANSCRIPTION_PROVIDER=mock` selalu menghasilkan tiga turn yang sama, apa
  pun rekamannya. Demo wawancara nyata hanya jalan lewat teks yang ditempel/diunggah atau setelah kunci
  Deepgram diisi. `whisper_local` tidak memisahkan pembicara.
- **Dua generasi kode berdampingan.** `backend/app/analysis_grid.py`, `content_analysis.py`, `llm.py`,
  `llm_mock.py` (dan `concept_testing.py`, `open_ends.py` untuk topik kuantitatif) masih terpasang lewat
  `backend/app/routers/`, tetapi UI hanya memakai modul baru. Mudah salah baca: path lama `/api/v1/analysis/grids/...`
  dan path baru `/grids/...` sama-sama aktif. `context/build-status.md` mencatat grid lama mengembalikan 4 tema
  hard-coded; `llm_mock.py` memilih tema acak.
- **`llm.py` tidak mengikuti `LLM_PROVIDER`.** Ia hanya memeriksa `ANTHROPIC_API_KEY`. Jika provider diatur
  ke Gemini dengan kunci Anthropic kosong, analisis satu transkrip lewat jalur lama (task `run_analysis`)
  tetap memakai mock. Jalur ini bukan yang dipakai UI baru.
- **Halaman `/analysis` di frontend hanya placeholder** ("Coming Soon"). Analisis hidup di tab proyek dan
  `/projects/{id}/grids/{gridId}`.
- **Tanpa RAG di modul baru** (3.8). Biaya dan batas konteks naik seiring jumlah wawancara; pemotongan
  korpus chat di atas 1,6 juta karakter diam-diam dan memakai kata kunci, bukan makna.
- **Masking tidak sempurna dan sengaja "precision first".** Nama tanpa sapaan yang bukan nama pembicara,
  nama tempat, dan merek tidak dimasker; ada risiko data pribadi lolos ke LLM. Hanya jalur dengan kunci AI
  yang dimasker. Ringkasan dan sintesis ditulis model dari teks bermasker, jadi bisa memuat placeholder
  seperti `[NAMA_1]` di layar, sementara kutipan tampil asli (dugaan dari kode, belum diuji langsung).
- **Gemini free tier.** UI menampilkan peringatan: Google dapat memakai prompt untuk memperbaiki produknya,
  jadi hanya data dummy. Jangan pakai data klien nyata di provider ini.
- **Rating concept test adalah tebakan model**, skala 1-5 dari ucapan, bukan data survei. Rata-rata dihitung
  kode, tetapi nilai dasarnya bukan dari responden.
- **Sintesis kurang ketat** daripada sel (3.3): id kutipan hanya harus ada di korpus, tidak harus sudah
  dikutip di sel.
- **Jalur Claude belum terbukti penuh.** `build-status.md` menyebut jalur Claude diuji dengan klien palsu dan
  belum dijalankan ke API langsung; jalur Gemini diverifikasi langsung. Cek tanggal catatan itu sebelum
  mengandalkannya.
- **Nama model.** Default `claude-sonnet-5` di `config.py`, sedangkan `llm_providers.py` memuat daftar
  `_FALLBACK_MODELS` yang berbeda (mis. `claude-sonnet-5-5`). Daftar itu menentukan apakah fitur fallback
  beta diaktifkan; model default tidak ada di daftar sehingga fallback tidak aktif untuk default
  (kesimpulan dari membaca kode).
- **Nama ambigu.** `concept-tests` ada dua: modul kualitatif di root (`/projects/{id}/concept-tests`) dan
  kuantitatif lama di `/api/v1/quant/...`. Jangan dicampur.
- **Kode ini belum saya jalankan.** Seluruh isi bab diambil dari membaca kode dan dokumen konteks, bukan
  dari eksekusi.
