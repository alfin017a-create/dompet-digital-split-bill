# Kontribusi modul UAS (Strategy Pattern — Split Bill) oleh Kelompok 2
from abc import ABC, abstractmethod


class SplitStrategy(ABC):
    """Abstract Strategy untuk menghitung porsi tagihan tiap anggota grup."""

    @abstractmethod
    def calculate(self, members: list, expenses: list) -> dict[str, float]:
        """Menghitung total kewajiban tagihan (Rp) per username anggota."""
        pass


class FlatSplitStrategy(SplitStrategy):
    """Membagi seluruh pengeluaran grup sama rata ke setiap anggota."""

    def calculate(self, members: list, expenses: list) -> dict[str, float]:
        if not members or not expenses:
            return {}
        total = sum(exp.get_amount() for exp in expenses)
        per_person = total / len(members)
        return {m.get_username(): round(per_person, 2) for m in members}


class ProportionalSplitStrategy(SplitStrategy):
    """Membagi setiap pengeluaran grup secara proporsional berdasarkan bobot/porsi anggota."""

    def __init__(self, default_weights: dict[str, float] | None = None):
        self._default_weights = default_weights or {}

    def calculate(self, members: list, expenses: list) -> dict[str, float]:
        if not members or not expenses:
            return {}

        owed = {m.get_username(): 0.0 for m in members}
        for exp in expenses:
            weights = exp.get_weights() or self._default_weights
            if not weights:
                # Fallback rata jika item pengeluaran tidak memiliki bobot khusus
                share = exp.get_amount() / len(members)
                for uname in owed:
                    owed[uname] += share
                continue

            member_weights = {m.get_username(): float(weights.get(m.get_username(), 0.0)) for m in members}
            total_weight = sum(member_weights.values())
            if any(w < 0 for w in member_weights.values()) or total_weight <= 0:
                raise ValueError("Total bobot split proporsional harus lebih besar dari 0 dan tidak negatif!")

            amount = exp.get_amount()
            for uname, w in member_weights.items():
                owed[uname] += amount * (w / total_weight)

        return {uname: round(val, 2) for uname, val in owed.items()}
