# Kontribusi modul oleh Jonathan Jovin (251110105)
from models.group import Group
from services.split_strategy import SplitStrategy


class DebtSimplifier:
    def __init__(self, group: Group):
        self._group = group

    def compute_net_balances(self, strategy: SplitStrategy | None = None) -> dict[str, float]:
        """Menghitung saldo bersih (piutang positif / utang negatif) secara akurat untuk multi-expense & pelunasan."""
        members = self._group.get_members()
        if not members:
            return {}

        owed = self._group.calculate_split(strategy=strategy)
        balances = {m.get_username(): 0.0 for m in members}

        for exp in self._group.get_expenses():
            payer_name = exp.get_payer().get_username()
            if payer_name in balances:
                balances[payer_name] += exp.get_amount()

        for uname, share in owed.items():
            if uname in balances:
                balances[uname] -= share

        for st in self._group.get_settlements():
            if st["payer"] in balances:
                balances[st["payer"]] += st["amount"]
            if st["receiver"] in balances:
                balances[st["receiver"]] -= st["amount"]

        return {uname: round(val, 2) for uname, val in balances.items()}

    def calculate_settlements(self, strategy: SplitStrategy | None = None) -> list[dict]:
        """Algoritma greedy debt settlement menghasilkan pasangan transfer minimal."""
        balances = self.compute_net_balances(strategy=strategy)
        debtors = [[u, round(-bal, 2)] for u, bal in balances.items() if bal < -0.01]
        creditors = [[u, round(bal, 2)] for u, bal in balances.items() if bal > 0.01]

        debtors.sort(key=lambda x: x[1], reverse=True)
        creditors.sort(key=lambda x: x[1], reverse=True)

        transfers = []
        i, j = 0, 0
        while i < len(debtors) and j < len(creditors):
            d_user, d_amt = debtors[i]
            c_user, c_amt = creditors[j]
            pay = round(min(d_amt, c_amt), 2)
            if pay > 0.01:
                transfers.append({"from": d_user, "to": c_user, "amount": pay})
            debtors[i][1] = round(d_amt - pay, 2)
            creditors[j][1] = round(c_amt - pay, 2)
            if debtors[i][1] <= 0.01:
                i += 1
            if creditors[j][1] <= 0.01:
                j += 1

        return transfers

    def simplify_debts(self, strategy: SplitStrategy | None = None) -> list[str]:
        balances = self.compute_net_balances(strategy=strategy)
        if not balances:
            return []

        summary = []
        for name, bal in balances.items():
            if bal < -0.01:
                summary.append(f"• {name} harus membayar utang sebesar Rp{abs(bal):,.2f}")
            elif bal > 0.01:
                summary.append(f"• {name} berhak menerima piutang sebesar Rp{bal:,.2f}")
            else:
                summary.append(f"• {name} lunas (tidak ada utang/piutang)")

        transfers = self.calculate_settlements(strategy=strategy)
        if transfers:
            summary.append("--- REKOMENDASI TRANSFER PELUNASAN MINIMAL ---")
            for t in transfers:
                summary.append(f"→ {t['from']} bayar ke {t['to']}: Rp{t['amount']:,.2f}")
        elif self._group.get_expenses():
            summary.append("✓ Semua utang grup telah lunas!")

        return summary
