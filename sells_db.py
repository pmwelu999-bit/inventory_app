from datetime import datetime
from typing import TypedDict

from db import Document, get_connection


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
    def __init__(self, user_id: str):
        self.user_id = user_id

    def record_sale(
        self,
        name: str,
        unit_sold: int,
        customer: str = "Walk-in",
        date: datetime | str | None = None,
    ) -> tuple[bool, str]:
        unit_sold = int(unit_sold)
        if unit_sold <= 0:
            return False, "Units sold must be greater than 0."

        with get_connection(self.user_id) as connection:
            item = connection.execute(
                """
                SELECT id, name, unit, buy_price, selling_price
                FROM inventory WHERE LOWER(name) = LOWER(%s)
                FOR UPDATE
                """,
                (name,),
            ).fetchone()
            if item is None:
                return False, f"Item '{name}' not found in inventory."

            available_units = int(item["unit"])
            if available_units < unit_sold:
                return False, f"Not enough stock. Only {available_units} left."

            buy_price = float(item["buy_price"])
            selling_price = float(item["selling_price"])
            total_revenue = selling_price * unit_sold
            profit = (selling_price - buy_price) * unit_sold
            if date is None:
                date_value = datetime.now().isoformat()
            elif isinstance(date, datetime):
                date_value = date.isoformat()
            else:
                date_value = str(date)

            remaining_units = available_units - unit_sold
            connection.execute(
                "UPDATE inventory SET unit = %s WHERE id = %s",
                (remaining_units, item["id"]),
            )
            connection.execute(
                """
                INSERT INTO sales (
                    user_id, item_name, unit_sold, buy_price, selling_price,
                    total_revenue, profit, customer, date
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    self.user_id,
                    item["name"],
                    unit_sold,
                    buy_price,
                    selling_price,
                    total_revenue,
                    profit,
                    customer,
                    date_value,
                ),
            )

        return (
            True,
            f"Sold {unit_sold} x {item['name']}. Remaining stock: {remaining_units}",
        )

    def extract_data(self):
        with get_connection(self.user_id) as connection:
            rows = connection.execute(
                """
                SELECT id, item_name, unit_sold, buy_price, selling_price,
                    total_revenue, profit, customer, date
                FROM sales ORDER BY id
                """
            ).fetchall()
        return [
            Document(
                row["id"],
                {
                    "item_name": row["item_name"],
                    "unit_sold": row["unit_sold"],
                    "buy_price": row["buy_price"],
                    "selling_price": row["selling_price"],
                    "total_revenue": row["total_revenue"],
                    "profit": row["profit"],
                    "customer": row["customer"],
                    "date": row["date"],
                },
            )
            for row in rows
        ]

    def get_total_revenue(self) -> float:
        with get_connection(self.user_id) as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(total_revenue), 0) AS total FROM sales"
            ).fetchone()
        return float(row["total"])

    def get_total_gross_profit(self) -> float:
        with get_connection(self.user_id) as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(profit), 0) AS total FROM sales"
            ).fetchone()
        return float(row["total"])

    def delete_sale(self, doc_id: int) -> bool:
        with get_connection(self.user_id) as connection:
            sale = connection.execute(
                "SELECT id, item_name, unit_sold FROM sales WHERE id = %s FOR UPDATE",
                (doc_id,),
            ).fetchone()
            if sale is None:
                return False

            item = connection.execute(
                """
                SELECT id, unit FROM inventory
                WHERE LOWER(name) = LOWER(%s)
                FOR UPDATE
                """,
                (sale["item_name"],),
            ).fetchone()
            if item is None:
                return False

            connection.execute(
                "UPDATE inventory SET unit = unit + %s WHERE id = %s",
                (int(sale["unit_sold"]), item["id"]),
            )
            connection.execute("DELETE FROM sales WHERE id = %s", (doc_id,))
        return True
