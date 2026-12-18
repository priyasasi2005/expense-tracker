from pathlib import Path
import sqlite3
from typing import Any, Optional

DB_PATH = Path(__file__).resolve().parent / "expenses.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE
            );

            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                month TEXT UNIQUE NOT NULL,
                limit_amount REAL NOT NULL CHECK(limit_amount > 0)
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                category TEXT NOT NULL,
                type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
                date TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_transactions_date
                ON transactions(date);

            CREATE INDEX IF NOT EXISTS idx_transactions_category
                ON transactions(category);
        """)

        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO users (name, email) VALUES (?, ?)",
                ("Alex Johnson", "alex@example.com"),
            )

        if conn.execute("SELECT COUNT(*) FROM budgets").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO budgets (month, limit_amount) VALUES (?, ?)",
                ("2026-12", 40000.0),
            )

        if conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0:
            sample_data = [
                ("Salary Credit", 75000.0, "Salary", "income", "2026-12-18"),
                ("Organic Groceries", 2450.0, "Food", "expense", "2026-12-17"),
                ("Monthly Electricity Bill", 3120.0, "Bills", "expense", "2026-12-16"),
                ("Metro Transit Pass", 850.0, "Transport", "expense", "2026-12-15"),
                ("Freelance Design Work", 12500.0, "Salary", "income", "2026-12-14"),
                ("Weekend Dinner", 1800.0, "Entertainment", "expense", "2026-12-12"),
            ]
            conn.executemany(
                """
                INSERT INTO transactions (title, amount, category, type, date)
                VALUES (?, ?, ?, ?, ?)
                """,
                sample_data,
            )

        conn.commit()


def fetch_all_transactions(
    category: Optional[str] = None,
    search: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    month: Optional[str] = None,
) -> list[dict[str, Any]]:
    query = "SELECT * FROM transactions WHERE 1=1"
    params: list[Any] = []

    if category and category != "All":
        query += " AND category = ?"
        params.append(category)
    if search:
        query += " AND (title LIKE ? OR category LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if start_date:
        query += " AND date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND date <= ?"
        params.append(end_date)
    if month:
        query += " AND date LIKE ?"
        params.append(f"{month}%")

    query += " ORDER BY date DESC, id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def insert_transaction(
    title: str, amount: float, category: str, tx_type: str, date: str
) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO transactions (title, amount, category, type, date)
            VALUES (?, ?, ?, ?, ?)
            """,
            (title, amount, category, tx_type, date),
        )
        conn.commit()
        return int(cursor.lastrowid)


def delete_transaction_by_id(tx_id: int) -> bool:
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        conn.commit()
        return cursor.rowcount > 0


def get_summary_data(month: Optional[str] = None) -> dict[str, Any]:
    with get_connection() as conn:
        if month:
            income = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type = 'income' AND date LIKE ?",
                (f"{month}%",),
            ).fetchone()[0]
            expense = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type = 'expense' AND date LIKE ?",
                (f"{month}%",),
            ).fetchone()[0]
            category_rows = conn.execute(
                """
                SELECT category, SUM(amount) AS total
                FROM transactions
                WHERE type = 'expense' AND date LIKE ?
                GROUP BY category
                ORDER BY total DESC
                """,
                (f"{month}%",),
            ).fetchall()
            budget_row = conn.execute(
                "SELECT limit_amount FROM budgets WHERE month = ?",
                (month,),
            ).fetchone()
        else:
            income = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type = 'income'"
            ).fetchone()[0]
            expense = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type = 'expense'"
            ).fetchone()[0]
            category_rows = conn.execute(
                """
                SELECT category, SUM(amount) AS total
                FROM transactions
                WHERE type = 'expense'
                GROUP BY category
                ORDER BY total DESC
                """
            ).fetchall()
            budget_row = conn.execute(
                "SELECT limit_amount FROM budgets ORDER BY month DESC LIMIT 1"
            ).fetchone()

    balance = income - expense
    savings_rate = round((balance / income * 100), 1) if income > 0 else 0.0
    budget_limit = float(budget_row["limit_amount"]) if budget_row else 40000.0

    return {
        "total_income": round(float(income), 2),
        "total_expense": round(float(expense), 2),
        "balance": round(float(balance), 2),
        "savings_rate": savings_rate,
        "budget_limit": round(budget_limit, 2),
        "categories": [dict(row) for row in category_rows],
    }


def upsert_budget(month: str, limit_amount: float) -> dict[str, Any]:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO budgets (month, limit_amount)
            VALUES (?, ?)
            ON CONFLICT(month) DO UPDATE SET limit_amount = excluded.limit_amount
            """,
            (month, limit_amount),
        )
        conn.commit()
    return {"month": month, "limit_amount": limit_amount}