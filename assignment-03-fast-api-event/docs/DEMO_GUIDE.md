# Demo and Swagger screenshot checklist

The instructor requires a demonstration video. Record your own screen while
explaining the project in your own words; a script alone is not a video.

## Suggested 6–9 minute recording

1. Introduce the corporate event management problem and explain the API purpose.
2. Show the folders in VS Code. Walk through db.py, models.py, schemas.py,
   services.py, auth.py, config.py and main.py.
3. Show PostgreSQL in pgAdmin (hide credentials). Start Uvicorn and open
   http://127.0.0.1:8000/docs.
4. Show the JWT login endpoint; copy the token into Swagger Authorize.
   Avoid recording real passwords, authentication tokens or database URLs.
5. Test all nine operations and the key errors using the table below.
6. Show the two tables in pgAdmin to prove the data persists in PostgreSQL.
7. Run pytest and explain the duplicate, capacity and concurrent last-seat tests.
8. Show your GitHub repository, branches, merge history and README.

## Swagger test flow

Use a clean demo database or create a new event each time. Actual IDs depend on
the database. After event creation, substitute that event ID in every request.

| Step | Operation | Input / action | Expected |
| --- | --- | --- | --- |
| 1 | POST /login | Local admin credentials | 200 |
| 2 | POST /events | Python Workshop, date 2027-02-20, cap 2 | 201 |
| 3 | GET /events | skip=0, limit=10, title=python | 200 |
| 4 | GET /events/{id} | Created ID | 200 |
| 5 | PUT /events/{id} | Full body, revised description | 200 |
| 6 | POST /events/{id}/registrations | Ali, ali@example.com | 201 |
| 7 | Repeat same registration | Ali again | 409 |
| 8 | POST registration | Sara, sara@example.com | 201 |
| 9 | POST registration | Ahmed, ahmed@example.com | 409 full |
| 10 | GET /events/{id}/registrations | skip=0, limit=10 | 200 |
| 11 | DELETE /registrations/{id} | Ali's registration ID | 204 |
| 12 | POST registration | Ahmed again | 201; freed place |
| 13 | DELETE /events/{id} | Event ID | 204 |
| 14 | GET /events/{id} | Same deleted ID | 404 |
| 15 | POST /events | Blank title with other valid fields | 422 |
| 16 | Log out from Authorize and POST /events | Valid body, no token | 401 |

For each operation, click Try it out, fill in the parameters/body, Execute, and
capture a screenshot of the endpoint name, response code and response body.
On Windows use Win+Shift+S. Save screenshots in docs/screenshots with clear
filenames such as 02-create-event.png. Use only fictional attendee names and
addresses. Redact your real credentials and JWT from screenshots.

## Submission reminders

- Public GitHub URL and feature branches merged to main.
- README.md and requirements.txt.
- Swagger screenshots of actual tests for all endpoints.
- AI_USAGE.md and original AI prompts/chat history as required.
- Your own recorded demo video (mandatory).
- Upload any additional materials explicitly requested by the full PDF.
