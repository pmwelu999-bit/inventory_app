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
from tinydb import Query, TinyDB


class customar(TypedDict):
    amount: int
    date: str  # TinyDB saves JSON, so datetime must be converted to str


class Customar_data:

    def __init__(self):
        self.customar = TinyDB(_db_path("Customar_data.json"))

    def creat_newd(self, name: str, amount: int, date: datetime):
        # Convert datetime to string with .isoformat() so TinyDB doesn't crash
        self.customar.insert(
            {name: customar(amount=amount, date=date.isoformat())}
        )

    def add_amount(self, name: str, amount: int):
        user = Query()

        # Define a transform function to update the nested dictionary
        def update_nested(doc):
            doc[name]["amount"] += (
                amount  # Use '=' instead of '+=' to overwrite
            )
            doc[name]["date"] = datetime.now().isoformat()

        # Pass the transform function and query to .update(), not .search()
        self.customar.update(update_nested, user[name].exists())

    def delete(self, name: str):
        user = Query()
        self.customar.remove(user[name].exists())

    def get_all_amount(self) -> int:
        total = 0
        for doc in self.customar.all():
            # Each doc looks like {"Alice": {"amount": 100, "date": "..."}}
            for customer_info in doc.values():
                total += customer_info["amount"]
        return total

    def extract_data(self):
        return self.customar.all()
