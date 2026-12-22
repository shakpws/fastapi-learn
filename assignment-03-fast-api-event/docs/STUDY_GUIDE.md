# Study guide for the assessment

## Request flow

1. A client sends an HTTP request to a route in main.py.
2. FastAPI validates the input using a Pydantic schema.
3. For protected routes, require_admin checks the JWT.
4. The route receives an async database session through Depends(get_db).
5. A service in services.py reads or writes SQLAlchemy models.
6. The service commits changes or raises a readable HTTPException.
7. FastAPI serializes the result using the response schema.

## What each file does

- db.py: uses create_async_engine with asyncpg, creates a session factory, and
  yields a session per HTTP request. The context manager closes it even on errors.
- models.py: maps Python classes to PostgreSQL tables. An event has many
  registrations through the event_id foreign key. The unique constraint
  prevents the same email from registering twice for an event.
- schemas.py: Pydantic models define what the API accepts and returns. Field
  rules stop blank titles, invalid dates, missing fields and non-positive
  capacity; EmailStr checks format and the validator lowercases the email.
- services.py: contains business logic, not endpoint declarations. Queries
  return data, updates use commit and refresh, and conflict rules raise 409.
- auth.py: verifies Argon2 password hashes and signs time-limited HS256 JWTs.
  The bearer dependency verifies signature, expiry and administrator identity.
- config.py: reads private values from environment variables or .env.
- main.py: initializes the database at startup and defines documented endpoints.
  Routes delegate the work to services or auth.
- tests/test_api.py: tests the HTTP API with a real isolated PostgreSQL database.
  Test cases exercise successful requests and error paths.

## Key lines to understand

- `await db.scalar(select(Event).where(Event.id == event_id))`: runs an
  asynchronous query and returns one value (or None).
- `db.add(event)`: adds a new ORM object to the session.
- `await db.commit()`: commits a transaction so data persists.
- `await db.refresh(event)`: reloads the database-generated fields.
- `select(Event).with_for_update()`: PostgreSQL locks the event row for the
  current transaction. Another registration for that event waits until commit
  or rollback. This prevents two requests from both reserving the final seat.
- `model_dump()`: converts validated request data into a Python dictionary.
- `Depends(...)`: FastAPI resolves reusable dependencies such as DB access
  or JWT checks.
- `Field(gt=0, strict=True)`: capacity must be a positive integer.
- `UniqueConstraint("event_id", "email")`: database-level duplicate protection.
- `async def` and `await`: permit other work while network/database I/O waits.

## Practice viva questions

1. Why PostgreSQL instead of a Python list? Data persists outside the API
   process and the database enforces constraints and transaction guarantees.
2. What is the difference between 404 and 409? 404 means the resource is
   missing; 409 means it exists but the requested operation conflicts with rules.
3. Why use 422? FastAPI reports invalid request data before business logic runs.
4. Why use 201 and 204? 201 means a resource was created; 204 means successful
   deletion with no response body.
5. Why hash passwords? A hash can be verified without storing the plain password.
6. Why do we not put a JWT signing key in Git? Anyone who obtains the signing key
   can forge tokens.
7. Why is the registration email normalized? Case differences must not bypass
   the duplicate rule.
8. Why use a database unique constraint as well as a service check? A database
   constraint protects stored data even if another code path inserts a duplicate.
9. Why use row locking? Without it, concurrent requests can read the same count
   and both take a single remaining seat.
10. What happens when an event is deleted? The foreign key's ON DELETE CASCADE
    deletes child registrations; both are included in one database transaction.
11. Why is GET events public but listing attendees private? Attendee email
    addresses are personal information.
12. Why a dedicated test database? Tests reset tables and must not delete live data.

Try modifying a validation rule and writing an additional test. Explain the
change in your own words during your demo.
