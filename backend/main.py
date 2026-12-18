from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from database import get_connection, init_db

app = FastAPI(title="Personal Expenses Tracker API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


class TransactionIn(BaseModel):
    title: str
    amount: float
    category: str
    type: str
    date: str


@app.get("/")
def root():
    return {"status": "Backend API running", "docs": "/docs"}


@app.get("/api/summary")
def get_summary():
    with get_connection() as conn:
        income = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type = 'income'"
        ).fetchone()[0]
        expense = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type = 'expense'"
        ).fetchone()[0]
        category_rows = conn.execute("""
            SELECT category, SUM(amount) AS total
            FROM transactions
            WHERE type = 'expense'
            GROUP BY category
            ORDER BY total DESC
        """).fetchall()

    balance = income - expense
    savings_rate = round((balance / income * 100), 1) if income > 0 else 0.0

    return {
        "total_income": round(income, 2),
        "total_expense": round(expense, 2),
        "balance": round(balance, 2),
        "savings_rate": savings_rate,
        "categories": [dict(row) for row in category_rows],
    }


@app.get("/api/transactions")
def list_transactions(
    category: Optional[str] = None,
    search: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    query = "SELECT * FROM transactions WHERE 1=1"
    params = []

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

    query += " ORDER BY date DESC, id DESC"

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/transactions", status_code=201)
def add_transaction(item: TransactionIn):
    if item.type not in ("income", "expense"):
        raise HTTPException(status_code=400, detail="Type must be 'income' or 'expense'")
    if item.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than 0")

    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO transactions (title, amount, category, type, date) VALUES (?, ?, ?, ?, ?)",
            (item.title, item.amount, item.category, item.type, item.date),
        )
        conn.commit()
        new_id = cursor.lastrowid
    return {"id": new_id, **item.model_dump()}


@app.delete("/api/transactions/{tx_id}")
def delete_transaction(tx_id: int):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Transaction not found")
    return {"message": "Deleted"}