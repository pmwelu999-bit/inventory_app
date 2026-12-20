import os
from pathlib import Path

def _db_path(name: str) -> str:
    base = os.getenv("FLET_APP_STORAGE_DATA")
    if base:
        Path(base).mkdir(parents=True, exist_ok=True)
        return str(Path(base) / name)
    return name

from datetime import datetime
from typing import TypedDict
from tinydb import TinyDB


class EXPENSE_RECORD(TypedDict):
    title: str
    category: str
    amount: float
    date: str


class EXPENSE_DB:
    def __init__(self):
        self.expenses = TinyDB(_db_path("expenses.json"))

    def add_expense(
        self,
        title: str,
        amount: float,
        category: str = "General",
        date: datetime | str | None = None,
    ):
        if date is None:
            date_str = datetime.now().isoformat()
        elif isinstance(date, datetime):
            date_str = date.isoformat()
        else:
            date_str = str(date)

        self.expenses.insert(
            EXPENSE_RECORD(
                title=title.strip(),
                category=category.strip(),
                amount=float(amount),
                date=date_str,
            )
        )

    def extract_data(self):
        return self.expenses.all()

    def get_total_expenses(self) -> float:
        return sum(float(doc["amount"]) for doc in self.expenses.all())

    def delete_expense(self, doc_id: int) -> bool:
        if self.expenses.contains(doc_id=doc_id):
            self.expenses.remove(doc_ids=[doc_id])
            return True
        return False
