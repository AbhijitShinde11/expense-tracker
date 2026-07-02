# Spec: Login and Logout

## Overview
This step wires up session-based authentication so a registered user can actually sign in and out of Spendly. `/login` currently only renders the form on `GET`; this step adds `POST` handling that verifies email/password against the `users` table and starts a Flask session. `/logout` is currently a placeholder string; this step clears the session and sends the user back to the landing page. The nav bar in `base.html` is updated to reflect session state (Sign in/Get started vs. a Logout link) so there's a way to actually log out through the UI. Protecting routes with a "must be logged in" requirement is out of scope here — `/profile` and the `/expenses/*` routes stay as-is and will get access control in their own steps (Step 4 onward).

## Depends on
- Step 1 (db_setup) — `database/db.py` must provide a working `get_db()` with the `users` table already created. Confirmed done.
- Step 2 (registration) — `users` rows with hashed passwords must exist to log in against. Confirmed done.

## Routes
- `POST /login` — accept `email`/`password`, verify against `users`, start a session, redirect to `/profile` on success — public
- `GET /login` — unchanged, continues to `render_template("login.html")` (now also renders an `error` message when re-rendered after a failed submission)
- `GET /logout` — clear the session and redirect to `/` (landing page) — logged-in (safe to call while logged out too; it's a no-op clear)

## Database changes
No database changes. `users` table (id, name, email, password_hash, created_at) already exists via `database/db.py`.

## Templates
- **Create:** none
- **Modify:**
  - `templates/login.html` — none needed; it already POSTs to `/login` with `email`/`password` and already renders `{% if error %}`
  - `templates/base.html` — nav links become conditional on `session`: show "Sign in" / "Get started" when logged out (current behavior), show the user's name and a "Logout" link (pointing to `{{ url_for('logout') }}`) when logged in

## Files to change
- `app.py` —
  - set `app.secret_key` (required for Flask sessions to work at all)
  - replace the `GET`-only `/login` route with one that accepts `GET` and `POST`, verifies credentials, and starts a session
  - replace the placeholder `/logout` route with one that clears the session and redirects to `/`
- `templates/base.html` — make the nav-links block conditional on session state

## Files to create
None.

## New dependencies
No new dependencies. Flask's built-in `session` (via `flask.session`) and `werkzeug.security.check_password_hash` (pairs with the existing `generate_password_hash` usage) cover everything needed.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug — verify with `check_password_hash`, never compare plaintext
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Validate server-side even though the form has HTML5 `required`/`type="email"` attributes — those can be bypassed
- Required validations for `POST /login`:
  - `email` and `password` must both be non-empty
  - look up the user by `email`; if no row matches, or `check_password_hash` fails, re-render `login.html` with a single generic error (e.g. "Invalid email or password") — do not reveal whether the email exists, to avoid leaking which emails are registered
- On successful login, store at minimum `session["user_id"]` (and `session["user_name"]` for display in the nav) — do not store the password or password hash in the session
- On any validation/auth failure, re-render `login.html` with the `error` message and HTTP 200 (do not redirect on failure)
- On success, `redirect(url_for("profile"))`
- `/logout` must call `session.clear()` before redirecting, regardless of whether a session currently exists
- `base.html` nav must not error out for anonymous visitors — guard with `{% if session.user_id %}` (or equivalent) rather than assuming the key exists

## Definition of done
- [ ] Submitting `/login` with a correct email/password for a seeded or registered user redirects to `/profile` and sets a session cookie
- [ ] Submitting `/login` with a correct email but wrong password re-renders `login.html` with an "Invalid email or password" error and does not set a session
- [ ] Submitting `/login` with an email not in `users` re-renders `login.html` with the same generic "Invalid email or password" error (no distinction from a wrong-password case)
- [ ] Submitting `/login` with an empty email or password re-renders `login.html` with a validation error
- [ ] After logging in, the nav bar shows a Logout link instead of "Sign in"/"Get started"
- [ ] Visiting `/logout` while logged in clears the session and redirects to `/`, after which the nav bar reverts to "Sign in"/"Get started"
- [ ] Visiting `/logout` while already logged out does not error and redirects to `/`
- [ ] `GET /login` still renders the form normally with no error
- [ ] The app starts with `python app.py` without errors and existing routes (`/`, `/register`, `/terms`, `/privacy`) are unaffected
