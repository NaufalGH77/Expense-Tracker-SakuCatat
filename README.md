# SakuCatat — Daily Expense Tracker (Django Full-Stack)

Aplikasi web **Pencatat Pengeluaran & Pemasukan Harian** berbasis **Django** dan **Tailwind CSS** yang dirancang sebagai proyek portofolio **Full-Stack Developer**. SakuCatat membantu pengguna mencatat arus kas harian dalam **IDR (`Rp`)**, memantau batas anggaran bulanan, menjadwalkan transaksi berulang otomatis, serta mengeksplorasi ringkasan keuangan melalui **dashboard interaktif**.

> **Live Demo:** *(Tambahkan link PythonAnywhere / Render Anda di sini)*  
> **Repository:** https://github.com/NaufalGH77/Expense-Tracker-SakuCatat

---

## Latar Belakang & Solusi

Banyak pencatat keuangan sederhana hanya berupa tabel CRUD dasar tanpa konteks anggaran atau visualisasi. **SakuCatat** menggabungkan pencatatan cepat (*quick-add* modal di desktop & mobile), pemisahan **Pemasukan vs Pengeluaran**, pengelompokan transaksi harian, grafik interaktif **Chart.js**, serta otomasi **transaksi berulang** dalam satu antarmuka yang bersih dan responsif.

---

## Fitur Utama

- **Autentikasi & Isolasi Data Multi-User**: Register, Login, Logout, proteksi seluruh endpoint dengan `@login_required`, serta isolasi data per akun pengguna.
- **Edit Profil & Foto Profil**: Ubah username, nama lengkap, email, unggah/hapus foto profil dengan pratinjau langsung, dan tombol Sign Out di halaman Pengaturan.
- **CRUD Transaksi via Pop-up Modal**: Tambah, ubah, dan hapus transaksi (*Pengeluaran* & *Pemasukan*) langsung melalui modal di desktop maupun mobile, lengkap dengan filter kategori dinamis dan validasi nominal IDR.
- **Live Search & Filter Pintar**: Pencarian transaksi otomatis (*debounce* 2 detik), filter tipe transaksi, filter kategori, dan navigasi antarbulan.
- **Dashboard Analitik (`/report/`)**: Grafik donat distribusi kategori, grafik batang tren harian (**Chart.js**), rincian persentase kategori, serta **Export CSV** (UTF-8 BOM siap buka di Excel).
- **Budgeting & Transaksi Berulang (`/plan/`)**: Atur batas anggaran bulanan keseluruhan maupun per kategori dengan *progress bar* status, serta jadwalkan tagihan/pemasukan rutin (mingguan/bulanan) yang tercatat otomatis saat jatuh tempo.
- **Dwibahasa (`ID` / `EN`) & Format IDR**: Pengaturan bahasa antarmuka Bahasa Indonesia dan English secara instan dengan pemformatan Rupiah (`Rp 125.000`).

---

## Tech Stack

- **Backend**: Python 3.13, Django 6.1.4, `python-dotenv`
- **Frontend**: Django Templates, Tailwind CSS, Vanilla JavaScript, Chart.js
- **Database**: SQLite (Development) / PostgreSQL-ready (Production)
- **Testing & Tooling**: Django `TestCase` (16 automated tests), Git

---

## Skema Database (Ringkas)

- **`User` & `UserProfile`**: Akun pengguna dan foto profil (`avatar`).
- **`Category`**: Kategori pengeluaran & pemasukan (`kind`: `expense` / `income`) dengan label dwibahasa (`name_id`, `name_en`), warna, dan ikon.
- **`Expense`**: Catatan transaksi harian (`transaction_type`, `title`, `amount`, `expense_date`, `payment_method`, `notes`) terikat ke `User` dan `Category`.
- **`Budget`**: Batas anggaran bulanan per pengguna (keseluruhan atau per kategori).
- **`RecurringTransaction`**: Jadwal transaksi otomatis mingguan/bulanan (`frequency`, `next_run_date`, `is_active`).

---

## Tampilan Aplikasi (Screenshots)

*(Taruh tangkapan layar Anda di folder `docs/screenshots/` lalu sesuaikan nama filenya di bawah ini)*

| Dashboard Desktop | Tampilan Mobile | Laporan Analitik |
|---|---|---|
| `docs/screenshots/dashboard-desktop.png` | `docs/screenshots/dashboard-mobile.png` | `docs/screenshots/report-chart.png` |

---

## Cara Menjalankan Proyek (Lokal)

```powershell
# 1. Masuk ke folder proyek
cd "D:\VS Code Project\Project Python\Expense Tracker"

# 2. Aktifkan virtual environment
.\venv\Scripts\activate

# 3. Install dependensi
pip install -r requirements.txt

# 4. Salin konfigurasi environment
copy .env.example .env

# 5. Jalankan migrasi & seed kategori default
python manage.py migrate
python manage.py seed_data

# (Opsional) Muat contoh transaksi IDR
python manage.py seed_data --with-sample

# 6. Jalankan server lokal
python manage.py runserver
```

Buka `http://127.0.0.1:8000/` di browser Anda.

### Menjalankan Automated Tests

```powershell
python manage.py test -v 2
```

---

## Checklist Deployment Produksi (PythonAnywhere / Render)

1. Set `DEBUG=False` pada file `.env` / environment variables platform.
2. Isi `SECRET_KEY` dengan string acak yang kuat.
3. Isi `ALLOWED_HOSTS` dan `CSRF_TRUSTED_ORIGINS` sesuai domain aplikasi Anda.
4. Jalankan `python manage.py collectstatic` dan `python manage.py migrate` di server produksi.

---

## Tahapan Pengembangan (Roadmap)

- [x] **Tahap 1 — Inisiasi & MVP Backend + UI Dasar**
- [x] **Tahap 2 — Autentikasi & Multi-User**
- [x] **Tahap 3 — Dashboard Interaktif, Budgeting & Export CSV**
- [x] **Tahap 4 — Transaksi Berulang Otomatis (*Recurring Transactions*)**
- [x] **Tahap 5 — Persiapan Produksi, Keamanan & Dokumentasi Portofolio**
