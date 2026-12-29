# Kontribusi modul UAS (Unit Testing Pytest — 22 Test Case) oleh Alfin Max Leandro (251110249)
import sys
from pathlib import Path
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database.repository import DatabaseRepository
from exceptions.wallet import (
    AccountFrozenException,
    InsufficientFundsException,
    InvalidAmountException,
    TransferLimitException,
)
from models.bill import BillPayment
from models.expense import GroupExpense
from models.group import Group
from models.transaction import Transaction
from models.user import User
from models.wallet import DigitalWallet
from services.observer import LowBalanceNotifier
from services.report import MonthlyReportService
from services.reward import RewardSystem
from services.simplifier import DebtSimplifier
from services.split_strategy import ProportionalSplitStrategy
from utils.exporter import CSVExporter
from utils.iterator import TransactionIterator
from web_app import create_app


def make_user(
    user_id: str,
    username: str,
    saldo_awal: float = 0.0,
    daily_limit: float = 2000000.0,
    min_balance: float = 50000.0,
    role: str = "USER",
) -> User:
    wallet = DigitalWallet(
        f"W_{user_id}",
        saldo_awal=saldo_awal,
        daily_limit=daily_limit,
        min_balance=min_balance,
        owner_name=username,
    )
    return User(user_id=user_id, username=username, email=f"{username}@mikroskil.ac.id", wallet=wallet, role=role)


def test_top_up_berhasil_menambah_saldo_dan_poin():
    wallet = DigitalWallet("W01")
    assert wallet.top_up(50000, method="VA") is True
    assert wallet.saldo == 50000.0
    assert wallet.reward_poin == 5
    details = wallet.history[0].get_details()
    assert details["category"] == "SALDO"
    assert "VA" in details["description"]


def test_top_up_nominal_tidak_valid_mengembalikan_false():
    wallet = DigitalWallet("W01")
    assert wallet.top_up(0) is False
    assert wallet.top_up(-10000) is False
    assert wallet.saldo == 0.0
    assert len(wallet.history) == 0


def test_withdraw_berhasil_dan_gagal_jika_saldo_kurang():
    wallet = DigitalWallet("W01", saldo_awal=100000.0)
    assert wallet.withdraw(40000, category="BELANJA") is True
    assert wallet.saldo == 60000.0
    with pytest.raises(InsufficientFundsException):
        wallet.withdraw(100000)


def test_transfer_sukses_catat_transfer_in_tanpa_poin_ganda():
    pengirim = make_user("U01", "jonathan", saldo_awal=500000.0)
    penerima = make_user("U02", "alfin", saldo_awal=0.0)

    assert pengirim.get_wallet().transfer(penerima, 150000.0) is True
    assert pengirim.get_wallet().saldo == 350000.0
    assert pengirim.get_wallet().reward_poin == 15
    assert penerima.get_wallet().saldo == 150000.0
    assert penerima.get_wallet().reward_poin == 0
    assert penerima.get_wallet().history[0].get_details()["type"] == "TRANSFER_IN"


def test_transfer_negatif_atau_ke_diri_sendiri_angkat_exception():
    pengirim = make_user("U01", "jonathan", saldo_awal=500000.0)
    penerima = make_user("U02", "alfin", saldo_awal=0.0)

    with pytest.raises(InvalidAmountException):
        pengirim.get_wallet().transfer(penerima, -50000.0)
    with pytest.raises(InvalidAmountException):
        pengirim.get_wallet().transfer(pengirim, 10000.0)
    assert pengirim.get_wallet().saldo == 500000.0


def test_transfer_melebihi_limit_harian_angkat_exception():
    pengirim = make_user("U01", "jonathan", saldo_awal=1000000.0, daily_limit=200000.0)
    penerima = make_user("U02", "alfin")
    with pytest.raises(TransferLimitException):
        pengirim.get_wallet().transfer(penerima, 250000.0)


def test_akun_dibekukan_angkat_account_frozen_exception():
    pengirim = make_user("U01", "jonathan", saldo_awal=200000.0)
    penerima = make_user("U02", "alfin")
    pengirim.get_wallet().set_frozen_status(True)

    with pytest.raises(AccountFrozenException):
        pengirim.get_wallet().top_up(50000.0)
    with pytest.raises(AccountFrozenException):
        pengirim.get_wallet().withdraw(10000.0)
    with pytest.raises(AccountFrozenException):
        pengirim.get_wallet().transfer(penerima, 10000.0)
    with pytest.raises(AccountFrozenException):
        pengirim.get_wallet().redeem_poin(1)


def test_redeem_poin_berhasil_catat_riwayat_dan_validasi_batas():
    wallet = DigitalWallet("W01")
    wallet.top_up(100000.0)  # 10 poin
    assert wallet.redeem_poin(5) is True
    assert wallet.reward_poin == 5
    assert wallet.saldo == 100500.0
    assert wallet.history[-1].get_details()["type"] == "REDEEM"
    assert wallet.redeem_poin(0) is False
    assert wallet.redeem_poin(99) is False


def test_bill_payment_mengurangi_saldo_dan_catat_kategori():
    wallet = DigitalWallet("W01", saldo_awal=300000.0)
    bill = BillPayment(bill_id="PLN-01", category="LISTRIK", amount=75000.0)

    assert bill.pay_bill(wallet) is True
    assert wallet.saldo == 225000.0
    assert wallet.history[-1].get_details()["category"] == "LISTRIK"


def test_group_flat_split_strategy():
    u1 = make_user("U01", "jonathan")
    u2 = make_user("U02", "alfin")
    group = Group("G01", "Liburan Bali")
    group.add_member(u1)
    group.add_member(u2)
    group.add_expense(GroupExpense("EXP_1", u1, 200000.0, "Makan Malam"))

    assert group.calculate_flat_split() == {"jonathan": 100000.0, "alfin": 100000.0}


def test_group_proportional_split_strategy_berbobot():
    u1 = make_user("U01", "jonathan")
    u2 = make_user("U02", "alfin")
    u3 = make_user("U03", "vincent")
    group = Group("G02", "Sewa Villa", split_strategy=ProportionalSplitStrategy())
    group.add_member(u1, weight=2.0)
    group.add_member(u2, weight=1.0)
    group.add_member(u3, weight=1.0)
    group.add_expense(GroupExpense("EXP_1", u1, 400000.0, "Villa"))

    split = group.calculate_split()
    assert split == {"jonathan": 200000.0, "alfin": 100000.0, "vincent": 100000.0}


def test_proportional_split_bobot_tidak_valid_angkat_error():
    u1 = make_user("U01", "jonathan")
    group = Group("G03", "Error Test")
    group.add_member(u1, weight=0.0)
    group.add_expense(GroupExpense("EXP_1", u1, 100000.0, "Test"))

    with pytest.raises(ValueError):
        group.calculate_proportional_split({"jonathan": 0.0})


def test_debt_simplifier_multi_expense_bebas_bug():
    u1 = make_user("U01", "jonathan")
    u2 = make_user("U02", "alfin")
    group = Group("G01", "Multi Expense")
    group.add_member(u1)
    group.add_member(u2)
    group.add_expense(GroupExpense("EXP_1", u1, 100000.0, "Parkir & Tol"))
    group.add_expense(GroupExpense("EXP_2", u1, 200000.0, "Makan Siang"))

    balances = DebtSimplifier(group).compute_net_balances()
    assert balances == {"jonathan": 150000.0, "alfin": -150000.0}
    assert round(sum(balances.values()), 2) == 0.0


def test_debt_simplifier_greedy_minimal_settlement_3_anggota():
    u1 = make_user("U01", "jonathan")
    u2 = make_user("U02", "alfin")
    u3 = make_user("U03", "vincent")
    group = Group("G04", "Trip")
    for u in (u1, u2, u3):
        group.add_member(u)
    group.add_expense(GroupExpense("EXP_1", u1, 240000.0, "Hotel"))
    group.add_expense(GroupExpense("EXP_2", u2, 60000.0, "Sarapan"))
    # Total 300k -> rata 100k/orang; net: jonathan=+140k, alfin=-40k, vincent=-100k
    settlements = DebtSimplifier(group).calculate_settlements()
    assert len(settlements) == 2
    assert {"from": "vincent", "to": "jonathan", "amount": 100000.0} in settlements
    assert {"from": "alfin", "to": "jonathan", "amount": 40000.0} in settlements


def test_group_mark_settled_mengurangi_sisa_utang():
    u1 = make_user("U01", "jonathan")
    u2 = make_user("U02", "alfin")
    group = Group("G01", "Liburan")
    group.add_member(u1)
    group.add_member(u2)
    group.add_expense(GroupExpense("EXP_1", u1, 200000.0, "Makan"))

    group.mark_settled("alfin", "jonathan", 100000.0)
    simplifier = DebtSimplifier(group)
    assert simplifier.compute_net_balances() == {"jonathan": 0.0, "alfin": 0.0}
    assert simplifier.calculate_settlements() == []


def test_observer_low_balance_notifier_memicu_peringatan():
    notifier = LowBalanceNotifier(emit_console=False)
    wallet = DigitalWallet("W01", saldo_awal=100000.0, min_balance=50000.0, owner_name="alfin")
    wallet.attach_observer(notifier)

    wallet.withdraw(60000.0, category="BELANJA")
    assert wallet.saldo == 40000.0
    assert len(notifier.alerts) == 1
    assert "PERINGATAN SALDO MINIMUM" in notifier.alerts[0]


def test_reward_system_kalkulasi_dan_konversi():
    reward = RewardSystem(poin_rate=0.001)
    assert reward.calculate_reward(150000.0) == 150
    assert reward.convert_poin_to_saldo(15) == 1500.0


def test_transaction_iterator_filter_kategori_dan_bulan():
    t1 = Transaction("T01", "WITHDRAW", 50000, "LISTRIK", timestamp="2026-11-10 10:00:00")
    t2 = Transaction("T02", "WITHDRAW", 75000, "LISTRIK", timestamp="2026-12-05 14:00:00")
    t3 = Transaction("T03", "WITHDRAW", 30000, "AIR", timestamp="2026-12-08 09:00:00")

    filtered = list(TransactionIterator([t1, t2, t3], category_filter="LISTRIK", month_filter="2026-12"))
    assert len(filtered) == 1
    assert filtered[0].get_details()["trx_id"] == "T02"


def test_monthly_report_service_rekap_kategori():
    txs = [
        Transaction("T01", "TOPUP", 500000, "SALDO", timestamp="2026-12-01 08:00:00"),
        Transaction("T02", "WITHDRAW", 100000, "LISTRIK", timestamp="2026-12-02 09:00:00"),
        Transaction("T03", "TRANSFER", 100000, "SESAMA", timestamp="2026-12-03 10:00:00"),
        Transaction("T04", "WITHDRAW", 50000, "AIR", timestamp="2026-11-28 10:00:00"),
    ]
    report = MonthlyReportService.generate_category_summary(txs, month_filter="2026-12")
    assert report["total_amount"] == 200000.0
    assert report["total_transactions"] == 2
    assert report["categories"]["LISTRIK"]["percentage"] == 50.0


def test_csv_exporter_ekspor_riwayat_valid(tmp_path):
    wallet = DigitalWallet("W01")
    wallet.top_up(250000.0)
    BillPayment("PLN-01", "LISTRIK", 50000.0).pay_bill(wallet)

    csv_file = tmp_path / "riwayat_uji.csv"
    assert CSVExporter.export_transactions(wallet.history, str(csv_file)) is True
    lines = csv_file.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "trx_id,type,amount,category,timestamp"
    assert len(lines) == 3


def test_sqlite_repository_save_load_dan_query(tmp_path):
    db_file = tmp_path / "uji_dompet.db"
    repo = DatabaseRepository(db_file)
    u1 = make_user("U01", "jonathan", role="ADMIN")
    u2 = make_user("U02", "alfin")
    u1.get_wallet().top_up(300000.0, method="QRIS")
    u1.get_wallet().transfer(u2, 50000.0)

    grp = Group("G01", "Kos", split_strategy=ProportionalSplitStrategy())
    grp.add_member(u1, weight=2.0)
    grp.add_member(u2, weight=1.0)
    exp = GroupExpense("EXP_1", u1, 150000.0, "Listrik Kos")
    grp.add_expense(exp)
    grp.mark_settled("alfin", "jonathan", 50000.0)

    repo.save_user(u1)
    repo.save_user(u2)
    repo.save_group(grp)
    repo.save_expense(grp.group_id, exp)
    repo.save_settlement(grp.group_id, grp.get_settlements()[0])

    users_loaded, groups_loaded = repo.load_all()
    assert users_loaded["jonathan"].is_admin() is True
    assert users_loaded["jonathan"].get_wallet().saldo == 250000.0
    assert users_loaded["alfin"].get_wallet().saldo == 50000.0
    assert DebtSimplifier(groups_loaded["Kos"]).calculate_settlements() == []
    assert repo.get_table_counts()["debt_settlements"] == 1


def test_flask_web_ui_seed_dan_halaman_dashboard(tmp_path):
    app = create_app(tmp_path / "web_test.db")
    app.config["TESTING"] = True
    client = app.test_client()

    res_empty = client.get("/")
    assert res_empty.status_code == 200
    assert b"Dompet Digital" in res_empty.data

    res_seed = client.post("/seed-demo", follow_redirects=True)
    assert res_seed.status_code == 200
    assert b"Liburan Bali" in res_seed.data

    res_split = client.post(
        "/groups/settle",
        data={
            "tab": "split",
            "group_name": "Liburan Bali",
            "payer": "alfin",
            "receiver": "jonathan",
            "amount": "100000",
            "pay_mode": "TUNAI",
        },
        follow_redirects=True,
    )
    assert res_split.status_code == 200
    assert b"TUNAI" in res_split.data

    res_csv = client.get("/export-csv/jonathan")
    assert res_csv.status_code == 200
    assert b"trx_id,type,amount,category,timestamp" in res_csv.data
