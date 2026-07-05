"""
Tests for Step 7: Add Expense.

Spec: .claude/specs/07-add-expense.md

Covers the `insert_expense` query helper and the `GET`/`POST` `/expenses/add`
route: auth guard on both methods, the category dropdown's fixed option set,
server-side validation of amount/category/date, and that invalid submissions
re-render the form with the user's previously typed values intact. Fixtures
reuse the app/client/seed patterns already established in tests/conftest.py.
"""

import pytest

from database import db as db_module
from database import queries


# -------------------- insert_expense (unit) -------------------- #

def test_insert_expense_valid_row(app, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["user_id"] == seed_user_id
    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"


def test_insert_expense_description_none_stored_as_null(app, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 25.0, "Transport", "2026-03-21", None
    )

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT description FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["description"] is None


# -------------------- GET /expenses/add -------------------- #

def test_get_add_expense_requires_login(client):
    response = client.get("/expenses/add")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_get_add_expense_authenticated_shows_form(auth_client):
    response = auth_client.get("/expenses/add")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "<form" in body
    assert "<select" in body
    for category in db_module.CATEGORIES:
        assert category in body


def test_get_add_expense_category_select_has_exact_seven_options(auth_client):
    response = auth_client.get("/expenses/add")
    body = response.get_data(as_text=True)

    assert body.count("<option") == 7


# -------------------- POST /expenses/add -------------------- #

def test_post_add_expense_requires_login(client):
    response = client.post("/expenses/add", data={
        "amount": "50.0",
        "category": "Food",
        "date": "2026-03-20",
        "description": "Lunch",
    })
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_post_add_expense_valid_redirects_to_profile(auth_client, seed_user_id):
    response = auth_client.post("/expenses/add", data={
        "amount": "50.0",
        "category": "Food",
        "date": "2026-03-20",
        "description": "Lunch",
    })

    assert response.status_code == 302
    assert "/profile" in response.headers["Location"]

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? AND description = ?",
            (seed_user_id, "Lunch"),
        ).fetchone()
    finally:
        conn.close()

    assert row is not None
    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"


@pytest.mark.parametrize("amount", ["", "0", "-5", "abc"])
def test_post_add_expense_invalid_amount_rerenders_with_error(auth_client, amount):
    response = auth_client.post("/expenses/add", data={
        "amount": amount,
        "category": "Food",
        "date": "2026-03-20",
        "description": "Lunch",
    })
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "<form" in body
    assert "auth-error" in body


def test_post_add_expense_invalid_category_rerenders_with_error(auth_client):
    response = auth_client.post("/expenses/add", data={
        "amount": "50.0",
        "category": "Bogus",
        "date": "2026-03-20",
        "description": "Lunch",
    })
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "auth-error" in body


@pytest.mark.parametrize("bad_date", ["", "not-a-date"])
def test_post_add_expense_invalid_date_rerenders_with_error(auth_client, bad_date):
    response = auth_client.post("/expenses/add", data={
        "amount": "50.0",
        "category": "Food",
        "date": bad_date,
        "description": "Lunch",
    })
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "auth-error" in body


def test_post_add_expense_no_description_saves_with_null(auth_client, seed_user_id):
    response = auth_client.post("/expenses/add", data={
        "amount": "12.5",
        "category": "Other",
        "date": "2026-03-22",
    })

    assert response.status_code == 302
    assert "/profile" in response.headers["Location"]

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT description FROM expenses WHERE user_id = ? AND amount = ?",
            (seed_user_id, 12.5),
        ).fetchone()
    finally:
        conn.close()

    assert row["description"] is None


def test_post_add_expense_invalid_input_retains_previous_values(auth_client):
    response = auth_client.post("/expenses/add", data={
        "amount": "",
        "category": "Health",
        "date": "2026-01-15",
        "description": "Kept me",
    })
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Kept me" in body
    assert "2026-01-15" in body
    assert 'value="Health" selected' in body
