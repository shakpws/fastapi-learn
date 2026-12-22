# Corporate Event Management API

A FastAPI backend for organizing corporate events and registering attendees.
Data is stored in PostgreSQL using SQLAlchemy 2.0 asynchronous sessions.

This project follows the supplied Assignment 03 grading rubric (which labels
the project Assignment 01). The full assignment PDF was not supplied.

## Features

- Full event CRUD and attendee registration, listing and cancellation.
- Duplicate-email prevention, maximum capacity and missing-event checks.
- PostgreSQL primary keys, foreign keys, unique and check constraints.
- Pydantic request and response schemas and correct HTTP statuses.
- Public event browsing and registration; admin-only event management,
  attendee listing and cancellation.
- Pagination, case-insensitive title search, date filtering, JWT authentication,
  Argon2 password hashing and asynchronous database access.
- Swagger UI at `/docs`; API integration and business-rule tests with pytest.

## Project structure

```text
corporate-event-api/
├── main.py           # API endpoints and startup
├── db.py             # Async engine, sessions, base model
├── models.py         # PostgreSQL table definitions
├── schemas.py        # Input validation and response schemas
├── services.py       # CRUD and registration business logic
├── auth.py           # Password verification and JWT authorization
├── config.py         # Environment settings
├── scripts/
│   ├── setup_env.py  # Generate secrets and local configuration
│   └── demo_requests.py
├── tests/
│   └── test_api.py
├── docs/
│   ├── test-results.txt
│   ├── api-output.json
│   ├── DEMO_GUIDE.md
│   ├── STUDY_GUIDE.md
│   ├── AI_USAGE.md
│   └── screenshots/
├── static/swagger/  # Local Swagger UI 5 distribution and license
├── requirements.txt
├── .env.example
└── .gitignore
```

## 1. Setup on Windows (VS Code)

Install Python 3.11+ (tested with 3.12), Git, PostgreSQL and pgAdmin.
Extract the ZIP and open the `corporate-event-api` folder in VS Code.
In Terminal > New Terminal (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, use `cmd.exe` and
`.venv\Scripts\activate.bat` or use
`.\.venv\Scripts\python.exe` instead of `python` throughout.

## 2. Create the PostgreSQL databases

In pgAdmin, open Query Tool connected to the built-in `postgres` database.
Run the following three statements separately. Replace the example password
with your own strong database password.

```sql
CREATE ROLE event_admin LOGIN PASSWORD 'replace_with_your_password';
CREATE DATABASE event_api OWNER event_admin;
CREATE DATABASE event_api_test OWNER event_admin;
```

The first database is for normal use. The second one is specifically for
tests, which reset the project tables. Never point tests at real data.

Run the configuration script:

```powershell
python scripts/setup_env.py
```

When asked for the application URL, enter (replace the password):

```text
postgresql+asyncpg://event_admin:YOUR_DB_PASSWORD@localhost:5432/event_api
```

For the test URL, use:

```text
postgresql+asyncpg://event_admin:YOUR_DB_PASSWORD@localhost:5432/event_api_test
```

Use a URL-encoded password if it contains special URL characters. Enter
an administrator username (default admin) and a new administrator password
of at least 12 characters. This script hashes your admin password and generates
a random JWT signing key in a private, git-ignored `.env` file.
The administrator login is separate from the database login.

## 3. Start the API

```powershell
python -m uvicorn main:app --reload
```

Open **http://127.0.0.1:8000/docs** in your web browser. On first startup the API
creates the two tables automatically. No separate frontend is required.

## 4. Test the API in Swagger

1. Open POST `/login` > Try it out. Enter the username and administrator
   password you configured. Execute the request.
2. Copy only the returned `access_token`.
3. Click **Authorize**, paste the JWT (do not type the word Bearer), then
   authorize and close the dialog.
4. Open POST `/events`, click Try it out, and use this JSON:

```json
{
  "title": "Python Workshop",
  "description": "Learn FastAPI and PostgreSQL",
  "date": "2027-02-20",
  "location": "Lahore",
  "max_capacity": 2
}
```

5. Execute; record the returned event ID. Use that ID for the remaining endpoints.
6. Register an attendee:

```json
{
  "name": "Ali Khan",
  "email": "ali@example.com"
}
```

The second registration using Ali's email returns 409. Register a second
unique attendee, then attempt a third to demonstrate the capacity check.
Follow [the demo guide](docs/DEMO_GUIDE.md) for the complete flow, including
updates, filters, deletion and screenshots.

## API endpoints

| Method | URL | Successful status | Access |
| --- | --- | --- | --- |
| POST | /login | 200 | Public |
| POST | /events | 201 | Admin |
| GET | /events | 200 | Public |
| GET | /events/{event_id} | 200 | Public |
| PUT | /events/{event_id} | 200 | Admin |
| DELETE | /events/{event_id} | 204 | Admin |
| POST | /events/{event_id}/registrations | 201 | Public |
| GET | /events/{event_id}/registrations | 200 | Admin |
| DELETE | /registrations/{registration_id} | 204 | Admin |

`GET /events?skip=0&limit=10&title=python&date=2027-02-20` applies combined
filters. `GET /events/1/registrations?skip=0&limit=10` paginates attendees.
Both list endpoints default to 10 items and permit at most 100 per request.

Status codes: 200 successful read/update/login; 201 created; 204 deleted with
no body; 401 invalid/missing credentials; 404 absent resource; 409 conflict;
422 validation failure.

## 5. Run pytest

With PostgreSQL running and `TEST_DATABASE_URL` configured in `.env`:

```powershell
python -m pytest -v
```

The test database name must end in `_test`. Tests drop only the project tables
in that database and recreate them between test cases. 27 tests were executed
against PostgreSQL 16.2 in the development environment. See
[the test log](docs/test-results.txt). The environment reported two
deprecation warnings from test dependencies, not test failures.

To generate your own live HTTP response transcript (with the server running):

```powershell
python scripts/demo_requests.py
```

## 6. Push your repository to GitHub

The ZIP includes a local Git repository with AI-assisted feature commits
already merged into `main`. Review the code and make your own meaningful
commits before submitting. Do not claim that the generated commits were
authored independently.

Create an **empty public repository** on GitHub named `corporate-event-api`
(no README or license initialization), then run these commands in the project:

```powershell
git branch
git log --oneline --graph --all
git status
git remote add origin https://github.com/YOUR_USERNAME/corporate-event-api.git
git push -u origin main
git push origin --all
```

If you want to make your own improvements using a feature branch:

```powershell
git checkout -b feature/my-improvements
# Edit, run and test the code, then:
git add .
git commit -m "Improve event validation and documentation"
git checkout main
git merge --no-ff feature/my-improvements
git push origin --all
```

Submit the public URL. Confirm that `.env` is not tracked:
`git ls-files .env` should produce no output.

## Design decisions and limitations

- The rubric does not explicitly name attendee fields. This implementation
  uses name and email, with one registration per normalized email per event.
- Event dates are calendar dates (YYYY-MM-DD); the rubric does not require
  times, time zones or rejection of past dates.
- PUT requires all event fields (full replacement). Capacity reductions below
  existing registrations are rejected.
- Only the configured administrator can manage events and view/delete attendee
  records; public visitors can browse events and register.
- Deleting an event also deletes its registrations through a foreign key.
- The event row is locked inside a transaction for registration, update and
  cancellation. This makes the capacity check safe against two concurrent
  registration requests for the same final seat.
- This is an educational API. The single administrator is configured in an
  environment file instead of a user-management system. Production would require
  HTTPS, migrations, rate limiting, monitoring, and a more complete auth and
  privacy strategy. Swagger UI 5.36.0 assets are bundled for local/offline use with their license.
- The full assignment brief was not provided. Compare the implementation with
  it before submission, particularly any additional required fields.
