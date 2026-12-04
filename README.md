# SiRekap — Sistem Pengelolaan & Pemantauan Nilai Kuis Mahasiswa

Proyek Kelompok **OKTO_Kelompok5** — Kelas **DDP1 A** (Dasar-Dasar Pemrograman 1, Fakultas Ilmu Komputer Universitas Indonesia).

## Anggota Kelompok & Pembagian Tugas

| No | Nama | GitHub | NPM | Tanggung Jawab Modul |
|---:|------|--------|-----|----------------------|
| 1 | **Gama Lingga Mahardhika** | `@gamalinggaa` | `2606887784` | **Authentication & User Management** (`accounts`): Login (NPM/Username/Email), registrasi terverifikasi peran (Kode Kelas & Kode Undangan Asisten), manajemen pengguna & role (`mahasiswa` / `asisten_dosen` / `admin`), deteksi angkatan otomatis, hak akses (RBAC), profil & ubah kata sandi, serta pengujian autentikasi & keamanan. |
| 2 | **Rafi Kusuma Purwanto** | `@fikusuma` | `2606748843` | **Quiz & Grade Management** (`grades`): Desain database kelas, kuis, UTS/UAS & nilai, CRUD komponen penilaian, input/edit nilai massal & satuan, validasi ketat `0–100`, pencarian nilai mahasiswa, audit riwayat perubahan nilai, serta pengujian pengelolaan nilai. |
| 3 | **Rheisya Andhini Saswanto** | `@rheisyaand` | `2606806875` | **Dashboard & Data Management** (`dashboard`, `templates`, `static`): Dashboard mahasiswa & asisten dosen, statistik nilai & visualisasi **Chart.js**, **Perencanaan & Target Nilai**, impor & ekspor Excel menggunakan **openpyxl**, tampilan responsif **Bootstrap 5**, serta pengujian dashboard & pengolahan data. |

---

## Latar Belakang

Mahasiswa sering kali harus mengambil lembar kuis secara fisik di sekretariat hanya untuk mengetahui nilainya, yang rentan tercecer atau hilang. Bertanya langsung ke asisten dosen secara berulang juga kurang efisien dan membebani asisten dosen. **SiRekap** hadir sebagai platform web terpusat agar asisten dosen dapat memasukkan dan memperbarui nilai kuis/ujian dengan rapi, sementara mahasiswa dapat memantau perkembangan nilainya kapan saja.

---

## Fitur yang Diimplementasikan

### Fitur Utama
1. **Login (NPM / Username / Email), Lupa Kata Sandi, & Registrasi Terverifikasi Peran**
   - Login langsung menggunakan **NPM, Username, atau Email + Kata Sandi**, lengkap dengan alur **Lupa Kata Sandi** (*cryptographic reset token* dengan simulasi lokal di mode `DEBUG` maupun SMTP di production) serta fitur **Ubah Kata Sandi** di halaman Profil.
   - **Registrasi Mahasiswa** (`/accounts/register/`): Wajib mengisi NPM agar otomatis terdeteksi **Angkatan** (`26...` → `2026`, `24...` → `2024`, dst.) dan langsung dicocokkan dengan seluruh **Roster SATU UI / SLCM** di Fasilkom UI. Opsional memasukkan **Kode Kelas** (mis. `DDP1A-2026`) atau bergabung & keluar kelas (dengan modal konfirmasi aman) kapan saja lewat menu khusus **Gabung Kelas**.
   - **Registrasi Asisten Dosen**: Dilindungi dengan **Kode Verifikasi Asisten** unik per kelas (mis. `ASDOS-DDP1A-2026`) yang dikelola di Panel Admin — mencegah mahasiswa mendaftar sendiri sebagai asisten dosen tanpa izin.
2. **Auto-Catch Roster SATU UI / SLCM & Nilai Pra-Registrasi (Skala 1 Fasilkom + Kating)**
   - Admin atau Asisten Dosen cukup mengunggah daftar peserta kelas dari SATU UI / SLCM (`.xlsx` berisi `NPM` & `Nama`) atau menambah NPM satuan di halaman **Roster SATU UI / SLCM** per kelas.
   - Begitu mahasiswa baru maupun kakak tingkat (kating) mendaftar atau login dengan NPM tersebut, sistem **otomatis memasukkan mereka ke seluruh kelas yang cocok** sekaligus **mengklaim seluruh nilai pra-registrasi** (`PendingGrade`) yang sudah diinput asisten sebelumnya.
   - **Dual-Mode Kating (`Asisten` ↔ `Mahasiswa`)**: Kating yang mengampu mata kuliah (mis. Asdos `DDP1 A`) sekaligus mengambil mata kuliah tingkat lanjut (mis. Mahasiswa `Basdat A`) mendapat tombol ganti mode cepat di top navbar, disertai proteksi ketat **anti self-grading** (asisten tidak pernah bisa mendaftar/dinilai sebagai mahasiswa di kelas yang diampunya sendiri).
   - **Filter Semester Lintas Angkatan**: Dashboard dan rekap nilai otomatis menampilkan filter semester terbaru-ke-lama (`Gasal 2026/2027`, `Genap 2025/2026`, dst.) untuk mahasiswa/kating yang memiliki kelas di lebih dari satu semester.
3. **Dashboard Berbasis Peran & Panel Admin Terintegrasi**
   - Desain terang & lapang bergaya situs resmi **Fasilkom UI (`cs.ui.ac.id`)** dengan **Top Navigation Bar** putih, logo resmi Fasilkom UI, serta palet **Biru (`#163269`) & Merah (`#D61B23`)**.
   - **Dashboard Mahasiswa**: Cincin skor SVG, rata-rata kuis vs ujian, grafik tren terhadap rata-rata kelas, progres per kelas, filter semester & kelas, gabung kelas cepat, dan nilai terbaru.
   - **Dashboard Asisten Dosen**: Ringkasan rata-rata kelas, grafik per komponen & distribusi nilai, salin kode gabung mahasiswa 1 klik, serta pengelolaan Roster SATU UI / SLCM & kuis/UTS/UAS.
   - **Panel Admin Terintegrasi (`/panel-admin/`)**: Kelola pengguna, ubah peran, buat/edit kelas beserta kode gabung, kode undangan asisten, Roster SATU UI / SLCM, serta pantau nilai lintas kelas tanpa perlu membuka Django Admin.
4. **Pengelolaan & Input Nilai Kuis oleh Asisten Dosen**
   - Tambah, edit, dan hapus komponen penilaian per kelas.
   - Input nilai massal satu kuis untuk seluruh mahasiswa (termasuk peserta **Roster SATU UI / SLCM** yang belum registrasi!) maupun edit satuan, disertai pencatatan **Riwayat Perubahan Nilai** (*audit trail*).
   - Pencarian & filter nilai berdasarkan nama mahasiswa, NPM, kelas, dan jenis komponen.
5. **Pemantauan Nilai oleh Mahasiswa**
   - Halaman rekap nilai pribadi dengan filter semester/kelas/komponen, pencarian, konversi huruf mutu UI (`A` hingga `E`), catatan asisten, dan riwayat pembaruan nilai.

### Fitur Pengembangan Tambahan
- **Statistik Nilai Kuis (Chart.js)**: Rata-rata, median, nilai tertinggi, nilai terendah, grafik garis tren nilai vs rata-rata kelas, grafik batang per kelas/komponen, dan grafik donat distribusi nilai.
- **Perencanaan & Target Nilai**: Membantu mahasiswa mensimulasikan nilai minimal yang perlu dicapai pada kuis/komponen berikutnya (mode rata-rata maupun bobot nilai akhir `%`) lengkap dengan tabel acuan huruf mutu UI (`A`, `A-`, `B+`, `B`).
- **Pengelolaan Nilai Ujian (UTS, UAS, & Tugas)**: Cakupan komponen penilaian tidak terbatas pada Kuis, melainkan juga UTS, UAS, dan Tugas/Lab beserta bobot masing-masing.
- **Ekspor Nilai Pribadi ke Excel (`openpyxl`) & Cetak PDF**: Mahasiswa dapat mengunduh rekap nilai pribadi berformat `.xlsx` rapi (sinkron dengan filter **Semester** & **Kelas**, termasuk ringkasan per kelas & proteksi *Excel formula injection*) atau langsung klik **Cetak / PDF** dengan kop resmi Fasilkom UI (`@media print`). Asisten dosen juga dapat mengekspor matriks rekap satu kelas penuh.
- **Notifikasi Nilai Ringan**: Indikator lonceng di navbar yang memberi tahu mahasiswa setiap kali ada nilai baru dipublikasikan, nilai diperbarui, atau kelas/nilai pra-registrasi otomatis terhubung dari Roster SATU UI / SLCM.
- **Impor Nilai dari Excel (`openpyxl`)**: Asisten dosen dapat mengunduh template `.xlsx` yang sudah berisi daftar NPM mahasiswa di kelasnya, lalu mengunggah file nilai dengan validasi otomatis rentang `0–100`, cek keanggotaan kelas/roster, dan laporan detail baris berhasil/gagal.

### Batasan & Keamanan Sistem
- **Pembatasan Hak Akses (RBAC & Isolasi Kelas)**:
  - Mahasiswa hanya dapat melihat nilai miliknya sendiri yang telah dipublikasikan.
  - Asisten dosen hanya dapat melihat, menambah, mengubah, mengimpor, dan mengekspor nilai pada kelas yang menjadi tanggung jawabnya (akses lintas peran/kelas ditolak dengan `403 Forbidden`).
  - Formulir profil menerapkan *allowlist* ketat sehingga pengguna tidak dapat memanipulasi `role`, `npm`, atau status staff.
- **Validasi Input Nilai Ketat (`0–100`)**: Ditegakkan di lapisan database (`CheckConstraint`), model Django, form, input massal, dan impor Excel.
- **Hardening HTTP Headers**: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy` tanpa `unsafe-inline` pada `script-src`, serta `Cache-Control: no-store` untuk halaman terautentikasi.

---

## Tech Stack

- **Bahasa & Framework**: Python 3.11+, Django 5.2
- **Database**: SQLite (bawaan Django)
- **Frontend**: HTML5, CSS3, JavaScript, Django Templates, **Bootstrap 5**, **Bootstrap Icons**, **Chart.js 4**
- **Pengolahan Excel**: `openpyxl`
- **Deployment Ready**: `whitenoise`, `python-dotenv`, contoh konfigurasi WSGI untuk **PythonAnywhere**

---

## Cara Menjalankan di Lokal

```bash
# 1. Clone repositori
git clone <url-repositori>
cd SiRekap

# 2. Buat & aktifkan virtual environment
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

# 3. Instal dependensi
pip install -r requirements.txt

# 4. (Opsional) Salin konfigurasi environment
copy .env.example .env

# 5. Jalankan migrasi database & isi data demo
python manage.py makemigrations
python manage.py migrate
python manage.py seed_sirekap

# 6. Jalankan server pengembangan
python manage.py runserver
```

Buka browser dan kunjungi `http://127.0.0.1:8000/`.

### Akun Demo (Hasil `seed_sirekap`)

| Peran | Username | NPM | Password | Kelas & Skenario |
|---|---|---|---|---|
| **Mahasiswa (2026)** | `dimas.wicaksono` | `2606100001` | `sirekap123` | DDP1 A, PSD A |
| **Mahasiswa (2026)** | `sekar.ayu` | `2606100002` | `sirekap123` | DDP1 A, PSD A |
| **Mahasiswa (2026)** | `rizky.firmansyah` | `2606100003` | `sirekap123` | DDP1 A, PSD A |
| **Mahasiswa (2026)** | `budi.santoso` | `2606701122` | `sirekap123` | DDP1 A |
| **Mahasiswa (2026)** | `citra.dewi` | `2606703344` | `sirekap123` | DDP1 B |
| **Dual-Mode Kating (2023)** | `asdos_ddp1a` | `2306123456` | `sirekap123` | **Asisten** DDP1 A & PSD A **+** **Mahasiswa** Basdat A (`Gasal 2026/2027`) & Matdis1 A (`Genap 2025/2026`) |
| **Asisten Dosen (2023)** | `asdos_ddp1b` | `2306654321` | `sirekap123` | Mengampu DDP1 B |
| **Asisten Dosen (2022)** | `asdos_basdat` | `2206112233` | `sirekap123` | Mengampu Basdat A & Matdis1 A |
| **Admin (Panel Terintegrasi)** | `admin` | — | `admin123` | `/panel-admin/` (Kelola Pengguna, Peran, Kelas, Roster & Monitoring) |

> **Uji Coba Auto-Catch Roster SATU UI / SLCM:** Coba daftar akun Mahasiswa baru di `/accounts/register/` menggunakan NPM **`2406556677`** (kosongkan Kode Kelas). Akun baru tersebut akan langsung terdeteksi sebagai **Angkatan 2024**, otomatis masuk ke **Basdat A & DDP1 A**, dan langsung menerima **3 nilai pra-registrasi** yang sudah diinput asisten!

---

## Pengujian Otomatis

Jalankan seluruh unit & integration tests (autentikasi, RBAC, Roster SATU UI / SLCM auto-catch, dual-mode kating, validasi `0–100`, notifikasi, target planner, impor/ekspor Excel, dan security headers):

```bash
python manage.py test -v 2
```

---

## Deployment ke PythonAnywhere

1. Upload/clone proyek ke PythonAnywhere (`/home/<username>/SiRekap`) dan buat virtualenv Python 3.11+.
2. Instal dependensi: `pip install -r requirements.txt`.
3. Buat file `.env` dari `.env.example` dan atur:
   - `DJANGO_DEBUG=False`
   - `DJANGO_SECRET_KEY=<kunci-acak-kuat>`
   - `DJANGO_ALLOWED_HOSTS=<username>.pythonanywhere.com`
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://<username>.pythonanywhere.com`
4. Jalankan `python manage.py migrate`, `python manage.py seed_sirekap` (opsional), dan `python manage.py collectstatic --noinput`.
5. Gunakan [`pythonanywhere_wsgi.py.example`](pythonanywhere_wsgi.py.example) sebagai acuan file WSGI pada tab **Web** di PythonAnywhere dan arahkan static files `/static/` ke `/home/<username>/SiRekap/staticfiles/`.
