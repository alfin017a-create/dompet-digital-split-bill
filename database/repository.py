# Kontribusi modul UAS (Repository Pattern & SQLite Persistence) oleh Kelompok 2
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from models.expense import GroupExpense
from models.group import Group
from models.transaction import Transaction
from models.user import User
from models.wallet import DigitalWallet
from services.observer import BalanceObserver
from services.split_strategy import FlatSplitStrategy, ProportionalSplitStrategy

ALLOWED_TABLES = (
    "users",
    "wallets",
    "transactions",
    "groups",
    "group_members",
    "group_expenses",
    "debt_settlements",
)


class DatabaseRepository:
    """Repository SQLite3 untuk persistensi data Dompet Digital & Split Bill."""

    def __init__(self, db_path: str | Path = "dompet_digital.db"):
        self._db_path = str(db_path)
        self._init_schema()

    @property
    def db_path(self) -> str:
        return self._db_path

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_schema(self):
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    role TEXT NOT NULL DEFAULT 'USER',
                    min_balance REAL NOT NULL DEFAULT 50000.0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS wallets (
                    wallet_id TEXT PRIMARY KEY,
                    user_id TEXT UNIQUE NOT NULL,
                    balance REAL NOT NULL DEFAULT 0.0,
                    daily_limit REAL NOT NULL DEFAULT 2000000.0,
                    daily_transacted REAL NOT NULL DEFAULT 0.0,
                    reward_points INTEGER NOT NULL DEFAULT 0,
                    is_frozen INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trx_id TEXT NOT NULL,
                    wallet_id TEXT NOT NULL,
                    trx_type TEXT NOT NULL,
                    amount REAL NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    timestamp TEXT NOT NULL,
                    UNIQUE (wallet_id, trx_id),
                    FOREIGN KEY (wallet_id) REFERENCES wallets(wallet_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS groups (
                    group_id TEXT PRIMARY KEY,
                    group_name TEXT UNIQUE NOT NULL,
                    split_mode TEXT NOT NULL DEFAULT 'FLAT'
                );

                CREATE TABLE IF NOT EXISTS group_members (
                    group_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    weight REAL NOT NULL DEFAULT 1.0,
                    PRIMARY KEY (group_id, user_id),
                    FOREIGN KEY (group_id) REFERENCES groups(group_id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS group_expenses (
                    expense_id TEXT PRIMARY KEY,
                    group_id TEXT NOT NULL,
                    payer_user_id TEXT NOT NULL,
                    description TEXT NOT NULL,
                    total_amount REAL NOT NULL,
                    weights_json TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (group_id) REFERENCES groups(group_id) ON DELETE CASCADE,
                    FOREIGN KEY (payer_user_id) REFERENCES users(user_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS debt_settlements (
                    settlement_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    group_id TEXT NOT NULL,
                    payer_username TEXT NOT NULL,
                    receiver_username TEXT NOT NULL,
                    amount REAL NOT NULL,
                    settled_at TEXT NOT NULL,
                    FOREIGN KEY (group_id) REFERENCES groups(group_id) ON DELETE CASCADE
                );
                """
            )

    def save_user(self, user: User):
        wallet = user.get_wallet()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, username, email, role, min_balance, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    email = excluded.email,
                    role = excluded.role,
                    min_balance = excluded.min_balance
                """,
                (user.get_user_id(), user.get_username(), user.email, user.role, wallet.min_balance, now),
            )
            conn.execute(
                """
                INSERT INTO wallets (wallet_id, user_id, balance, daily_limit, daily_transacted, reward_points, is_frozen)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(wallet_id) DO UPDATE SET
                    balance = excluded.balance,
                    daily_limit = excluded.daily_limit,
                    daily_transacted = excluded.daily_transacted,
                    reward_points = excluded.reward_points,
                    is_frozen = excluded.is_frozen
                """,
                (
                    wallet.wallet_id,
                    user.get_user_id(),
                    wallet.saldo,
                    wallet.daily_limit,
                    wallet.daily_transacted,
                    wallet.reward_poin,
                    1 if wallet.is_frozen else 0,
                ),
            )
            self._sync_transactions_conn(conn, wallet)

    def sync_wallet(self, wallet: DigitalWallet):
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE wallets
                SET balance = ?, daily_limit = ?, daily_transacted = ?, reward_points = ?, is_frozen = ?
                WHERE wallet_id = ?
                """,
                (
                    wallet.saldo,
                    wallet.daily_limit,
                    wallet.daily_transacted,
                    wallet.reward_poin,
                    1 if wallet.is_frozen else 0,
                    wallet.wallet_id,
                ),
            )
            self._sync_transactions_conn(conn, wallet)

    def _sync_transactions_conn(self, conn: sqlite3.Connection, wallet: DigitalWallet):
        for trx in wallet.history:
            d = trx.get_details()
            conn.execute(
                """
                INSERT OR IGNORE INTO transactions (trx_id, wallet_id, trx_type, amount, category, description, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    d["trx_id"],
                    wallet.wallet_id,
                    d["type"],
                    d["amount"],
                    d["category"],
                    d.get("description", ""),
                    d["timestamp"],
                ),
            )

    def save_group(self, group: Group):
        mode = "PROPORTIONAL" if isinstance(group.split_strategy, ProportionalSplitStrategy) else "FLAT"
        weights = group.get_member_weights()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO groups (group_id, group_name, split_mode)
                VALUES (?, ?, ?)
                ON CONFLICT(group_id) DO UPDATE SET
                    group_name = excluded.group_name,
                    split_mode = excluded.split_mode
                """,
                (group.group_id, group.get_group_name(), mode),
            )
            for m in group.get_members():
                conn.execute(
                    """
                    INSERT INTO group_members (group_id, user_id, weight)
                    VALUES (?, ?, ?)
                    ON CONFLICT(group_id, user_id) DO UPDATE SET weight = excluded.weight
                    """,
                    (group.group_id, m.get_user_id(), weights.get(m.get_username(), 1.0)),
                )

    def save_expense(self, group_id: str, expense: GroupExpense):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        weights_json = json.dumps(expense.get_weights()) if expense.get_weights() else None
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO group_expenses
                    (expense_id, group_id, payer_user_id, description, total_amount, weights_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    expense.expense_id,
                    group_id,
                    expense.get_payer().get_user_id(),
                    expense.get_description(),
                    expense.get_amount(),
                    weights_json,
                    now,
                ),
            )

    def save_settlement(self, group_id: str, settlement: dict):
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO debt_settlements (group_id, payer_username, receiver_username, amount, settled_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    group_id,
                    settlement["payer"],
                    settlement["receiver"],
                    settlement["amount"],
                    settlement["settled_at"],
                ),
            )

    def load_all(
        self, observer: BalanceObserver | None = None
    ) -> tuple[dict[str, User], dict[str, Group]]:
        users_by_name: dict[str, User] = {}
        users_by_id: dict[str, User] = {}
        groups_by_name: dict[str, Group] = {}
        groups_by_id: dict[str, Group] = {}

        with self._connect() as conn:
            user_rows = conn.execute(
                """
                SELECT u.user_id, u.username, u.email, u.role, u.min_balance,
                       w.wallet_id, w.balance, w.daily_limit, w.daily_transacted, w.reward_points, w.is_frozen
                FROM users u
                JOIN wallets w ON u.user_id = w.user_id
                ORDER BY u.rowid
                """
            ).fetchall()

            for row in user_rows:
                uid, uname, email, role, min_bal, wid, bal, d_lim, d_trx, pts, frozen = row
                trx_rows = conn.execute(
                    """
                    SELECT trx_id, trx_type, amount, category, description, timestamp
                    FROM transactions
                    WHERE wallet_id = ?
                    ORDER BY id
                    """,
                    (wid,),
                ).fetchall()
                history = [
                    Transaction(r[0], r[1], r[2], r[3], timestamp=r[5], description=r[4])
                    for r in trx_rows
                ]
                wallet = DigitalWallet(
                    wallet_id=wid,
                    saldo_awal=bal,
                    daily_limit=d_lim,
                    min_balance=min_bal,
                    owner_name=uname,
                )
                wallet.restore_state(
                    saldo=bal,
                    daily_limit=d_lim,
                    daily_transacted=d_trx,
                    reward_poin=pts,
                    is_frozen=bool(frozen),
                    history=history,
                )
                if observer is not None:
                    wallet.attach_observer(observer)

                user = User(user_id=uid, username=uname, email=email, wallet=wallet, role=role)
                users_by_name[uname] = user
                users_by_id[uid] = user

            group_rows = conn.execute(
                "SELECT group_id, group_name, split_mode FROM groups ORDER BY rowid"
            ).fetchall()
            for gid, gname, split_mode in group_rows:
                strategy = ProportionalSplitStrategy() if split_mode == "PROPORTIONAL" else FlatSplitStrategy()
                group = Group(group_id=gid, group_name=gname, split_strategy=strategy)

                mem_rows = conn.execute(
                    "SELECT user_id, weight FROM group_members WHERE group_id = ? ORDER BY rowid",
                    (gid,),
                ).fetchall()
                for m_uid, weight in mem_rows:
                    if m_uid in users_by_id:
                        group.add_member(users_by_id[m_uid], weight=weight)

                exp_rows = conn.execute(
                    """
                    SELECT expense_id, payer_user_id, description, total_amount, weights_json
                    FROM group_expenses
                    WHERE group_id = ?
                    ORDER BY rowid
                    """,
                    (gid,),
                ).fetchall()
                for eid, payer_uid, desc, amt, w_json in exp_rows:
                    if payer_uid in users_by_id:
                        weights = json.loads(w_json) if w_json else None
                        group.add_expense(GroupExpense(eid, users_by_id[payer_uid], amt, desc, weights=weights))

                stl_rows = conn.execute(
                    """
                    SELECT payer_username, receiver_username, amount, settled_at
                    FROM debt_settlements
                    WHERE group_id = ?
                    ORDER BY settlement_id
                    """,
                    (gid,),
                ).fetchall()
                for p_un, r_un, amt, s_at in stl_rows:
                    try:
                        group.mark_settled(p_un, r_un, amt, settled_at=s_at)
                    except ValueError:
                        pass

                groups_by_name[gname] = group
                groups_by_id[gid] = group

        return users_by_name, groups_by_name

    def get_table_counts(self) -> dict[str, int]:
        counts = {}
        with self._connect() as conn:
            for tbl in ALLOWED_TABLES:
                counts[tbl] = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        return counts

    def fetch_table_rows(self, table_name: str, limit: int = 20) -> tuple[list[str], list[tuple]]:
        if table_name not in ALLOWED_TABLES:
            raise ValueError(f"Tabel '{table_name}' tidak dikenal!")
        with self._connect() as conn:
            cur = conn.execute(f"SELECT * FROM {table_name} LIMIT ?", (int(limit),))
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
        return cols, rows

    def reset_all(self):
        with self._connect() as conn:
            for tbl in reversed(ALLOWED_TABLES):
                conn.execute(f"DELETE FROM {tbl}")
