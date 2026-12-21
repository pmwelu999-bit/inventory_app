from datetime import datetime

from db import Document, get_connection


class Customar_data:
    def __init__(self, user_id: str):
        self.user_id = user_id

    def creat_newd(self, name: str, amount: int, date: datetime) -> None:
        with get_connection(self.user_id) as connection:
            connection.execute(
                """
                INSERT INTO customers (user_id, name, amount, date)
                VALUES (%s, %s, %s, %s)
                """,
                (self.user_id, name.strip(), amount, date.isoformat()),
            )

    def add_amount(self, name: str, amount: int) -> None:
        with get_connection(self.user_id) as connection:
            connection.execute(
                """
                UPDATE customers
                SET amount = amount + %s, date = %s
                WHERE LOWER(name) = LOWER(%s)
                """,
                (amount, datetime.now().isoformat(), name),
            )

    def delete(self, name: str) -> bool:
        with get_connection(self.user_id) as connection:
            result = connection.execute(
                "DELETE FROM customers WHERE LOWER(name) = LOWER(%s)",
                (name,),
            )
        return result.rowcount > 0

    def get_all_amount(self) -> float:
        with get_connection(self.user_id) as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(amount), 0) AS total FROM customers"
            ).fetchone()
        return float(row["total"])

    def extract_data(self):
        with get_connection(self.user_id) as connection:
            rows = connection.execute(
                "SELECT id, name, amount, date FROM customers ORDER BY name"
            ).fetchall()
        return [
            Document(
                row["id"],
                {
                    row["name"]: {
                        "amount": row["amount"],
                        "date": row["date"],
                    }
                },
            )
            for row in rows
        ]
