import pytest

from database import db as db_module
import app as app_module


@pytest.fixture
def app(monkeypatch, tmp_path):
    """Flask app wired to an isolated, seeded, temporary SQLite DB."""
    test_db_path = tmp_path / "test_expense_tracker.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(test_db_path))

    flask_app = app_module.app
    flask_app.config.update(TESTING=True)

    with flask_app.app_context():
        db_module.init_db()
        db_module.seed_db()

    yield flask_app


@pytest.fixture
def seed_user_id(app):
    """The id of the seeded demo user (demo@spendly.com)."""
    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT id FROM users WHERE email = ?", ("demo@spendly.com",)
        ).fetchone()
    finally:
        conn.close()
    return row["id"]


@pytest.fixture
def new_user_id(app):
    """A freshly-created user with zero expenses."""
    conn = db_module.get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("No Expenses", "noexpenses@example.com", "not-a-real-hash"),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


@pytest.fixture
def auth_client(client, seed_user_id):
    """Test client logged in as the seeded demo user."""
    with client.session_transaction() as sess:
        sess["user_id"] = seed_user_id
        sess["user_name"] = "Demo User"
    return client
