# Bab 4 · Rekaman, integrasi meeting, klip, dan tugas latar
> Bab ini menjelaskan jalan sebuah rekaman wawancara dari Google Meet atau Zoom sampai menjadi transkrip di database, lalu bagaimana potongan transkrip dijadikan klip dan reel video. Penting karena inilah bagian "CoLoop-complete" yang paling banyak bergantung pada akun dan kunci luar, jadi paling banyak yang belum teruji sungguhan. Semua pekerjaan berat (unduh, ASR, render video) jalan di Celery worker, bukan di request HTTP.

Kunci status yang dipakai di seluruh bab:

| Label | Arti |
|---|---|
| JALAN SUNGGUHAN | Kode lengkap, terpasang di `main.py`, dan tidak butuh akun luar untuk jalan |
| JALAN TAPI MOCK | Kode jalan, tetapi hasilnya data palsu |
| BUTUH KUNCI LUAR | Kode ditulis dan diuji dengan objek palsu (fake), belum pernah dicoba ke Google, Zoom, Deepgram, dsb. |
| TERPASANG TAPI TIDAK DIPAKAI | Ada di repo dan mungkin ter-mount, tetapi tidak ada yang memanggil |
| TIDAK TERPASANG | Ada file-nya, tetapi tidak di-mount atau gagal diimpor |

## 1. Untuk apa

Peneliti Kadence merekam FGD atau wawancara di Google Meet atau Zoom. Tanpa bab ini, mereka harus mengunduh file lalu mengunggah ulang secara manual. Dengan bab ini:

1. Peneliti menghubungkan akun Google atau Zoom sekali lewat OAuth (halaman Settings).
2. Peneliti memilih satu rekaman dari daftar meeting terakhir, lalu klik import ke sebuah project.
3. Server mengunduh rekaman, menyimpannya ke storage, menjalankan ASR (speech-to-text, mengubah suara jadi teks plus pemisahan pembicara), dan menyimpan transkrip per giliran bicara.
4. Dari transkrip, peneliti menyimpan **klip** (potongan kutipan, dengan atau tanpa video), menyusunnya jadi **reel** (video sorotan), lalu merender dan mengunduhnya. Opsi `mask_pii` menyamarkan nama di kartu dan teks (UU PDP), tetapi audionya tidak diubah.

Bab ini juga mencakup apa yang ada di sekitarnya: autentikasi (login JWT), storage (disk lokal atau S3/MinIO), pilihan ASR, dan daftar semua tugas Celery. Yang hanya diberi tautan: analisis (Bab 3), Fieldwork QC (Bab 2), halaman transkrip (Bab 3).

Peringatan jujur di awal: **Microsoft Teams tidak ada di kode**, dan **perekam bot live (`live_recorder.py`) hanya mock yang tidak terpasang**. Lihat bagian 8.

## 2. Peta file

Semua path relatif terhadap `backend/app/` kecuali disebut lain.

| File | Tugasnya | Prioritas baca | Status |
|---|---|---|---|
| `celery_app.py` | Membuat objek Celery, broker = Redis, daftar modul tugas (`include`) | 1 | jalan |
| `tasks.py` | Semua tugas latar inti: `transcribe_media`, `render_reel`, QC, analisis, dsb. | 1 | jalan (ASR = mock secara default) |
| `storage.py` | `LocalStorage` (disk) atau `S3Storage` (S3/MinIO), dipilih lewat `STORAGE_BACKEND` | 1 | jalan lokal; S3 butuh bucket |
| `transcription.py` | ASR pluggable: `mock`, `deepgram`, `assemblyai`, `whisper_local` | 1 | mock jalan; tiga lainnya BUTUH KUNCI LUAR |
| `modules/integrations/router.py` | 6 endpoint: status, connect, callback, disconnect, daftar rekaman, import | 1 | jalan, BUTUH KUNCI LUAR untuk Google/Zoom asli |
| `modules/integrations/service.py` | Logika connect OAuth, `state` bertanda tangan, import rekaman atau transkrip | 1 | idem |
| `modules/integrations/tasks.py` | Tugas Celery `import_meeting_recording` (unduh lalu antre ASR) | 1 | idem |
| `modules/integrations/connections.py` | Simpan token terenkripsi, refresh token jika hampir kedaluwarsa | 1 | jalan (teruji dengan fake) |
| `modules/integrations/crypto.py` | Enkripsi Fernet untuk token OAuth | 1 | jalan |
| `modules/integrations/providers/base.py` | Antarmuka `RecordingProvider`, parser WebVTT, unduh streaming dengan batas ukuran | 2 | jalan |
| `modules/integrations/providers/google_meet.py` | Adapter Meet REST API v2 + Drive | 2 | BUTUH KUNCI LUAR |
| `modules/integrations/providers/zoom.py` | Adapter Zoom Cloud Recording API | 2 | BUTUH KUNCI LUAR |
| `modules/integrations/models.py`, `repository.py`, `schemas.py` | Tabel `oauth_connections`, akses data per org, DTO | 2 | jalan |
| `modules/auth/router.py`, `service.py`, `repository.py` | Register, login, `/auth/me`, dengan rate limit | 2 | jalan |
| `deps.py` (di luar folder auth) | `get_current_user`, `require_role` dipakai semua router | 1 | jalan |
| `security.py` | Hash password bcrypt, buat dan baca JWT | 2 | jalan |
| `modules/clips/router.py`, `service.py`, `schemas.py` | API klip dan reel baru (tanpa prefix `/api/v1`) | 1 | jalan |
| `modules/clips/media.py` | Pekerjaan ffmpeg: potong klip, render reel (kartu judul + segmen) | 2 | jalan jika ffmpeg terpasang |
| `modules/clips/render.py` | Badan tugas render reel, termasuk penyamaran PII | 2 | jalan |
| `modules/clips/repository.py`, `models.py` | Akses data; entitas ada di `models_phase5.py` | 3 | jalan |
| `routers/clips.py` | Router klip LAMA (`/api/v1/...`): share link, template, kompilasi lama | 3 | terpasang, frontend tidak memakainya (dugaan) |
| `services/media_processor.py` | `MediaProcessor` ffmpeg versi lama, dipakai router klip lama | 3 | terpasang tapi hampir tidak dipakai |
| `routers/multimodal.py` | Upload multimedia, waveform, sinkron video, highlight | 3 | **TIDAK TERPASANG** (gagal impor) |
| `services/waveform_service.py` | Data gelombang audio (librosa, atau mock bila librosa tak ada) | 3 | TIDAK TERPASANG (hanya dipakai multimodal) |
| `services/video_sync_service.py` | Sinkron transkrip ke video, bab, WebVTT/SRT | 3 | TIDAK TERPASANG (idem) |
| `live_recorder.py` | Perekam bot ala Recall.ai | 3 | mock, TIDAK TERPASANG |
| `ingestion.py` + `routers/ingestion.py` | Impor XLSX open-end, WhatsApp, koreksi dan terjemahan segmen | 3 | TIDAK TERPASANG |
| `integrations.py` (root) | Importer lama: Dscout, Discuss.io, OneDrive, JSON generik | 3 | mock, tidak diimpor siapa pun (dugaan) |
| `frontend/views/settings/` + `frontend/components/moleculs/integrations/ConnectionsCard.tsx` | Layar koneksi Meet/Zoom | 2 | jalan |
| `frontend/components/moleculs/integrations/ImportFromMeetingPanel.tsx` | Panel pilih rekaman dan import (di dialog Add Interview) | 2 | jalan |
| `frontend/views/clips/` (`ClipsTab.tsx`, `ReelView.tsx`, `logic/*`) | Tab klip di project, halaman reel | 2 | jalan |
| `frontend/store/queries/integrations.ts`, `clips.ts`, `requests/*` | React Query dan pemanggil API | 3 | jalan |

Catatan penamaan yang menjebak: ada **dua** hal bernama "integrations". `modules/integrations/` (OAuth Meet/Zoom, dibahas bab ini) berbeda dari `integrations.py` di root dan model `Integration` di `models_phase1.py` (sumber data Fieldwork QC, lihat [Bab 2](02-fieldwork-qc.md)).

## 3. Cara kerjanya, langkah demi langkah

Kita ikuti satu kejadian nyata: **Dewi, peneliti, baru selesai FGD di Zoom dan ingin rekamannya masuk ke project "Kemasan Teh"**. Anggap `TRANSCRIPTION_PROVIDER` sudah diset ke provider asli (kalau masih `mock`, lihat catatan di langkah 9).

### 3.1 Sekali saja: menyambungkan akun (OAuth connect)

1. Admin server mengisi `ZOOM_CLIENT_ID`, `ZOOM_CLIENT_SECRET`, `ZOOM_REDIRECT_URI` (dan versi `GOOGLE_*`) di environment. Tanpa itu, `is_configured()` bernilai salah dan tombol Connect nonaktif (`modules/integrations/providers/zoom.py`, `ConnectionsCard.tsx`). Cara membuat app di konsol Google/Zoom ada di `context/integrations-setup.md`.
2. Dewi membuka `/settings`. `useSettings` memanggil `GET /integrations`, yang menjawab per provider: `configured` (kunci ada di environment) dan `connected` (ada baris di `oauth_connections`).
3. Dewi klik Connect. Frontend memanggil `GET /integrations/zoom/connect`. Backend (`IntegrationService.connect_url`) membuat `state`, yaitu JWT pendek berisi id user, nama provider, dan kedaluwarsa 10 menit, ditandatangani dengan `SECRET_KEY`. Backend mengembalikan `auth_url` Zoom. Frontend lalu memindahkan browser ke sana (`window.location.href`).
4. Dewi menyetujui di halaman Zoom. Zoom mengarahkan browser ke `GET /integrations/zoom/callback?code=...&state=...`. Endpoint ini **tidak membawa header Bearer** (ini redirect browser), sehingga identitas user diambil dari `state`.
5. `complete_callback` memverifikasi `state` (tanda tangan, tipe, provider cocok), menukar `code` dengan token ke Zoom (`exchange_code`), lalu memanggil `store_tokens`.
6. `store_tokens` mengenkripsi access token dan refresh token, lalu `upsert` ke tabel `oauth_connections` (satu baris per user per provider, constraint `uq_oauth_user_provider`).
7. Backend membalas redirect ke `{FRONTEND_URL}/settings?connected=zoom`. `useSettings` membaca query itu, menampilkan toast "Zoom connected", lalu membersihkan URL.

Bila gagal, backend redirect ke `/settings?integration_error=<pesan>` dan toast merah muncul. Tidak ada halaman error terpisah.

### 3.2 Cara token disimpan (tanpa menampilkan kunci)

- Enkripsi memakai Fernet (`cryptography`). Kunci Fernet **diturunkan** dari `SECRET_KEY`: SHA-256 atas teks `qual-engine:oauth-tokens:<SECRET_KEY>`, lalu base64 (`modules/integrations/crypto.py`). Tidak ada variabel kunci terpisah.
- Kolom di database: `access_token_enc`, `refresh_token_enc` (teks terenkripsi), `expires_at`, `account_email`, `account_name`, `scopes` (`modules/integrations/models.py`). Token tidak pernah dikirim ke frontend; `IntegrationStatusOut` hanya memuat `configured`, `connected`, `account`, `connected_at`.
- Setiap pemakaian lewat `valid_access_token` (`connections.py`): jika `expires_at` tinggal kurang dari 60 detik, token di-refresh ke provider dan baris diperbarui. Zoom memutar refresh token (yang baru menggantikan yang lama); Google hanya mengirim refresh token sekali, jadi kode mempertahankan yang lama.
- Jika `SECRET_KEY` berganti, `decrypt` mengembalikan string kosong dan sistem menganggapnya "perlu connect ulang". Artinya: **mengganti `SECRET_KEY` mematikan semua koneksi dan juga semua login** (JWT juga memakai kunci yang sama).
- Default `SECRET_KEY` di `config.py` adalah `dev-secret-change-me`. Nilai produksi harus diganti. Nilainya tidak dicatat di bab ini.

### 3.3 Dari "meeting selesai" sampai transkrip tersimpan

Misalkan meeting sudah berakhir dan Zoom sudah selesai memproses rekaman cloud.

1. **Daftar rekaman.** Dewi membuka dialog Add Interview di project, tab dari meeting. `ImportFromMeetingPanel` memanggil `GET /integrations/zoom/recordings?days=30`. Provider mengambil daftar dari Zoom (`/users/me/recordings`, dipecah per jendela 30 hari) lalu mengembalikan `RecordingOut`: judul, durasi, `has_recording`, `has_transcript`, `processing`. Rekaman yang masih diproses ditandai "Processing".
2. **Import.** Dewi memilih satu rekaman dan klik import. Frontend memanggil `POST /projects/{id}/imports` dengan `source: "recording"` (atau `"transcript"`).
3. **Jalur cepat (`source = transcript`).** Jika Dewi memilih transkrip bawaan Zoom atau Meet, server mengunduhnya sekarang juga, mengurai (WebVTT untuk Zoom, entri transkrip untuk Meet), menggabungkan giliran bicara berurutan dari pembicara yang sama, lalu langsung menyimpan `Transcript` dan segmennya. Tidak ada Celery, tidak ada ASR.
4. **Jalur rekaman.** Server membuat dulu **baris kosong**: `MediaAsset` (kind video, belum ada `storage_key`) dan `Transcript` dengan `transcription_status = "pending"`. Respons langsung dikembalikan ke browser, sehingga UI cepat.
5. Server mengantre tugas `import_meeting_recording(transcript_id, connection_id, recording_id, title_given)` ke Redis (`.delay`).
6. **Worker mengambil tugas.** Ia membuka session DB sendiri, memuat koneksi, memastikan token valid (refresh bila perlu), lalu `provider.download_recording`. Zoom memilih file M4A (audio saja) lebih dulu, baru MP4. Unduhan **di-stream ke memori** dengan batas `MAX_MEDIA_BYTES` = 500 MB (`transcripts/service.py`). Lewat batas, tugas gagal dengan pesan "larger than 500 MB".
7. Worker menyimpan byte ke storage lewat `storage.save("{org_id}/{media_id}/{nama file}", data)`, memperbarui `MediaAsset` (nama, tipe, `storage_key`) dan judul transkrip bila Dewi tidak memberi judul sendiri.
8. Jika langkah 6 atau 7 gagal, `_fail` mengubah status transkrip menjadi `error` dan mengisi `transcription_error` dengan pesan yang bisa dibaca. Bila belum ada file tersimpan, baris media placeholder dihapus supaya tombol retry tidak menunjuk file yang tidak ada.
9. Setelah sukses, worker mengantre `transcribe_media(transcript_id)` (tugas di `tasks.py`). Tugas ini: status jadi `running`, `storage.local_path(...)` memberi path file (untuk S3, file diunduh ke temp), lalu `transcription.transcribe(path, language)`. Hasilnya (teks, bahasa, segmen dengan pembicara dan detik, durasi) ditulis ke `Transcript`, `TranscriptSegment`, dan `MediaAsset.duration_sec`, lalu status `done`. Error apa pun ditangkap dan disimpan sebagai `error`.
   - Dengan `TRANSCRIPTION_PROVIDER=mock` (default), hasilnya **selalu tiga kalimat Indonesia yang sama**, apa pun isi audionya (`transcription.py`, fungsi `_mock`).
10. **Frontend polling.** Daftar dan detail transkrip di-refetch berkala selama ada transkrip yang `pending` atau `running` (`store/queries/transcripts.ts`, `refetchInterval`). Begitu `done`, Dewi melihat transkrip. Bila `error`, ada tombol retry (`POST /transcripts/{id}/retry`) yang mengulang `transcribe_media`.

Upload manual dari komputer mengikuti jalur yang sama mulai langkah 9: `POST /projects/{id}/media` menyimpan file, membuat transkrip `pending`, lalu mengantre `transcribe_media` (`transcripts/service.py`, `upload_media`).

### 3.4 Dari transkrip ke klip

1. Di halaman transkrip, Dewi memilih giliran bicara nomor 12 sampai 14 dan klik simpan klip. `useSaveClip` memanggil `POST /transcripts/{id}/clips` dengan `start_idx`, `end_idx`, judul, catatan, tag.
2. `ClipService.create` mengambil segmen terpilih. Jika transkrip punya rekaman **dan** semua segmen punya waktu, waktu mulai/akhir dihitung dengan bantalan 0,5 detik di kedua sisi (`PAD_SEC`), maksimal 10 menit (`MAX_CLIP_SEC`). Jika tidak (misalnya transkrip hasil unggah teks), klip menjadi **klip kutipan teks** tanpa media dan langsung berstatus `ready`.
3. Klip video/audio berstatus `pending`. **Tidak ada tugas Celery untuk memotong klip.** File klip baru dipotong ffmpeg saat pertama kali diminta lewat `GET /clips/{id}/media`, lalu disimpan ke storage dan dipakai ulang (cache) (`ClipService.media_file`). Ini berjalan sinkron di request.

### 3.5 Dari klip ke reel

1. Di Clips tab, Dewi mencentang beberapa klip (urutan klik = urutan reel) dan klik buat reel. `POST /projects/{id}/reels` menyimpan reel `draft` beserta urutan (`ReelItem.position`).
2. Di `ReelView`, Dewi bisa menggeser urutan, menambah, menghapus klip. Setiap perubahan mengirim **daftar lengkap** `clip_ids` lewat `PATCH /reels/{id}`. Mengubah isi akan mengembalikan reel yang sudah `ready` atau `failed` ke `draft` dan melepaskan file hasilnya (`_invalidate_render`).
3. Dewi klik render (opsional centang mask PII). `POST /reels/{id}/render` menandai reel `processing` dan mengantre `render_reel(reel_id)`. Reel yang `processing` kurang dari 30 menit ditolak diedit atau dirender ulang; lewat 30 menit dianggap macet dan boleh diulang (`STALE_RENDER`).
4. Worker menjalankan `run_reel_render` (`modules/clips/render.py`): menyusun daftar segmen (dengan penyamaran nama bila `mask_pii`), lalu `media.render_reel`: kartu judul 2,5 detik, tiap segmen dirender (video diberi teks caption, audio dan kutipan teks diberi kartu hitam), lalu semuanya digabung dengan `ffmpeg -f concat`. Hasil disimpan ke `reels/{org}/{reel}.mp4` dan dicatat sebagai `MediaAsset`.
5. Frontend polling `GET /reels/{id}` selama `processing`. Setelah `ready`, tombol unduh memanggil `GET /reels/{id}/download` (blob), nama file diberi akhiran `-masked` bila disamarkan.
6. Gagal (ffmpeg tidak ada, file rekaman hilang, dsb.) berakhir di status `failed` dengan `error_message` yang bisa dibaca.

**Ekspor PPTX bukan bagian klip.** Pencarian di kode menunjukkan PPTX ada di `modules/analysis/pptx_export.py` (ekspor grid analisis dan laporan). Lihat [Bab 3](03-riset-kualitatif.md). Modul klip hanya mengekspor MP4.

## 4. Diagram

Diagram 1: urutan dari klik import sampai transkrip tersimpan, termasuk siapa yang bekerja di request dan siapa di worker.

```mermaid
sequenceDiagram
    participant U as "Peneliti di browser"
    participant API as "FastAPI"
    participant DB as "Database"
    participant R as "Redis broker"
    participant W as "Celery worker"
    participant P as "Zoom atau Google"
    participant S as "Storage"
    participant A as "Penyedia ASR"
    U->>API: "POST imports dengan recording id"
    API->>DB: "Buat MediaAsset dan Transcript pending"
    API->>R: "Antre import_meeting_recording"
    API-->>U: "Transkrip status pending"
    R->>W: "Kirim tugas"
    W->>DB: "Ambil koneksi, dekripsi token"
    W->>P: "Unduh rekaman, batas 500 MB"
    W->>S: "Simpan file media"
    W->>R: "Antre transcribe_media"
    R->>W: "Kirim tugas ASR"
    W->>A: "Kirim audio"
    A-->>W: "Segmen, pembicara, durasi"
    W->>DB: "Simpan segmen, status done"
    U->>API: "Polling daftar transkrip"
    API-->>U: "Status done, transkrip siap"
```

Diagram 2: alur OAuth connect, dan ke mana token pergi.

```mermaid
sequenceDiagram
    participant U as "Browser"
    participant F as "Frontend Settings"
    participant API as "FastAPI integrations"
    participant P as "Google atau Zoom"
    participant DB as "Tabel oauth_connections"
    U->>F: "Klik Connect"
    F->>API: "GET connect dengan Bearer"
    API-->>F: "auth_url berisi state JWT 10 menit"
    F->>P: "Browser pindah ke halaman izin"
    P-->>U: "Redirect ke callback dengan code dan state"
    U->>API: "GET callback, tanpa Bearer"
    API->>API: "Verifikasi state, ambil user id"
    API->>P: "Tukar code dengan token"
    P-->>API: "access token dan refresh token"
    API->>API: "Enkripsi Fernet"
    API->>DB: "Upsert baris user dan provider"
    API-->>U: "Redirect ke settings connected"
```

Diagram 3: siapa memanggil siapa di sisi klip dan reel (hanya modul baru yang dipakai frontend).

```mermaid
flowchart LR
    A["Transkrip dengan giliran bicara"] --> B["POST clips"]
    B --> C{"Ada rekaman dan waktu?"}
    C -->|"ya"| D["Klip pending, file belum dipotong"]
    C -->|"tidak"| E["Klip kutipan teks, langsung ready"]
    D --> F["GET clips media memotong dengan ffmpeg dan cache"]
    D --> G["Pilih klip, buat reel draft"]
    E --> G
    G --> H["POST render"]
    H --> I["Celery render_reel"]
    I --> J["ffmpeg gabung kartu judul dan segmen"]
    J --> K["MP4 di storage, reel ready"]
    K --> L["GET download"]
```

Diagram 4: siklus status sebuah reel.

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> processing: "render dipanggil"
    processing --> ready: "MP4 tersimpan"
    processing --> failed: "ffmpeg atau file hilang"
    processing --> processing: "macet lewat 30 menit, boleh diulang"
    ready --> draft: "isi klip diubah"
    failed --> draft: "isi klip diubah"
    failed --> processing: "render ulang"
    ready --> processing: "render ulang"
```

### Tabel tugas Celery

Konfigurasi di `celery_app.py`: broker dan backend hasil = Redis (`REDIS_URL`), `include` = `app.tasks` dan `app.modules.integrations.tasks`. Worker dijalankan `celery -A app.celery_app worker --loglevel=info` (`docker-compose.yml`). **Tidak ada** konfigurasi antrean khusus, routing, retry otomatis, batas waktu, atau jadwal berkala (grep `retry`, `task_routes`, `queue=`, `beat_schedule`, `time_limit` tidak menemukan apa pun di kode aplikasi). Semua tugas masuk satu antrean default. Dengan `CELERY_TASK_ALWAYS_EAGER=true`, tugas jalan langsung di dalam proses API tanpa Redis (untuk dev dan tes).

| Nama tugas | File | Dipicu oleh | Isi singkat | Butuh dari luar | Catatan status |
|---|---|---|---|---|---|
| `import_meeting_recording` | `modules/integrations/tasks.py` | `POST /projects/{id}/imports` (source recording) | Unduh rekaman, simpan ke storage, antre ASR | Akun Google/Zoom, token | BUTUH KUNCI LUAR |
| `transcribe_media` | `tasks.py` | Upload media, import meeting, retry | ASR + diarization, simpan segmen | Kunci ASR (selain mock) | JALAN TAPI MOCK secara default |
| `render_reel` | `tasks.py` | `POST /reels/{id}/render` | Render reel MP4 via ffmpeg | ffmpeg di image worker | JALAN SUNGGUHAN (butuh ffmpeg) |
| `translate_transcript` | `tasks.py` | Terjemahan transkrip | Terjemah Indonesia dan Inggris per batch | Kunci LLM bila bukan mock | lihat [Bab 3](03-riset-kualitatif.md) |
| `run_analysis_grid` | `tasks.py` | Grid analisis | Isi sel grid | LLM | lihat [Bab 3](03-riset-kualitatif.md) |
| `run_analysis` | `tasks.py` | Analisis transkrip lama | Tema, verbatim, topline | LLM | lihat [Bab 3](03-riset-kualitatif.md) |
| `run_concept_test` | `tasks.py` | Uji konsep | Reaksi peserta dan sintesis | LLM | lihat [Bab 3](03-riset-kualitatif.md) |
| `run_fieldwork_qc` | `tasks.py` | Jalankan QC batch | Deteksi dan skor | tidak ada | lihat [Bab 2](02-fieldwork-qc.md) |
| `import_fieldwork_batch` | `tasks.py` | Impor CSV/XLSX | Urai ke Interview | tidak ada (jalur integrasi: kredensial sumber) | lihat [Bab 2](02-fieldwork-qc.md) |
| `verify_interview_audio` | `tasks.py` | Cek audio vs jawaban | Pakai ASR, buat flag | ASR | lihat [Bab 2](02-fieldwork-qc.md) |

Dua fungsi di `tasks.py`, `process_clip_extraction` dan `process_reel_compilation`, **bukan** tugas Celery (tanpa dekorator). Keduanya hanya dipakai router klip lama lewat `BackgroundTasks` FastAPI.

## 5. Istilah penting

| Istilah | Artinya di proyek ini |
|---|---|
| OAuth | Cara memberi izin ke aplikasi lain tanpa membagikan password. Hasilnya access token (umur pendek) dan refresh token (untuk minta access token baru). |
| `state` | JWT 10 menit berisi id user dan nama provider. Dibawa bolak-balik lewat Google/Zoom supaya callback tahu siapa yang sedang connect. |
| Provider | Adapter satu platform meeting yang mengimplementasikan `RecordingProvider` (`base.py`): `google` dan `zoom`. |
| Fernet | Enkripsi simetris dari pustaka `cryptography`. Dipakai untuk token OAuth saat disimpan. |
| ASR | Automatic Speech Recognition, suara menjadi teks. Di sini sekaligus diarization (siapa bicara). |
| Diarization | Pemisahan pembicara (Speaker 0, Speaker 1, dst). |
| Mock (provider) | Pengganti palsu yang menjawab data tetap supaya alur tetap jalan tanpa kunci luar. |
| Worker | Proses Celery terpisah yang mengerjakan tugas berat dari antrean Redis. |
| Broker | Redis, tempat tugas menunggu sebelum diambil worker. |
| Eager mode | `CELERY_TASK_ALWAYS_EAGER=true`: tugas dijalankan langsung di proses pemanggil. Untuk dev. |
| `MediaAsset` | Baris database untuk satu file media (rekaman, klip, reel) dengan `storage_key`. |
| `storage_key` | Alamat file di storage (path relatif di disk, atau object key di S3). |
| Klip (Clip) | Potongan transkrip (rentang giliran bicara), dengan atau tanpa potongan media. |
| Klip kutipan teks | Klip tanpa media, hanya teks, ditampilkan 3 sampai 15 detik di reel. |
| Reel | Video sorotan: kartu judul plus klip berurutan. |
| `mask_pii` | Opsi render yang mengganti nama dan data pribadi di kartu dan caption dengan placeholder. Audio tidak diubah. |
| Multi-tenant (`org_id`) | Setiap query dibatasi ke organisasi pemanggil. Repository menerima `org_id` di konstruktor. |
| `require_role` | Penjaga endpoint. Menulis butuh peran `admin` atau `researcher`; membaca cukup login. |

## 6. Daftar yang harus dipelajari

- [ ] (±30 mnt) Baca `celery_app.py`, `docker-compose.yml` bagian `worker`, lalu `tasks.py` bagian `transcribe_media` sampai bisa menjawab: apa yang terjadi pada baris transkrip bila ASR melempar error, dan siapa yang menampilkannya ke user?
- [ ] (±30 mnt) Baca `storage.py` dan `.env.example` bagian storage sampai bisa menjawab: apa beda `local_path` di `LocalStorage` dan `S3Storage`, dan kenapa worker dan API harus melihat storage yang sama?
- [ ] (±30 mnt) Baca `transcription.py` sampai bisa menjawab: provider mana yang benar-benar mendengarkan audio, dan apa hasil `mock` untuk file sembarang?
- [ ] (±30 mnt) Baca `deps.py`, `security.py`, dan `modules/auth/service.py` sampai bisa menjawab: apa isi JWT, berapa lama berlaku, dan apa bedanya `get_current_user` dengan `require_role`?
- [ ] (±30 mnt) Baca `modules/integrations/crypto.py` dan `connections.py` sampai bisa menjawab: kunci enkripsi token berasal dari mana, dan apa akibatnya bila nilai itu diganti?
- [ ] (±30 mnt) Baca `modules/integrations/service.py` dan `router.py` sampai bisa menjawab: kenapa endpoint callback tidak butuh header Bearer, dan bagaimana ia tahu user siapa?
- [ ] (±30 mnt) Baca `providers/base.py` lalu `zoom.py` sampai bisa menjawab: apa yang harus diimplementasikan provider baru (misal Teams), dan di mana batas 500 MB ditegakkan?
- [ ] (±30 mnt) Baca `modules/integrations/tasks.py` sampai bisa menjawab: pada langkah mana `_fail` dipanggil, dan kenapa baris media placeholder kadang dihapus?
- [ ] (±30 mnt) Baca `modules/clips/service.py` bagian `create` dan `media_file` sampai bisa menjawab: kapan sebuah klip menjadi klip kutipan teks, dan kapan file klip benar-benar dipotong?
- [ ] (±30 mnt) Baca `modules/clips/media.py` dan `render.py` sampai bisa menjawab: apa saja yang dilakukan ffmpeg untuk satu reel, dan apa yang terjadi pada teks bila font tidak ditemukan?
- [ ] (±30 mnt) Baca `frontend/views/settings/logic/useSettings.ts` dan `views/clips/logic/useReelView.ts` sampai bisa menjawab: bagaimana UI tahu OAuth berhasil, dan bagaimana UI tahu render selesai?
- [ ] (±30 mnt) Baca `routers/multimodal.py` baris impor di atas, lalu bandingkan dengan `tasks.py` dan `deps.py`, sampai bisa menjawab: kenapa router ini tidak ter-mount?

## 7. Cek pemahaman

1. Dewi klik import untuk rekaman Zoom 700 MB. Pada langkah mana ia melihat error, di request HTTP atau di status transkrip, dan pesan apa yang ia dapat?
2. Seorang admin mengganti `SECRET_KEY` di server produksi saat deploy. Sebutkan semua hal yang berhenti bekerja, dan apa yang harus dilakukan para peneliti setelahnya.
3. Kenapa import transkrip bawaan Meet atau Zoom tidak lewat Celery, sedangkan import rekaman lewat Celery dua kali berturut-turut?
4. Sebuah reel berstatus `ready`. Dewi menukar urutan dua klip. Apa yang terjadi pada status dan file hasil, dan apa yang harus ia lakukan agar punya MP4 baru?
5. Tim ingin menambah Microsoft Teams. Sebutkan file yang harus disentuh di backend dan di frontend, dan satu tempat yang gampang terlupa karena tipe datanya dibatasi.

## 8. Jebakan dan hal yang belum beres

**Yang belum teruji sungguhan (butuh akun atau kunci luar):**
- Google Meet dan Zoom: seluruh jalur OAuth, daftar rekaman, unduhan, dan transkrip bawaan **hanya teruji dengan fake** (`backend/tests/test_integrations.py`; `context/build-status.md` menyebut 40 tes dengan fake). Belum pernah menyentuh Google atau Zoom sungguhan. Perlu `GOOGLE_*` atau `ZOOM_*` dan, untuk Google, app OAuth yang sudah disetujui (mode testing dengan test user).
- ASR: `TRANSCRIPTION_PROVIDER=mock` adalah default, dan hasilnya tiga kalimat tetap. Deepgram, AssemblyAI, dan `whisper_local` belum pernah dijalankan. `whisper_local` butuh paket opsional `faster_whisper` dan hanya memberi satu label pembicara ("Speaker"), jadi **tanpa diarization**. Konfirmasi di `build-status.md`: "transcription is still the mock provider".
- S3/MinIO: `S3Storage` ada, tetapi bucket dan kredensial hanya dicantumkan di `.env.example` dan docker-compose (nilai default dev). Dugaan: belum teruji di jalur import meeting. Cek ke `build-status.md` untuk kondisi terbaru.
- Render reel: butuh `ffmpeg` dan font. Image Docker memasang keduanya (`backend/Dockerfile`). Di luar Docker, tanpa font, kartu teks diam-diam tampil kosong (kode melewati `drawtext` bila font tidak ada).

**Janji yang tidak ada di kode:**
- **Teams tidak ada.** `CLAUDE.md` menyebut Google Meet, Zoom, dan Teams sebagai integrasi kelas satu. Kode hanya punya `google` dan `zoom` (`providers/__init__.py`, tipe `Provider = Literal["google", "zoom"]` di `schemas.py`, `types/integrations.ts`). Kata "teams" hanya muncul di enum mock `live_recorder.py`.
- **Perekam bot live tidak ada.** `live_recorder.py` adalah tiruan Recall.ai: status diacak dengan `random.choice`, unduhan mengembalikan byte palsu, dan tidak diimpor oleh aplikasi mana pun (hanya `tests/test_phase1.py`). Docstring `providers/base.py` menyebut bot Recall.ai "bisa ditambahkan nanti".
- Ekspor PPTX **tidak** ada di modul klip, hanya di modul analisis.

**Kode yang ada tapi mati atau menyesatkan:**
- `routers/multimodal.py` (waveform, sinkron video, highlight): **gagal diimpor**, jadi `main.py` melewatinya diam-diam lewat `try/except ImportError`. Penyebab yang terlihat di kode: ia mengimpor `process_media_file` dan `generate_highlights` dari `app.tasks`, `get_current_active_user` dari `deps.py`, dan `app.utils`, dan keempatnya tidak ditemukan di repo. Akibatnya `waveform_service.py` dan `video_sync_service.py` ikut tak terpasang. `build-status.md` mencatat "Multimodal router still unmounted (known)" dan itu cocok dengan kode.
- `routers/clips.py` (prefix `/api/v1`) **ter-mount bersamaan** dengan modul klip baru. Frontend hanya memanggil rute baru tanpa prefix (`store/requests/clips.ts`). Bahaya kebingungan: dua set endpoint bernama sama, dengan skema berbeda (`PUT` vs `PATCH`, `ClipResponse` vs `ClipOut`).
- `routers/ingestion.py` dan `ingestion.py` (XLSX open-end, WhatsApp, koreksi, terjemahan): tidak ada di daftar router `main.py`, jadi tidak terpasang. Terjemahan di situ juga hanya mock (komentar "mock translation"). Terjemahan yang sungguhan ada di `modules/transcripts/translation.py`.
- `integrations.py` di root (Dscout, Discuss.io, OneDrive): berisi komentar "Mock implementation" dan tidak diimpor oleh aplikasi (pencarian impor tidak menemukannya).
- `asr_language_routing` di `config.py` (Indonesia ke Deepgram, dst.) **tidak dipakai** oleh `transcription.py`, yang hanya membaca satu `TRANSCRIPTION_PROVIDER`. Hanya dites di `tests/test_phase0.py`.

**Risiko teknis yang terlihat di kode:**
- **Tidak ada retry otomatis, batas waktu, atau antrean terpisah.** Satu tugas ASR panjang bisa menahan worker, dan ASR yang gagal hanya bisa diulang manual lewat tombol retry. Rekaman besar diunduh penuh ke memori (hingga 500 MB) lalu dikirim sekaligus ke `storage.save`; `_deepgram` dan `_assemblyai` juga membaca seluruh file. Beban memori worker perlu diperhatikan.
- `S3Storage.local_path` mengunduh ke file sementara via `mkstemp` dan **tidak pernah menghapusnya** (tidak ada pembersihan di kode). Dugaan: di produksi dengan S3, disk worker bisa menumpuk.
- `ClipService.media_file` memakai `os.path.exists(storage.local_path(...))`. Dengan S3 itu memicu unduhan dan, bila key tidak ada, kemungkinan melempar error alih-alih mengembalikan salah (dugaan, tidak dicoba).
- Pemotongan klip (`GET /clips/{id}/media`) dan ffmpeg jalan **sinkron di request API** (timeout ffmpeg hingga 900 detik), sedangkan render reel lewat Celery. Tidak konsisten.
- Token: `access_token` dan `refresh_token` dari login berisi JWT yang sama persis (komentar `TODO(auth)` di `modules/auth/service.py`), masa berlaku 24 jam (`access_token_expire_minutes`). Tidak ada refresh endpoint yang nyata. Pendaftaran baru otomatis berperan `admin` untuk org barunya.
- Fernet dan JWT sama-sama bergantung pada satu `SECRET_KEY` yang defaultnya `dev-secret-change-me`. Tidak ada pemeriksaan yang menolak start jika nilai default dipakai (dugaan, belum dicari di `main.py` secara menyeluruh).
- Callback OAuth tidak memakai nonce atau cookie; `state` hanya JWT bertanda tangan 10 menit. Cukup untuk identitas, tetapi bukan perlindungan CSRF penuh (dugaan).
- Ukuran dan izin: Google meminta scope `drive.readonly`, yang lebih lebar dari kebutuhan membaca satu file rekaman. ID token Google tidak diverifikasi tanda tangannya, hanya dibaca untuk label email (disebut di komentar kode).
- Nama file dari provider dipakai di `storage_key` (`{org}/{media}/{filename}`) tanpa disaring di jalur import meeting. Zoom menyaringnya lewat `_safe_name`; Google memakai nama file Drive apa adanya (dugaan risiko path, perlu dicek).
