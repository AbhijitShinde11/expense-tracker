# Spec: Delete Expense

## Overview
Step 9 lets a logged-in user permanently remove an expense they previously
created. The route `/expenses/<id>/delete` already exists as a GET-only
placeholder returning a plain string; this step upgrades it to a POST-only
handler that deletes the matching row from the `expenses` table. Each
transaction row on the profile page gets a "Delete" action with a
confirmation prompt so the feature is reachable from the UI. Ownership must
be checked on every request — a user must never be able to delete another
user's expense by guessing an id.

## Depends on
- Step 1: Database setup (`expenses` table exists with all required columns)
- Step 3: Login / Logout (`session["user_id"]` is set and checked)
- Step 4 / 5: Profile page exists and lists transactions
- Step 7: Add Expense (`CATEGORIES` list and general route conventions)
- Step 8: Edit Expense (`get_expense_by_id` is reused for the ownership lookup)

## Routes
- `POST /expenses/<id>/delete` — delete the expense — logged-in only, owner only

The existing route accepts GET only; it is changed to accept POST only.
Deleting data must never happen on a GET request (GET requests can be
triggered by link prefetching, crawlers, or browser history replay, which
would cause accidental data loss).

## Database changes
No new tables or columns. The `expenses` table already has all required
columns: `id`, `user_id`, `amount`, `category`, `date`, `description`,
`created_at`.

Query helper changes in `database/queries.py`:
- Add `delete_expense(expense_id, user_id)` — runs
  `DELETE FROM expenses WHERE id = ? AND user_id = ?`, scoping the delete to
  the owning user so it can never remove another user's row.
- Reuse the existing `get_expense_by_id(expense_id, user_id)` (added in Step
  8) to verify ownership before deleting — no new lookup helper needed.

## Templates
- **Create:** none
- **Modify:** `templates/profile.html`
  - Add a "Delete" action next to the existing "Edit" link on each
    transaction row, implemented as a small `<form method="POST"
    action="{{ url_for('delete_expense', id=transaction.id) }}">` containing
    only a submit button (no separate confirmation page)
  - Add a JavaScript confirmation (`onsubmit="return confirm(...)"` or an
    equivalent listener in `static/js/main.js`) so an accidental click can't
    delete data without the user confirming

## Files to change
- `app.py` — replace the GET-only placeholder at `/expenses/<id>/delete`
  with a POST-only handler:
  - Redirect to `/login` if not authenticated
  - Look up the expense with `queries.get_expense_by_id(id, user_id)`; if
    `None`, return a 404 (`abort(404)`)
  - Call `queries.delete_expense(id, user_id)`
  - Flash a confirmation message (e.g. "Expense deleted") and redirect to
    `/profile`
- `database/queries.py` — add `delete_expense`
- `templates/profile.html` — add a "Delete" form/button per transaction row
  with a confirmation prompt

## Files to create
No new files.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only — never string-format values into SQL
- Passwords hashed with werkzeug (unaffected by this step, carried over as a
  standing project rule)
- Foreign keys PRAGMA must be enabled on every connection (already done in
  `get_db()`)
- The route must only accept `POST` — remove `GET` support entirely so
  deletion can never be triggered by a plain link or prefetch
- Unauthenticated `POST /expenses/<id>/delete` must redirect to `/login`
- The delete must be scoped to the logged-in user's `user_id` — requesting
  deletion of another user's expense id must return 404 and must NOT delete
  that row
- Deleting a non-existent id must return 404
- After a successful delete, redirect to `url_for("profile")`
- The delete action in the UI must require an explicit confirmation
  (JavaScript `confirm()` or equivalent) before the form submits
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles
- Currency must always display as ₹ — never £ or $

## Tests to write
File: `tests/test_delete_expense.py`

### Unit tests
| Function | Input | Expected output |
|---|---|---|
| `delete_expense` | valid id, owning `user_id` | row is removed; re-querying `get_expense_by_id` returns `None` |
| `delete_expense` | valid id, a *different* `user_id` | row is NOT removed; re-querying `get_expense_by_id` with the true owner still returns the row |
| `delete_expense` | non-existent id | no error raised; no rows affected |

### Route tests
`POST /expenses/<id>/delete` — unauthenticated:
- Redirects to `/login` (302)
- The expense row is unchanged

`GET /expenses/<id>/delete` — any state:
- Returns 405 (method not allowed), since the route no longer accepts GET

`POST /expenses/<id>/delete` — authenticated, owns the expense:
- Redirects to `/profile` (302)
- The expense no longer appears in `get_recent_transactions` for that user
- Re-fetching the profile page no longer lists that transaction

`POST /expenses/<id>/delete` — authenticated, expense belongs to another user:
- Returns 404
- The other user's row is unchanged in the database

`POST /expenses/<id>/delete` — authenticated, id does not exist:
- Returns 404

## Definition of done
- [ ] Visiting `/expenses/<id>/delete` with GET returns 405, not a plain string
- [ ] Submitting the delete form while logged out redirects to `/login` and does not delete the row
- [ ] Clicking "Delete" on a transaction you own prompts for confirmation before submitting
- [ ] Confirming delete on a transaction you own removes it and redirects to `/profile`, where it no longer appears in the transaction list or category breakdown
- [ ] Attempting to delete another user's expense id (or a non-existent id) returns 404 and leaves all data unchanged
- [ ] No console errors in the browser when deleting an expense from the profile page
