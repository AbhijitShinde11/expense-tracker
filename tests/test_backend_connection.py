import pytest

from database import db as db_module
from database import queries


# -------------------- get_user_by_id -------------------- #

def test_get_user_by_id_valid(app, seed_user_id):
    user = queries.get_user_by_id(seed_user_id)
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    month, year = user["member_since"].split()
    assert year.isdigit()


def test_get_user_by_id_missing(app):
    assert queries.get_user_by_id(999999) is None


# -------------------- get_summary_stats -------------------- #

def test_get_summary_stats_with_expenses(app, seed_user_id):
    stats = queries.get_summary_stats(seed_user_id)
    assert stats["total_spent"] == pytest.approx(1816.24)
    assert stats["transaction_count"] == 8
    assert stats["top_category"] == "Food"


def test_get_summary_stats_no_expenses(app, new_user_id):
    assert queries.get_summary_stats(new_user_id) == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": "—",
    }


# -------------------- get_recent_transactions -------------------- #

def test_get_recent_transactions_with_expenses(app, seed_user_id):
    txns = queries.get_recent_transactions(seed_user_id)
    assert len(txns) == 8
    dates = [t["date"] for t in txns]
    assert dates == sorted(dates, reverse=True)
    for key in ("date", "description", "category", "amount"):
        assert key in txns[0]


def test_get_recent_transactions_no_expenses(app, new_user_id):
    assert queries.get_recent_transactions(new_user_id) == []


# -------------------- get_category_breakdown -------------------- #

def test_get_category_breakdown_with_expenses(app, seed_user_id):
    breakdown = queries.get_category_breakdown(seed_user_id)
    amounts = [entry["amount"] for entry in breakdown]
    assert amounts == sorted(amounts, reverse=True)
    assert breakdown[0]["name"] == "Food"
    assert all(isinstance(entry["pct"], int) for entry in breakdown)
    assert sum(entry["pct"] for entry in breakdown) == 100


def test_get_category_breakdown_no_expenses(app, new_user_id):
    assert queries.get_category_breakdown(new_user_id) == []


# -------------------- GET /profile -------------------- #

def test_profile_requires_login(client):
    response = client.get("/profile")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_profile_authenticated_shows_real_data(auth_client):
    response = auth_client.get("/profile")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Demo User" in body
    assert "demo@spendly.com" in body
    assert "₹" in body
    assert "$" not in body and "£" not in body
    assert "₹1,816.24" in body
    assert "Food" in body


def test_profile_transactions_newest_first(auth_client, seed_user_id):
    conn = db_module.get_db()
    try:
        rows = conn.execute(
            "SELECT description FROM expenses WHERE user_id = ? "
            "ORDER BY date DESC, id DESC",
            (seed_user_id,),
        ).fetchall()
    finally:
        conn.close()
    expected_order = [row["description"] for row in rows]

    body = auth_client.get("/profile").get_data(as_text=True)
    positions = [body.index(desc) for desc in expected_order]
    assert positions == sorted(positions)


def test_profile_category_breakdown_has_all_categories(auth_client):
    body = auth_client.get("/profile").get_data(as_text=True)
    for category in (
        "Food", "Transport", "Bills", "Health",
        "Entertainment", "Shopping", "Other",
    ):
        assert category in body


def test_profile_new_user_zero_state(client, new_user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = new_user_id
    response = client.get("/profile")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "₹0.00" in body
