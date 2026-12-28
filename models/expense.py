# kontribusi modul oleh vincent lim (251110685)
from models.user import User


class GroupExpense:
    def __init__(
        self,
        expense_id: str,
        payer: User,
        total_amount: float,
        description: str,
        weights: dict[str, float] | None = None,
    ):
        self._expense_id = expense_id
        self._payer = payer
        self._total_amount = float(total_amount)
        self._description = description
        self._weights = dict(weights) if weights else None

    @property
    def expense_id(self) -> str:
        return self._expense_id

    def get_amount(self) -> float:
        return self._total_amount

    def get_payer(self) -> User:
        return self._payer

    def get_description(self) -> str:
        return self._description

    def get_weights(self) -> dict[str, float] | None:
        return dict(self._weights) if self._weights is not None else None
