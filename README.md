# [A2] Dompet Digital & Split Bill (CLI + SQLite + Web UI)

Aplikasi **Python Object-Oriented Programming (OOP)** untuk mengelola transaksi dompet digital, manajemen tagihan kelompok (*split bill*), algoritma simplifikasi utang, laporan pengeluaran bulanan, serta antarmuka ganda (**CLI** & **Flask Web Dashboard**) dengan persistensi **SQLite3**.

---

## Informasi Akademik & Kelompok

- **Institusi:** Universitas Mikroskil — Fakultas Informatika, Program Studi Teknik Informatika
- **Mata Kuliah:** Perancangan dan Pemrograman Berorientasi Objek (`11.OODP.201`)
- **Semester:** Ganjil TA 2026/2027
- **Kelas / Kelompok:** IF-C Sore — Kelompok 2
- **Dosen Pengampu:** Kelvin, S.Kom., M.Kom.

### Daftar Anggota Kelompok

| No | Nama Lengkap | NIM | Username GitHub |
| :---: | :--- | :--- | :--- |
| 1 | Jonathan Jovin | 251110105 | `Ryu-zen` |
| 2 | Vincent Lim | 251110685 | `VionixLim` |
| 3 | Alfin Max Leandro | 251110249 | `alfin017a-create` |
| 4 | Jovin Evan Chumadin | 251111299 | `ApekLegend002` |
| 5 | Nealsen Anthony | 251110566 | `sennealsen7-ops` |

---

## Fitur Lengkap (Fitur 1–20 + Bonus DB & Web UI)

1. **Registrasi Pengguna & Wallet** — Buat akun `USER` / `ADMIN` dan inisialisasi `DigitalWallet` (limit harian & batas minimum alert).
2. **Top Up Saldo + Metode Pembayaran** — Isi saldo melalui `TRANSFER`, `VA`, atau `QRIS`.
3. **Transfer Antar-Pengguna & Cek Limit Harian** — Validasi akumulasi batas harian & transfer aman (`TRANSFER_IN` terpisah di penerima).
4. **Custom Exception Handling** — `TransferLimitException`, `InsufficientFundsException`, `AccountFrozenException`, `InvalidAmountException`.
5. **Bayar Tagihan Rutin** — Pembayaran tagihan `LISTRIK`, `AIR`, dan `INTERNET` lewat `BillPayment`.
6. **Pencatatan Riwayat Otomatis** — Semua aktivitas (`TOPUP`, `WITHDRAW`, `TRANSFER`, `TRANSFER_IN`, `REDEEM`) terekam ke objek `Transaction` dan SQLite.
7. **Kelola Grup Split Bill** — Buat grup beserta anggota & bobot/porsi masing-masing.
8. **Input Pengeluaran Bersama** — Mencatat `GroupExpense` sekaligus memotong saldo pembayar awal.
9. **Split Bill Rata (*FlatSplitStrategy*)** — Pembagian rata antar anggota grup.
10. **Tampilan Rincian Utang-Piutang** — Menampilkan tanggungan tagihan dan saldo bersih tiap anggota.
11. **Split Bill Proporsional (*ProportionalSplitStrategy*)** — Pembagian tagihan sesuai bobot/porsi tiap anggota (**Strategy Pattern**).
12. **Algoritma Simplifikasi Utang (*DebtSimplifier*)** — Algoritma greedy penentuan pasangan transfer minimal antar anggota (mendukung multi-pengeluaran).
13. **Tandai Utang Lunas** — Mencatat pelunasan antar-anggota (`via Wallet` atau `Tunai/Eksternal`) ke tabel `debt_settlements`.
14. **Iterator Riwayat Transaksi (*TransactionIterator*)** — Penelusuran log dengan filter kategori & bulan (**Iterator Pattern**).
15. **Akumulasi Reward Poin (*RewardSystem*)** — Pemberian poin otomatis dari transaksi dompet.
16. **Penukaran Poin Reward ke Saldo** — Menu & aksi penukaran poin (`1 poin = Rp100`) disertai log transaksi `REDEEM`.
17. **Laporan Pengeluaran Bulanan per Kategori** — Rekapitulasi persentase dan total pengeluaran per kategori (`MonthlyReportService`).
18. **Notifikasi Saldo Minimum (*LowBalanceNotifier*)** — Peringatan otomatis saat saldo menyentuh di bawah batas minimum (**Observer Pattern**).
19. **Manajemen Status Akun Admin (Freeze/Unfreeze)** — Panel Admin (`UC-01`) untuk membekukan/mengaktifkan akun serta inspeksi tabel database.
20. **Ekspor Riwayat ke CSV (*CSVExporter*)** — Penerapan **SOLID SRP** untuk ekspor ke file `.csv`.
- **Bonus Database SQLite3 (`database/repository.py`)** — Persistensi penuh ke `dompet_digital.db` (**Repository Pattern**).
- **Bonus Web UI (`web_app.py` + `templates/index.html`)** — Dashboard interaktif berbasis Flask.

---

## Struktur Folder Proyek

```text
dompet_digital/
├── main.py                      # Entry point antarmuka CLI (Menu 1–14, mencakup Fitur 1–20)
├── web_app.py                   # Server & routing Flask Web UI Dashboard
├── README.md                    # Dokumentasi proyek & panduan menjalankan program
├── requirements.txt             # Dependensi Flask (Web UI) & pytest (Unit Test)
├── .gitignore                   # Abaikan .venv, *.db, riwayat_*.csv, .pytest_cache
├── templates/
│   └── index.html               # Halaman Web UI interaktif (Dompet, Split Bill, DB Inspector)
├── database/
│   ├── __init__.py
│   └── repository.py            # DatabaseRepository (SQLite3 + Repository Pattern)
├── exceptions/
│   └── wallet.py                # TransferLimit, InsufficientFunds, AccountFrozen, InvalidAmount
├── models/
│   ├── bill.py                  # BillPayment (pembayaran tagihan rutin)
│   ├── expense.py               # GroupExpense (pengeluaran kelompok & bobot)
│   ├── group.py                 # Group (anggota, SplitStrategy, dan pelunasan utang)
│   ├── transaction.py           # Transaction (model log riwayat transaksi)
│   ├── user.py                  # User (entitas USER / ADMIN & pemilik DigitalWallet)
│   └── wallet.py                # WalletBase (ABC) & DigitalWallet (Observer Subject)
├── services/
│   ├── observer.py              # BalanceObserver (ABC) & LowBalanceNotifier (Observer Pattern)
│   ├── report.py                # MonthlyReportService (Laporan pengeluaran bulanan)
│   ├── reward.py                # RewardSystem (perhitungan & konversi poin reward)
│   ├── simplifier.py            # DebtSimplifier (greedy debt settlement algorithm)
│   └── split_strategy.py        # SplitStrategy (ABC), FlatSplitStrategy, ProportionalSplitStrategy
├── tests/
│   └── test_dompet_digital.py   # 22 unit test pytest (UTS, UAS, Patterns, SQLite, Web UI)
└── utils/
    ├── exporter.py              # CSVExporter (SOLID SRP ekspor transaksi ke CSV)
    └── iterator.py              # TransactionIterator (Iterator Pattern filter kategori & bulan)
```

---

## Cara Instalasi & Menjalankan Program

1. **Clone repository & masuk ke folder proyek:**
   ```bash
   git clone https://github.com/alfin017a-create/dompet-digital-split-bill.git
   cd dompet-digital-split-bill
   ```

2. **Buat virtual environment & install dependensi (`flask`, `pytest`) lewat CMD / Terminal VS Code:**
   ```text
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. **Menjalankan mode CLI (langsung siap tanpa server database eksternal):**
   ```text
   python main.py
   ```
   *(File database `dompet_digital.db` otomatis dibuat pada pemakaian pertama.)*

4. **Menjalankan mode Web UI Dashboard (Flask):**
   ```text
   .venv\Scripts\python.exe web_app.py
   ```
   Browser akan terbuka otomatis ke **`http://127.0.0.1:5000`**. Tersedia tombol **"Muat Data Demo"** di kanan atas untuk langsung mencoba data simulasi.

5. **Menjalankan Unit Test (`pytest`):**
   ```text
   .venv\Scripts\python.exe -m pytest -v
   ```
