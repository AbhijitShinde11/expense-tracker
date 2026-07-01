# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

"Spendly" is a Flask expense-tracker web app built as a step-by-step learning project. The codebase is an intentional **scaffold**: templates, routes, and static assets exist, but core functionality (database layer, auth, expense CRUD) is left as placeholders for the student to implement incrementally. Route handlers and `database/db.py` contain comments like `# Students will implement these` / `# Students will write this file in Step 1` marking unfinished work — check these before assuming a feature is missing vs. not yet built.

## Commands

```bash
# Activate the existing virtualenv (Python 3.9)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the dev server (http://localhost:5001, debug mode on)
python app.py

# Run tests (pytest + pytest-flask are installed; no test files exist yet)
pytest
```

There is no build step, linter, or frontend bundler — templates and static assets are served directly by Flask.

## Architecture

- **`app.py`** — single-file Flask app containing all routes. No blueprints/factory pattern; new routes are added directly here.
  - Implemented: `/`, `/register`, `/login`, `/terms`, `/privacy` (all just `render_template`).
  - Placeholder stubs (return a plain string, not yet wired to templates/DB): `/logout`, `/profile`, `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete`.
- **`database/db.py`** — intended to hold `get_db()` (SQLite connection with `row_factory` and foreign keys enabled), `init_db()` (create tables with `CREATE TABLE IF NOT EXISTS`), and `seed_db()` (sample data). Not yet implemented — this is the first thing a "Step 1" task will fill in. The SQLite file (`expense_tracker.db`) is gitignored.
- **`templates/`** — Jinja2 templates, all extending `templates/base.html` (nav, footer, `{% block title/head/content/scripts %}`). Auth forms (`login.html`, `register.html`) already POST to `/login` and `/register` with `name`/`email`/`password` fields and render an `{% if error %}` block — the backend just needs to handle the POST and pass `error` into the template context.
- **`static/css/style.css`** — single stylesheet for the whole app (landing page + auth pages were consolidated into this file; `landing.css` is an empty legacy leftover, not actually linked from `base.html`).
- **`static/js/main.js`** — currently empty; JS is added here as features require it.
- No ORM — the project is meant to use raw `sqlite3` via `database/db.py`, not SQLAlchemy.
