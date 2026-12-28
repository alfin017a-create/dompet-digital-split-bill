# Kontribusi modul oleh Alfin Max Leandro (251110249)
class TransactionIterator:
    def __init__(
        self,
        transactions: list,
        category_filter: str | None = None,
        month_filter: str | None = None,
    ):
        self._transactions = transactions
        self._category_filter = category_filter.upper() if category_filter else None
        self._month_filter = month_filter.strip() if month_filter else None
        self._index = 0

    def __iter__(self):
        return self

    def __next__(self):
        while self._index < len(self._transactions):
            trx = self._transactions[self._index]
            self._index += 1
            details = trx.get_details()
            if self._category_filter and details["category"] != self._category_filter:
                continue
            if self._month_filter and not details["timestamp"].startswith(self._month_filter):
                continue
            return trx
        raise StopIteration
