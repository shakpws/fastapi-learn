"""API integration tests against a separate, disposable PostgreSQL database."""

import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

import jwt
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from sqlalchemy.engine import make_url

from config import Settings
from db import Base, make_engine
from main import create_app

PASSWORD = "Test-only-pass-123"
EVENT = {
    "title": "Python Workshop", "description": "Learn FastAPI",
    "date": "2027-02-20", "location": "Lahore", "max_capacity": 2,
}
ATTENDEE = {"name": "Ali Khan", "email": "ali@example.com"}


@pytest.fixture(scope="session")
def settings():
    """Use a dedicated test database; never reset the regular event database."""
    load_dotenv()
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.exit("Set TEST_DATABASE_URL to a disposable PostgreSQL database.")
    parsed = make_url(url)
    if not parsed.database or not parsed.database.endswith("_test"):
        pytest.exit("For safety, the database name must end with _test.")
    main_url = os.getenv("DATABASE_URL")
    if main_url and make_url(main_url) == parsed:
        pytest.exit("Test and application database URLs must be different.")
    return Settings(url, "admin", PasswordHash.recommended().hash(PASSWORD),
                    token_urlsafe(48))


async def reset_tables(settings):
    """Drop only this project's two tables in the explicitly designated test DB."""
    engine = make_engine(settings.database_url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
    finally:
        await engine.dispose()


@pytest.fixture
def client(settings):
    """Start with an empty database and dispose of the API after each test."""
    asyncio.run(reset_tables(settings))
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def headers(client):
    """Log in using test credentials and return a bearer authorization header."""
    response = client.post("/login", json={"username": "admin", "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def create_event(client, headers, **changes):
    """Helper for creating a test event and returning its JSON representation."""
    response = client.post("/events", json={**EVENT, **changes}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_login(client, headers):
    """A valid token is issued; an incorrect password is rejected."""
    assert headers["Authorization"].startswith("Bearer ")
    response = client.post("/login", json={"username": "admin", "password": "wrong"})
    assert response.status_code == 401


def test_auth_required(client):
    """All event mutations and private attendee data require admin access."""
    assert client.post("/events", json=EVENT).status_code == 401
    assert client.put("/events/1", json=EVENT).status_code == 401
    assert client.delete("/events/1").status_code == 401
    assert client.get("/events/1/registrations").status_code == 401
    assert client.delete("/registrations/1").status_code == 401
    assert client.get("/events").status_code == 200


def test_invalid_and_expired_token(client, settings):
    """Forged and expired tokens are both rejected."""
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {"sub": "admin", "iat": now - timedelta(minutes=10),
         "exp": now - timedelta(minutes=1)},
        settings.jwt_secret_key, algorithm="HS256",
    )
    for token in ("invalid-token", expired):
        assert client.post(
            "/events", json=EVENT, headers={"Authorization": f"Bearer {token}"}
        ).status_code == 401


def test_create_and_get_event(client, headers):
    """Event data is persisted and publicly readable by ID."""
    event = create_event(client, headers)
    assert event["id"] > 0
    assert all(event[key] == value for key, value in EVENT.items())
    response = client.get(f"/events/{event['id']}")
    assert response.status_code == 200
    assert response.json() == event


def test_list_search_filter_and_pagination(client, headers):
    """Case-insensitive title, exact date and skip/limit work together."""
    first = create_event(client, headers)
    second = create_event(client, headers, title="Advanced Python")
    create_event(client, headers, title="Python Online", date="2027-02-21")
    create_event(client, headers, title="Design Meeting")
    response = client.get("/events", params={"title": "pYtHoN", "date": EVENT["date"],
                                             "skip": 1, "limit": 1})
    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [second["id"]]
    response = client.get("/events", params={"limit": 1})
    assert response.json()[0]["id"] == first["id"]
    assert client.get("/events", params={"skip": -1}).status_code == 422
    assert client.get("/events", params={"limit": 101}).status_code == 422
    assert client.get("/events", params={"date": "bad-date"}).status_code == 422


def test_update_event(client, headers):
    """PUT replaces the event fields."""
    event = create_event(client, headers)
    body = {**EVENT, "title": "Updated Workshop", "max_capacity": 10}
    response = client.put(f"/events/{event['id']}", json=body, headers=headers)
    assert response.status_code == 200
    assert response.json()["title"] == body["title"]
    assert response.json()["max_capacity"] == 10


def test_delete_event_and_cascade(client, headers):
    """DELETE returns 204 and cascades to attendee registrations."""
    event = create_event(client, headers)
    event_url = f"/events/{event['id']}"
    registration = client.post(event_url + "/registrations", json=ATTENDEE).json()
    response = client.delete(event_url, headers=headers)
    assert response.status_code == 204 and response.content == b""
    assert client.get(event_url).status_code == 404
    assert client.delete(
        f"/registrations/{registration['id']}", headers=headers
    ).status_code == 404


def test_missing_event_and_registration(client, headers):
    """Non-existent resources return 404 for every applicable operation."""
    assert client.get("/events/999").status_code == 404
    assert client.put("/events/999", json=EVENT, headers=headers).status_code == 404
    assert client.delete("/events/999", headers=headers).status_code == 404
    assert client.post("/events/999/registrations", json=ATTENDEE).status_code == 404
    assert client.get("/events/999/registrations", headers=headers).status_code == 404
    assert client.delete("/registrations/999", headers=headers).status_code == 404


@pytest.mark.parametrize("changes", [
    {"title": ""}, {"title": "   "}, {"date": "2027-02-30"},
    {"location": ""}, {"max_capacity": 0}, {"max_capacity": -2},
    {"max_capacity": 1.5}, {"max_capacity": "2"},
    {"description": ""}, {"unexpected": "value"},
])
def test_invalid_event(client, headers, changes):
    """Invalid or unknown event data returns Pydantic's 422 response."""
    assert client.post(
        "/events", json={**EVENT, **changes}, headers=headers
    ).status_code == 422


def test_missing_required_field(client, headers):
    """Creating or replacing an event requires the full set of fields."""
    invalid = {key: value for key, value in EVENT.items() if key != "location"}
    assert client.post("/events", json=invalid, headers=headers).status_code == 422
    event = create_event(client, headers)
    assert client.put(
        f"/events/{event['id']}", json=invalid, headers=headers
    ).status_code == 422


@pytest.mark.parametrize("body", [
    {"name": "", "email": "ali@example.com"},
    {"name": "Ali", "email": "not-an-email"},
    {"name": "Ali"},
])
def test_invalid_registration(client, headers, body):
    """Reject blank names, invalid email formats and missing fields."""
    event = create_event(client, headers)
    assert client.post(
        f"/events/{event['id']}/registrations", json=body
    ).status_code == 422


def test_registration_add_list_and_cancel(client, headers):
    """Register, list with pagination, cancel, then reuse the freed place."""
    event = create_event(client, headers, max_capacity=1)
    url = f"/events/{event['id']}/registrations"
    response = client.post(url, json=ATTENDEE)
    assert response.status_code == 201
    registration = response.json()
    assert registration["email"] == ATTENDEE["email"]
    assert client.get(url, headers=headers).json() == [registration]
    assert client.get(url, params={"skip": 1}, headers=headers).json() == []
    assert client.delete(
        f"/registrations/{registration['id']}", headers=headers
    ).status_code == 204
    assert client.get(url, headers=headers).json() == []
    assert client.post(url, json=ATTENDEE).status_code == 201


def test_duplicate_and_capacity(client, headers):
    """Case-insensitive duplicate and full capacity both return 409."""
    event = create_event(client, headers, max_capacity=1)
    url = f"/events/{event['id']}/registrations"
    assert client.post(url, json=ATTENDEE).status_code == 201
    duplicate = client.post(url, json={**ATTENDEE, "email": "ALI@example.com"})
    assert duplicate.status_code == 409
    assert "already registered" in duplicate.json()["detail"]
    full = client.post(url, json={"name": "Sara", "email": "sara@example.com"})
    assert full.status_code == 409
    assert "capacity" in full.json()["detail"]


def test_capacity_cannot_be_reduced_below_attendance(client, headers):
    """Updating capacity may not invalidate existing registrations."""
    event = create_event(client, headers)
    url = f"/events/{event['id']}"
    assert client.post(url + "/registrations", json=ATTENDEE).status_code == 201
    assert client.post(url + "/registrations",
                       json={"name": "Sara", "email": "sara@example.com"}).status_code == 201
    response = client.put(url, json={**EVENT, "max_capacity": 1}, headers=headers)
    assert response.status_code == 409


def test_concurrent_last_seat(client, headers):
    """Two concurrent requests compete for one remaining seat; one must fail."""
    event = create_event(client, headers, max_capacity=1)
    url = f"/events/{event['id']}/registrations"

    def register(i):
        return client.post(url, json={"name": f"Attendee {i}",
                                      "email": f"person{i}@example.com"}).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        statuses = sorted(workers.map(register, [1, 2]))
    assert statuses == [201, 409]
    assert len(client.get(url, headers=headers).json()) == 1


def test_docs_and_openapi(client):
    """The Swagger page, local assets and documented endpoint schema load."""
    assert client.get("/docs").status_code == 200
    assert client.get("/static/swagger-ui-bundle.js").status_code == 200
    spec = client.get("/openapi.json").json()
    assert spec["info"]["title"] == "Corporate Event Management API"
    assert "post" in spec["paths"]["/events"]
    assert "HTTPBearer" in spec["components"]["securitySchemes"]
