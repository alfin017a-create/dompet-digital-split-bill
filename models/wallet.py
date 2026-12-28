#kontribusi dari nealsen anthony
from abc import ABC, abstractmethod
from exceptions.wallet import (
    AccountFrozenException,
    InsufficientFundsException,
    InvalidAmountException,
    TransferLimitException,
)
from models.transaction import Transaction
from services.reward import RewardSystem


class WalletBase(ABC):
    def __init__(self, wallet_id: str, saldo_awal: float = 0.0):
        self._wallet_id = wallet_id
        self._saldo = float(saldo_awal)

    @property
    def wallet_id(self) -> str:
        return self._wallet_id

    @property
    def saldo(self) -> float:
        return self._saldo

    def get_saldo(self) -> float:
        return self._saldo

    @abstractmethod
    def top_up(self, amount: float) -> bool:
        pass

    @abstractmethod
    def withdraw(self, amount: float, category: str = "BELANJA") -> bool:
        pass


class DigitalWallet(WalletBase):
    def __init__(
        self,
        wallet_id: str,
        saldo_awal: float = 0.0,
        daily_limit: float = 2000000.0,
        min_balance: float = 50000.0,
        reward_system: RewardSystem | None = None,
        owner_name: str = "",
    ):
        super().__init__(wallet_id, saldo_awal)
        self._daily_limit = float(daily_limit)
        self._daily_transacted = 0.0
        self._reward_poin = 0
        self._is_frozen = False
        self._min_balance = float(min_balance)
        self._reward_system = reward_system or RewardSystem()
        self._owner_name = owner_name
        self._observers = []
        self._history = []

    @property
    def daily_limit(self) -> float:
        return self._daily_limit

    @daily_limit.setter
    def daily_limit(self, value: float):
        if value < 0:
            raise ValueError("Limit harian tidak boleh negatif!")
        self._daily_limit = float(value)

    @property
    def daily_transacted(self) -> float:
        return self._daily_transacted

    @property
    def min_balance(self) -> float:
        return self._min_balance

    @min_balance.setter
    def min_balance(self, value: float):
        if value < 0:
            raise ValueError("Batas saldo minimum tidak boleh negatif!")
        self._min_balance = float(value)

    @property
    def is_frozen(self) -> bool:
        return self._is_frozen

    @property
    def history(self) -> list:
        return self._history

    @property
    def reward_poin(self) -> int:
        return self._reward_poin

    def attach_observer(self, observer):
        if observer not in self._observers:
            self._observers.append(observer)

    def detach_observer(self, observer):
        if observer in self._observers:
            self._observers.remove(observer)

    def notify_observers(self) -> list[str]:
        alerts = []
        for obs in self._observers:
            msg = obs.update(self._wallet_id, self._owner_name, self._saldo, self._min_balance)
            if msg:
                alerts.append(msg)
        return alerts

    def set_frozen_status(self, status: bool):
        self._is_frozen = bool(status)

    def restore_state(
        self,
        *,
        saldo: float,
        daily_limit: float,
        daily_transacted: float,
        reward_poin: int,
        is_frozen: bool,
        history: list,
    ):
        """Memulihkan state dompet saat data dimuat dari SQLite Repository."""
        self._saldo = float(saldo)
        self._daily_limit = float(daily_limit)
        self._daily_transacted = float(daily_transacted)
        self._reward_poin = int(reward_poin)
        self._is_frozen = bool(is_frozen)
        self._history = list(history)

    def top_up(self, amount: float, method: str = "TRANSFER") -> bool:
        if self._is_frozen:
            raise AccountFrozenException()
        if not self.is_valid_amount(amount):
            return False

        self._saldo += float(amount)
        self._reward_poin += self._reward_system.calculate_reward(float(amount))

        trx = Transaction(
            f"TRX{len(self._history) + 1:03d}",
            "TOPUP",
            amount,
            "SALDO",
            description=f"Top-up via {method.upper()}",
        )
        self._history.append(trx)
        return True

    def withdraw(self, amount: float, category: str = "BELANJA", description: str = "") -> bool:
        if self._is_frozen:
            raise AccountFrozenException()
        if not self.is_valid_amount(amount):
            raise InvalidAmountException()
        if amount > self._saldo:
            raise InsufficientFundsException()

        self._saldo -= float(amount)
        self._reward_poin += self._reward_system.calculate_reward(float(amount))
        trx = Transaction(
            f"TRX{len(self._history) + 1:03d}",
            "WITHDRAW",
            amount,
            category.upper(),
            description=description,
        )
        self._history.append(trx)
        self.notify_observers()
        return True

    def receive_transfer(self, amount: float, sender_username: str = "") -> bool:
        """Mencatat transfer masuk ke dompet penerima tanpa menambah reward top-up."""
        if self._is_frozen:
            raise AccountFrozenException("Transaksi gagal: Akun penerima sedang dibekukan (frozen)!")
        if not self.is_valid_amount(amount):
            raise InvalidAmountException()

        self._saldo += float(amount)
        trx = Transaction(
            f"TRX{len(self._history) + 1:03d}",
            "TRANSFER_IN",
            amount,
            "SESAMA",
            description=f"Transfer masuk dari {sender_username}" if sender_username else "Transfer masuk",
        )
        self._history.append(trx)
        return True

    def check_limit(self, amount: float):
        if (self._daily_transacted + amount) > self._daily_limit:
            raise TransferLimitException()

    def transfer(self, target_user, amount: float) -> bool:
        if self._is_frozen:
            raise AccountFrozenException()
        if not self.is_valid_amount(amount):
            raise InvalidAmountException()
        if target_user.get_wallet() is self:
            raise InvalidAmountException("Transaksi gagal: Tidak dapat transfer ke akun sendiri!")
        if amount > self._saldo:
            raise InsufficientFundsException()
        self.check_limit(amount)

        self._saldo -= float(amount)
        self._daily_transacted += float(amount)
        target_user.get_wallet().receive_transfer(amount, sender_username=self._owner_name)

        self._reward_poin += self._reward_system.calculate_reward(float(amount))
        trx = Transaction(
            f"TRX{len(self._history) + 1:03d}",
            "TRANSFER",
            amount,
            "SESAMA",
            description=f"Transfer ke {target_user.get_username()}",
        )
        self._history.append(trx)
        self.notify_observers()
        return True

    def redeem_poin(self, poin: int) -> bool:
        if self._is_frozen:
            raise AccountFrozenException()
        if not isinstance(poin, int) or poin <= 0 or poin > self._reward_poin:
            return False
        nilai_konversi = self._reward_system.convert_poin_to_saldo(poin)
        self._reward_poin -= poin
        self._saldo += nilai_konversi
        trx = Transaction(
            f"TRX{len(self._history) + 1:03d}",
            "REDEEM",
            nilai_konversi,
            "REWARD",
            description=f"Tukar {poin} poin reward ke saldo",
        )
        self._history.append(trx)
        return True

    @staticmethod
    def is_valid_amount(amount: float) -> bool:
        return isinstance(amount, (int, float)) and not isinstance(amount, bool) and amount > 0
