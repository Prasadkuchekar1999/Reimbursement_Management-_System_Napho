# Reimbursement Management System

Employees submit expense claims, and approvers review them, approve them (fully or partially) or reject them, then mark them as paid.

```
Draft → Submitted → Approved / Rejected → Paid
              ▲              │
              └── resubmit ──┘ (after correcting a rejected claim)
```

| Layer    | Tech                                     | Folder      |
|----------|------------------------------------------|-------------|
| Frontend | React 19 + Vite + React Router           | `frontend/` |
| Backend  | Python 3.11, Django 5.2, Django REST Framework | `backend/`  |
| Database | SQLite (`backend/db.sqlite3`)            | —           |

The frontend only talks to the backend through the REST API (`/api/...`). Only the backend touches the database.

---

## Setup

### Option A: Docker (easiest)

You only need Docker Desktop.

```bash
docker compose up --build
```

Open http://localhost:5173. The database is created and the demo data is loaded automatically.

| Command | What it does |
|---|---|
| `docker compose up --build` | Build and start everything |
| `docker compose down` | Stop (keeps your data) |
| `docker compose down -v` | Stop and delete the data (fresh demo data next time) |
| `docker compose exec backend python manage.py test claims` | Run the tests inside the container |

How it works:
- The `backend` container runs Django on port 8000. SQLite is stored in a Docker volume, so the data survives restarts.
- The `frontend` container builds the React app and serves it with nginx on port 5173. nginx forwards `/api` requests to the backend.

### Option B: Run locally without Docker

You need **Python 3.11+** and **Node 18+**.

### 1. Backend (port 8000)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python manage.py migrate
python manage.py seed           # demo users + sample claims
python manage.py runserver
```

### 2. Frontend (port 5173)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite forwards `/api` calls to Django, so no CORS setup is needed.

### 3. Run the tests

```bash
cd backend
python manage.py test claims
```

### Reset the demo data

Delete `backend/db.sqlite3`, then run `migrate` and `seed` again.

---

## Demo walkthrough

Seeded users (login is mocked: you just pick one):

| User        | Role     |
|-------------|----------|
| Asha Sharma | Employee |
| Rahul Verma | Employee |
| Priya Nair  | Approver |
| Vikram Rao  | Approver |

1. **Asha**: create a claim → *Save & submit*.
2. **Priya**: *Pending review* → open the claim. Change the amount from ₹8,000 to ₹6,500 and add a comment → **partial approval**.
3. **Asha**: sees *Partially approved: ₹6,500 of ₹8,000*, the ₹1,500 not approved, and the comment.
4. **Priya**: *Reviewed* tab → *Mark as paid* (pays ₹6,500).
5. Rejection flow: Priya rejects a claim with a reason → Asha clicks *Correct & resubmit* → edits → resubmits. The history shows every step, including the old and new values of each edit.
6. Concurrency: open the same submitted claim as Priya and Vikram in two browsers and act in both. The second one gets *"This claim was changed by someone else"*, and the page reloads.

---

## Data model

```
AppUser 1 ──── * Claim 1 ──── * ClaimEvent
```

**AppUser**: `name, email, role (EMPLOYEE | APPROVER)`. This is a mocked user with no password.

**Claim**

| Field | Purpose |
|---|---|
| `employee` | Owner of the claim |
| `title, description, category, expense_date, amount` | Filled in by the employee. `amount` is the claimed amount in ₹ |
| `status` | DRAFT, SUBMITTED, APPROVED, REJECTED, PAID |
| `version` | Goes up by 1 on every change. Used to detect conflicting updates |
| `submission_count, submitted_at` | How many times it has been submitted, and when |
| `approved_amount` | Set when approved. Less than `amount` means a partial approval |
| `review_comment, reviewed_by, reviewed_at` | The latest review decision |
| `paid_by, paid_at, payment_reference` | Mock payment details |

**ClaimEvent**: the history, one row per action: `action, from_status, to_status, actor, comment, changes, created_at`. For edits, `changes` stores `{field: [old, new]}`. Rows are only ever added, never changed. This gives a complete history of both *changes* and *actions*.

---

## Key design decisions

1. **All business rules are in one file**: [backend/claims/services.py](backend/claims/services.py). The views only read the request and call a service function. Each service function checks the role, then checks the status, then saves the change, then writes a history event.

2. **The state machine is a single dictionary** (`ALLOWED_FROM` in `services.py`). It lists which statuses each action is allowed from. Anything else returns **409 Conflict**:

   | Action  | Allowed from          | Who |
   |---------|-----------------------|-----|
   | edit    | DRAFT, REJECTED       | Owner (employee) |
   | delete  | DRAFT                 | Owner (employee) |
   | submit  | DRAFT, REJECTED       | Owner (employee) |
   | approve | SUBMITTED             | Approver (not the owner) |
   | reject  | SUBMITTED             | Approver (not the owner) |
   | pay     | APPROVED              | Approver |

3. **Optimistic locking for concurrent actions and duplicate requests.** The client sends back the `version` it saw. The update runs as
   `UPDATE claim SET ..., version = version + 1 WHERE id = ? AND version = ?`.
   If 0 rows change, someone else got there first, and the API returns 409 instead of silently overwriting their change. This one mechanism handles two approvers acting at once, double-clicks, and stale browser tabs. SQLite also takes the write lock at the start of each transaction (`transaction_mode=IMMEDIATE`).

4. **Partial approval reuses the APPROVED status.** "Partially approved" just means `approved_amount < amount`. The state machine stays small, and payment always uses `approved_amount`.
   - `0 < approved_amount ≤ amount`. To approve nothing, the approver should reject instead.
   - A comment is **required** when approving less than the claimed amount.
   - On resubmission, the previous review (approved amount and comment) is cleared.

5. **A claim is checked in full every time it is saved**, including as a draft. So a claim is always complete and can be submitted at any time, and there is no separate "validate on submit" step.

6. **Money uses `Decimal`** (2 decimal places), never floats.

7. **Visibility.** Employees only see their own claims. Approvers see every claim except drafts. Another person's claim returns **404**, not 403, so the API doesn't reveal that it exists.

---

## Edge cases handled

| Case | Behaviour |
|---|---|
| Invalid status change (edit a submitted claim, pay a rejected one, approve a paid one…) | 409 with a clear message |
| Wrong role (employee approves, approver creates a claim) | 403 |
| Approver acting on their own claim | 403 |
| Two approvers act on the same claim at once | The first wins; the second gets 409 and the page reloads |
| Double-click on submit / approve / pay | Buttons are disabled while a request runs. A repeated request gets 409 (stale version) |
| "Save & submit": the save works but the submit fails | The form keeps the saved claim, so a retry updates it instead of creating a duplicate |
| Resubmission | Only from REJECTED. `submission_count` goes up and the old review is cleared. Edits are logged with old → new values |
| Wrong amounts | ≤ 0, more than 2 decimals, or above ₹5,00,000 → 400. Approved amount > claimed, or 0 → 400 |
| Missing information | Title, category, date and amount are required. Every missing field is reported at once. Blank or whitespace-only text is rejected. Category "Other" needs a description |
| Future expense date | 400 |
| Reject without a reason / partial approval without a comment | 400 |
| Not logged in, or unknown user id | 401 |
| Viewing someone else's claim | 404 |

---

## API

All endpoints need the `X-User-Id` header, except `/api/users/`.

| Method | Path | Body |
|---|---|---|
| GET | `/api/users/` | — |
| GET | `/api/claims/?tab=pending\|reviewed` | — |
| POST | `/api/claims/` | `title, description, category, expense_date, amount` |
| GET | `/api/claims/{id}/` | — (includes `events`) |
| PUT | `/api/claims/{id}/` | claim fields + `version` |
| DELETE | `/api/claims/{id}/?version=N` | — |
| POST | `/api/claims/{id}/submit/` | `version` |
| POST | `/api/claims/{id}/approve/` | `approved_amount, comment, version` |
| POST | `/api/claims/{id}/reject/` | `comment, version` |
| POST | `/api/claims/{id}/pay/` | `payment_reference?, version` |

Errors come back as `{"detail": "message"}`, or `{"field": ["message"]}` for validation errors.

---

## Tests

[backend/claims/tests.py](backend/claims/tests.py) has 33 API tests covering:
- the full flow and the reject → correct → resubmit flow, including the history
- partial approval: with and without a comment, more than claimed, zero, and the amount paid
- invalid status changes
- permissions and visibility
- validation
- concurrency and duplicate requests

---

## Assumptions

- There is one level of approval, and any approver can review any submitted claim.
- One claim = one expense (no line items). Partial approval applies to the whole claim.
- Currency is INR only. The maximum per claim is ₹5,00,000 (`MAX_CLAIM_AMOUNT` in settings).
- A partial approval is final. An employee who disagrees raises a new claim.
- Only drafts can be deleted. Anything that has been submitted keeps its history.
- "Mark as paid" only records the payment. No money moves.

## Known limitations / future work

- No real authentication. The `X-User-Id` header can be set by anyone, so this setup is for demo use only.
- No receipt or attachment upload.
- No line items, so approvers can't partially approve individual expenses.
- No email or in-app notifications.
- No pagination or search on the claim lists.
- An employee can't withdraw a submitted claim.
- SQLite is fine for a demo. A real deployment would use PostgreSQL.
- There are no frontend unit tests. The business rules are tested on the backend, where they live.

---

## AI usage

I used **Claude Code** (Anthropic) as a coding assistant to:
- break down the assignment into a plan (data model, state machine, edge cases),
- generate the first version of the Django models, services, views and tests, and the React pages,
- run the tests and an end-to-end smoke test against the running servers.

I reviewed the generated code, kept it deliberately simple, and can explain and change any part of it.
