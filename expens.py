from datetime import datetime

from db import Document, get_connection


class EXPENSE_DB:
    def __init__(self, user_id: str):
        self.user_id = user_id

    def add_expense(
        self,
        title: str,
        amount: float,
        category: str = "General",
        date: datetime | str | None = None,
    ) -> None:
        if date is None:
            date_value = datetime.now().isoformat()
        elif isinstance(date, datetime):
            date_value = date.isoformat()
        else:
            date_value = str(date)

        with get_connection(self.user_id) as connection:
            connection.execute(
                """
                INSERT INTO expenses (user_id, title, category, amount, date)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    self.user_id,
                    title.strip(),
                    category.strip(),
                    float(amount),
                    date_value,
                ),
            )

    def extract_data(self):
        with get_connection(self.user_id) as connection:
            rows = connection.execute(
                """
                SELECT id, title, category, amount, date
                FROM expenses ORDER BY id
                """
            ).fetchall()
        return [
            Document(
                row["id"],
                {
                    "title": row["title"],
                    "category": row["category"],
                    "amount": row["amount"],
                    "date": row["date"],
                },
            )
            for row in rows
        ]

    def get_total_expenses(self) -> float:
        with get_connection(self.user_id) as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses"
            ).fetchone()
        return float(row["total"])

    def delete_expense(self, doc_id: int) -> bool:
        with get_connection(self.user_id) as connection:
            result = connection.execute(
                "DELETE FROM expenses WHERE id = %s",
                (doc_id,),
            )
        return result.rowcount > 0
