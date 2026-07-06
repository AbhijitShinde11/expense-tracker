"""
Tests for Step 8: Edit Expense.

Spec: .claude/specs/08-edit-expense.md

Covers the `get_expense_by_id`/`update_expense` query helpers and the
`GET`/`POST` `/expenses/<id>/edit` route: auth guard on both methods,
ownership scoping (404 for another user's expense or a nonexistent id),
server-side validation of amount/category/date, and that invalid submissions
re-render the form with the user's previously typed values intact. Fixtures
reuse the app/client/seed patterns already established in tests/conftest.py.
"""

import pytest

from database import db as db_module
from database import queries


# -------------------- get_expense_by_id (unit) -------------------- #

def test_get_expense_by_id_returns_row_for_owner(app, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    expense = queries.get_expense_by_id(expense_id, seed_user_id)

    assert expense == {
        "id": expense_id,
        "amount": 50.0,
        "category": "Food",
        "date": "2026-03-20",
        "description": "Lunch",
    }


def test_get_expense_by_id_returns_none_for_different_user(app, seed_user_id, new_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    assert queries.get_expense_by_id(expense_id, new_user_id) is None


def test_get_expense_by_id_returns_none_for_nonexistent_id(app, seed_user_id):
    assert queries.get_expense_by_id(999999, seed_user_id) is None


# -------------------- update_expense (unit) -------------------- #

def test_update_expense_updates_row_for_owner(app, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    queries.update_expense(
        expense_id, seed_user_id, 99.0, "Bills", "2026-04-01", "Rent"
    )

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["amount"] == 99.0
    assert row["category"] == "Bills"
    assert row["date"] == "2026-04-01"
    assert row["description"] == "Rent"


def test_update_expense_does_not_modify_other_users_row(app, seed_user_id, new_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    queries.update_expense(
        expense_id, new_user_id, 99.0, "Bills", "2026-04-01", "Rent"
    )

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"


def test_update_expense_description_none_stored_as_null(app, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    queries.update_expense(
        expense_id, seed_user_id, 10.0, "Other", "2026-04-02", None
    )

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT description FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["description"] is None


# -------------------- GET /expenses/<id>/edit -------------------- #

def test_get_edit_expense_requires_login(client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = client.get(f"/expenses/{expense_id}/edit")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_get_edit_expense_shows_form_prefilled(auth_client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.get(f"/expenses/{expense_id}/edit")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "<form" in body
    assert 'value="50.0"' in body
    assert 'value="Food" selected' in body
    assert 'value="2026-03-20"' in body
    assert 'value="Lunch"' in body


def test_get_edit_expense_other_users_expense_returns_404(auth_client, new_user_id):
    expense_id = queries.insert_expense(
        new_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.get(f"/expenses/{expense_id}/edit")
    assert response.status_code == 404


def test_get_edit_expense_nonexistent_id_returns_404(auth_client):
    response = auth_client.get("/expenses/999999/edit")
    assert response.status_code == 404


# -------------------- POST /expenses/<id>/edit -------------------- #

def test_post_edit_expense_requires_login(client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = client.post(f"/expenses/{expense_id}/edit", data={
        "amount": "99.0",
        "category": "Bills",
        "date": "2026-04-01",
        "description": "Rent",
    })
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_post_edit_expense_valid_redirects_and_updates_db(auth_client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/edit", data={
        "amount": "99.0",
        "category": "Bills",
        "date": "2026-04-01",
        "description": "Rent",
    })

    assert response.status_code == 302
    assert "/profile" in response.headers["Location"]

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["amount"] == 99.0
    assert row["category"] == "Bills"
    assert row["date"] == "2026-04-01"
    assert row["description"] == "Rent"


def test_post_edit_expense_other_users_expense_returns_404_and_unchanged(auth_client, new_user_id):
    expense_id = queries.insert_expense(
        new_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/edit", data={
        "amount": "99.0",
        "category": "Bills",
        "date": "2026-04-01",
        "description": "Rent",
    })

    assert response.status_code == 404

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"


@pytest.mark.parametrize("amount", ["", "0", "-5", "abc"])
def test_post_edit_expense_invalid_amount_rerenders_with_error(auth_client, seed_user_id, amount):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/edit", data={
        "amount": amount,
        "category": "Food",
        "date": "2026-03-20",
        "description": "Lunch",
    })
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "<form" in body
    assert "auth-error" in body

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT amount FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["amount"] == 50.0


def test_post_edit_expense_invalid_category_rerenders_with_error(auth_client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/edit", data={
        "amount": "50.0",
        "category": "Bogus",
        "date": "2026-03-20",
        "description": "Lunch",
    })
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "auth-error" in body


@pytest.mark.parametrize("bad_date", ["", "not-a-date"])
def test_post_edit_expense_invalid_date_rerenders_with_error(auth_client, seed_user_id, bad_date):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/edit", data={
        "amount": "50.0",
        "category": "Food",
        "date": bad_date,
        "description": "Lunch",
    })
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "auth-error" in body


def test_post_edit_expense_blank_description_saves_with_null(auth_client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/edit", data={
        "amount": "50.0",
        "category": "Food",
        "date": "2026-03-20",
        "description": "",
    })

    assert response.status_code == 302
    assert "/profile" in response.headers["Location"]

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT description FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row["description"] is None


def test_post_edit_expense_invalid_input_retains_previous_values(auth_client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/edit", data={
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
