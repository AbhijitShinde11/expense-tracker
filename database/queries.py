"""
Query helpers for Spendly.

Pure functions only — no Flask imports. Each function opens its own
connection via get_db() and closes it before returning, matching the
try/finally pattern already used in app.py's register()/login() views.
"""

from datetime import datetime

from database.db import get_db


def get_user_by_id(user_id):
    """Return {'name', 'email', 'member_since'} for a user, or None."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    created_at = datetime.strptime(row["created_at"], "%Y-%m-%d %H:%M:%S")
    return {
        "name": row["name"],
        "email": row["email"],
        "member_since": created_at.strftime("%B %Y"),
    }


def _date_range_clause(user_id, date_from, date_to):
    """Build the shared 'WHERE user_id = ? [AND date BETWEEN ? AND ?]' clause and params."""
    if date_from is not None and date_to is not None:
        return "WHERE user_id = ? AND date BETWEEN ? AND ?", (user_id, date_from, date_to)
    return "WHERE user_id = ?", (user_id,)


def get_summary_stats(user_id, date_from=None, date_to=None):
    """Return {'total_spent', 'transaction_count', 'top_category'}."""
    where, params = _date_range_clause(user_id, date_from, date_to)
    conn = get_db()
    try:
        totals = conn.execute(
            f"SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count "
            f"FROM expenses {where}",
            params,
        ).fetchone()

        top = conn.execute(
            f"SELECT category, SUM(amount) AS category_total "
            f"FROM expenses {where} "
            f"GROUP BY category "
            f"ORDER BY category_total DESC, category ASC "
            f"LIMIT 1",
            params,
        ).fetchone()
    finally:
        conn.close()

    return {
        "total_spent": totals["total"],
        "transaction_count": totals["count"],
        "top_category": top["category"] if top is not None else "—",
    }


def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    """Return a list of {'id', 'date', 'description', 'category', 'amount'}, newest-first."""
    where, params = _date_range_clause(user_id, date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            f"SELECT id, date, description, category, amount "
            f"FROM expenses {where} "
            f"ORDER BY date DESC, id DESC "
            f"LIMIT ?",
            (*params, limit),
        ).fetchall()
    finally:
        conn.close()

    return [
        {
            "id": row["id"],
            "date": row["date"],
            "description": row["description"],
            "category": row["category"],
            "amount": row["amount"],
        }
        for row in rows
    ]


def get_category_breakdown(user_id, date_from=None, date_to=None):
    """Return a list of {'name', 'amount', 'pct'} ordered by amount desc.

    pct values are integers that always sum to exactly 100 — any rounding
    remainder is absorbed by the largest category.
    """
    where, params = _date_range_clause(user_id, date_from, date_to)
    conn = get_db()
    try:
        rows = conn.execute(
            f"SELECT category, SUM(amount) AS category_total "
            f"FROM expenses {where} "
            f"GROUP BY category "
            f"ORDER BY category_total DESC, category ASC",
            params,
        ).fetchall()
    finally:
        conn.close()

    if not rows:
        return []

    total = sum(row["category_total"] for row in rows)

    breakdown = [
        {
            "name": row["category"],
            "amount": row["category_total"],
            "pct": round(row["category_total"] / total * 100),
        }
        for row in rows
    ]

    remainder = 100 - sum(entry["pct"] for entry in breakdown)
    if remainder != 0:
        breakdown[0]["pct"] += remainder

    return breakdown


def insert_expense(user_id, amount, category, date, description):
    """Insert a new expense row; returns the new row's id."""
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description),
        )
        conn.commit()
    finally:
        conn.close()
    return cursor.lastrowid


def get_expense_by_id(expense_id, user_id):
    """Return {'id', 'amount', 'category', 'date', 'description'} for the row
    owned by user_id, or None if it doesn't exist or belongs to someone else."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, amount, category, date, description "
            "FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    return {
        "id": row["id"],
        "amount": row["amount"],
        "category": row["category"],
        "date": row["date"],
        "description": row["description"],
    }


def update_expense(expense_id, user_id, amount, category, date, description):
    """Update an expense row scoped to the owning user; a foreign id matches no rows."""
    conn = get_db()
    try:
        conn.execute(
            "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? "
            "WHERE id = ? AND user_id = ?",
            (amount, category, date, description, expense_id, user_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_expense(expense_id, user_id):
    """Delete an expense row scoped to the owning user; a foreign id matches no rows."""
    conn = get_db()
    try:
        conn.execute(
            "DELETE FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        )
        conn.commit()
    finally:
        conn.close()
