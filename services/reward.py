# Kontribusi modul oleh Jonathan Jovin (251110105)
class RewardSystem:
    def __init__(self, poin_rate: float = 0.0001):
        """Default 1 poin per Rp10.000 transaksi (poin_rate = 0.0001)."""
        self._poin_rate = poin_rate

    @property
    def poin_rate(self) -> float:
        return self._poin_rate

    def calculate_reward(self, amount: float) -> int:
        if amount <= 0:
            return 0
        return int(amount * self._poin_rate)

    def convert_poin_to_saldo(self, poin: int) -> float:
        if poin <= 0:
            return 0.0
        return float(poin * 100)
