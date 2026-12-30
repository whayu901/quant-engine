# Bab 6 · Frontend Next.js
> Bab ini membahas seluruh isi folder `frontend/`: aplikasi Next.js 13 (App Router) yang jadi wajah Quant Engine. Polanya "page tipis, view, logic hook", dan data server diambil lewat React Query, sedangkan Redux hanya dipakai untuk login. Kalau kamu paham bab ini, kamu bisa menelusuri satu layar dari klik tombol sampai angka muncul, dan tahu bagian mana yang sisa dari eksperimen lama.

## 1. Untuk apa

Frontend adalah satu-satunya antarmuka manusia untuk backend FastAPI (lihat bab backend yang terkait). Ia melakukan empat hal:

1. **Login dan menjaga sesi**: menyimpan token, menempelkannya ke setiap request, dan menolak halaman terproteksi bila belum login.
2. **Menampilkan layar kerja**: daftar project, transkrip wawancara, grid analisis, chat, concept test, klip dan reel, pengaturan integrasi, dan Fieldwork QC (layar pembeda produk, lihat [Bab 2](02-fieldwork-qc.md)).
3. **Memanggil API backend** lewat satu pintu (`frontend/lib/api-client.ts`).
4. **Landing page marketing** untuk pengunjung yang belum login (`/landing`).

Aturan arsitektur dari `CLAUDE.md`: frontend mengikuti pola `elangsung/web-ecommerce`, yaitu *page tipis → view → logic hook*. Pola ini sudah dipakai di semua layar baru (`views/*`). Layar lama (dashboard, analysis, admin, auth selain login) masih menulis semuanya di file `page.tsx`.

Stack (dari `frontend/package.json`): Next 13.5, React 18, MUI 5 (komponen UI), Redux Toolkit (state login), TanStack React Query 5 (data dari server), axios (HTTP), react-hook-form + zod (form), recharts (grafik), leaflet/react-leaflet (peta).

## 2. Peta file

Hanya file yang perlu kamu kenal. `node_modules`, `.next`, dan `dist` tidak dibaca isinya.

| file | tugasnya | prioritas | status |
|---|---|---|---|
| `frontend/app/layout.tsx` | Root layout; membungkus semua halaman dengan `Providers` | 1 | jalan |
| `frontend/app/providers.tsx` | Memasang Redux, React Query, tema MUI; memanggil `initializeAuth` saat mount | 1 | jalan |
| `frontend/middleware.ts` | Penjaga di sisi server: cek cookie `qe_token`, arahkan ke `/login` atau `/dashboard` | 1 | jalan |
| `frontend/lib/api-client.ts` | Satu instance axios: tempel `Authorization`, coba refresh saat 401, rapikan pesan error | 1 | jalan (refresh tidak berfungsi, lihat bab 8) |
| `frontend/lib/auth-cookie.ts` | Tulis/hapus cookie `qe_token` supaya middleware bisa melihat login | 1 | jalan |
| `frontend/lib/services/auth-service.ts` | Panggilan login/register/logout + simpan token ke localStorage | 1 | jalan sebagian |
| `frontend/store/slices/authSlice.ts` | State login di Redux (user, token, isAuthenticated) + thunk login/register/logout | 1 | jalan |
| `frontend/components/ProtectedRoute.tsx` | Penjaga di sisi klien: tampil spinner, lalu redirect ke `/login` bila belum login | 1 | jalan |
| `frontend/components/layouts/AppShell.tsx` | `ProtectedRoute` + `AppLayout` jadi satu; dipakai semua view; plus `PageLoader` | 1 | jalan |
| `frontend/components/AppLayout.tsx` | Sidebar, app bar, menu profil, tombol logout | 2 | jalan |
| `frontend/views/<domain>/*View.tsx` | Tampilan murni (JSX) satu layar | 1 | jalan |
| `frontend/views/<domain>/logic/use*.ts` | "Otak" layar: state lokal, handler, panggil hook query | 1 | jalan |
| `frontend/store/queries/*.ts` | Hook React Query (`useQuery`/`useMutation`) + daftar query key per domain | 1 | jalan |
| `frontend/store/requests/*.ts` | Fungsi HTTP polos per domain (tanpa cache) | 1 | jalan |
| `frontend/lib/query-client.ts` | Setelan default React Query (stale 1 menit, retry 1) | 2 | jalan |
| `frontend/store/index.ts`, `store/hooks.ts` | Konfigurasi store Redux dan hook bertipe `useAppSelector`/`useAppDispatch` | 2 | jalan |
| `frontend/store/slices/projectsSlice.ts` | Slice Redux untuk project (daftar, filter) | 3 | tidak dipakai (dugaan, lihat bagian 8) |
| `frontend/lib/validation/auth-schemas.ts` | Skema zod untuk form login/register/reset | 2 | jalan |
| `frontend/types/*.ts` | Tipe TypeScript yang mencerminkan respons backend (`fieldwork.ts`, `transcripts.ts`, dst.) | 2 | jalan |
| `frontend/helpers/**` | Fungsi kecil murni: teks flag, warna status QC, format waktu, `saveBlob` | 2 | jalan |
| `frontend/components/moleculs/**` | Komponen bersama per domain (ejaan folder memang `moleculs`) | 2 | jalan |
| `frontend/components/auth/*` | Layout dan potongan UI halaman auth | 3 | jalan |
| `frontend/components/landing/*` | Seksi landing page | 3 | jalan |
| `frontend/components/common/SmartImage.tsx`, `ImageShimmer.tsx` | Gambar dengan placeholder; hanya dipakai landing | 3 | jalan (hanya landing) |
| `frontend/styles/theme.ts` | Tema MUI | 3 | jalan |
| `frontend/next.config.js` | Konfigurasi Next (transpile leaflet, emotion, domain gambar) | 2 | jalan |
| `frontend/Dockerfile` | Image dev frontend | 3 | salah arah (dugaan sisa Vite, lihat bab 8) |
| `frontend/lib/hooks/useAuth.ts` | Hook `useAuth`/`useRequireAuth` | 3 | tidak dipakai (tidak ada pengimpor) |
| `frontend/lib/hooks/useWebSocket.ts` | Hook WebSocket generik | 3 | tidak dipakai |
| `frontend/lib/services/higgsfield.service.ts`, `lib/higgsfields.ts`, `lib/assets/assetManifest.ts`, `lib/utils/event-emitter.ts` | Sisa eksperimen generator aset gambar Higgsfield | 3 | tidak dipakai (dugaan sisa) |
| `frontend/src/components/landing/HiggsfieldAssets.tsx` | Satu file di `src/`, folder yang di-`.gitignore` | 3 | tidak dipakai (dugaan sisa) |
| `frontend/dist/` | Hasil build Vite (`index.html` + `assets/`), tercatat di git | 3 | tidak dipakai (dugaan sisa) |
| `frontend/fix-imports.cjs`, `frontend/scripts/*.js` | Skrip sekali pakai (ubah import, generate aset) | 3 | tidak dipakai |
| `frontend/.agents/`, `skills-lock.json` | Skill agent Higgsfield, bukan bagian aplikasi | 3 | tidak dipakai |

## 3. Cara kerjanya, langkah demi langkah

### 3.1 Pola "page tipis, view, logic hook"

Setiap layar baru dibagi tiga lapis, mirip MVVM di backend:

- **Page** (`app/.../page.tsx`): hanya 3 sampai 5 baris. Isinya `return <XView />`, kadang dibungkus `<Suspense>` karena view memakai `useSearchParams`. Contoh `frontend/app/fieldwork-qc/page.tsx` cuma me-render `BatchListView`.
- **View** (`views/<domain>/XView.tsx`): hanya JSX dan komponen MUI. Ia memanggil satu hook `const vm = useX()` lalu membaca `vm.batches`, `vm.openBatch(...)`. Tidak ada `fetch` di sini. Ia membungkus dirinya dengan `<AppShell>` (penjaga login + sidebar).
- **Logic hook** (`views/<domain>/logic/useX.ts`): memegang `useState` lokal, `useRouter`, dan memanggil hook di `store/queries`. Mengembalikan satu objek "view model" (`vm`).

Di bawahnya ada dua lapis data: `store/queries/<domain>.ts` (hook React Query + cache) dan `store/requests/<domain>.ts` (fungsi HTTP polos yang memanggil `apiClient`).

Layar lama (dashboard, analysis, admin, settings page, auth selain login) belum dimigrasi: `page.tsx` berisi JSX dan logika sekaligus, dan membungkus diri dengan `<ProtectedRoute><AppLayout>` sendiri.

### 3.2 Tabel semua rute

Pembungkus "AppShell" = `ProtectedRoute` + `AppLayout` (sidebar). Semua nama API adalah path di backend FastAPI.

| path | file page | view atau isi | API backend yang dipanggil |
|---|---|---|---|
| `/` | `app/page.tsx` | spinner lalu redirect: login ke `/dashboard`, belum ke `/landing` | tidak ada |
| `/landing` | `app/landing/page.tsx` | rakit seksi `components/landing/*` | tidak ada (statis) |
| `/login` | `app/login/page.tsx` | `views/auth/LoginView` + `useLogin` | `POST /auth/login` (form data) |
| `/register` | `app/register/page.tsx` | form di dalam page (belum dimigrasi) | `POST /auth/register` |
| `/forgot-password` | `app/forgot-password/page.tsx` | form di page | `POST /auth/forgot-password` (tidak ada di backend) |
| `/reset-password` | `app/reset-password/page.tsx` | form di page | `POST /auth/reset-password` (tidak ada di backend) |
| `/verify-email` | `app/verify-email/page.tsx` | proses token di page | `POST /auth/verify-email` (tidak ada di backend) |
| `/dashboard` | `app/dashboard/page.tsx` | kartu statistik; angkanya tampak hardcoded (contoh `value: 45`) | tidak ada |
| `/analysis` | `app/analysis/page.tsx` | halaman kosong "segera hadir" | tidak ada |
| `/admin` | `app/admin/page.tsx` | halaman kosong "segera hadir" | tidak ada |
| `/settings` | `app/settings/page.tsx` | `views/settings/SettingsView` + `useSettings` | `GET /integrations`, `GET /integrations/{provider}/connect`, `DELETE /integrations/{provider}` |
| `/projects` | `app/projects/page.tsx` | `ProjectListView` | `GET/POST /projects`, `DELETE /projects/{id}` |
| `/projects/[projectId]` | `.../[projectId]/page.tsx` | `ProjectDetailView` dengan 5 tab (Interviews, Analysis, Concepts, Clips, Chat) | `GET /projects/{id}`, `/projects/{id}/transcripts`, `/media`, `/transcripts/upload`, `/grids`, `/concept-tests`, `/clips`, `/reels` |
| `/projects/[projectId]/transcripts/[transcriptId]` | `.../transcripts/[transcriptId]/page.tsx` | `TranscriptView` | `GET /transcripts/{id}`, `/media`, `/masked`, `/translations`, `PATCH /speakers`, `POST /transcripts/{id}/clips`, impor meeting `POST /projects/{id}/imports` |
| `/projects/[projectId]/grids/[gridId]` | `.../grids/[gridId]/page.tsx` | `GridView` | `GET/PATCH/DELETE /grids/{id}`, `POST /grids/{id}/run`, `GET /grids/{id}/report` dan `.docx`, `.pptx` |
| `/projects/[projectId]/chat` | `.../chat/page.tsx` | `ChatView` | `/projects/{id}/chats`, `/chats/{id}`, `POST /chats/{id}/messages` |
| `/projects/[projectId]/concepts/[studyId]` | `.../concepts/[studyId]/page.tsx` | `ConceptResultsView` | `GET /concept-tests/{id}` dan `/results`, `POST /concept-tests/{id}/run` |
| `/projects/[projectId]/reels/[reelId]` | `.../reels/[reelId]/page.tsx` | `ReelView` | `GET/PATCH/DELETE /reels/{id}`, `POST /reels/{id}/render`, `GET /reels/{id}/download`, `/clips/{id}/media` |
| `/fieldwork-qc` | `app/fieldwork-qc/page.tsx` | `BatchListView` | `GET/POST /api/v1/fieldwork-qc/batches`, `POST .../import`, `POST .../run`, `GET .../import-profiles` |
| `/fieldwork-qc/[batchId]` | `.../[batchId]/page.tsx` | `BatchDashboardView` | `GET .../batches/{id}`, `/setup`, `/report`, `/interviewers`, `/interviews`, `/audit-report`, `/audit-events`, unduh `audit-report.docx` dan `.xlsx` |
| `/fieldwork-qc/[batchId]/interviews/[interviewId]` | `.../interviews/[interviewId]/page.tsx` | `InterviewDetailView` | `GET .../interviews/{id}`, `POST .../flags/{id}/resolve` |

Catatan: path chat, grid, dan lain-lain di atas tidak berawalan `/api/v1`, karena router backend-nya memang tanpa prefix (lihat `backend/app/modules/*/router.py`). Hanya Fieldwork QC yang berawalan `/api/v1/fieldwork-qc` (konstanta `BASE` di `frontend/store/requests/fieldwork.ts`). Sidebar (`AppLayout.tsx`) hanya menampilkan lima menu: Dashboard, Projects, Fieldwork QC, Analysis, Settings, plus Admin bila `user.role === 'admin'`.

### 3.3 Alur login sampai token dipakai

Satu kejadian nyata: Wahyu mengisi email dan password di `/login`, lalu menekan tombol.

1. `app/login/page.tsx` hanya merender `LoginView`. `LoginView` memanggil `useLogin()` (`views/auth/logic/useLogin.ts`).
2. `useLogin` memakai react-hook-form dengan resolver zod (`loginSchema` dari `lib/validation/auth-schemas.ts`). Saat submit, ia menjalankan `dispatch(loginUser(data))`.
3. `loginUser` adalah thunk di `store/slices/authSlice.ts`. Ia memanggil `authService.login(credentials)` (`lib/services/auth-service.ts`).
4. `authService.login` mengirim `POST /auth/login` dengan body `application/x-www-form-urlencoded` (`username` = email, `password`), karena backend memakai `OAuth2PasswordRequestForm` (`backend/app/modules/auth/router.py`).
5. Backend membalas `{access_token, refresh_token, token_type, user}`. Catatan: backend membuat `refresh_token` dengan fungsi yang sama dengan access token (komentar `TODO(auth)` di `backend/app/modules/auth/service.py`).
6. `authService` membangun objek user **sementara** (`id: 'temp-id'`, `role: 'researcher'`) dari email yang diketik, bukan dari respons backend, lalu `setAuthData` menyimpan tiga hal ke `localStorage`: `qe_token`, `qe_refresh_token`, `qe_user`.
7. Pada saat yang sama `setToken` memanggil `setAuthCookie` (`lib/auth-cookie.ts`) untuk menulis cookie `qe_token` (berlaku 7 hari, `SameSite=Lax`, tanpa `HttpOnly` karena ditulis dari JavaScript).
8. Reducer `loginUser.fulfilled` mengisi state Redux: `user`, `token`, `isAuthenticated = true`. `useLogin` lalu `router.push('/dashboard')`.
9. Di request berikutnya, interceptor request di `lib/api-client.ts` membaca `localStorage.getItem('qe_token')` dan menambahkan header `Authorization: Bearer <token>`. Jadi **axios memakai localStorage, middleware memakai cookie**. Dua tempat ini harus sama; itu sebabnya `auth-cookie.ts` ada.
10. Saat halaman dimuat ulang, `Providers` memanggil `initializeAuth` yang membaca `qe_token` dan `qe_user` dari localStorage dan mengisi Redux lagi.

Tiga lapis penjaga rute bekerja bersama:

- **`middleware.ts`** (server): bila tidak ada cookie `qe_token` dan rute bukan publik (`/`, `/login`, `/register`, `/forgot-password`, `/reset-password`, `/verify-email`, `/landing`), redirect ke `/login?from=<path>`. Bila ada cookie dan rute adalah `/login` atau sejenisnya, redirect ke `/dashboard`.
- **`ProtectedRoute`** (klien): menunggu `mounted` dan `isLoading` selesai (supaya tidak ada hydration mismatch), lalu `router.push('/login')` bila `isAuthenticated` false.
- **Interceptor 401** di `api-client.ts`: bila API membalas 401, ia mencoba `POST /auth/refresh`; bila gagal, hapus semua data auth dan `window.location.href = '/login'`.

### 3.4 Alur satu layar lengkap: Fieldwork QC, daftar batch

Contoh: pengguna membuka `/fieldwork-qc`, lalu menekan ikon upload di satu baris batch.

**A. Halaman terbuka dan data tampil**

1. Browser meminta `/fieldwork-qc`. `middleware.ts` lolos karena cookie ada. `app/fieldwork-qc/page.tsx` merender `BatchListView`.
2. `BatchListView` memanggil `useBatchList()` (`views/fieldwork-qc/logic/useBatchList.ts`). Hook ini memanggil `useBatches()` dan `useProjectOptions()` dari `store/queries`.
3. `useBatches` (`store/queries/fieldwork.ts`) adalah `useQuery` dengan key `['fieldwork','batches']`. `queryFn`-nya memanggil `fieldworkService.listBatches({limit:100})` di `store/requests/fieldwork.ts`.
4. Fungsi itu memanggil `apiClient.get('/api/v1/fieldwork-qc/batches')`. Interceptor menempel token. Backend menjawab daftar `{items: [...]}`.
5. React Query menyimpan hasilnya di cache. Hook mengembalikan `vm.batches = data.items`. View merender baris tabel; selama `vm.isLoading` ia menampilkan `PageLoader`, bila gagal tampil `Alert`.
6. Bonus: `useBatches` punya `refetchInterval` 2 detik **hanya selama** ada batch berstatus `running` atau `importing`. Jadi status berubah sendiri tanpa refresh.

**B. Klik ikon upload (wizard import CAPI)**

7. Tombol memanggil `vm.openImportWizard(b.id)`, yang meneruskan ke `importWizard.start(batchId)` dari `useImportWizard`. Komponen `ImportWizardDialog` (di `components/moleculs/fieldwork/`) menampilkan langkah pilih file, pemetaan kolom, pratinjau.
8. Pratinjau memanggil `usePreviewImport` lalu `POST /api/v1/fieldwork-qc/imports/preview` (multipart). Konfirmasi memanggil `useImportWithMapping` lalu `POST .../batches/{id}/import-with-mapping`.
9. Pada `onSuccess` mutation memanggil `queryClient.invalidateQueries` untuk key `batch`, `batches`, dan `import-profiles`. Invalidasi membuat `useBatches` mengambil ulang data otomatis, dan tabel menampilkan status terbaru.
10. Setelah impor, pengguna menekan ikon play: `vm.rerun(id)` memanggil `useRunBatch` lalu `POST .../batches/{id}/run`. Karena `onSuccess` meng-invalidasi **semua** key `['fieldwork']`, dashboard, laporan, dan skor interviewer ikut diambil ulang.

**C. Masuk dashboard batch**

11. Klik baris memanggil `router.push('/fieldwork-qc/<id>')`. `useBatchDashboard` memanggil delapan query sekaligus (batch, setup, report, interviewers, audit report, audit events, interviews). Grafik `recharts`, peta leaflet (`LazyInterviewMap`, dimuat malas), dan tabel interviewer dirakit dari data itu lewat `useMemo`. Detailnya ada di [Bab 2](02-fieldwork-qc.md).

## 4. Diagram

Diagram 1: lapisan frontend dari klik sampai API, dengan Redux dan React Query di jalurnya masing-masing.

```mermaid
flowchart TD
  Page["app page.tsx tipis"] --> View["views X View.tsx JSX saja"]
  View --> Hook["views logic useX.ts"]
  Hook --> Queries["store queries React Query"]
  Queries --> Requests["store requests fungsi HTTP"]
  Requests --> Api["lib api-client.ts axios"]
  Api --> Backend["Backend FastAPI"]
  Hook --> Redux["store slices Redux auth"]
  Redux --> Local["localStorage dan cookie qe_token"]
  Api -.->|"baca token"| Local
  View --> Shell["AppShell ProtectedRoute AppLayout"]
  Shell --> Redux
```

Diagram 2: urutan kejadian saat login, dari form sampai token tersimpan dan dipakai.

```mermaid
sequenceDiagram
  participant U as Pengguna
  participant H as useLogin
  participant S as authSlice
  participant A as authService
  participant B as Backend
  participant L as localStorage dan cookie
  U->>H: isi form lalu submit
  H->>S: dispatch loginUser
  S->>A: login email password
  A->>B: POST auth login form data
  B-->>A: access_token refresh_token
  A->>L: simpan qe_token qe_refresh_token qe_user
  A->>L: tulis cookie qe_token
  A-->>S: user sementara dan token
  S-->>H: isAuthenticated true
  H->>U: pindah ke dashboard
```

Diagram 3: perlindungan rute, siapa yang menolak di tahap mana.

```mermaid
flowchart TD
  Req["Browser minta halaman"] --> Mw{"middleware ada cookie"}
  Mw -->|"tidak dan rute privat"| ToLogin["redirect ke login"]
  Mw -->|"ya atau rute publik"| Render["Next render halaman"]
  Render --> PR{"ProtectedRoute isAuthenticated"}
  PR -->|"tidak"| ToLogin
  PR -->|"ya"| Screen["Layar tampil"]
  Screen --> Call["Panggil API dengan Bearer"]
  Call --> Ok{"Balasan 401"}
  Ok -->|"ya"| Refresh["coba POST auth refresh"]
  Refresh -->|"gagal"| ToLogin
  Ok -->|"tidak"| Data["Data tampil"]
```

Diagram 4: peta pembagian state, yang mana disimpan di mana.

```mermaid
flowchart LR
  subgraph Redux["Redux Toolkit"]
    Auth["auth user token isAuthenticated"]
    Proj["projects dugaan tidak dipakai"]
  end
  subgraph RQ["React Query"]
    Fw["fieldwork batches report interviews audit"]
    Pr["projects daftar dan detail"]
    Tr["transcripts varian terjemahan"]
    Others["analysis chat clips concepts integrations"]
  end
  subgraph Local["useState di logic hook"]
    Dlg["dialog terbuka nama input filter tab"]
  end
  Server["Data server"] --> RQ
  Session["Sesi login"] --> Redux
  Ui["Keadaan layar sementara"] --> Local
```

## 5. Istilah penting

| istilah | artinya di proyek ini |
|---|---|
| App Router | Cara Next.js 13 memetakan folder `app/` ke URL; satu folder dengan `page.tsx` = satu rute |
| Page tipis | `page.tsx` yang hanya me-render satu View; tidak ada logika |
| View | Komponen JSX murni untuk satu layar (`views/.../XView.tsx`), analog "View" di MVVM |
| Logic hook / vm | Hook `useX` yang mengembalikan objek "view model" berisi data dan handler untuk View |
| AppShell | `ProtectedRoute` + `AppLayout`; pembungkus layar yang butuh login dan sidebar |
| `store/requests` | Fungsi HTTP polos per domain; tidak tahu soal cache |
| `store/queries` | Hook React Query per domain; punya query key dan aturan invalidasi |
| Query key | Larik penanda cache, misalnya `['fieldwork','batch',id]`; invalidasi memakai awalan key |
| Invalidate | Menandai cache basi sehingga React Query mengambil ulang otomatis |
| `qe_token` | Nama kunci token akses, dipakai di localStorage dan di cookie |
| Middleware Next | `middleware.ts`; kode yang jalan di server sebelum halaman, hanya bisa membaca cookie |
| Hydration mismatch | Error React saat HTML server beda dengan render pertama klien; sebab `ProtectedRoute` menunggu `mounted` |
| moleculs | Ejaan folder komponen bersama (`components/moleculs`); sengaja atau salah ketik, tapi sudah dipakai di semua import |
| MUI | Pustaka komponen UI (Material UI) beserta `sx` untuk gaya |

## 6. Daftar yang harus dipelajari

- [ ] (±30 mnt) Baca `frontend/app/layout.tsx`, `app/providers.tsx`, `store/index.ts` sampai bisa menjawab: provider apa saja yang membungkus aplikasi, dan urutannya?
- [ ] (±30 mnt) Baca `frontend/lib/api-client.ts` dan `lib/auth-cookie.ts` sampai bisa menjawab: dari mana token dibaca, dan mengapa ada dua tempat penyimpanan (localStorage dan cookie)?
- [ ] (±30 mnt) Baca `frontend/middleware.ts` dan `components/ProtectedRoute.tsx` sampai bisa menjawab: apa beda penjaga server dan penjaga klien, dan kapan masing-masing menolak?
- [ ] (±45 mnt) Baca `store/slices/authSlice.ts`, `lib/services/auth-service.ts`, `views/auth/logic/useLogin.ts` sampai bisa menjawab: apa yang tersimpan setelah login, dan mengapa user-nya "sementara"?
- [ ] (±30 mnt) Baca `frontend/app/fieldwork-qc/page.tsx`, `views/fieldwork-qc/BatchListView.tsx`, dan `logic/useBatchList.ts` sampai bisa menjawab: apa tugas masing-masing dari ketiga lapis ini?
- [ ] (±45 mnt) Baca `store/queries/fieldwork.ts` dan `store/requests/fieldwork.ts` sampai bisa menjawab: query mana yang melakukan polling, dan mutation mana yang meng-invalidasi apa?
- [ ] (±30 mnt) Baca `views/fieldwork-qc/logic/useBatchDashboard.ts` sampai bisa menjawab: query apa saja yang dibutuhkan satu dashboard, dan bagian mana yang dihitung dengan `useMemo`?
- [ ] (±30 mnt) Baca `views/projects/ProjectDetailView.tsx` dan `logic/useProjectDetail.ts` sampai bisa menjawab: bagaimana lima tab berbagi satu halaman, dan tab mana memanggil hook query domain lain?
- [ ] (±30 mnt) Telusuri `components/moleculs/fieldwork/ImportWizardDialog.tsx` dan `logic/useImportWizard.ts` sampai bisa menjawab: apa langkah wizard dan request mana yang dikirim di tiap langkah?
- [ ] (±20 mnt) Buka `types/fieldwork.ts` dan `helpers/fieldwork/*` sampai bisa menjawab: dari mana teks flag dan warna status berasal, dan mengapa disimpan terpisah dari view?
- [ ] (±20 mnt) Telusuri daftar "tidak dipakai" di bagian 2 dengan mencari impornya (Grep) sampai bisa menjawab: file mana yang aman diabaikan saat belajar?

## 7. Cek pemahaman

1. Pengguna sudah login, lalu menghapus cookie `qe_token` secara manual tapi localStorage masih terisi. Apa yang terjadi saat ia membuka `/projects`, dan di lapis mana ia dihentikan?
2. Kamu ingin menambah layar "Daftar Interviewer" di Fieldwork QC. File apa saja yang harus dibuat atau diubah, dan di lapis mana kamu menaruh tiap potong logika?
3. Setelah `useRunBatch` sukses, mengapa dashboard batch yang sedang terbuka di tab lain ikut menampilkan angka baru, dan kunci cache mana yang dipakai agar itu terjadi?
4. Mengapa `ProtectedRoute` merender spinner dulu sebelum memeriksa `isAuthenticated`, padahal Redux sudah punya nilainya?
5. Bila backend membalas 401 pada request biasa, urutan apa yang dijalankan `api-client.ts`, dan mengapa pengguna tetap berakhir di `/login` pada kondisi proyek sekarang?

## 8. Jebakan dan hal yang belum beres

**Sisi login dan sesi**

- **Refresh token tidak berfungsi.** `api-client.ts` dan `auth-service.ts` memanggil `POST /auth/refresh`, `/auth/logout`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/verify-email`. Saya mencari semua file Python di `backend/app` dan **tidak ada** rute dengan nama itu; `backend/app/modules/auth/router.py` hanya punya `/register`, `/login`, `/login/json`, `/me`. Akibatnya halaman lupa password, reset password, dan verifikasi email tampil tapi gagal saat disubmit, dan saat token kedaluwarsa pengguna dilempar ke `/login`.
- **User setelah login itu palsu sementara.** `authService.login` mengisi `id: 'temp-id'`, `role: 'researcher'`. `getCurrentUser()` (yang memanggil `GET /auth/me`) tidak dipanggil di mana pun. Dampak: sidebar menu Admin (`user.role === 'admin'`) tidak muncul setelah login, dan nama di dashboard kosong ("User"). Setelah **register**, role diisi `admin`, jadi perilakunya beda antara dua jalur.
- **Parameter `?from=` diabaikan.** `middleware.ts` menambahkan `/login?from=<path>`, tetapi `useLogin` selalu `router.push('/dashboard')`.
- **Logout tidak lengkap.** Tombol logout di `AppLayout.tsx` hanya `clearUser`, hapus `qe_token`, `qe_user`, dan cookie; tidak memanggil backend dan tidak menghapus `qe_refresh_token`.
- **Token di localStorage dan cookie tanpa `HttpOnly`** berarti bisa dibaca skrip apa pun di halaman (risiko XSS). Ini pilihan desain yang perlu kamu sadari, bukan bug fungsional.
- **Login sosial (Google/Microsoft/GitHub)** hanya `console.log` (`TODO` di `useLogin.ts`). Tombolnya ada, fungsinya tidak.

**Status layar**

| layar | status |
|---|---|
| Login, projects, transcripts, grids, chat, concepts, reels, settings, Fieldwork QC | JALAN SUNGGUHAN di sisi frontend (kualitas data bergantung pada backend; sebagian backend-nya mock, lihat bab terkait) |
| Dashboard | JALAN TAPI HARDCODED: kartu statistik berisi angka tetap |
| Analysis, Admin | TERPASANG TAPI KOSONG: hanya teks placeholder |
| Landing | JALAN, hanya marketing; memuat gambar dari `public/assets/*` dan SmartImage |
| Forgot/reset/verify email, login sosial | TERPASANG TAPI BACKEND TIDAK ADA |
| `/admin` sebagai pembatas | Hanya menyembunyikan menu; halaman `/admin` sendiri tidak memeriksa role (dugaan dari `app/admin/page.tsx` yang cuma `ProtectedRoute`) |

**Sisa, duplikat, dan tidak jelas (semua "dugaan" kecuali disebutkan)**

- `frontend/dist/`: hasil build Vite (`index.html` dengan `<div id="root">`), padahal aplikasi ini Next. Folder ini **tercatat di git** (`git ls-files`). Kemungkinan sisa dari versi awal berbasis Vite. Tidak dipakai Next.
- `frontend/src/components/landing/HiggsfieldAssets.tsx`: `/src` ada di `frontend/.gitignore`, jadi file ini tidak ikut git. Tidak ada yang mengimpornya. Isinya URL CloudFront aset Higgsfield. Dugaan sisa eksperimen.
- `lib/higgsfields.ts`, `lib/services/higgsfield.service.ts` (memakai `child_process`, tidak mungkin jalan di browser), `lib/assets/assetManifest.ts`, `scripts/generate-assets.js`, `scripts/download-assets.js`, `.agents/skills/higgsfield-*`, `skills-lock.json`, `public/assets/higgsfield|generated|ai-generated`: satu rumpun eksperimen pembuatan gambar landing. Hanya `components/common/SmartImage.tsx` dan `ImageShimmer.tsx` yang dipakai (oleh landing).
- `fix-imports.cjs`: skrip sekali pakai yang mengubah import `@/` menjadi relatif; hard-code path laptop dan menargetkan folder `src`. Jangan dijalankan.
- `lib/hooks/useAuth.ts`, `lib/hooks/useWebSocket.ts`, `lib/utils/event-emitter.ts`: tidak ada pengimpor yang saya temukan (Grep). Backend punya `/ws`, tapi frontend belum memakainya; layar polling memakai `refetchInterval`.
- `store/slices/projectsSlice.ts`: terpasang di store, tetapi layar project memakai React Query (`store/queries/projects.ts`). Dugaan: sisa pola lama; saya tidak menelusuri semua pengimpor slice ini.
- `useBatchList.ts` masih memuat `pickFileFor` dan `<input type="file">` tersembunyi (jalur impor lama), sementara tombol memakai wizard. Jalur lama tampaknya mati.
- Sebuah komponen `StatCard` terdefinisi **dua kali**: lokal di `app/dashboard/page.tsx` dan bersama di `components/moleculs/StatCard.tsx`.

**Konfigurasi dan deploy**

- **Dockerfile dan compose salah arah.** `frontend/Dockerfile` mengekspos port 5173 dan menjalankan `npm run dev -- --host 0.0.0.0` (gaya Vite), dan `docker-compose.yml` memberi `VITE_API_URL`. Padahal Next membaca `NEXT_PUBLIC_API_URL` (lihat `lib/api-client.ts` dan `next.config.js`) dan default-nya port 3000. Menjalankan lewat Docker kemungkinan tidak sesuai harapan. Saya tidak menjalankannya; ini dugaan dari membaca file.
- `.env.example` di frontend berisi `VITE_API_URL` (nama variabel Vite), sedangkan kode memakai `NEXT_PUBLIC_API_URL`. `.env.local` ada dan di-`.gitignore`; isinya tidak saya baca.
- `next.config.js` memakai opsi `swcMinify` dan `images.domains` gaya Next 13; bila Next dinaikkan versi, kemungkinan perlu disesuaikan.
- Backend punya CORS dengan `allow_credentials=True` dan header terbatas (`Authorization`, `Content-Type`, `Accept`); permintaan dari frontend lain asal harus sesuai `settings.cors_origins` (`backend/app/main.py`).

**Pertentangan dokumen dan kode**

- `CLAUDE.md` menyebut frontend "MUI + React Query"; kode memang begitu, tetapi Redux masih ada untuk auth. Bukan pertentangan, hanya jangan kaget melihat dua pustaka state.
- Tidak ada pertentangan lain yang saya temukan antara kode dan `context/build-status.md` pada cakupan bab ini; saya tidak membaca ulang seluruh isi `build-status.md` baris demi baris.
