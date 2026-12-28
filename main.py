#Kontribusi modul oleh Jovin Evan Chumadin (251111299)
from pathlib import Path

from database.repository import ALLOWED_TABLES, DatabaseRepository
from exceptions.wallet import (
    AccountFrozenException,
    InsufficientFundsException,
    InvalidAmountException,
    TransferLimitException,
)
from models.bill import BillPayment
from models.expense import GroupExpense
from models.group import Group
from models.user import User
from models.wallet import DigitalWallet
from services.observer import LowBalanceNotifier
from services.report import MonthlyReportService
from services.simplifier import DebtSimplifier
from services.split_strategy import FlatSplitStrategy, ProportionalSplitStrategy
from utils.exporter import CSVExporter
from utils.iterator import TransactionIterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "dompet_digital.db"


def input_float(prompt: str, default: float | None = None) -> float:
    raw = input(prompt).strip()
    if raw == "" and default is not None:
        return default
    return float(raw)


def main(db_path: str | Path = DEFAULT_DB_PATH):
    repo = DatabaseRepository(db_path)
    notifier = LowBalanceNotifier(emit_console=True)
    users_db, groups_db = repo.load_all(observer=notifier)

    print("==========================================================")
    print("   APLIKASI DOMPET DIGITAL & SPLIT BILL (CLI + SQLite)    ")
    print("==========================================================")
    print(f"Database aktif: {repo.db_path} ({len(users_db)} pengguna, {len(groups_db)} grup)")

    while True:
        print("\n--- MENU UTAMA ---")
        print("1.  Tambah Pengguna Baru (User / Admin & Wallet)")
        print("2.  Top Up Saldo Wallet (Pilih Metode Pembayaran)")
        print("3.  Transfer Saldo (Limit Harian, Reward & Observer)")
        print("4.  Bayar Tagihan (Listrik, Air, Internet)")
        print("5.  Buat Grup Split Bill & Atur Anggota/Bobot")
        print("6.  Tambah Pengeluaran Kelompok")
        print("7.  Hitung Split Bill (Rata/Proporsional) & Simplifikasi Utang")
        print("8.  Tandai Utang Lunas Antar-Anggota")
        print("9.  Lihat Saldo, Poin, Notifikasi & Riwayat (Iterator)")
        print("10. Tukar Poin Reward ke Saldo")
        print("11. Laporan Pengeluaran Bulanan per Kategori")
        print("12. Ekspor Riwayat Transaksi ke File CSV")
        print("13. [Admin] Freeze/Unfreeze Akun & Cek Tabel SQLite")
        print("14. Keluar")

        pilihan = input("Pilih menu (1-14): ").strip()

        if pilihan == "1":
            uid = input("Masukkan ID User (misal: U01): ").strip()
            uname = input("Masukkan Username: ").strip()
            email = input("Masukkan Email: ").strip()
            if not uid or not uname or not email:
                print("❌ ID User, Username, dan Email tidak boleh kosong!")
                continue
            if uname in users_db or any(u.get_user_id() == uid for u in users_db.values()):
                print("❌ ID User atau Username sudah terdaftar!")
                continue

            role_in = input("Peran akun (1=USER [default], 2=ADMIN): ").strip()
            role = "ADMIN" if role_in == "2" else "USER"
            try:
                limit = input_float("Masukkan Limit Transfer Harian (Enter=2000000): ", default=2000000.0)
                min_bal = input_float("Masukkan Batas Notifikasi Saldo Minimum (Enter=50000): ", default=50000.0)
                if limit < 0 or min_bal < 0:
                    print("❌ Limit dan batas saldo minimum tidak boleh negatif!")
                    continue
            except ValueError:
                print("❌ Limit dan batas saldo minimum harus berupa angka!")
                continue

            wallet = DigitalWallet(
                wallet_id=f"W_{uid}",
                saldo_awal=0.0,
                daily_limit=limit,
                min_balance=min_bal,
                owner_name=uname,
            )
            wallet.attach_observer(notifier)
            user = User(user_id=uid, username=uname, email=email, wallet=wallet, role=role)
            users_db[uname] = user
            repo.save_user(user)
            print(f"✅ Pengguna '{uname}' ({role}) berhasil didaftarkan & disimpan ke database!")

        elif pilihan == "2":
            uname = input("Masukkan Username: ").strip()
            if uname not in users_db:
                print("❌ Pengguna tidak ditemukan!")
                continue
            print("Metode Top Up: 1. TRANSFER BANK | 2. VIRTUAL ACCOUNT | 3. QRIS / E-WALLET")
            m_opsi = input("Pilih metode (1-3, Enter=1): ").strip()
            metode = {"1": "TRANSFER", "2": "VA", "3": "QRIS"}.get(m_opsi, "TRANSFER")
            try:
                nominal = input_float("Masukkan Nominal Top Up: ")
                wallet = users_db[uname].get_wallet()
                if not wallet.top_up(nominal, method=metode):
                    print("❌ Nominal top up harus lebih besar dari 0!")
                    continue
                repo.sync_wallet(wallet)
                print(
                    f"✅ Top Up via {metode} Berhasil! "
                    f"Saldo {uname}: Rp{wallet.saldo:,.2f} | Poin: {wallet.reward_poin}"
                )
            except AccountFrozenException as e:
                print(f"⚠️ {e}")
            except ValueError:
                print("❌ Nominal top up harus berupa angka yang valid!")

        elif pilihan == "3":
            pengirim = input("Masukkan Username Pengirim: ").strip()
            penerima = input("Masukkan Username Penerima: ").strip()
            if pengirim not in users_db or penerima not in users_db:
                print("❌ Pengirim atau Penerima tidak ditemukan!")
                continue
            try:
                nominal = input_float("Masukkan Nominal Transfer: ")
                w_pengirim = users_db[pengirim].get_wallet()
                w_penerima = users_db[penerima].get_wallet()
                w_pengirim.transfer(users_db[penerima], nominal)
                repo.sync_wallet(w_pengirim)
                repo.sync_wallet(w_penerima)
                print(
                    f"✅ Transfer Berhasil Rp{nominal:,.2f} dari {pengirim} ke {penerima}! "
                    f"(Poin {pengirim}: {w_pengirim.reward_poin})"
                )
            except (
                InsufficientFundsException,
                TransferLimitException,
                AccountFrozenException,
                InvalidAmountException,
            ) as e:
                print(f"⚠️ {e}")
            except ValueError:
                print("❌ Nominal transfer harus berupa angka yang valid!")

        elif pilihan == "4":
            uname = input("Masukkan Username: ").strip()
            if uname not in users_db:
                print("❌ Pengguna tidak ditemukan!")
                continue

            print("\nPilih Jenis Tagihan:")
            print("1. Listrik (PLN)")
            print("2. Air (PDAM)")
            print("3. Internet / Wi-Fi")
            opsi_tagihan = input("Pilih jenis tagihan (1-3): ").strip()
            kategori = {"1": "LISTRIK", "2": "AIR", "3": "INTERNET"}.get(opsi_tagihan)
            if not kategori:
                print("❌ Pilihan tagihan tidak valid!")
                continue

            bill_id = input(f"Masukkan ID/No. Pelanggan {kategori}: ").strip()
            try:
                nominal = input_float(f"Masukkan Nominal Tagihan {kategori}: ")
                bill = BillPayment(bill_id=bill_id, category=kategori, amount=nominal)
                wallet = users_db[uname].get_wallet()
                bill.pay_bill(wallet)
                repo.sync_wallet(wallet)
                print(f"✅ Tagihan {kategori} [{bill_id}] sebesar Rp{nominal:,.2f} berhasil dibayar!")
                print(f"   Sisa Saldo: Rp{wallet.saldo:,.2f} | Poin: {wallet.reward_poin}")
            except (InsufficientFundsException, AccountFrozenException, InvalidAmountException) as e:
                print(f"❌ Pembayaran Gagal: {e}")
            except ValueError:
                print("❌ Nominal harus berupa angka yang valid!")

        elif pilihan == "5":
            gid = input("Masukkan ID Grup (misal: G01): ").strip()
            gname = input("Masukkan Nama Grup (misal: Liburan Bali): ").strip()
            if not gid or not gname:
                print("❌ ID dan Nama Grup tidak boleh kosong!")
                continue
            if gname in groups_db or any(g.group_id == gid for g in groups_db.values()):
                print("❌ ID atau Nama Grup sudah terdaftar!")
                continue

            mode_in = input("Skema split default (1=Rata/Flat, 2=Proporsional Berbobot): ").strip()
            is_prop = mode_in == "2"
            strategy = ProportionalSplitStrategy() if is_prop else FlatSplitStrategy()
            group = Group(group_id=gid, group_name=gname, split_strategy=strategy)

            print("Masukkan anggota grup (ketik 'selesai' jika cukup):")
            while True:
                uname = input("Masukkan Username Anggota: ").strip()
                if uname.lower() == "selesai":
                    break
                if uname not in users_db:
                    print("  -> Username tidak terdaftar!")
                    continue
                bobot = 1.0
                if is_prop:
                    try:
                        bobot = input_float(f"  -> Bobot/porsi '{uname}' (Enter=1): ", default=1.0)
                    except ValueError:
                        print("  -> Bobot tidak valid, memakai default 1.0.")
                        bobot = 1.0
                group.add_member(users_db[uname], weight=bobot)
                print(f"  -> {uname} (bobot {bobot}) ditambahkan ke grup.")

            if not group.get_members():
                print("❌ Grup minimal harus memiliki 1 anggota!")
                continue

            groups_db[gname] = group
            repo.save_group(group)
            print(f"✅ Grup '{gname}' berhasil dibuat dengan mode {'Proporsional' if is_prop else 'Rata'}!")

        elif pilihan == "6":
            gname = input("Masukkan Nama Grup: ").strip()
            if gname not in groups_db:
                print("❌ Grup tidak ditemukan!")
                continue
            group = groups_db[gname]
            payer_name = input("Masukkan Username Pembayar Awal: ").strip()
            if payer_name not in users_db:
                print("❌ Pembayar tidak terdaftar!")
                continue
            desc = input("Deskripsi Pengeluaran (misal: Makan Malam): ").strip()
            try:
                nominal = input_float("Total Nominal Pengeluaran: ")
                payer_wallet = users_db[payer_name].get_wallet()
                payer_wallet.withdraw(nominal, category="SPLIT_BILL", description=f"Grup {gname}: {desc}")

                exp = GroupExpense(
                    f"EXP_{group.group_id}_{len(group.get_expenses()) + 1}",
                    users_db[payer_name],
                    nominal,
                    desc,
                )
                group.add_expense(exp)
                repo.sync_wallet(payer_wallet)
                repo.save_expense(group.group_id, exp)
                print(f"✅ Pengeluaran '{desc}' sebesar Rp{nominal:,.2f} dicatat & saldo {payer_name} terpotong!")
                print(f"   Sisa Saldo {payer_name}: Rp{payer_wallet.saldo:,.2f}")
            except (InsufficientFundsException, AccountFrozenException, InvalidAmountException) as e:
                print(f"❌ Gagal: {e}")
            except ValueError:
                print("❌ Nominal harus berupa angka yang valid!")

        elif pilihan == "7":
            gname = input("Masukkan Nama Grup: ").strip()
            if gname not in groups_db:
                print("❌ Grup tidak ditemukan!")
                continue

            group = groups_db[gname]
            print("Pilih strategi hitung: 1=Default Grup | 2=Split Rata (Flat) | 3=Split Proporsional")
            st_in = input("Pilihan (Enter=1): ").strip()
            strat = None
            if st_in == "2":
                strat = FlatSplitStrategy()
            elif st_in == "3":
                strat = ProportionalSplitStrategy(group.get_member_weights())

            split = group.calculate_split(strategy=strat)
            label_mode = "PROPORSIONAL" if isinstance(strat or group.split_strategy, ProportionalSplitStrategy) else "RATA"
            print(f"\n--- HASIL KALKULASI SPLIT BILL {label_mode} ({group.get_group_name()}) ---")
            for u, amt in split.items():
                w_info = f" (bobot {group.get_member_weights().get(u, 1.0)})" if label_mode == "PROPORSIONAL" else ""
                print(f"• Tanggung Jawab Tagihan {u}{w_info}: Rp{amt:,.2f}")

            print("\n--- SIMPLIFIKASI UTANG ---")
            simplifier = DebtSimplifier(group)
            for line in simplifier.simplify_debts(strategy=strat):
                print(line)

        elif pilihan == "8":
            gname = input("Masukkan Nama Grup: ").strip()
            if gname not in groups_db:
                print("❌ Grup tidak ditemukan!")
                continue
            group = groups_db[gname]
            simplifier = DebtSimplifier(group)
            recs = simplifier.calculate_settlements()
            if not recs:
                print("✓ Tidak ada utang aktif yang perlu dilunasi di grup ini.")
                continue

            print("\nDaftar utang aktif:")
            for idx, r in enumerate(recs, 1):
                print(f"{idx}. {r['from']} -> {r['to']}: Rp{r['amount']:,.2f}")

            payer = input("Username yang Melunasi Utang: ").strip()
            receiver = input("Username Penerima Pelunasan: ").strip()
            try:
                nominal = input_float("Nominal Pelunasan: ")
                metode_lunas = input("Metode (1=Potong Saldo Wallet, 2=Konfirmasi Tunai/Eksternal): ").strip()
                if metode_lunas == "1":
                    if payer not in users_db or receiver not in users_db:
                        print("❌ Pengguna tidak ditemukan!")
                        continue
                    users_db[payer].get_wallet().transfer(users_db[receiver], nominal)
                    repo.sync_wallet(users_db[payer].get_wallet())
                    repo.sync_wallet(users_db[receiver].get_wallet())

                group.mark_settled(payer, receiver, nominal)
                repo.save_settlement(group.group_id, group.get_settlements()[-1])
                print(f"✅ Pelunasan utang {payer} -> {receiver} sebesar Rp{nominal:,.2f} berhasil dicatat!")
            except (
                InsufficientFundsException,
                TransferLimitException,
                AccountFrozenException,
                InvalidAmountException,
                ValueError,
            ) as e:
                print(f"❌ Pelunasan Gagal: {e}")

        elif pilihan == "9":
            uname = input("Masukkan Username: ").strip()
            if uname not in users_db:
                print("❌ Pengguna tidak ditemukan!")
                continue

            u = users_db[uname]
            w = u.get_wallet()
            print(f"\n--- INFORMASI AKUN {uname.upper()} ({u.role}) ---")
            print(f"Saldo Saat Ini : Rp{w.saldo:,.2f} (Batas minimum alert: Rp{w.min_balance:,.2f})")
            print(f"Poin Reward    : {w.reward_poin} Poin (Senilai Rp{w.reward_poin * 100:,.2f})")
            print(f"Status Akun    : {'Dibekukan' if w.is_frozen else 'Aktif'}")
            if w.min_balance > 0 and w.saldo < w.min_balance:
                print(f"⚠️  PERINGATAN: Saldo saat ini di bawah batas minimum Rp{w.min_balance:,.2f}!")

            filter_kat = input("Filter kategori (Enter untuk semua): ").strip().upper()
            filter_bln = input("Filter bulan YYYY-MM (Enter untuk semua): ").strip()

            print("\n--- RIWAYAT TRANSAKSI (ITERATOR) ---")
            trx_iterator = TransactionIterator(
                w.history,
                category_filter=filter_kat or None,
                month_filter=filter_bln or None,
            )
            count = 0
            for trx in trx_iterator:
                d = trx.get_details()
                ket = f" | {d['description']}" if d.get("description") else ""
                print(f"[{d['timestamp']}] {d['type']:<11} - Rp{d['amount']:,.2f} ({d['category']}){ket}")
                count += 1
            if count == 0:
                print("(Tidak ada riwayat transaksi ditemukan)")

        elif pilihan == "10":
            uname = input("Masukkan Username: ").strip()
            if uname not in users_db:
                print("❌ Pengguna tidak ditemukan!")
                continue
            w = users_db[uname].get_wallet()
            print(f"Poin tersedia untuk {uname}: {w.reward_poin} poin (1 poin = Rp100,00)")
            try:
                poin = int(input("Jumlah poin yang ingin ditukar: ").strip())
                if w.redeem_poin(poin):
                    repo.sync_wallet(w)
                    print(f"✅ Penukaran {poin} poin berhasil! Saldo {uname} sekarang: Rp{w.saldo:,.2f}")
                else:
                    print("❌ Poin tidak valid atau melebihi poin yang dimiliki!")
            except AccountFrozenException as e:
                print(f"⚠️ {e}")
            except ValueError:
                print("❌ Jumlah poin harus berupa bilangan bulat!")

        elif pilihan == "11":
            uname = input("Masukkan Username: ").strip()
            if uname not in users_db:
                print("❌ Pengguna tidak ditemukan!")
                continue
            bulan = input("Filter bulan YYYY-MM (Enter untuk semua bulan): ").strip() or None
            summary = MonthlyReportService.generate_category_summary(
                users_db[uname].get_wallet().history, month_filter=bulan
            )
            print()
            for line in MonthlyReportService.format_cli_report(summary, uname):
                print(line)

        elif pilihan == "12":
            uname = input("Masukkan Username: ").strip()
            if uname not in users_db:
                print("❌ Pengguna tidak ditemukan!")
                continue
            path = f"riwayat_{uname}.csv"
            if CSVExporter.export_transactions(users_db[uname].get_wallet().history, path):
                print(f"✅ Riwayat berhasil diekspor ke file '{path}'!")
            else:
                print(f"❌ Gagal mengekspor riwayat ke file '{path}'.")

        elif pilihan == "13":
            print("\n--- PANEL ADMIN (UC-01 & DATABASE SQLITE) ---")
            admin_user = input("Masukkan Username Admin (atau Enter untuk pakai PIN admin123): ").strip()
            is_authorized = False
            if admin_user:
                if admin_user in users_db and users_db[admin_user].is_admin():
                    is_authorized = True
                else:
                    print("❌ Akun tersebut bukan Admin!")
            else:
                pin = input("Masukkan PIN Admin (demo: admin123): ").strip()
                if pin == "admin123":
                    is_authorized = True
                else:
                    print("❌ PIN Admin salah!")

            if not is_authorized:
                continue

            print("1. Freeze Akun Pengguna | 2. Unfreeze Akun Pengguna | 3. Inspeksi Tabel SQLite")
            adm_act = input("Pilih aksi Admin (1-3): ").strip()
            if adm_act in ("1", "2"):
                target = input("Masukkan Username Target: ").strip()
                if target not in users_db:
                    print("❌ Pengguna tidak ditemukan!")
                    continue
                freeze = adm_act == "1"
                w = users_db[target].get_wallet()
                w.set_frozen_status(freeze)
                repo.sync_wallet(w)
                print(f"✅ Status akun '{target}' berhasil diubah menjadi: {'DIBEKUKAN' if freeze else 'AKTIF'}!")
            elif adm_act == "3":
                counts = repo.get_table_counts()
                print("\n--- RINGKASAN TABEL SQLITE ---")
                for tbl, cnt in counts.items():
                    print(f"• {tbl:<18}: {cnt} baris")
                tbl_pick = input(f"Lihat isi tabel ({'/'.join(ALLOWED_TABLES)}): ").strip()
                if tbl_pick in ALLOWED_TABLES:
                    cols, rows = repo.fetch_table_rows(tbl_pick, limit=15)
                    print(" | ".join(cols))
                    for row in rows:
                        print(" | ".join(str(x) for x in row))

        elif pilihan == "14":
            print("\nTerima kasih telah menggunakan aplikasi Dompet Digital & Split Bill!")
            break
        else:
            print("❌ Pilihan tidak valid. Silakan pilih angka 1–14.")


if __name__ == "__main__":
    main()
