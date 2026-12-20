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
from db import DATABASE


class SALE_RECORD(TypedDict):
    item_name: str
    unit_sold: int
    buy_price: float
    selling_price: float
    total_revenue: float
    profit: float
    customer: str
    date: str


class SALES_DB:
    def __init__(self):
        self.sales = TinyDB(_db_path("sales.json"))
        self.inventory_db = DATABASE()

    def record_sale(
        self,
        name: str,
        unit_sold: int,
        customer: str = "Walk-in",
        date: datetime | str | None = None,
    ) -> tuple[bool, str]:
        """Records a sale and removes sold units from inventory.json."""
        unit_sold = int(unit_sold)
        if unit_sold <= 0:
            return False, "Units sold must be greater than 0."

        item = self.inventory_db.seach_item(name)
        if not item:
            return False, f"Item '{name}' not found in inventory."

        exact_name = item["name"]
        available_units = int(item["unit"])

        if available_units < unit_sold:
            return False, f"Not enough stock. Only {available_units} left."

        new_units = available_units - unit_sold
        self.inventory_db.update_unit(exact_name, new_units)

        buy_price = float(item["buy_price"])
        selling_price = float(item["selling_price"])
        total_revenue = selling_price * unit_sold
        profit = (selling_price - buy_price) * unit_sold

        if date is None:
            date_str = datetime.now().isoformat()
        elif isinstance(date, datetime):
            date_str = date.isoformat()
        else:
            date_str = str(date)

        self.sales.insert(
            SALE_RECORD(
                item_name=exact_name,
                unit_sold=unit_sold,
                buy_price=buy_price,
                selling_price=selling_price,
                total_revenue=total_revenue,
                profit=profit,
                customer=customer,
                date=date_str,
            )
        )
        return True, f"Sold {unit_sold} x {exact_name}. Remaining stock: {new_units}"

    def extract_data(self):
        """Return all recorded sales."""
        return self.sales.all()

    def get_total_revenue(self) -> float:
        return sum(float(doc["total_revenue"]) for doc in self.sales.all())

    def get_total_gross_profit(self) -> float:
        return sum(float(doc["profit"]) for doc in self.sales.all())

    def delete_sale(self, doc_id: int) -> bool:
        sale = self.sales.get(doc_id=doc_id)
        if sale is None:
            return False

        item = self.inventory_db.seach_item(sale["item_name"])
        if item is None:
            return False

        restored_units = int(item["unit"]) + int(sale["unit_sold"])
        self.inventory_db.update_unit(item["name"], restored_units)
        self.sales.remove(doc_ids=[doc_id])
        return True
