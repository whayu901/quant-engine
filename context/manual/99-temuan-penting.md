---
tags: [manual, findings]
---
# Temuan penting dari membaca seluruh kode

Dikumpulkan dari tujuh bab, 29 Desember 2026. Tidak ada kode yang diubah dan tidak ada yang
dijalankan. Kolom **Dicek** menjelaskan seberapa kuat buktinya:

- **Kode**: sudah dicocokkan langsung ke kode setelah agent melaporkannya.
- **Agent**: hanya dari pembacaan agent penulis bab. Anggap sebagai petunjuk sampai dibuktikan.

Ini daftar masalah, bukan daftar tugas. Mana yang dikerjakan, itu keputusanmu. Pilot Fieldwork
QC tetap yang pertama.

## A. Menyentuh pilot Fieldwork QC (baca dulu)

| # | Temuan | Dampak ke pilot | Bab | Dicek |
|---|---|---|---|---|
| A1 | Detektor yang jalan **9**, bukan 10. `audio_mismatch` tidak masuk daftar `DETECTORS`, dan `interview.media_id` tidak pernah diisi oleh kode mana pun, jadi pemeriksaan audio-vs-jawaban langsung berhenti. | Jangan menjanjikan ke Kadence bahwa rekaman dicocokkan dengan jawaban. `context/fieldwork-qc.md` masih menyebut 10 check. | [2](02-fieldwork-qc.md) | Kode |
| A2 | **Run ulang batch menghapus semua flag lalu membuatnya lagi berstatus open.** Hasil Confirm/Dismiss hilang, hanya jejak audit yang bertahan. Mengubah aturan juga tidak memicu run ulang otomatis. | Kalau Kadence mengubah ambang di tengah pilot dan menekan run ulang, keputusan QC lead-nya hilang. Ini risiko kepercayaan terbesar. | [2](02-fieldwork-qc.md) | Agent |
| A3 | Layar hanya punya Confirm dan Dismiss. Reopen, catatan, exclude, dan reinstate hanya ada di API. Check `eligibility` berkeparahan critical, jadi satu orang di luar usia target membuat wawancaranya `reject` padahal itu bukan kecurangan. | Salah paham soal "reject" di wawancara pertama dengan QC lead. | [2](02-fieldwork-qc.md) | Agent |
| A4 | Batch demo "Jakarta Fieldwork QC — Demo" **tidak dibuat oleh `seed.py`**, padahal README dan runbook bilang begitu. Harus dibuat dengan mengunggah `fieldwork_qc_sample.csv` lewat layar. | Menyiapkan demo ulang dari mesin kosong akan macet. | [7](07-uji-dan-menjalankan.md) | Agent |
| A5 | Fieldwork QC tidak memakai LLM, RAG, atau LangSmith. | Ini kekuatan: setiap flag bisa dijelaskan dengan angka. | [2](02-fieldwork-qc.md) | Kode |

## B. Login dan keamanan dasar

| # | Temuan | Bab | Dicek |
|---|---|---|---|
| B1 | Backend hanya punya `/register`, `/login`, `/login/json`, `/me`. Frontend memanggil `/auth/refresh`, `/auth/logout`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/verify-email`, yang **tidak ada di backend**. Halaman lupa password dan reset gagal saat disubmit, dan refresh token selalu gagal sehingga pengguna dilempar ke login. | [6](06-frontend.md) | Kode |
| B2 | Data pengguna setelah login itu palsu (`id: 'temp-id'`). Menu Admin tidak muncul setelah login tetapi muncul setelah register. | [6](06-frontend.md) | Kode |
| B3 | `refresh_token` isinya sama dengan access token (ada `TODO` di `auth/service.py`). `get_current_user` tidak memeriksa `is_active`. | [1](01-arsitektur.md) | Kode (TODO), Agent (`is_active`) |
| B4 | Kunci enkripsi token integrasi diturunkan dari `SECRET_KEY` yang sama dengan JWT. Mengganti nilainya mematikan semua koneksi dan semua login sekaligus. | [4](04-rekaman-dan-integrasi.md) | Agent |

## C. Dokumen yang tidak cocok dengan kode

| # | Yang tertulis | Kenyataan di kode | Dicek |
|---|---|---|---|
| C1 | `CLAUDE.md` dan `build-status.md`: "pgvector RAG" | pgvector dikomentari di `requirements.txt`, kolom `embedding` bertipe JSON, kemiripan dihitung di Python. Tanpa `OPENAI_API_KEY` yang terbaca, vektornya tiruan. | Kode |
| C2 | `CLAUDE.md`: Teams integrasi kelas satu | Provider hanya `google_meet.py` dan `zoom.py`. Teams tidak ada. | Kode |
| C3 | `fde-learning.md`: "tidak ada CI" | Ada `ci.yml` dan `cd.yml`, tetapi di `backend/.github/`. GitHub hanya membaca `.github/` di root repo, jadi keduanya tidak pernah jalan. Isinya juga menunjuk file yang tidak ada. | Kode (lokasi), Agent (isi) |
| C4 | README: 344 uji lulus. `build-status.md`: 631. | Dua angka berbeda, tidak ada yang cocok dengan hitungan agent (596 fungsi uji). | Agent |
| C5 | `smoke.py` | Mengharapkan `/health` mengembalikan `"ok"` dan register berstatus 200. Kode: `"healthy"` dan 201. | Agent |

## D. Kode yang terpasang tapi tidak dipakai, atau tidak terpasang

| # | Temuan | Bab | Dicek |
|---|---|---|---|
| D1 | Router `multimodal` gagal diimpor, dan `main.py` menelan `ImportError`-nya, jadi waveform dan sinkron video tidak aktif tanpa pesan apa pun. `enterprise` dimatikan lewat komentar, `ingestion` dan `visualization` tidak pernah diimpor. | [1](01-arsitektur.md), [5](05-kode-lama-dan-rag.md) | Kode (multimodal, enterprise) |
| D2 | Dari 14 router lama (sekitar 145 endpoint), tidak satu pun dipanggil frontend. UI hanya memakai `modules/*`. | [5](05-kode-lama-dan-rag.md) | Agent |
| D3 | `statistical_analysis.py`, `redis_cache.py`, `query_optimizations.py`, `database_optimized.py` tidak diimpor siapa pun. `RedisCache` ada dua salinan. | [5](05-kode-lama-dan-rag.md) | Agent |
| D4 | `live_recorder.py` (perekam bot live) hanya tiruan Recall.ai dan tidak terpasang. PPTX bukan di modul klip tetapi di `modules/analysis/pptx_export.py`. | [4](04-rekaman-dan-integrasi.md) | Agent |
| D5 | Dashboard memakai angka hardcoded. Halaman Analysis dan Admin hanya placeholder. Folder `frontend/dist` (hasil build Vite) tercatat di git. `Dockerfile` frontend dan servis compose masih bergaya Vite padahal aplikasinya Next.js. | [6](06-frontend.md) | Kode (`dist`), Agent (sisanya) |

## E. Mock dan batas kualitas di jalur kualitatif

| # | Temuan | Bab | Dicek |
|---|---|---|---|
| E1 | ASR bawaan tidak membaca rekaman: selalu mengembalikan tiga kalimat yang sama. `whisper_local` memberi satu label pembicara untuk semua turn. | [3](03-riset-kualitatif.md), [4](04-rekaman-dan-integrasi.md) | Agent |
| E2 | Modul baru memasukkan seluruh korpus ke prompt tanpa RAG. Chat memotong ke 1.500 turn berdasarkan kata kunci bila korpus melebihi 1,6 juta karakter, tanpa peringatan ke pengguna. | [3](03-riset-kualitatif.md) | Agent |
| E3 | Kalau masking PII aktif, ringkasan ditulis dari teks bermasker tetapi kutipan dibaca dari transkrip asli, jadi layar bisa menampilkan `[NAMA_1]` di ringkasan dan nama asli di kutipan. Validasi kutipan di sintesis lebih longgar daripada di sel. | [3](03-riset-kualitatif.md) | Agent (dugaan, belum diuji) |
| E4 | `llm.py` lama hanya memeriksa `ANTHROPIC_API_KEY` dan mengabaikan `LLM_PROVIDER`. Model default `claude-sonnet-5` tidak ada di `_FALLBACK_MODELS`. | [3](03-riset-kualitatif.md) | Agent |
| E5 | Celery: satu antrean untuk 10 tugas, tanpa retry dan batas waktu. Pencatatan pemakaian dan batas paket gratis (HTTP 402) hanya berlaku di pipeline analisis lama, bukan grid, chat, dan QC di modul baru. | [4](04-rekaman-dan-integrasi.md), [1](01-arsitektur.md) | Agent |

## Kalau mau menindaklanjuti, urutan yang masuk akal

1. **A2** sebelum pilot dipakai sungguhan: keputusan review jangan bisa hilang.
2. **A1, C1, C2** hanya soal ucapan: koreksi dokumen dan jangan janjikan fitur yang tidak ada.
3. **B1, B2** sebelum ada pengguna kedua.
4. **C3**: pindahkan CI ke root, setelah isinya dicocokkan dengan repo.
5. Sisanya (D, E) tidak mendesak. Bab 5 memberi saran "pelajari, abaikan, atau kandidat dihapus" per file.

Setiap perbaikan di atas menyentuh `backend/app` atau frontend, jadi masing-masing perlu
keputusan terpisah dan, bila memengaruhi perilaku, catatan di `context/decisions/`.
