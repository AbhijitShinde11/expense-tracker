from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import get_db, init_db, seed_db

app = Flask(__name__)
# NOTE: hardcoded for this learning project; a real app would load this from an environment variable.
app.secret_key = "dev-secret-key-change-in-production"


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


@app.route("/profile")
def profile():
    if session.get("user_id") is None:
        return redirect(url_for("login"))

    # Step 4: UI layout only, with hardcoded data — real queries land in Step 5.
    user = {
        "initials": "DU",
        "name": "Demo User",
        "email": "demo@spendly.com",
        "member_since": "12 Jan 2025",
    }

    stats = {
        "total_spent": "₹18,240.00",
        "transaction_count": 34,
        "top_category": "Food",
    }

    transactions = [
        {"date": "29 Jun 2026", "description": "Groceries at supermarket", "category": "Food", "amount": "₹1,200.50"},
        {"date": "27 Jun 2026", "description": "Uber ride to work", "category": "Transport", "amount": "₹245.00"},
        {"date": "25 Jun 2026", "description": "Electricity bill", "category": "Bills", "amount": "₹1,890.00"},
        {"date": "22 Jun 2026", "description": "Movie tickets", "category": "Entertainment", "amount": "₹650.00"},
        {"date": "20 Jun 2026", "description": "Pharmacy purchase", "category": "Health", "amount": "₹340.00"},
    ]

    category_breakdown = [
        {"category": "Food", "total": "₹6,420.00"},
        {"category": "Bills", "total": "₹4,180.00"},
        {"category": "Shopping", "total": "₹3,050.00"},
        {"category": "Transport", "total": "₹2,210.00"},
        {"category": "Entertainment", "total": "₹1,340.00"},
        {"category": "Health", "total": "₹690.00"},
        {"category": "Other", "total": "₹350.00"},
    ]

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        transactions=transactions,
        category_breakdown=category_breakdown,
    )


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    with app.app_context():
        init_db()
        seed_db()
    app.run(debug=True, port=5001)
