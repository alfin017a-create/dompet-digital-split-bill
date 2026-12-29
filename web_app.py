# Kontribusi modul UAS (Web UI Presentation Layer — Flask) oleh Kelompok 2
from pathlib import Path
from flask import Flask, Response, flash, redirect, render_template, request, url_for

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
from utils.iterator import TransactionIterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "dompet_digital.db"


def create_app(db_path: str | Path = DEFAULT_DB_PATH) -> Flask:
    app = Flask(__name__, template_folder=str(Path(__file__).resolve().parent / "templates"))
    app.secret_key = "dompet-digital-oop-uas-secret"
    app.config["DB_PATH"] = str(db_path)
    app.config["OBSERVER"] = LowBalanceNotifier(emit_console=False)

    def get_repo() -> DatabaseRepository:
        return DatabaseRepository(app.config["DB_PATH"])

    VALID_TABS = ("overview", "wallet", "split", "analytics", "database")

    def resolve_tab(raw_tab: str | None, fallback: str = "overview") -> str:
        t = (raw_tab or "").strip().lower()
        return t if t in VALID_TABS else fallback

    def redirect_index(default_tab: str = "overview", **params):
        tab = resolve_tab(request.values.get("tab"), fallback=default_tab)
        clean_params = {"tab": tab}
        for key in ("user", "group", "table", "strategy", "category", "month"):
            val = params.get(key) or request.values.get(key)
            if val:
                clean_params[key] = val
        return redirect(url_for("index", **clean_params))

    def flash_observer_alerts():
        notifier: LowBalanceNotifier = app.config["OBSERVER"]
        for msg in notifier.alerts:
            flash(msg, "warning")
        notifier.clear_alerts()

    @app.route("/")
    def index():
        repo = get_repo()
        notifier = app.config["OBSERVER"]
        users_db, groups_db = repo.load_all(observer=notifier)

        active_tab = resolve_tab(request.args.get("tab"), fallback="overview")
        selected_user = request.args.get("user", "")
        if selected_user not in users_db and users_db:
            selected_user = next(iter(users_db))

        selected_group = request.args.get("group", "")
        if selected_group not in groups_db and groups_db:
            selected_group = next(iter(groups_db))

        category_filter = request.args.get("category", "").strip().upper()
        month_filter = request.args.get("month", "").strip()
        split_override = request.args.get("strategy", "").strip().upper()
        selected_table = request.args.get("table", "transactions")
        if selected_table not in ALLOWED_TABLES:
            selected_table = "transactions"

        filtered_tx = []
        monthly_report = None
        if selected_user in users_db:
            w = users_db[selected_user].get_wallet()
            filtered_tx = [
                t.get_details()
                for t in TransactionIterator(
                    w.history,
                    category_filter=category_filter or None,
                    month_filter=month_filter or None,
                )
            ]
            monthly_report = MonthlyReportService.generate_category_summary(
                w.history, month_filter=month_filter or None
            )

        group_analysis = None
        if selected_group in groups_db:
            g = groups_db[selected_group]
            strat = None
            if split_override == "FLAT":
                strat = FlatSplitStrategy()
            elif split_override == "PROPORTIONAL":
                strat = ProportionalSplitStrategy(g.get_member_weights())
            mode_used = (
                "PROPORTIONAL"
                if isinstance(strat or g.split_strategy, ProportionalSplitStrategy)
                else "FLAT"
            )
            simplifier = DebtSimplifier(g)
            group_analysis = {
                "group": g,
                "mode": mode_used,
                "weights": g.get_member_weights(),
                "split": g.calculate_split(strategy=strat),
                "balances": simplifier.compute_net_balances(strategy=strat),
                "settlements": simplifier.calculate_settlements(strategy=strat),
                "history_settlements": g.get_settlements(),
                "expenses": g.get_expenses(),
            }

        db_counts = repo.get_table_counts()
        db_cols, db_rows = repo.fetch_table_rows(selected_table, limit=15)

        total_balance = sum(u.get_wallet().saldo for u in users_db.values())
        total_trx = sum(len(u.get_wallet().history) for u in users_db.values())
        available_categories = sorted(
            {"SALDO", "SESAMA", "LISTRIK", "AIR", "INTERNET", "SPLIT_BILL", "REWARD"}
            | {
                t.category
                for u in users_db.values()
                for t in u.get_wallet().history
                if getattr(t, "category", "")
            }
        )

        return render_template(
            "index.html",
            users=users_db,
            groups=groups_db,
            active_tab=active_tab,
            selected_user=selected_user,
            selected_group=selected_group,
            category_filter=category_filter,
            month_filter=month_filter,
            split_override=split_override,
            available_categories=available_categories,
            filtered_tx=filtered_tx,
            monthly_report=monthly_report,
            group_analysis=group_analysis,
            allowed_tables=ALLOWED_TABLES,
            selected_table=selected_table,
            db_counts=db_counts,
            db_cols=db_cols,
            db_rows=db_rows,
            total_balance=total_balance,
            total_trx=total_trx,
        )

    @app.route("/seed-demo", methods=["POST"])
    def seed_demo():
        repo = get_repo()
        notifier = app.config["OBSERVER"]
        notifier.clear_alerts()
        users_db, _ = repo.load_all(observer=notifier)
        if users_db:
            flash("Database sudah terisi data. Reset DB terlebih dahulu jika ingin memuat ulang demo.", "info")
            return redirect(url_for("index"))

        u1 = User("U01", "jonathan", "jonathan@mikroskil.ac.id", DigitalWallet("W_U01", 0.0, 2000000.0, 50000.0, owner_name="jonathan"), role="ADMIN")
        u2 = User("U02", "alfin", "alfin@mikroskil.ac.id", DigitalWallet("W_U02", 0.0, 2000000.0, 50000.0, owner_name="alfin"), role="USER")
        u3 = User("U03", "vincent", "vincent@mikroskil.ac.id", DigitalWallet("W_U03", 0.0, 2000000.0, 50000.0, owner_name="vincent"), role="USER")
        for u in (u1, u2, u3):
            u.get_wallet().attach_observer(notifier)

        u1.get_wallet().top_up(800000.0, method="VA")
        u2.get_wallet().top_up(300000.0, method="QRIS")
        u3.get_wallet().top_up(250000.0, method="TRANSFER")
        BillPayment("PLN-2511", "LISTRIK", 120000.0).pay_bill(u1.get_wallet())
        u2.get_wallet().transfer(u3, 50000.0)

        grp = Group("G01", "Liburan Bali", split_strategy=ProportionalSplitStrategy())
        grp.add_member(u1, weight=2.0)
        grp.add_member(u2, weight=1.0)
        grp.add_member(u3, weight=1.0)

        u1.get_wallet().withdraw(400000.0, category="SPLIT_BILL", description="Grup Liburan Bali: Villa & Makan")
        exp = GroupExpense("EXP_G01_1", u1, 400000.0, "Villa & Makan Malam")
        grp.add_expense(exp)

        for u in (u1, u2, u3):
            repo.save_user(u)
        repo.save_group(grp)
        repo.save_expense(grp.group_id, exp)
        flash_observer_alerts()
        flash("Data demo lengkap berhasil dimuat ke SQLite (3 user, transaksi, & grup Liburan Bali)!", "success")
        return redirect_index("overview")

    @app.route("/reset-db", methods=["POST"])
    def reset_db():
        get_repo().reset_all()
        flash("Seluruh tabel database SQLite berhasil dikosongkan.", "info")
        return redirect(url_for("index"))

    @app.route("/users", methods=["POST"])
    def register_user():
        repo = get_repo()
        notifier = app.config["OBSERVER"]
        users_db, _ = repo.load_all(observer=notifier)
        uid = request.form.get("user_id", "").strip()
        uname = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        role = request.form.get("role", "USER").strip().upper()
        try:
            limit = float(request.form.get("daily_limit", "2000000") or 2000000)
            min_bal = float(request.form.get("min_balance", "50000") or 50000)
        except ValueError:
            flash("Limit harian dan batas minimum harus berupa angka valid.", "danger")
            return redirect_index("overview")

        if not uid or not uname or not email:
            flash("ID User, Username, dan Email wajib diisi.", "danger")
            return redirect_index("overview")
        if uname in users_db or any(u.get_user_id() == uid for u in users_db.values()):
            flash("ID User atau Username sudah terdaftar!", "danger")
            return redirect_index("overview")
        if limit < 0 or min_bal < 0:
            flash("Limit harian dan batas saldo minimum tidak boleh negatif!", "danger")
            return redirect_index("overview")

        w = DigitalWallet(f"W_{uid}", 0.0, limit, min_bal, owner_name=uname)
        w.attach_observer(notifier)
        user = User(uid, uname, email, w, role="ADMIN" if role == "ADMIN" else "USER")
        repo.save_user(user)
        flash(f"Pengguna '{uname}' ({user.role}) berhasil didaftarkan.", "success")
        return redirect_index("overview", user=uname)

    @app.route("/topup", methods=["POST"])
    def topup():
        repo = get_repo()
        notifier = app.config["OBSERVER"]
        users_db, _ = repo.load_all(observer=notifier)
        uname = request.form.get("username", "").strip()
        method = request.form.get("method", "TRANSFER").strip()
        if uname not in users_db:
            flash("Pengguna tidak ditemukan.", "danger")
            return redirect_index("wallet")
        try:
            amt = float(request.form.get("amount", "0"))
            w = users_db[uname].get_wallet()
            if not w.top_up(amt, method=method):
                flash("Nominal top up harus lebih besar dari 0!", "danger")
                return redirect_index("wallet", user=uname)
            repo.sync_wallet(w)
            flash(f"Top up Rp{amt:,.2f} via {method} ke {uname} berhasil!", "success")
        except AccountFrozenException as e:
            flash(str(e), "danger")
        except ValueError:
            flash("Nominal harus berupa angka.", "danger")
        return redirect_index("wallet", user=uname)

    @app.route("/transfer", methods=["POST"])
    def transfer():
        repo = get_repo()
        notifier = app.config["OBSERVER"]
        notifier.clear_alerts()
        users_db, _ = repo.load_all(observer=notifier)
        sender = request.form.get("sender", "").strip()
        receiver = request.form.get("receiver", "").strip()
        if sender not in users_db or receiver not in users_db:
            flash("Pengirim atau penerima tidak ditemukan.", "danger")
            return redirect_index("wallet")
        try:
            amt = float(request.form.get("amount", "0"))
            w_s = users_db[sender].get_wallet()
            w_r = users_db[receiver].get_wallet()
            w_s.transfer(users_db[receiver], amt)
            repo.sync_wallet(w_s)
            repo.sync_wallet(w_r)
            flash_observer_alerts()
            flash(f"Transfer Rp{amt:,.2f} dari {sender} ke {receiver} berhasil!", "success")
        except (
            InsufficientFundsException,
            TransferLimitException,
            AccountFrozenException,
            InvalidAmountException,
            ValueError,
        ) as e:
            flash(str(e), "danger")
        return redirect_index("wallet", user=sender)

    @app.route("/bill", methods=["POST"])
    def pay_bill():
        repo = get_repo()
        notifier = app.config["OBSERVER"]
        notifier.clear_alerts()
        users_db, _ = repo.load_all(observer=notifier)
        uname = request.form.get("username", "").strip()
        category = request.form.get("category", "LISTRIK").strip().upper()
        bill_id = request.form.get("bill_id", "").strip() or "BILL-001"
        if uname not in users_db:
            flash("Pengguna tidak ditemukan.", "danger")
            return redirect_index("wallet")
        try:
            amt = float(request.form.get("amount", "0"))
            w = users_db[uname].get_wallet()
            BillPayment(bill_id, category, amt).pay_bill(w)
            repo.sync_wallet(w)
            flash_observer_alerts()
            flash(f"Tagihan {category} [{bill_id}] sebesar Rp{amt:,.2f} berhasil dibayar!", "success")
        except (InsufficientFundsException, AccountFrozenException, InvalidAmountException, ValueError) as e:
            flash(str(e), "danger")
        return redirect_index("wallet", user=uname)

    @app.route("/redeem", methods=["POST"])
    def redeem():
        repo = get_repo()
        users_db, _ = repo.load_all(observer=app.config["OBSERVER"])
        uname = request.form.get("username", "").strip()
        if uname not in users_db:
            flash("Pengguna tidak ditemukan.", "danger")
            return redirect_index("wallet")
        try:
            pts = int(request.form.get("poin", "0"))
            w = users_db[uname].get_wallet()
            if w.redeem_poin(pts):
                repo.sync_wallet(w)
                flash(f"Berhasil menukar {pts} poin reward menjadi saldo Rp{pts * 100:,.2f}!", "success")
            else:
                flash("Jumlah poin tidak valid atau tidak mencukupi.", "danger")
        except (AccountFrozenException, ValueError) as e:
            flash(str(e), "danger")
        return redirect_index("wallet", user=uname)

    @app.route("/freeze", methods=["POST"])
    def toggle_freeze():
        repo = get_repo()
        users_db, _ = repo.load_all(observer=app.config["OBSERVER"])
        uname = request.form.get("username", "").strip()
        if uname not in users_db:
            flash("Pengguna tidak ditemukan.", "danger")
            return redirect_index("overview")
        w = users_db[uname].get_wallet()
        new_status = not w.is_frozen
        w.set_frozen_status(new_status)
        repo.sync_wallet(w)
        flash(
            f"[Admin] Akun '{uname}' sekarang berstatus {'DIBEKUKAN' if new_status else 'AKTIF'}.",
            "info",
        )
        return redirect_index("overview", user=uname)

    @app.route("/groups", methods=["POST"])
    def create_group():
        repo = get_repo()
        users_db, groups_db = repo.load_all(observer=app.config["OBSERVER"])
        gid = request.form.get("group_id", "").strip()
        gname = request.form.get("group_name", "").strip()
        mode = request.form.get("split_mode", "FLAT").strip().upper()
        weights_raw = request.form.get("weights", "").strip()

        if not gid or not gname:
            flash("ID Grup dan Nama Grup wajib diisi.", "danger")
            return redirect_index("split")
        if gname in groups_db or any(g.group_id == gid for g in groups_db.values()):
            flash("ID atau Nama Grup sudah terdaftar.", "danger")
            return redirect_index("split")

        strat = ProportionalSplitStrategy() if mode == "PROPORTIONAL" else FlatSplitStrategy()
        group = Group(gid, gname, split_strategy=strat)

        # Parse format "jonathan:2, alfin:1" atau list "jonathan, alfin"
        items = [x.strip() for x in weights_raw.split(",") if x.strip()]
        for item in items:
            if ":" in item:
                uname_part, w_part = item.split(":", 1)
                uname_part = uname_part.strip()
                try:
                    weight = float(w_part.strip())
                except ValueError:
                    weight = 1.0
            else:
                uname_part = item
                weight = 1.0
            if uname_part in users_db:
                group.add_member(users_db[uname_part], weight=max(0.0, weight))

        if not group.get_members():
            flash("Minimal tambahkan 1 username anggota terdaftar (misal: jonathan:2, alfin:1).", "danger")
            return redirect_index("split")

        repo.save_group(group)
        flash(f"Grup '{gname}' ({mode}) berhasil dibuat!", "success")
        return redirect_index("split", group=gname)

    @app.route("/groups/expense", methods=["POST"])
    def add_group_expense():
        repo = get_repo()
        notifier = app.config["OBSERVER"]
        notifier.clear_alerts()
        users_db, groups_db = repo.load_all(observer=notifier)
        gname = request.form.get("group_name", "").strip()
        payer = request.form.get("payer", "").strip()
        desc = request.form.get("description", "").strip()
        if gname not in groups_db or payer not in users_db:
            flash("Grup atau pembayar tidak ditemukan.", "danger")
            return redirect_index("split")
        try:
            amt = float(request.form.get("amount", "0"))
            g = groups_db[gname]
            w = users_db[payer].get_wallet()
            w.withdraw(amt, category="SPLIT_BILL", description=f"Grup {gname}: {desc}")
            exp = GroupExpense(f"EXP_{g.group_id}_{len(g.get_expenses()) + 1}", users_db[payer], amt, desc)
            g.add_expense(exp)
            repo.sync_wallet(w)
            repo.save_expense(g.group_id, exp)
            flash_observer_alerts()
            flash(f"Pengeluaran '{desc}' Rp{amt:,.2f} ditambahkan ke grup '{gname}'!", "success")
        except (InsufficientFundsException, AccountFrozenException, InvalidAmountException, ValueError) as e:
            flash(str(e), "danger")
        return redirect_index("split", group=gname)

    @app.route("/groups/settle", methods=["POST"])
    def settle_group_debt():
        repo = get_repo()
        notifier = app.config["OBSERVER"]
        notifier.clear_alerts()
        users_db, groups_db = repo.load_all(observer=notifier)
        gname = request.form.get("group_name", "").strip()
        payer = request.form.get("payer", "").strip()
        receiver = request.form.get("receiver", "").strip()
        pay_mode = request.form.get("pay_mode", "WALLET").strip().upper()
        if gname not in groups_db:
            flash("Grup tidak ditemukan.", "danger")
            return redirect_index("split")
        try:
            amt = float(request.form.get("amount", "0"))
            g = groups_db[gname]
            if pay_mode == "WALLET":
                if payer not in users_db or receiver not in users_db:
                    flash("Akun pengirim/penerima tidak valid.", "danger")
                    return redirect_index("split", group=gname)
                users_db[payer].get_wallet().transfer(users_db[receiver], amt)
                repo.sync_wallet(users_db[payer].get_wallet())
                repo.sync_wallet(users_db[receiver].get_wallet())
                flash_observer_alerts()
            g.mark_settled(payer, receiver, amt)
            repo.save_settlement(g.group_id, g.get_settlements()[-1])
            flash(f"Utang {payer} ke {receiver} sebesar Rp{amt:,.2f} berhasil ditandai lunas ({pay_mode})!", "success")
        except (
            InsufficientFundsException,
            TransferLimitException,
            AccountFrozenException,
            InvalidAmountException,
            ValueError,
        ) as e:
            flash(str(e), "danger")
        return redirect_index("split", group=gname)

    @app.route("/export-csv/<username>")
    def export_csv(username: str):
        users_db, _ = get_repo().load_all(observer=app.config["OBSERVER"])
        if username not in users_db:
            return Response("User not found", status=404)
        lines = ["trx_id,type,amount,category,timestamp"]
        for trx in users_db[username].get_wallet().history:
            lines.append(trx.to_csv_row())
        csv_body = "\n".join(lines) + "\n"
        return Response(
            csv_body,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename=riwayat_{username}.csv"},
        )

    return app


app = create_app()


def open_browser_when_ready(host: str, port: int, url: str):
    """Membuka browser otomatis segera setelah server Flask siap menerima koneksi."""
    import socket
    import time
    import webbrowser

    for _ in range(50):
        try:
            with socket.create_connection((host, port), timeout=0.25):
                webbrowser.open_new_tab(url)
                return
        except OSError:
            time.sleep(0.1)


if __name__ == "__main__":
    import sys
    import threading

    host, port = "127.0.0.1", 5000
    url = f"http://{host}:{port}"
    print(f"Menjalankan Dompet Digital Web UI di {url} (Ctrl+C untuk berhenti)...")
    if "--no-browser" not in sys.argv:
        threading.Thread(target=open_browser_when_ready, args=(host, port, url), daemon=True).start()
    app.run(host=host, port=port, debug=False)
