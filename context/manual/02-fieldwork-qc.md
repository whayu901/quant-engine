# Bab 2 · Fieldwork QC, produk pilot
> Fieldwork QC memeriksa apakah data wawancara lapangan itu asli dan bersih, sebelum ada yang menganalisisnya. Seluruh pemeriksaannya aturan biasa (if/else dan hitungan), tanpa LLM, RAG, atau LangSmith. Modul ini yang sekarang dipakai Kadence pada tahap pilot, jadi ini bab yang paling penting untuk kamu kuasai.

> Penegasan di awal: **modul ini tidak memakai LLM, RAG, ataupun LangSmith.** Mesin pemeriksanya (`backend/app/modules/fieldwork_qc/engine.py`) berisi fungsi murni: input yang sama dan ambang yang sama selalu menghasilkan flag yang sama. Satu-satunya jalur yang menyentuh model (transkrip audio lewat ASR) adalah `audio_mismatch`, dan jalur itu praktis tidak terhubung (lihat bagian 8). Bab LLM, RAG, dan LangSmith ada di bab lain; peta jalurnya ada di `../fde-gambar/01-peta-besar.png`.

## 1. Untuk apa

Kadence mengirim pewawancara ke lapangan, dan data hasilnya harus dicek: apakah wawancara benar-benar terjadi, apakah pewawancara mengarang jawaban ("curbstoning"), apakah responden memenuhi kuota. Hari ini tim QC Kadence mengerjakannya manual (lihat `context/fieldwork-qc.md`). Modul ini mengotomatiskan pemeriksaan itu pada 100% data, lalu menyerahkan keputusan akhir ke manusia.

Prinsip yang dipegang kode:

- **Flag adalah sinyal, bukan vonis.** Mesin hanya menandai. Manusia menekan Confirm atau Dismiss.
- **Setiap flag membawa bukti** (kolom `detail` berisi angka dan ID yang membuat flag itu muncul).
- **Data yang hilang bukan bukti.** Sel kosong, baris tanpa pewawancara, dan GPS 0,0 dilewati (`engine._ans`, `engine.coord_key`).
- **Pemeriksaan yang tidak bisa jalan harus kelihatan.** `engine.check_status` melaporkan check mana yang tidak jalan dan alasannya, supaya "tidak ada masalah" tidak tertukar dengan "tidak diperiksa".
- **Ada jejak audit** yang tidak bisa diubah, dan laporan ISO 20252 (Word dan Excel) dibuat dari jejak itu.

Strukturnya MVVM seperti di `CLAUDE.md`: `router*.py` = View, `service.py` + `schemas.py` = ViewModel, `models.py` + `repository.py` = Model.

## 2. Peta file

Status: **jalan** = dipakai dalam alur nyata dan di-mount di `backend/app/main.py` (tiga router: `router`, `router_import`, `router_audit`). Prioritas 1 = baca dulu.

### Backend (`backend/app/modules/fieldwork_qc/`)

| file | tugasnya | prioritas | status |
|---|---|---|---|
| `engine.py` | 9 detektor, `score()`, `check_status()`, skor anomali pewawancara, `build_report()`. Semua fungsi murni, tanpa DB | 1 | jalan |
| `models.py` | Tabel `FieldworkBatch`, `Interview`, `QCFlag`, `InterviewerScore`, `QCReviewEvent` (append-only) | 1 | jalan |
| `../../tasks.py` (di luar folder, wajib dibaca) | Tugas Celery `run_fieldwork_qc`, `import_fieldwork_batch`, `verify_interview_audio`; tempat engine dipanggil dan flag disimpan | 1 | jalan (verify_audio: lihat bagian 8) |
| `service.py` | Operasi bisnis: buat batch, impor, jalankan QC, `resolve_flag` (Confirm/Dismiss) | 1 | jalan |
| `router.py` | Endpoint `/api/v1/fieldwork-qc/*` inti (batch, interview, run, resolve) | 2 | jalan |
| `importer.py` | Baca CSV/XLSX jadi baris `Interview`; dedup per `(batch_id, external_id)` | 1 | jalan |
| `sources.py` | Penyedia impor dari Integration: `mock`, `surveytogo`, `dooblo` | 2 | mock jalan; surveytogo/dooblo belum terverifikasi |
| `qc_setup.py` | Menggambarkan kuesioner, menyarankan blok pertanyaan, memvalidasi aturan | 2 | jalan |
| `schemas.py` | DTO Pydantic (bentuk JSON masuk/keluar) | 3 | jalan |
| `repository.py` | Semua query DB, dibatasi per `org_id` | 3 | jalan |
| `router_import.py` | Endpoint impor CAPI: preview, import-with-mapping, profil | 2 | jalan |
| `capi/mapping.py` | Menerapkan mapping kolom ke baris kanonik; mencatat masalah per baris | 2 | jalan |
| `capi/profiles.py` | Profil bawaan `qual_engine_csv` dan `surveytogo`, deteksi format + confidence | 2 | jalan (alias header SurveyToGo belum diverifikasi) |
| `capi/transforms.py` | Parse tanggal day-first, durasi `HH:MM:SS`, koordinat koma desimal | 3 | jalan |
| `capi/service.py`, `capi/repository.py`, `capi/models.py`, `capi/schemas.py` | Preview, impor dengan mapping, profil tersimpan per org | 2 | jalan |
| `capi/dooblo.py` | Klien API SurveyToGo/Dooblo (transport bisa diganti) | 3 | terpasang, belum pernah dijalankan ke layanan asli |
| `router_audit.py` | Endpoint audit-events, history, audit-report (json/docx/xlsx), reopen, note, exclude, reinstate, `PUT rules` | 2 | jalan |
| `audit/service.py` | Aksi non-keputusan (reopen, note, exclude, rules) + pembuat laporan | 2 | jalan |
| `audit/recorder.py` | Menulis `QCReviewEvent` dan event `qc_run` | 1 | jalan |
| `audit/views.py` | `rescore()`, status exclude, timeline riwayat | 2 | jalan |
| `audit/report.py` | Merakit data laporan ISO 20252 (cover, coverage, outcomes, interviewers, method) | 2 | jalan |
| `audit/render_docx.py`, `audit/render_xlsx.py` | Menggambar laporan jadi Word dan Excel | 3 | jalan |

### Frontend (`frontend/`)

| file | tugasnya | prioritas | status |
|---|---|---|---|
| `views/fieldwork-qc/BatchListView.tsx` + `logic/useBatchList.ts` | Daftar batch, tombol impor (wizard) dan Re-run | 2 | jalan |
| `views/fieldwork-qc/BatchDashboardView.tsx` + `logic/useBatchDashboard.ts` | Dashboard batch: kartu angka, flags per check, tren, papan anomali pewawancara, peta, kartu audit | 1 | jalan |
| `views/fieldwork-qc/InterviewDetailView.tsx` + `logic/useInterviewDetail.ts` | Detail satu wawancara: metadata, peta, jawaban, flag, tombol Confirm/Dismiss, History | 1 | jalan |
| `components/moleculs/fieldwork/FlagCard.tsx` | Satu flag: label, kalimat penjelasan, bukti mentah, tombol | 1 | jalan |
| `views/fieldwork-qc/logic/useImportWizard.ts`, `useQcSetup.ts` + komponen wizard dan `QcSetupDialog.tsx` | Wizard impor dan dialog pengaturan aturan | 2 | jalan |
| `helpers/fieldwork/flagText.ts` | Label check dan kalimat penjelasan per flag | 2 | jalan |
| `helpers/fieldwork/qcStatus.ts`, `auditText.ts`, `errorText.ts` | Warna status, teks event audit, teks error | 3 | jalan |

### Data uji (`backend/tests/fixtures/`)

| file | tugasnya | prioritas | status |
|---|---|---|---|
| `fieldwork_qc_sample.csv` | 52 wawancara sintetis dari 7 pewawancara (INT-001 sampai INT-007) | 1 | jalan (dipakai tes dan sumber `mock`) |
| `fieldwork_qc_expected.csv` | Kunci jawaban: `external_id` ke daftar check yang seharusnya muncul | 1 | jalan (dipakai tes) |

## 3. Cara kerjanya, langkah demi langkah

Kita ikuti satu kejadian nyata: wawancara **R1042** dari berkas `fieldwork_qc_sample.csv`. Barisnya:

```
R1042,INT-007,resp-1042,2026-06-24T09:05:00,2026-06-24T09:06:42,102,-6.3,106.7,,25-34,M,5,5,5,5,5,5,bagus,6
```

Artinya: pewawancara INT-007, durasi 102 detik, GPS `-6.3, 106.7`, kolom audio kosong, jawaban q3 sampai q8 semuanya 5, kata merek "bagus". Pewawancara yang sama punya 8 wawancara (R1042 sampai R1049) dengan GPS yang sama persis. Gambar perjalanannya: `../fde-gambar/02-perjalanan-R1042.png`.

### 3.1 Dari berkas sampai tersimpan (impor)

1. Pengguna membuat **batch** (satu dataset lapangan terikat ke satu project): `POST /batches` ke `FieldworkQCService.create_batch`. Status awal `pending`.
2. Ada dua jalur impor dari UI:
   - **Jalur polos** `POST /batches/{id}/import` (`router.py`). `service.import_file` memeriksa ekstensi (`.csv .xlsx .xlsm .xls`), menolak berkas kosong, menyimpan berkas ke storage dengan kunci `fieldwork/{org}/{batch}/{uid}_{nama}`, membuat `ImportJob`, mengubah batch jadi `importing`, lalu memanggil tugas Celery `import_fieldwork_batch`. Di dev Celery berjalan eager (langsung, di proses yang sama).
   - **Jalur wizard CAPI** `POST /imports/preview` lalu `POST /batches/{id}/import-with-mapping` (`router_import.py`, `capi/service.py`). Berbeda dari jalur polos, jalur ini langsung berjalan di request (tanpa Celery) dan memakai mapping kolom.
   - Jalur ketiga: `POST /batches/{id}/import-from-integration`, memanggil `sources.fetch_interviews` (lihat 3.2).
3. **Membaca baris.** Jalur polos memakai `importer._rows_from_bytes` (CSV UTF-8 atau XLSX). Jalur wizard memakai `importer.read_table`, yang menebak pemisah (`,` `;` tab `|`, karena Excel Indonesia memakai `;`), menerima teks Windows-1252, dan membuang baris kosong. `.xls` lama ditolak.
4. **Normalisasi.** `importer.parse_rows` mengambil sembilan kolom meta (`external_id, interviewer_id, respondent_ref, started_at, ended_at, duration_sec, gps_lat, gps_lng, audio_ref`) ke kolom `Interview`. Sisa kolom (q1_age sampai q10_nps) masuk ke `answers` (JSON). Baris tanpa `external_id` dilewati dan dicatat.
   Pada jalur wizard, `capi/mapping.apply_mapping` melakukan hal serupa dengan lebih banyak kemampuan: alias kolom (SbjNum, Srvyr, VStart...), tanggal day-first, durasi `HH:MM:SS`, durasi dihitung dari selisih start dan end bila kolom kosong, GPS satu sel, GPS 0,0 dibuang dengan peringatan. Masalah per baris tidak menggagalkan impor; baris tetap masuk dengan field itu kosong.
5. **Simpan.** `importer._persist` memeriksa `(batch_id, external_id)` yang sudah ada, melewati duplikat (impor ulang aman, idempoten), membuat baris `Interview` dengan `qc_status="pending"`, commit, dan mengembalikan ringkasan (`imported`, `skipped`, alasan). Tugas lalu menandai job `completed` dan batch kembali `pending` ("sudah diimpor, menunggu QC").
6. Untuk R1042, hasil akhirnya satu baris `Interview`: `duration_sec=102`, `gps_lat=-6.3`, `gps_lng=106.7`, `audio_ref=None` (sel kosong jadi `None`), `answers={"q1_age":"25-34", ..., "q9_brand_word":"bagus", ...}`.

### 3.2 Sumber lain: Integration

`sources.py` memilih penyedia dari `integration.kind` lewat tabel `_SOURCES`:

- `mock`: membaca `fieldwork_qc_sample.csv`; bila berkas tidak ada, memakai 3 baris sintetis cadangan. Jalan, offline.
- `surveytogo` dan `dooblo` (sama): memeriksa kredensial di `integration.config` (`api_token` atau `username`+`password`, ditambah `project_id`/`survey_id`), memanggil `capi.dooblo.DoobloClient`, memetakan dengan profil `surveytogo`. Kode ini **belum pernah dijalankan ke layanan asli**; URL dan nama field adalah asumsi (dikatakan jelas di docstring `capi/dooblo.py` dan `capi/profiles.py`).

### 3.3 Aturan (rules) dan QC setup

Ambang ada di `batch.rules`, digabung di atas `DEFAULT_RULES` oleh `engine.resolve_rules`. Aturan yang menggambarkan satu studi (`STUDY_RULES`: batas durasi, blok pertanyaan, kuota, area GPS) **hanya berlaku bawaan jika batch memang memakai kuesioner demo** (`uses_reference_questionnaire`: semua kolom `duplicate_block` ada). Di kuesioner lain aturan itu dikosongkan, dan check terkait tampil "tidak jalan" sampai orang mengisinya lewat dialog **QC setup**. `qc_setup.describe` membaca jawaban yang sudah diimpor dan menyarankan blok rating (minimal 3 pertanyaan berurutan pada skala sama) dan blok pembanding (minimal 5). Saran tidak diterapkan otomatis. `PUT /batches/{id}/rules` (`audit/service.update_rules`) memvalidasi lewat `qc_setup.validate_rules`, menyimpan, dan mencatat event `rules_changed`. **Ia tidak menjalankan ulang QC**; harus ditekan Re-run.

### 3.4 Alur skor

`POST /batches/{id}/run` memanggil `service.run_batch`, yang menandai batch `running` dan memicu tugas `run_fieldwork_qc` (`backend/app/tasks.py`). Tugas ini:

1. Menghitung berapa flag yang sudah direview (untuk dicatat), lalu **menghapus semua flag dan skor pewawancara lama** dan mengembalikan tiap interview ke `pending`. Itu sebabnya menjalankan ulang aman tetapi menghapus hasil review sebelumnya (event audit tetap ada).
2. `resolve_rules(batch.rules, interviews)`.
3. `run_all_detectors` menjalankan 9 detektor berurutan, membuang duplikat per (interview, check), lalu tiap flag disimpan sebagai `QCFlag(status="open")`.
4. `engine.score(flags)` per interview: tanpa flag jadi `pass` (skor 1.0); ada satu saja flag `critical` jadi `reject`; hanya flag `warn` jadi `flag`. `qc_score = max(0, 1 - jumlah penalti)`, dengan penalti `warn` 0.2 dan `critical` 0.5.
5. `compute_interviewer_scores` menyimpan skor anomali per pewawancara: `0.5 x rasio fabrikasi + 0.2 x rasio speeder + 0.3 x laju flag`.
6. Menulis `batch.result_summary` (jumlah per check, per status, dan `check_status`), status batch `completed`, dan satu event `qc_run` dengan snapshot aturan dan hash-nya.

**R1042 menurut mesin:** enam dari sembilan check menyala, dan sesuai kunci jawaban `fieldwork_qc_expected.csv` (baris R1042: `speeder|straightlining|gps_identical|duplicate_openend|audio_presence|cadence_impossible`).

| check | bukti pada R1042 | severity |
|---|---|---|
| `speeder` | durasi 102 detik, di bawah batas 240 | warn |
| `straightlining` | q3 sampai q8 semuanya "5" (6 pertanyaan) | warn |
| `audio_presence` | kolom audio kosong, padahal batch ini punya rekaman di wawancara lain | warn |
| `gps_identical` | `-6.3, 106.7` dipakai 8 wawancara INT-007 (`shared_with` berisi R1042 sampai R1049) | critical |
| `duplicate_openend` | vektor jawaban lengkap (q3 sampai q8 = 5 dan q9 = "bagus") identik di 8 wawancara INT-007 | critical |
| `cadence_impossible` | R1042 selesai 09:06:42, R1043 mulai 09:07:12: jeda 30 detik, minimal 60 | critical |

Tidak menyala: `too_long` (102 < 2400), `gps_out_of_area` (titik di dalam kotak Jakarta), `eligibility` (25-34 termasuk yang diizinkan). Penalti: 3 warn (0.6) + 3 critical (1.5) = 2.1, jadi `qc_score = 0.0` dan `qc_status = reject`. Pewawancara INT-007 mendapat anomali 0.5 + 0.2 + 0.3 = 1.0 (semua 8 wawancaranya fabrikasi dan speeder), tertinggi di papan.

### 3.5 Alur review manusia dan jejak audit

1. Pengguna membuka dashboard batch (`BatchDashboardView`), melihat papan anomali dan daftar wawancara, lalu mengklik R1042 menuju `InterviewDetailView` (`/fieldwork-qc/{batchId}/interviews/{interviewId}`).
2. `GET /interviews/{id}` mengembalikan metadata, jawaban, flag, dan riwayat. Frontend mengurutkan flag critical di atas (`useInterviewDetail`).
3. Tiap `FlagCard` punya **Confirm** dan **Dismiss**:
   - Confirm memanggil `POST /flags/{id}/resolve` dengan `status="confirmed"`.
   - Dismiss pada flag **warn** langsung dikirim. Dismiss pada flag **critical** membuka dialog yang mewajibkan alasan tertulis. Backend juga menegakkannya: tanpa catatan, `service.resolve_flag` melempar `ValidationException` (422).
4. `resolve_flag` mengubah status flag, mengisi `reviewer_id` dan `reviewed_at`, menyimpan alasan di `detail.reviewer_note`, lalu **menilai ulang interview dari flag yang tidak di-dismiss** (`audit/views.rescore`; kalau semua di-dismiss kembali `pass`). Lalu `recorder.record_event` menulis satu baris `QCReviewEvent` berisi siapa, kapan, dari status apa ke status apa, alasan, dan `qc_status`/skor sebelum dan sesudah.
5. `qc_review_events` **append-only**: dua listener SQLAlchemy di `models.py` melempar `RuntimeError` untuk update atau delete, dan tidak ada route untuk itu. Event memakai soft reference (tanpa foreign key) supaya tetap hidup ketika QC dijalankan ulang dan flag dibuat ulang.
6. Aksi audit lain ada di API (`router_audit.py`): `reopen` flag, `notes`, `exclude`/`reinstate` interview, dan `rules`. **UI hanya menyediakan Confirm dan Dismiss**; pencarian di `frontend/` tidak menemukan pemanggil reopen, notes, exclude, reinstate, maupun verify-audio. Frontend hanya menampilkan hasilnya (timeline History dan banner "Excluded").
7. **Laporan ISO 20252:** `GET /batches/{id}/audit-report` (JSON), `.docx`, `.xlsx`. `audit/report.build_audit` merakit cover, coverage, outcomes (fraud dipisah dari eligibility), tabel pewawancara dengan rekomendasi (bukan keputusan), method (ambang batch dan check yang tidak jalan), register flag, dan log event. Pernyataan validasi akan berbunyi "NOT YET VALIDATED" selama masih ada flag open atau interview `pending`. Teks laporan sengaja hanya mengatakan mendukung pencatatan validasi lapangan ISO 20252 dan tidak mengutip nomor klausul (`SUPPORT_STATEMENT`).

## 4. Diagram

Diagram 1 menunjukkan jalur berkas dari unggahan sampai baris `Interview` tersimpan, termasuk tiga pintu masuknya.

```mermaid
flowchart TD
    U["Pengguna unggah CSV atau XLSX"] --> P1["Jalur polos import"]
    U --> P2["Wizard CAPI preview lalu import-with-mapping"]
    I["Integration mock atau surveytogo"] --> P3["import-from-integration"]
    P1 --> T["Celery import_fieldwork_batch"]
    P3 --> T
    T --> R1["importer baca CSV atau XLSX"]
    P2 --> R2["capi mapping apply_mapping"]
    R1 --> N["parse_rows normalisasi"]
    R2 --> N
    N --> D["persist cek duplikat batch_id plus external_id"]
    D --> S["Interview tersimpan qc_status pending"]
    S --> B["Batch kembali pending menunggu QC"]
```

Diagram 2 menunjukkan apa yang terjadi pada satu batch ketika QC dijalankan, sampai tiap wawancara mendapat status.

```mermaid
flowchart TD
    A["POST run"] --> B["Batch status running"]
    B --> C["Tugas run_fieldwork_qc"]
    C --> D["Hapus flag dan skor lama"]
    D --> E["resolve_rules gabung ke DEFAULT_RULES"]
    E --> F["run_all_detectors 9 detektor"]
    F --> G["Simpan QCFlag status open"]
    G --> H{"Ada flag critical?"}
    H -->|"ya"| J["reject"]
    H -->|"tidak"| K{"Ada flag warn?"}
    K -->|"ya"| L["flag"]
    K -->|"tidak"| M["pass skor 1.0"]
    J --> O["Skor anomali pewawancara"]
    L --> O
    M --> O
    O --> Q["result_summary plus event qc_run"]
```

Diagram 3 menunjukkan urutan pesan saat reviewer menekan Dismiss pada flag critical dan bagaimana jejak audit tertulis.

```mermaid
sequenceDiagram
    participant Rv as Reviewer
    participant UI as InterviewDetailView
    participant API as ResolveEndpoint
    participant Svc as FieldworkQCService
    participant Db as Database
    Rv->>UI: Klik Dismiss pada flag critical
    UI->>Rv: Dialog minta alasan tertulis
    Rv->>UI: Isi alasan lalu kirim
    UI->>API: status dismissed plus note
    API->>Svc: resolve_flag
    Svc->>Svc: Tolak jika critical dan alasan kosong
    Svc->>Db: Update flag reviewer dan reviewed_at
    Svc->>Db: rescore dari flag yang tidak di-dismiss
    Svc->>Db: Tambah QCReviewEvent append-only
    Svc-->>UI: QCFlagOut terbaru
    UI-->>Rv: Timeline History bertambah satu baris
```

Diagram 4 menunjukkan siklus hidup sebuah flag.

```mermaid
stateDiagram-v2
    [*] --> open: Detektor membuat flag
    open --> confirmed: Confirm
    open --> dismissed: Dismiss
    confirmed --> dismissed: Dismiss
    dismissed --> confirmed: Confirm
    confirmed --> open: Reopen lewat API
    dismissed --> open: Reopen lewat API
    open --> [*]: QC dijalankan ulang menghapus flag
```

Diagram 5 menunjukkan tabel yang dipakai dan hubungannya.

```mermaid
erDiagram
    FIELDWORKBATCH ||--o{ INTERVIEW : "punya"
    FIELDWORKBATCH ||--o{ QCFLAG : "punya"
    FIELDWORKBATCH ||--o{ INTERVIEWERSCORE : "punya"
    INTERVIEW ||--o{ QCFLAG : "ditandai oleh"
    QCFLAG ||..o{ QCREVIEWEVENT : "dicatat tanpa foreign key"
    FIELDWORKBATCH {
        string name
        json rules
    }
    INTERVIEW {
        string qc_status
        float qc_score
        json answers
    }
    QCFLAG {
        string check
        string severity
        string status
        json detail
    }
```

### Rujukan untuk diagram: tabel 9 detektor

Urutan sama dengan tuple `DETECTORS` di `engine.py`. Ambang bawaan dari `DEFAULT_RULES`. "Pada kuesioner lain" artinya aturan studi dikosongkan sampai diisi di QC setup.

| # | check | apa yang dicek | ambang bawaan | severity | fungsi (di `engine.py`) |
|---|---|---|---|---|---|
| 1 | `speeder` | Durasi wawancara lebih pendek dari batas wajar | `speeder_below` = 240 detik | warn | `detect_speeder` |
| 2 | `too_long` | Durasi lebih panjang dari batas wajar (mungkin dibiarkan terbuka) | `too_long_above` = 2400 detik | warn | `detect_too_long` |
| 3 | `straightlining` | Semua pertanyaan di blok rating dijawab sama persis | blok q3 sampai q8, harus terisi semua | warn | `detect_straightlining` |
| 4 | `gps_out_of_area` | Titik GPS di luar kotak area sampling | lat -6.40 sampai -6.05, lng 106.65 sampai 106.95 (Jakarta) | warn | `detect_gps_out_of_area` |
| 5 | `audio_presence` | Wawancara tanpa rekaman, di batch yang punya rekaman. Jika tak satu pun punya audio, check ini "tidak jalan", bukan flag massal | tanpa angka | warn | `detect_audio_presence` |
| 6 | `eligibility` | Jawaban screening di luar kuota (screen-out, bukan fraud) | `q1_age` harus 18-24, 25-34, atau 35-44 | critical | `detect_eligibility` |
| 7 | `gps_identical` | Koordinat sama (6 desimal) dipakai 2 wawancara atau lebih milik pewawancara yang sama | min. 2 wawancara; GPS 0,0 diabaikan | critical | `detect_gps_identical` |
| 8 | `duplicate_openend` | Seluruh vektor jawaban identik di 2 wawancara atau lebih milik satu pewawancara. Termasuk jawaban terbuka q9, supaya wawancara straightline tetapi berbeda tidak dianggap kembar | blok q3 sampai q9, semua harus terisi | critical | `detect_duplicate_openend` |
| 9 | `cadence_impossible` | Dua wawancara berurutan oleh satu pewawancara bertumpuk waktu, atau jeda kurang dari minimum. Kedua wawancara pada transisi itu diberi flag | `cadence_min_gap_sec` = 60 detik | critical | `detect_cadence` |

Catatan penting tentang tabel ini:

- Kolom "severity" ada di `engine.SEVERITY`. **Check 6 sampai 9 critical, jadi satu flag saja langsung menghasilkan `reject`.** Itu termasuk `eligibility`, yang sebenarnya bukan kecurangan; laporan memisahkannya dari fraud lewat `FABRICATION_CHECKS` (`gps_identical`, `duplicate_openend`, `cadence_impossible`, `audio_mismatch`).
- Detektor 7 sampai 9 membandingkan antarbaris dan dikelompokkan per pewawancara (`_by_interviewer`). Baris tanpa pewawancara dikeluarkan supaya orang asing tidak dibandingkan seolah satu orang.
- `run_all_detectors` membuang duplikat per (interview, check), jadi wawancara yang terkena dua transisi cadence tetap hanya punya satu flag cadence.
- **Check ke-10, `audio_mismatch`** (critical) ada di engine sebagai `audio_match_check`, tetapi bukan bagian dari `DETECTORS` dan tidak ikut run batch. Ia dijalankan per wawancara oleh tugas `verify_interview_audio`. Lihat bagian 8: praktis tidak terhubung.

## 5. Istilah penting

| istilah | artinya di proyek ini |
|---|---|
| Batch (`FieldworkBatch`) | Satu dataset lapangan yang diperiksa bersama, terikat ke satu project, membawa `rules` sendiri |
| Interview | Satu baris responden; `answers` menyimpan jawaban survei (q1 sampai q10) sebagai JSON |
| `external_id` | ID responden dari alat survei (mis. R1042); kunci dedup bersama `batch_id` |
| Flag (`QCFlag`) | Satu temuan pada satu wawancara: nama check, severity, bukti (`detail`), status open, confirmed, atau dismissed |
| Severity | `warn` (penalti 0.2, hanya menurunkan ke `flag`) atau `critical` (penalti 0.5, langsung `reject`) |
| `qc_status` | `pending`, `pass`, `flag`, `reject`. Nilai `review` ada di tipe tetapi tidak pernah diisi mesin |
| Speeder | Wawancara terlalu cepat untuk benar-benar dilakukan |
| Straightlining | Responden (atau pengarang jawaban) menjawab semua butir rating dengan angka yang sama |
| Curbstoning | Pewawancara mengisi sendiri jawaban tanpa mewawancarai (istilah industri; "duduk di pinggir jalan") |
| Cadence | Ritme antar-wawancara satu pewawancara; terlalu rapat berarti mustahil berpindah ke responden berikutnya |
| Screen-out | Responden tidak memenuhi kuota; bukan kecurangan |
| Skor anomali | Peringkat pewawancara 0 sampai 1 dari rasio fabrikasi, speeder, dan laju flag |
| QC setup | Dialog untuk mengisi aturan studi (durasi, blok pertanyaan, kuota, area GPS) |
| CAPI | Computer-assisted personal interviewing; wawancara tatap muka di tablet, mis. SurveyToGo |
| Profil mapping | JSON yang memetakan kolom ekspor alat tertentu ke kolom kanonik; ada bawaan dan bisa disimpan per org |
| `check_status` | Daftar per check: jalan atau tidak, dievaluasi pada berapa wawancara, alasan jika tidak jalan |
| Append-only | Event audit hanya bisa ditambah; ubah atau hapus ditolak kode |
| ISO 20252 | Standar riset pasar; laporan di sini mendukung pencatatannya, klausul belum dipetakan |
| Idempoten | Dijalankan berulang menghasilkan keadaan yang sama (impor ulang dan run ulang) |

## 6. Daftar yang harus dipelajari

- [ ] (±20 mnt) Baca `backend/tests/fixtures/fieldwork_qc_sample.csv` (baris INT-007) dan `fieldwork_qc_expected.csv` sampai bisa menjawab: kenapa R1042 sampai R1049 punya enam flag yang sama, dan kenapa INT-001 bersih?
- [ ] (±40 mnt) Baca `engine.py` dari atas sampai `detect_eligibility` sampai bisa menjawab: apa beda `warn` dan `critical`, dan kenapa sel kosong dan GPS 0,0 tidak dihitung bukti?
- [ ] (±30 mnt) Baca bagian lintas-baris di `engine.py` (`_by_interviewer`, `detect_gps_identical`, `detect_duplicate_openend`, `detect_cadence`) sampai bisa menjawab: mengapa perbandingan dibatasi per pewawancara, dan kenapa kedua wawancara pada transisi cadence sama-sama diflag?
- [ ] (±30 mnt) Baca `resolve_rules`, `check_status`, `score`, dan `compute_interviewer_scores` sampai bisa menjawab: bagaimana R1042 mendapat skor 0.0 dan INT-007 mendapat anomali 1.0?
- [ ] (±40 mnt) Baca `run_fieldwork_qc` dan `import_fieldwork_batch` di `backend/app/tasks.py` sampai bisa menjawab: apa yang terhapus ketika QC dijalankan ulang, dan apa yang tetap?
- [ ] (±30 mnt) Baca `importer.py` dan `sources.py` sampai bisa menjawab: bagaimana baris CSV menjadi `Interview`, dan apa yang membuat impor ulang aman?
- [ ] (±40 mnt) Baca `capi/mapping.py` dan `capi/profiles.py` sampai bisa menjawab: apa yang berbeda antara jalur impor polos dan wizard, dan bagian mana yang masih asumsi tentang format SurveyToGo?
- [ ] (±30 mnt) Baca `qc_setup.py` dan `engine.uses_reference_questionnaire` sampai bisa menjawab: mengapa batch dengan kuesioner lain menampilkan "check tidak jalan" alih-alih memakai ambang demo?
- [ ] (±40 mnt) Baca `service.resolve_flag`, `audit/recorder.py`, `audit/views.py`, dan akhir `models.py` sampai bisa menjawab: apa yang tertulis di jejak audit saat flag critical di-dismiss, dan apa yang menjamin event tidak bisa diubah?
- [ ] (±40 mnt) Baca `InterviewDetailView.tsx`, `useInterviewDetail.ts`, `FlagCard.tsx`, dan `helpers/fieldwork/flagText.ts` sampai bisa menjawab: bagaimana angka di `detail` berubah menjadi kalimat yang dibaca reviewer?
- [ ] (±30 mnt) Baca `BatchDashboardView.tsx` dan `useBatchDashboard.ts` sampai bisa menjawab: dari endpoint mana setiap kartu angka berasal, dan kapan dashboard memuat ulang data?
- [ ] (±30 mnt) Baca `audit/report.py` bagian `build_audit` sampai bisa menjawab: kapan laporan berbunyi "NOT YET VALIDATED", dan mengapa laporan tidak menyebut nomor klausul ISO?

## 7. Cek pemahaman

1. Sebuah batch berisi kuesioner baru (kolom `p1` sampai `p12`) dan belum pernah melewati QC setup. Pengguna menekan Run. Check apa saja yang bisa menyala, check apa yang tidak, dan di mana pengguna melihat perbedaannya?
2. Dua wawancara pewawancara berbeda memakai koordinat GPS yang sama persis. Apakah `gps_identical` menyala? Bagaimana jika dua-duanya milik pewawancara yang sama tetapi koordinatnya `0, 0`?
3. Wawancara punya satu flag `warn` dan satu flag `critical`. Reviewer men-dismiss flag critical dengan alasan tertulis. Apa `qc_status` dan `qc_score` sesudahnya, dan apa yang tercatat di `qc_review_events`?
4. Setelah reviewer memproses 40 flag, seseorang mengubah ambang lewat QC setup lalu menekan Re-run. Apa yang terjadi pada 40 keputusan itu, pada event audit, dan pada pernyataan di laporan ISO?
5. Mengapa `eligibility` berseverity critical (memicu `reject`) tetapi tidak dihitung sebagai `fraud_rejected` di `build_report`? Apa akibatnya jika satu wawancara punya kedua jenis flag?

## 8. Jebakan dan hal yang belum beres

Bagian ini sengaja jujur. Urutan kira-kira dari yang paling berisiko menipu pembaca.

- **`audio_mismatch` praktis tidak bisa terjadi.** Kode `verify_interview_audio` (`backend/app/tasks.py`) langsung keluar tanpa error jika `interview.media_id` kosong. Tidak ada kode di `modules/fieldwork_qc` yang mengisi `media_id` (docstring `importer.py` bahkan menyatakan ia selalu null), dan tidak ada pemanggil `verify-audio` di frontend. Tombol Play di detail wawancara dinonaktifkan dan berlabel "(Phase 5)". Jadi pada pilot saat ini: **yang jalan hanya 9 detektor; audio_mismatch hanya hidup di unit test dengan transkrip mock.** Bila nanti memakai ASR asli, itulah satu-satunya titik modul ini bersentuhan dengan model, dan itu pun transkripsi, bukan LLM.
- **Pertentangan dokumen dan kode.** `context/fieldwork-qc.md` menyebut 10 check dalam satu tabel seolah semua ikut batch run; kode menjalankan 9, dan yang ke-10 terpisah. Dokumen itu juga menyebut SurveyToGo/Dooblo "stub", padahal `sources.py` dan `capi/dooblo.py` sudah berisi implementasi lengkap; yang benar: belum terverifikasi, bukan kosong. Kode yang benar.
- **Status `review` tidak pernah dihasilkan.** `engine.score()` hanya mengembalikan `pass`, `flag`, atau `reject`. `by_status` di `tasks.py` dan kartu laporan tetap membawa kolom `review` yang selalu 0.
- **Run ulang menghapus hasil review.** `run_fieldwork_qc` menghapus semua `QCFlag` dan membuatnya lagi berstatus open. Event audit lama tetap ada, dan event `qc_run` mencatat berapa flag yang sudah direview yang terbuang, tetapi flag baru harus direview lagi. Mengubah aturan (`PUT rules`) tidak memicu run ulang otomatis; laporan hanya menandai `rerun_required`. UI tidak menjalankan ulang sendiri setelah menyimpan aturan.
- **Dua jalur impor berperilaku berbeda.** Jalur polos lewat Celery dan hanya memakai kolom berNama kanonik; jalur wizard berjalan langsung di request dan memakai mapping. Jalur wizard punya masalah per baris dan profil tersimpan; jalur polos tidak.
- **Alias header SurveyToGo hanya asumsi.** Daftar kolom di `capi/profiles.py` dan seluruh kontrak API di `capi/dooblo.py` belum dicocokkan dengan ekspor atau akses API asli Kadence. Konteks proyek mencatat ini sebagai hal yang harus dikonfirmasi dengan Kadence. Format k-oins belum diketahui; pengguna mengandalkan profil tersimpan.
- **Angka demo terikat ke kuesioner demo.** Kunci jawaban (24 bersih, 28 bermasalah, 70 flag) hanya berlaku untuk `fieldwork_qc_sample.csv`. Pada data nyata, nama pertanyaan harus dipilih di QC setup, dan check tanpa aturan tampil "tidak jalan". Kuesioner demo juga yang membuat `audio_match_check` membaca `q9_brand_word` secara tetap.
- **Critical belum tentu fraud.** `eligibility` berseverity critical sehingga menyebabkan `reject`, padahal ia screen-out. Dashboard memisahkannya (`Ineligible` vs `Fraud rejected`), tetapi `qc_status = reject` saja tidak memberi tahu alasannya.
- **Urutan flag dari API.** `repository.flags_for_interview` mengurutkan severity secara abjad menurun, sehingga `warn` muncul sebelum `critical`; frontend mengoreksi dengan mengurutkan ulang. Konsumen API lain tidak mendapat koreksi itu.
- **Fitur audit yang belum ada di UI.** Reopen, catatan, exclude, reinstate hanya tersedia lewat API. Peran penulis dibatasi `admin` dan `researcher`; semua pengguna lain hanya bisa membaca.
- **Risiko data.** Flag membawa jawaban responden dan koordinat GPS dalam `detail` dan di peta. Laporan Word/Excel memuat register flag. Pastikan ini sesuai kebijakan data Kadence sebelum dibagikan keluar.
- **Tanggal yang tidak terbaca hilang diam-diam.** `importer._parse_dt` hanya menerima ISO atau `datetime` asli; tanggal teks bukan ISO hanya terbaca lewat wizard CAPI. Pada jalur polos, tanggal yang tidak terbaca diam-diam menjadi `None`, dan check cadence lalu dilewati untuk baris itu.

Tidak ada satu pun bagian modul ini yang memakai LLM, RAG, atau LangSmith; jika kamu mencari LangChain atau panggilan model di folder ini, hasilnya kosong (pencarian kata kunci `llm`, `langsmith`, `openai`, `anthropic`, `embedding` di `modules/fieldwork_qc` tidak menemukan apa pun selain komentar yang menyatakan "No LLM").
