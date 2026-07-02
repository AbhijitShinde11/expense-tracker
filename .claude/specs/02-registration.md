# Spec: Registration

## Overview
This step wires up the `/register` route so visitors can actually create a Spendly account. The database layer (Step 1) already provides a `users` table and a working `get_db()`; this step adds the server-side logic to validate the registration form, hash the password, insert the new user, and route the visitor to sign in. Registration does not log the user in automatically — session/login handling is out of scope for this step and will be implemented separately.

## Depends on
- Step 1 (db_setup) — `database/db.py` must provide a working `get_db()` with the `users` table already created. This is confirmed done.

## Routes
- `POST /register` — accept the registration form (`name`, `email`, `password`), validate, hash the password, insert the user, and redirect to `/login` on success — public
- `GET /register` — unchanged, continues to just `render_template("register.html")` (now also renders an `error` message when redirected back after a failed submission)

## Database changes
No database changes. `users` table (id, name, email, password_hash, created_at) already exists via `database/db.py`.

## Templates
- **Create:** none
- **Modify:** none — `templates/register.html` already POSTs to `/register` with `name`/`email`/`password` and already renders `{% if error %}`, so no template changes are needed

## Files to change
- `app.py` — replace the `GET`-only `/register` route with one that accepts `GET` and `POST`, validates input, inserts the user via `get_db()`, and handles errors

## Files to create
None.

## New dependencies
No new dependencies. Use `werkzeug.security.generate_password_hash` (already a project dependency, already used in `database/db.py`).

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (`generate_password_hash(..., method="pbkdf2:sha256")`, matching the method already used in `database/db.py`)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Validate server-side even though the form has HTML5 `required`/`type="email"` attributes — those can be bypassed
- Required validations:
  - `name`, `email`, `password` must all be non-empty
  - `password` must be at least 8 characters (matches the "Min. 8 characters" placeholder already in `register.html`)
  - `email` must not already exist in `users` — catch the `UNIQUE` constraint (via `sqlite3.IntegrityError` or a pre-check `SELECT`) and re-render `register.html` with `error="Email already registered"`
- On any validation failure, re-render `register.html` with an appropriate `error` message and HTTP 200 (do not redirect on failure, so the user's input context — aside from the password — isn't lost from the page)
- On success, insert the user with a hashed password and `redirect(url_for("login"))`

## Definition of done
- [ ] Submitting `/register` with a valid unique name/email/password creates a new row in `users` with a hashed (not plaintext) password
- [ ] After a successful submission, the browser is redirected to `/login`
- [ ] Submitting `/register` with an email already in `users` re-renders `register.html` showing "Email already registered" and does not create a duplicate row
- [ ] Submitting `/register` with a password under 8 characters re-renders `register.html` with a validation error and does not create a user
- [ ] Submitting `/register` with any of `name`/`email`/`password` empty (e.g. via a direct POST bypassing HTML5 validation) re-renders `register.html` with a validation error and does not create a user
- [ ] `GET /register` still renders the form normally with no error
- [ ] The app starts with `python app.py` without errors and existing routes (`/`, `/login`, `/terms`, `/privacy`) are unaffected
