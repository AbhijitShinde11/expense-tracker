"""
Database layer for Spendly.

Raw sqlite3 only — no ORM. All queries are parameterized.
"""

import calendar
import os
import sqlite3
from datetime import date

from werkzeug.security import generate_password_hash

# Resolve expense_tracker.db relative to the project root, regardless of
# the process's current working directory. __file__ is database/db.py,
# so its parent's parent is the project root.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.abspath(os.path.join(BASE_DIR, "..", "expense_tracker.db"))

CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]


def get_db():
    """Open a new connection to expense_tracker.db.

    Foreign key enforcement is OFF by default in SQLite and is not
    persisted in the database file, so PRAGMA foreign_keys must be set
    on every connection, not just once.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables if they don't already exist. Safe to call repeatedly."""
    conn = get_db()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                description TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def seed_db():
    """Insert demo user + sample expenses, once only."""
    conn = get_db()
    try:
        existing = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing > 0:
            return  # already seeded — do nothing

        # Pin the hashing method explicitly: werkzeug's default is
        # "scrypt", which requires hashlib.scrypt — unavailable on Python
        # builds linked against LibreSSL. pbkdf2:sha256 has no such
        # dependency.
        password_hash = generate_password_hash("demo123", method="pbkdf2:sha256")

        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", password_hash),
        )
        user_id = cursor.lastrowid

        today = date.today()
        year, month = today.year, today.month
        last_day_of_month = calendar.monthrange(year, month)[1]

        def day_in_month(day):
            return date(year, month, min(day, last_day_of_month)).isoformat()

        # (amount, category, day-of-month, description)
        # 8 rows, all 7 categories covered, "Food" has 2 rows.
        sample_expenses = [
            (1200.50, "Food", day_in_month(2), "Groceries at supermarket"),
            (45.00, "Transport", day_in_month(4), "Uber ride to work"),
            (89.99, "Bills", day_in_month(5), "Electricity bill"),
            (150.00, "Health", day_in_month(7), "Pharmacy purchase"),
            (35.00, "Entertainment", day_in_month(9), "Movie tickets"),
            (220.75, "Shopping", day_in_month(12), "New running shoes"),
            (60.00, "Food", day_in_month(15), "Dinner with friends"),
            (15.00, "Other", day_in_month(18), "Miscellaneous purchase"),
        ]

        conn.executemany(
            """
            INSERT INTO expenses (user_id, amount, category, date, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (user_id, amount, category, exp_date, description)
                for amount, category, exp_date, description in sample_expenses
            ],
        )
        conn.commit()
    finally:
        conn.close()
