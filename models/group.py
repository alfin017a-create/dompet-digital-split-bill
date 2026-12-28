# kontribusi modul oleh vincent lim (251110685)
from datetime import datetime
from models.expense import GroupExpense
from models.user import User
from services.split_strategy import FlatSplitStrategy, ProportionalSplitStrategy, SplitStrategy


class Group:
    def __init__(
        self,
        group_id: str,
        group_name: str,
        split_strategy: SplitStrategy | None = None,
    ):
        self._group_id = group_id
        self._group_name = group_name
        self._members: list[User] = []
        self._expenses: list[GroupExpense] = []
        self._member_weights: dict[str, float] = {}
        self._settlements: list[dict] = []
        self._split_strategy: SplitStrategy = split_strategy or FlatSplitStrategy()

    @property
    def group_id(self) -> str:
        return self._group_id

    @property
    def split_strategy(self) -> SplitStrategy:
        return self._split_strategy

    def set_split_strategy(self, strategy: SplitStrategy):
        self._split_strategy = strategy

    def add_member(self, user: User, weight: float = 1.0):
        if weight < 0:
            raise ValueError("Bobot anggota tidak boleh negatif!")
        if user not in self._members:
            self._members.append(user)
        self._member_weights[user.get_username()] = float(weight)

    def set_member_weight(self, username: str, weight: float):
        if weight < 0:
            raise ValueError("Bobot anggota tidak boleh negatif!")
        self._member_weights[username] = float(weight)

    def get_member_weights(self) -> dict[str, float]:
        return dict(self._member_weights)

    def add_expense(self, expense: GroupExpense):
        self._expenses.append(expense)

    def get_expenses(self) -> list[GroupExpense]:
        return list(self._expenses)

    def calculate_split(self, strategy: SplitStrategy | None = None) -> dict[str, float]:
        strat = strategy or self._split_strategy
        if isinstance(strat, ProportionalSplitStrategy) and not strat._default_weights:
            strat = ProportionalSplitStrategy(self._member_weights)
        return strat.calculate(self._members, self._expenses)

    def calculate_flat_split(self) -> dict[str, float]:
        return FlatSplitStrategy().calculate(self._members, self._expenses)

    def calculate_proportional_split(self, weights: dict[str, float] | None = None) -> dict[str, float]:
        strat = ProportionalSplitStrategy(weights or self._member_weights)
        return strat.calculate(self._members, self._expenses)

    def mark_settled(self, payer_username: str, receiver_username: str, amount: float, settled_at: str | None = None):
        if amount <= 0:
            raise ValueError("Nominal pelunasan harus lebih besar dari 0!")
        member_names = {m.get_username() for m in self._members}
        if payer_username not in member_names or receiver_username not in member_names:
            raise ValueError("Pembayar atau penerima pelunasan bukan anggota grup!")
        if payer_username == receiver_username:
            raise ValueError("Tidak dapat melunasi utang ke diri sendiri!")
        self._settlements.append(
            {
                "payer": payer_username,
                "receiver": receiver_username,
                "amount": float(amount),
                "settled_at": settled_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    def get_settlements(self) -> list[dict]:
        return list(self._settlements)

    def get_members(self) -> list[User]:
        return self._members

    def get_group_name(self) -> str:
        return self._group_name
