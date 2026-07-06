"""
Tests for Step 9: Delete Expense.

Spec: .claude/specs/09-delete-expense.md

Covers the `delete_expense` query helper and the `POST` `/expenses/<id>/delete`
route: auth guard, ownership scoping (404 for another user's expense or a
nonexistent id), and that GET is no longer allowed on the route. Fixtures
reuse the app/client/seed patterns already established in tests/conftest.py.
"""

from database import db as db_module
from database import queries


# -------------------- delete_expense (unit) -------------------- #

def test_delete_expense_removes_row_for_owner(app, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    queries.delete_expense(expense_id, seed_user_id)

    assert queries.get_expense_by_id(expense_id, seed_user_id) is None


def test_delete_expense_does_not_remove_other_users_row(app, seed_user_id, new_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    queries.delete_expense(expense_id, new_user_id)

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row is not None
    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"


def test_delete_expense_nonexistent_id_is_noop(app, seed_user_id):
    queries.delete_expense(999999, seed_user_id)


# -------------------- POST /expenses/<id>/delete -------------------- #

def test_post_delete_expense_requires_login(client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = client.post(f"/expenses/{expense_id}/delete")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row is not None


def test_post_delete_expense_valid_redirects_and_removes_row(auth_client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/delete")

    assert response.status_code == 302
    assert "/profile" in response.headers["Location"]

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row is None

    profile_response = auth_client.get("/profile")
    assert "Lunch" not in profile_response.get_data(as_text=True)


def test_post_delete_expense_other_users_expense_returns_404_and_unchanged(auth_client, new_user_id):
    expense_id = queries.insert_expense(
        new_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.post(f"/expenses/{expense_id}/delete")

    assert response.status_code == 404

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    finally:
        conn.close()

    assert row is not None
    assert row["amount"] == 50.0
    assert row["category"] == "Food"
    assert row["date"] == "2026-03-20"
    assert row["description"] == "Lunch"


def test_post_delete_expense_nonexistent_id_returns_404(auth_client):
    response = auth_client.post("/expenses/999999/delete")
    assert response.status_code == 404


# -------------------- GET /expenses/<id>/delete -------------------- #

def test_get_delete_expense_not_allowed(auth_client, seed_user_id):
    expense_id = queries.insert_expense(
        seed_user_id, 50.0, "Food", "2026-03-20", "Lunch"
    )

    response = auth_client.get(f"/expenses/{expense_id}/delete")
    assert response.status_code == 405
