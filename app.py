import math
from datetime import date, datetime

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import CATEGORIES, get_db, init_db, seed_db
from database import queries

app = Flask(__name__)
# NOTE: hardcoded for this learning project; a real app would load this from an environment variable.
app.secret_key = "dev-secret-key-change-in-production"


@app.template_filter("inr")
def format_inr(value):
    return f"₹{value:,.2f}"


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not name or not email or not password:
        return render_template("register.html", error="All fields are required")

    if len(password) < 8:
        return render_template(
            "register.html", error="Password must be at least 8 characters"
        )

    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing is not None:
            return render_template(
                "register.html", error="Email already registered"
            )

        password_hash = generate_password_hash(password, method="pbkdf2:sha256")
        conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, password_hash),
        )
        conn.commit()
    finally:
        conn.close()

    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not email or not password:
        return render_template("login.html", error="Email and password are required")

    conn = get_db()
    try:
        user = conn.execute(
            "SELECT id, name, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
    finally:
        conn.close()

    if user is None or not check_password_hash(user["password_hash"], password):
        return render_template("login.html", error="Invalid email or password")

    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


def parse_date_range(args):
    """Read/validate date_from and date_to from request.args.

    Returns (date_from, date_to) as ISO strings, or (None, None) if either
    param is absent, malformed, or the range is backwards. Flashes a
    user-visible message only for malformed/backwards input — not for the
    plain "no filter applied" case of both params being absent.
    """
    raw_from = args.get("date_from")
    raw_to = args.get("date_to")

    if not raw_from and not raw_to:
        return None, None

    if not raw_from or not raw_to:
        flash("Please provide both a start and end date.")
        return None, None

    try:
        parsed_from = datetime.strptime(raw_from, "%Y-%m-%d").date()
        parsed_to = datetime.strptime(raw_to, "%Y-%m-%d").date()
    except ValueError:
        flash("Enter valid dates in YYYY-MM-DD format.")
        return None, None

    if parsed_from > parsed_to:
        flash("Start date must be before end date.")
        return None, None

    return raw_from, raw_to


def months_back(today, n):
    """First day of the month n months before today, wrapping across years."""
    m = today.month - n
    y = today.year + (m - 1) // 12
    m = (m - 1) % 12 + 1
    return today.replace(year=y, month=m, day=1)


def compute_date_presets():
    today = date.today()
    return {
        "this_month": (today.replace(day=1).isoformat(), today.isoformat()),
        "last_3_months": (months_back(today, 2).isoformat(), today.isoformat()),
        "last_6_months": (months_back(today, 5).isoformat(), today.isoformat()),
    }


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("login"))

    user = queries.get_user_by_id(user_id)
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    user["initials"] = "".join(part[0] for part in user["name"].split()[:2]).upper()

    date_from, date_to = parse_date_range(request.args)
    presets = compute_date_presets()

    stats = queries.get_summary_stats(user_id, date_from=date_from, date_to=date_to)
    transactions = queries.get_recent_transactions(user_id, date_from=date_from, date_to=date_to)
    category_breakdown = queries.get_category_breakdown(user_id, date_from=date_from, date_to=date_to)

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        category_breakdown=category_breakdown,
        presets=presets,
        active_from=date_from,
        active_to=date_to,
    )


def validate_expense_form(form):
    """Validate submitted add-expense fields; return an error message, or None if valid."""
    if not form["amount"]:
        return "Amount is required"
    try:
        amount = float(form["amount"])
    except ValueError:
        return "Amount must be a number"
    if not math.isfinite(amount) or amount <= 0:
        return "Amount must be greater than 0"

    if form["category"] not in CATEGORIES:
        return "Please select a valid category"

    if not form["date"]:
        return "Date is required"
    try:
        datetime.strptime(form["date"], "%Y-%m-%d")
    except ValueError:
        return "Enter a valid date in YYYY-MM-DD format"

    return None


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("login"))

    context = {"categories": CATEGORIES, "today": date.today().isoformat()}

    if request.method == "GET":
        return render_template("add_expense.html", **context)

    form = {
        "amount": request.form.get("amount", "").strip(),
        "category": request.form.get("category", "").strip(),
        "date": request.form.get("date", "").strip(),
        "description": request.form.get("description", "").strip(),
    }

    error = validate_expense_form(form)
    if error is not None:
        return render_template("add_expense.html", **context, form=form, error=error)

    description = form["description"] or None

    queries.insert_expense(
        user_id, float(form["amount"]), form["category"], form["date"], description
    )

    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("login"))

    expense = queries.get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    context = {"categories": CATEGORIES, "expense": expense}

    if request.method == "GET":
        return render_template("edit_expense.html", **context)

    form = {
        "amount": request.form.get("amount", "").strip(),
        "category": request.form.get("category", "").strip(),
        "date": request.form.get("date", "").strip(),
        "description": request.form.get("description", "").strip(),
    }

    error = validate_expense_form(form)
    if error is not None:
        return render_template("edit_expense.html", **context, form=form, error=error)

    description = form["description"] or None

    queries.update_expense(
        id, user_id, float(form["amount"]), form["category"], form["date"], description
    )

    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("login"))

    expense = queries.get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    queries.delete_expense(id, user_id)
    flash("Expense deleted")

    return redirect(url_for("profile"))


if __name__ == "__main__":
    with app.app_context():
        init_db()
        seed_db()
    app.run(debug=True, port=5001)
