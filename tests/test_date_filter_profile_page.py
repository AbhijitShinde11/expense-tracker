"""
Tests for Step 6: Date Filter for Profile Page.

Spec: .claude/specs/06-date-filter-profile-page.md

These tests exercise `GET /profile` purely through its public query-string
contract (`date_from` / `date_to`), never by reading app.py's or
queries.py's implementation. Fixtures reuse the app/client/seed patterns
already established in tests/conftest.py and tests/test_backend_connection.py.

Design notes:
- `blank_client` logs in as a brand-new, zero-expense user so each test can
  insert exactly the expenses it needs via `insert_expense`, independent of
  the (today-relative) seeded demo data.
- The spec leaves the exact day-level boundary of "Last 3 Months" / "Last 6
  Months" unspecified beyond "a window ending today". Rather than assume an
  implementation-specific boundary formula, those tests only assert that a
  date clearly inside the window is included and a date clearly outside it
  is excluded — this is true under any reasonable interpretation of the
  spec and won't produce a false failure on a correct implementation.
- "This Month" has an unambiguous spec definition (current calendar month),
  so its boundary is asserted exactly.
- The `profile-stat-value` / `profile-stat-card` structure and the preset
  anchor tags are the stable, pre-existing (Step 4/5) page contract that
  this step's spec explicitly says must NOT change structurally — only the
  data fed into it changes — so relying on those hooks for assertions does
  not count as reading this step's filter implementation.
"""

import calendar
import re
from datetime import date, timedelta

import pytest
from flask import url_for

from database import db as db_module


# --------------------------------------------------------------------- #
# Fixtures                                                                #
# --------------------------------------------------------------------- #

@pytest.fixture
def insert_expense(app):
    """Factory to insert an expense row directly (bypassing routes), so
    filter tests can control exactly which expenses exist and when."""

    def _insert(user_id, amount, category, expense_date, description="Test expense"):
        conn = db_module.get_db()
        try:
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, amount, category, expense_date, description),
            )
            conn.commit()
        finally:
            conn.close()

    return _insert


@pytest.fixture
def blank_client(client, new_user_id):
    """A logged-in test client for a brand-new user with zero expenses."""
    with client.session_transaction() as sess:
        sess["user_id"] = new_user_id
        sess["user_name"] = "No Expenses"
    return client


# --------------------------------------------------------------------- #
# Helpers                                                                 #
# --------------------------------------------------------------------- #

TODAY = date.today()


def _inr(value):
    return f"₹{value:,.2f}"


def _shift_months(d, months_back):
    """Return `d` shifted `months_back` calendar months into the past,
    clamping the day to the target month's length.

    Used only to build unambiguous fixture dates ("clearly inside" /
    "clearly outside" a window) — never to assert an exact preset
    boundary, since the spec doesn't pin that down precisely.
    """
    total = d.year * 12 + (d.month - 1) - months_back
    year, month = divmod(total, 12)
    month += 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(d.day, last_day))


def _stat_values(html):
    """Extract [total_spent, transaction_count, top_category] display
    strings from the (structurally stable, pre-existing) summary cards."""
    values = re.findall(r'class="profile-stat-value">\s*([^<]*?)\s*</div>', html)
    assert len(values) >= 3, "Expected three summary stat cards on /profile"
    return values


def _preset_anchor(html, label):
    match = re.search(rf"<a[^>]*>\s*{re.escape(label)}\s*</a>", html)
    assert match is not None, f"Could not find a preset link labeled {label!r}"
    return match.group(0)


def _anchor_class(anchor_html):
    match = re.search(r'class="([^"]*)"', anchor_html)
    return match.group(1) if match else ""


def _anchor_href(anchor_html):
    match = re.search(r'href="([^"]*)"', anchor_html)
    return match.group(1) if match else ""


# --------------------------------------------------------------------- #
# Auth guard                                                              #
# --------------------------------------------------------------------- #

def test_profile_with_filter_params_still_requires_login(client):
    """Auth guard must apply before any filter parsing happens."""
    response = client.get(
        "/profile", query_string={"date_from": "2026-01-01", "date_to": "2026-01-31"}
    )
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


# --------------------------------------------------------------------- #
# No filter -> unfiltered (Step 5 parity)                                 #
# --------------------------------------------------------------------- #

def test_no_query_params_shows_all_expenses_unfiltered(blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 100.00, "Food", TODAY.isoformat(), "Recent lunch")
    insert_expense(new_user_id, 50.00, "Transport", _shift_months(TODAY, 8).isoformat(), "Old cab ride")

    response = blank_client.get("/profile")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Recent lunch" in body
    assert "Old cab ride" in body

    total, count, _ = _stat_values(body)
    assert total == _inr(150.00)
    assert count == "2"


# --------------------------------------------------------------------- #
# Presets                                                                  #
# --------------------------------------------------------------------- #

def test_this_month_preset_filters_to_current_calendar_month(blank_client, new_user_id, insert_expense):
    this_month_start = TODAY.replace(day=1)
    last_month_end = this_month_start - timedelta(days=1)

    insert_expense(new_user_id, 200.00, "Food", TODAY.isoformat(), "This month lunch")
    insert_expense(new_user_id, 75.00, "Bills", last_month_end.isoformat(), "Last month bill")

    response = blank_client.get(
        "/profile",
        query_string={"date_from": this_month_start.isoformat(), "date_to": TODAY.isoformat()},
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "This month lunch" in body
    assert "Last month bill" not in body

    total, count, _ = _stat_values(body)
    assert total == _inr(200.00)
    assert count == "1"


def test_last_3_months_preset_filters_within_window(blank_client, new_user_id, insert_expense):
    inside = _shift_months(TODAY, 1)   # clearly within any reasonable 3-month window
    outside = _shift_months(TODAY, 5)  # clearly outside a 3-month window

    insert_expense(new_user_id, 300.00, "Shopping", inside.isoformat(), "Inside 3mo window")
    insert_expense(new_user_id, 40.00, "Other", outside.isoformat(), "Outside 3mo window")

    date_from = _shift_months(TODAY, 2).replace(day=1)  # mirrors a "last 3 months" preset link
    response = blank_client.get(
        "/profile",
        query_string={"date_from": date_from.isoformat(), "date_to": TODAY.isoformat()},
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Inside 3mo window" in body
    assert "Outside 3mo window" not in body


def test_last_6_months_preset_filters_within_window(blank_client, new_user_id, insert_expense):
    inside = _shift_months(TODAY, 3)   # clearly within any reasonable 6-month window
    outside = _shift_months(TODAY, 8)  # clearly outside a 6-month window

    insert_expense(new_user_id, 500.00, "Health", inside.isoformat(), "Inside 6mo window")
    insert_expense(new_user_id, 20.00, "Other", outside.isoformat(), "Outside 6mo window")

    date_from = _shift_months(TODAY, 5).replace(day=1)  # mirrors a "last 6 months" preset link
    response = blank_client.get(
        "/profile",
        query_string={"date_from": date_from.isoformat(), "date_to": TODAY.isoformat()},
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Inside 6mo window" in body
    assert "Outside 6mo window" not in body


def test_all_time_preset_link_is_clean_url_and_shows_everything(app, blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 60.00, "Food", TODAY.isoformat(), "Recent")
    insert_expense(new_user_id, 90.00, "Bills", _shift_months(TODAY, 10).isoformat(), "Ancient")

    # Load a filtered view first so we can inspect the "All Time" link on it.
    filtered = blank_client.get(
        "/profile",
        query_string={"date_from": TODAY.replace(day=1).isoformat(), "date_to": TODAY.isoformat()},
    )
    filtered_body = filtered.get_data(as_text=True)
    all_time_anchor = _preset_anchor(filtered_body, "All Time")
    href = _anchor_href(all_time_anchor)

    with app.test_request_context():
        expected_href = url_for("profile")

    assert href == expected_href, "The 'All Time' link must be a clean /profile URL with no query params"
    assert "?" not in href

    # Actually following it must show everything again.
    response = blank_client.get("/profile")
    body = response.get_data(as_text=True)
    assert "Recent" in body
    assert "Ancient" in body

    total, count, _ = _stat_values(body)
    assert total == _inr(150.00)
    assert count == "2"


# --------------------------------------------------------------------- #
# Custom date range                                                        #
# --------------------------------------------------------------------- #

def test_custom_date_range_filters_all_three_sections(blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 100.00, "Food", "2025-03-10", "March expense")
    insert_expense(new_user_id, 200.00, "Bills", "2025-06-15", "June expense")
    insert_expense(new_user_id, 300.00, "Shopping", "2025-09-20", "September expense")

    response = blank_client.get(
        "/profile", query_string={"date_from": "2025-05-01", "date_to": "2025-07-31"}
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200

    # Recent transactions section
    assert "June expense" in body
    assert "March expense" not in body
    assert "September expense" not in body

    # Summary stats section
    total, count, top_category = _stat_values(body)
    assert total == _inr(200.00)
    assert count == "1"
    assert top_category == "Bills"

    # Category breakdown section — only the in-range category appears
    assert "Bills" in body
    assert "Food" not in body
    assert "Shopping" not in body


def test_invalid_range_start_after_end_flashes_error_and_falls_back(blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 111.00, "Food", "2025-01-05", "January expense")
    insert_expense(new_user_id, 222.00, "Bills", "2025-08-05", "August expense")

    response = blank_client.get(
        "/profile", query_string={"date_from": "2025-08-05", "date_to": "2025-01-05"}
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Start date must be before end date." in body

    # Falls back to the unfiltered view.
    assert "January expense" in body
    assert "August expense" in body
    total, count, _ = _stat_values(body)
    assert total == _inr(333.00)
    assert count == "2"


@pytest.mark.parametrize(
    "date_from, date_to",
    [
        ("not-a-date", "2025-12-31"),
        ("2025-01-01", "also-not-a-date"),
        ("banana", "banana"),
        ("2025-13-40", "2025-12-31"),  # syntactically invalid calendar date
        ("'; DROP TABLE expenses; --", "2025-12-31"),  # injection-shaped garbage
    ],
)
def test_malformed_date_params_do_not_crash_and_fall_back_to_unfiltered(
    blank_client, new_user_id, insert_expense, date_from, date_to
):
    insert_expense(new_user_id, 50.00, "Food", "2025-02-01", "Feb expense")
    insert_expense(new_user_id, 75.00, "Transport", "2025-11-01", "Nov expense")

    response = blank_client.get(
        "/profile", query_string={"date_from": date_from, "date_to": date_to}
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Feb expense" in body
    assert "Nov expense" in body


def test_sql_injection_attempt_in_date_param_does_not_break_db(blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 20.00, "Food", "2025-05-01", "Safe expense")

    malicious = "2025-01-01'; DROP TABLE expenses; --"
    response = blank_client.get(
        "/profile", query_string={"date_from": malicious, "date_to": "2025-12-31"}
    )
    assert response.status_code == 200

    conn = db_module.get_db()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM expenses WHERE user_id = ?", (new_user_id,)
        ).fetchone()
    finally:
        conn.close()
    assert row["n"] == 1, "The expenses table must survive an injection-shaped date param"


# --------------------------------------------------------------------- #
# Active state reflected back to the template                             #
# --------------------------------------------------------------------- #

def test_active_preset_is_visually_distinguished_from_inactive_presets(blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 10.00, "Food", TODAY.isoformat(), "Today expense")

    this_month_start = TODAY.replace(day=1)
    response = blank_client.get(
        "/profile",
        query_string={"date_from": this_month_start.isoformat(), "date_to": TODAY.isoformat()},
    )
    body = response.get_data(as_text=True)
    assert response.status_code == 200

    active_class = _anchor_class(_preset_anchor(body, "This Month"))
    assert active_class, "Expected the active preset link to carry a CSS class reflecting its state"

    for label in ("Last 3 Months", "Last 6 Months", "All Time"):
        inactive_class = _anchor_class(_preset_anchor(body, label))
        assert inactive_class != active_class, (
            f"The active preset ('This Month') should be visually distinguished from {label!r}"
        )


def test_custom_range_values_are_reflected_back_into_form_inputs(blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 10.00, "Food", "2025-03-01", "March expense")

    response = blank_client.get(
        "/profile", query_string={"date_from": "2025-03-01", "date_to": "2025-03-31"}
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'value="2025-03-01"' in body
    assert 'value="2025-03-31"' in body


# --------------------------------------------------------------------- #
# Currency + zero-state                                                   #
# --------------------------------------------------------------------- #

def test_inr_symbol_present_regardless_of_active_filter(blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 1234.56, "Shopping", TODAY.isoformat(), "Filtered item")

    query_strings = (
        {},
        {"date_from": TODAY.replace(day=1).isoformat(), "date_to": TODAY.isoformat()},
        {"date_from": "garbage", "date_to": "garbage"},
    )
    for qs in query_strings:
        response = blank_client.get("/profile", query_string=qs)
        body = response.get_data(as_text=True)
        assert response.status_code == 200
        assert "₹" in body
        assert "$" not in body and "£" not in body


def test_no_expenses_in_selected_range_shows_zero_state(blank_client, new_user_id, insert_expense):
    insert_expense(new_user_id, 500.00, "Food", "2020-01-01", "Way in the past")

    response = blank_client.get(
        "/profile", query_string={"date_from": "2030-01-01", "date_to": "2030-01-31"}
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    total, count, top_category = _stat_values(body)
    assert total == _inr(0)
    assert count == "0"
    assert top_category == "—"  # em dash placeholder, per Step 5's no-data contract
    assert "Way in the past" not in body
