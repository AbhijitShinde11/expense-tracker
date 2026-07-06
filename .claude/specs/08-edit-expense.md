# Spec: Edit Expense

## Overview
Step 8 lets a logged-in user edit an expense they previously created. The route
`/expenses/<id>/edit` already exists as a GET-only placeholder returning a plain
string; this step upgrades it to a full GET + POST handler that loads the
existing expense into a form, validates edits with the same rules used for
adding an expense, and updates the `expenses` row in place. Each transaction row
on the profile page gets an "Edit" link so the feature is reachable from the UI.
Ownership must be checked on every request — a user must never be able to view
or modify another user's expense by guessing an id.

## Depends on
- Step 1: Database setup (`expenses` table exists with all required columns)
- Step 3: Login / Logout (`session["user_id"]` is set and checked)
- Step 4 / 5: Profile page exists and lists transactions
- Step 7: Add Expense (`validate_expense_form`, `add_expense.html` structure, and
  the `CATEGORIES` list are reused/mirrored for this feature)

## Routes
- `GET /expenses/<id>/edit` — render the edit form pre-filled with the existing expense — logged-in only, owner only
- `POST /expenses/<id>/edit` — validate and update the expense — logged-in only, owner only

## Database changes
No new tables or columns. The `expenses` table already has all required columns:
`id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`.

Query helper changes in `database/queries.py`:
- Add `get_expense_by_id(expense_id, user_id)` — returns
  `{'id', 'amount', 'category', 'date', 'description'}` for the row matching
  both `id` and `user_id`, or `None` if it doesn't exist or belongs to a
  different user.
- Add `update_expense(expense_id, user_id, amount, category, date, description)` —
  runs `UPDATE expenses SET ... WHERE id = ? AND user_id = ?`, scoping the
  update to the owning user so it can never affect another user's row.
- Modify `get_recent_transactions` to also select and return `id` for each row,
  so `profile.html` can link to `/expenses/<id>/edit`.

## Templates
- **Create:** `templates/edit_expense.html`
  - Extends `base.html`
  - Same field set and markup pattern as `add_expense.html`: `amount`,
    `category` (`<select>` of the 7 fixed categories), `date`, `description`
  - Form values are pre-filled from the loaded expense on GET, and from
    resubmitted form values on a validation error
  - `<form method="POST" action="{{ url_for('edit_expense', id=expense.id) }}">`
  - Submit button ("Save Changes") and a cancel link back to `/profile`
  - Display an error message when validation fails, re-populating previously
    submitted values
- **Modify:** `templates/profile.html`
  - Add an "Edit" link/button on each row of the transaction table pointing to
    `{{ url_for('edit_expense', id=transaction.id) }}`

## Files to change
- `app.py` — replace the GET-only placeholder at `/expenses/<id>/edit` with a
  GET+POST handler:
  - Redirect to `/login` if not authenticated
  - Look up the expense with `queries.get_expense_by_id(id, user_id)`; if
    `None`, return a 404 (`abort(404)`)
  - GET: render `edit_expense.html` with the loaded expense
  - POST: read form fields, validate with the same rules as `add_expense`
    (extract the shared logic into the existing `validate_expense_form`
    helper — no duplication), call `queries.update_expense`, redirect to
    `/profile`
- `database/queries.py` — add `get_expense_by_id`, add `update_expense`, modify
  `get_recent_transactions` to include `id` in each returned row
- `templates/profile.html` — add "Edit" link per transaction row

## Files to create
- `templates/edit_expense.html` — the edit-expense form template

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` only via `get_db()`
- Parameterised queries only — never string-format values into SQL
- Foreign keys PRAGMA must be enabled on every connection (already done in `get_db()`)
- Unauthenticated access to both GET and POST `/expenses/<id>/edit` must redirect to `/login`
- Every lookup and update must be scoped to the logged-in user's `user_id` —
  requesting or editing another user's expense id must return 404, never leak
  or modify the row
- Validation rules for POST (identical to Step 7's `add_expense`):
  - `amount`: required, must be a positive number greater than 0 (parse with `float()`; catch `ValueError`)
  - `category`: required, must be one of the 7 fixed categories (reject anything else)
  - `date`: required, must be a valid `YYYY-MM-DD` date (parse with `datetime.strptime`)
  - `description`: optional; strip whitespace; store `None` if blank
  - On any validation error, re-render the form with the error message and the previously submitted values pre-filled
- After a successful update, redirect to `url_for("profile")` — do NOT render the form again
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- No inline styles
- Currency must always display as ₹ — never £ or $

## Tests to write
File: `tests/test_edit_expense.py`

### Unit tests
| Function | Input | Expected output |
|---|---|---|
| `get_expense_by_id` | existing id, owning `user_id` | returns dict with matching `id`, `amount`, `category`, `date`, `description` |
| `get_expense_by_id` | existing id, a *different* `user_id` | returns `None` |
| `get_expense_by_id` | non-existent id | returns `None` |
| `update_expense` | valid id, owning `user_id`, new `amount=99.0`, `category="Bills"`, `date="2026-04-01"`, `description="Rent"` | row updated; re-querying returns the new values |
| `update_expense` | valid id, a *different* `user_id` | row is not modified |
| `update_expense` | `description=None` | row updated with `description` stored as `NULL` |

### Route tests
`GET /expenses/<id>/edit` — unauthenticated:
- Redirects to `/login` (302)

`GET /expenses/<id>/edit` — authenticated, owns the expense:
- Returns 200
- Response body contains a `<form` with `method` POST
- Response body contains the existing amount/category/date/description pre-filled

`GET /expenses/<id>/edit` — authenticated, expense belongs to another user:
- Returns 404

`GET /expenses/<id>/edit` — authenticated, id does not exist:
- Returns 404

`POST /expenses/<id>/edit` — unauthenticated:
- Redirects to `/login` (302)

`POST /expenses/<id>/edit` — authenticated, owns the expense, valid data:
- Redirects to `/profile` (302)
- The expense row in the database reflects the new values

`POST /expenses/<id>/edit` — authenticated, expense belongs to another user:
- Returns 404
- The other user's row is unchanged

`POST /expenses/<id>/edit` — authenticated, missing amount:
- Returns 200 (re-renders form)
- Response body contains an error message
- The row in the database is unchanged

`POST /expenses/<id>/edit` — authenticated, amount = 0:
- Returns 200 (re-renders form)
- Response body contains an error message

`POST /expenses/<id>/edit` — authenticated, non-numeric amount:
- Returns 200 (re-renders form)
- Response body contains an error message

`POST /expenses/<id>/edit` — authenticated, invalid category (not in fixed list):
- Returns 200 (re-renders form)
- Response body contains an error message

`POST /expenses/<id>/edit` — authenticated, invalid date string:
- Returns 200 (re-renders form)
- Response body contains an error message

`POST /expenses/<id>/edit` — authenticated, description cleared to blank:
- Redirects to `/profile` (302)
- Row updated with `description = NULL`

## Definition of done
- [ ] Visiting `/expenses/<id>/edit` while logged out redirects to `/login`
- [ ] Visiting `/expenses/<id>/edit` for an expense you own shows a form pre-filled with its current amount, category, date, and description
- [ ] Visiting `/expenses/<id>/edit` for an expense you don't own (or that doesn't exist) returns a 404
- [ ] Submitting valid changes redirects to `/profile` and the updated values appear in the transaction list
- [ ] Submitting with a missing, zero, or non-numeric amount re-renders the form with an error and previously entered values retained
- [ ] Submitting with an invalid category re-renders the form with an error
- [ ] Submitting with an invalid date re-renders the form with an error
- [ ] Clearing the description saves the expense with no description (no error)
- [ ] The "Edit" link on each transaction row in the profile page navigates to that expense's edit form
