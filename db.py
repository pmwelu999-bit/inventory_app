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

class ITEM(TypedDict):
    unit: int
    buy_price: float
    selling_price: float
    date: str

class DATABASE:
    def __init__(self):
        self.inventory = TinyDB(_db_path("inventory.json"))

    def creat_invt(
        self,
        name: str,
        unit: int,
        data: datetime | str,
        buy_price: float,
        selling_price: float,
    ):
        date_str = data.isoformat() if isinstance(data, datetime) else str(data)
        self.inventory.insert({
            name: ITEM(
                unit=int(unit),
                buy_price=float(buy_price),
                selling_price=float(selling_price),
                date=date_str,
            )
        })

    def update_unit(self, name: str, unit: int):
        item = Query()

        def set_unit(record):
            record[name]["unit"] = int(unit)

        self.inventory.update(set_unit, item[name].exists())

    def extract(self, name: str, info: str):
        for item in self.inventory.all():
            if name in item:
                return item[name].get(info)
        return None

    def extract_data(self):
        return self.inventory.all()

    def delete_item(self, name: str) -> bool:
        for item in self.inventory.all():
            if name in item:
                self.inventory.remove(doc_ids=[item.doc_id])
                return True
        return False

    def seach_item(self, name: str):
        for item in self.inventory.all():
            for key, value in item.items():
                if key.lower() == name.lower():
                    return {"name": key, **value}
        return None

    def get_all_price(self, price_type: str) -> float:
        stock = 0.0
        for item in self.inventory.all():
            for value in item.values():
                if price_type == "buy price":
                    stock += value["buy_price"] * value["unit"]
                elif price_type == "selling price":
                    stock += value["selling_price"] * value["unit"]
        return stock
