---
tags: [manual, index]
---
# Buku panduan Quant Engine · mulai di sini

Tujuan buku ini: **mengerti apa yang sudah dibangun, tanpa mengubah kode.** Tiap bab menjelaskan satu
bagian software, lengkap dengan peta file, diagram, daftar yang harus dipelajari, dan pertanyaan
pemahaman. Isinya dibaca dari kode per 29 Desember 2026. Kalau kode berubah, bab ini bisa basi,
jadi kalau ada yang berbeda dengan kode, **kode yang benar**.

## Gambaran satu halaman

Quant Engine punya **dua jalur produk dan satu lab**:

| Bagian | Isinya | Memakai AI? | Status |
|---|---|---|---|
| **Jalur A · Fieldwork QC** | Mengecek wawancara tatap muka asli atau palsu (9 detektor, skor, review manusia, laporan audit) | **Tidak** (LLM, RAG, LangSmith semuanya tidak) | Produk pilot Kadence |
| **Jalur B · Riset kualitatif** | Transkrip, grid analisis, chat proyek, uji konsep, klip, integrasi meeting | LLM (Gemini atau Claude), tanpa RAG | Jalan, ASR masih mock |
| **Lab · `backend/labs`** | Latihan LLM, RAG, agent, LangGraph, evals, LangSmith | Ya, data sintetis | Belajar, belum masuk produk |

Peta bergambarnya: ![Peta besar](../fde-gambar/01-peta-besar.png)

Satu wawancara dari awal sampai akhir (R1042): ![Perjalanan R1042](../fde-gambar/02-perjalanan-R1042.png)

## Daftar bab

| Bab | Isi | Kenapa penting |
|---|---|---|
| [Bab 1 · Arsitektur dan fondasi](01-arsitektur.md) | Startup backend, database, migrasi, auth, Celery, Docker | Semua bab lain berdiri di atasnya |
| [Bab 2 · Fieldwork QC](02-fieldwork-qc.md) | 9 detektor, impor, skor, review, audit | Ini yang dipakai di pilot |
| [Bab 3 · Riset kualitatif dan LLM](03-riset-kualitatif.md) | Grid analisis, chat, uji konsep, transkrip, penyedia LLM | Di sinilah LLM bekerja di produk |
| [Bab 4 · Rekaman, integrasi, klip, tugas latar](04-rekaman-dan-integrasi.md) | Meet/Zoom/Teams, OAuth, klip, Celery, ASR | Pintu masuk data kualitatif |
| [Bab 5 · Kode lama: RAG, kuantitatif, enterprise](05-kode-lama-dan-rag.md) | Peta mana yang jalan, mana yang tinggal | Supaya tidak menghabiskan waktu di kode mati |
| [Bab 6 · Frontend Next.js](06-frontend.md) | Pola page tipis, view, logic hook, state, rute | Sisi layar yang dilihat pengguna |
| [Bab 7 · Uji, menjalankan, dan lab](07-uji-dan-menjalankan.md) | Cara menjalankan, uji, gejala dan penyebab, peta lab | Supaya bisa membuktikan sendiri |

Rangkuman masalah yang ditemukan saat membaca semuanya, diurutkan menurut dampak ke pilot: [Temuan penting](99-temuan-penting.md).

## Urutan belajar yang disarankan

Jangan baca berurutan dari Bab 1. Mulai dari yang paling konkret dan paling penting untuk pilot.

| Urutan | Yang dibaca | Perkiraan waktu | Kamu sudah paham kalau bisa... |
|---|---|---|---|
| 1 | Halaman ini + dua gambar di atas | 30 menit | Menjelaskan tiga bagian di tabel gambaran, dan bagian mana yang memakai LLM |
| 2 | **Bab 2** Fieldwork QC | 3 sampai 4 jam | Menerangkan kenapa R1042 kena 6 flag tanpa membuka kode |
| 3 | **Bab 1** Arsitektur (cukup bagian alur permintaan) | 2 jam | Mengikuti satu permintaan API dari router sampai database |
| 4 | **Bab 6** Frontend (contoh layar fieldwork-qc) | 2 jam | Menunjuk file yang menampilkan satu kartu flag |
| 5 | **Bab 7** Menjalankan dan uji | 1 sampai 2 jam | Menyalakan aplikasi dan menjalankan uji sendiri, mengikuti langkahnya |
| 6 | **Bab 3** Riset kualitatif | 3 sampai 4 jam | Menjelaskan bagaimana sebuah kutipan di grid dipastikan benar-benar ada |
| 7 | **Bab 4** Integrasi dan tugas latar | 2 sampai 3 jam | Menjelaskan apa yang terjadi setelah meeting Zoom selesai |
| 8 | **Bab 5** Kode lama | 1 sampai 2 jam | Menyebut tiga router yang terpasang tapi tidak dipakai layar mana pun |

Waktunya perkiraan kasar, bukan hasil ukur. Tiap bab punya checklist dan lima pertanyaan di
akhir. Kalau satu pertanyaan tidak bisa dijawab tanpa membuka kode, baca ulang bagian itu.

## Cara memakai buku ini

1. Buka bab, baca "Untuk apa" dan lihat diagramnya dulu. Barulah buka kode.
2. Kerjakan checklist "Daftar yang harus dipelajari" dari atas ke bawah. Centang dengan mengubah `[ ]` jadi `[x]`.
3. Jawab lima pertanyaan di akhir bab dengan kata-katamu sendiri, tertulis, tanpa membuka kode.
4. Setiap bab ada bagian "Jebakan". Itu yang paling jujur soal kondisi sebenarnya.

Diagram ditulis dengan Mermaid. Di Obsidian dan GitHub langsung tampil. Di editor lain, salin
blok kodenya ke https://mermaid.live untuk melihat gambarnya.

## Bagian lain yang sudah ada

- [[architecture]], [[build-status]], [[fieldwork-qc]]: catatan ringkas yang lebih tua. Bab di sini lebih rinci.
- [[fde-learning]]: rencana belajar membuat sendiri (lab L0 sampai L9). Buku ini untuk **memahami**, rencana itu untuk **membangun**.
- [[glossary]]: istilah riset pasar Kadence.
