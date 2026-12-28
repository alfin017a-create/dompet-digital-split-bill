# Kontribusi modul UAS (Observer Pattern — Notifikasi Saldo Minimum) oleh Kelompok 2
from abc import ABC, abstractmethod


class BalanceObserver(ABC):
    """Abstract Observer untuk memantau perubahan saldo minimum pada DigitalWallet."""

    @abstractmethod
    def update(self, wallet_id: str, owner_name: str, saldo: float, min_balance: float) -> str | None:
        pass


class LowBalanceNotifier(BalanceObserver):
    """Observer konkret yang mencatat dan mencetak peringatan saat saldo < min_balance."""

    def __init__(self, emit_console: bool = False):
        self._alerts: list[str] = []
        self._emit_console = emit_console

    @property
    def alerts(self) -> list[str]:
        return list(self._alerts)

    def clear_alerts(self):
        self._alerts.clear()

    def update(self, wallet_id: str, owner_name: str, saldo: float, min_balance: float) -> str | None:
        if min_balance > 0 and saldo < min_balance:
            label = owner_name or wallet_id
            msg = (
                f"PERINGATAN SALDO MINIMUM [{label}]: "
                f"Saldo Rp{saldo:,.2f} berada di bawah batas minimum Rp{min_balance:,.2f}!"
            )
            self._alerts.append(msg)
            if self._emit_console:
                print(f"[NOTIFIKASI] {msg}")
            return msg
        return None
