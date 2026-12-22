"""FastAPI application, Swagger documentation and thin endpoint functions."""

from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Query, Request, Response
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession

import auth
import services
from config import Settings
from db import Base, get_db, make_engine, make_session_factory
from schemas import (
    ErrorResponse, EventCreate, EventResponse, EventUpdate, LoginRequest,
    RegistrationCreate, RegistrationResponse, TokenResponse,
)

DB = Annotated[AsyncSession, Depends(get_db)]
ID = Annotated[int, Path(gt=0)]
Skip = Annotated[int, Query(ge=0, description="Number of records to skip")]
Limit = Annotated[int, Query(ge=1, le=100, description="Maximum records (1–100)")]
Admin = [Depends(auth.require_admin)]


def errors(*codes: int) -> dict:
    """Describe expected error responses in the OpenAPI specification."""
    messages = {401: "Authentication required", 404: "Not found", 409: "Conflict"}
    return {code: {"model": ErrorResponse, "description": messages[code]}
            for code in codes}


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API with injectable settings for isolated database tests."""

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        """Open the database on startup and dispose of it on shutdown."""
        application.state.settings = settings or Settings.from_env()
        engine = make_engine(application.state.settings.database_url)
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            application.state.session_factory = make_session_factory(engine)
            yield
        finally:
            await engine.dispose()

    app = FastAPI(
        title="Corporate Event Management API",
        description="Manage corporate events and attendee registrations.",
        version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None,
        openapi_tags=[
            {"name": "Authentication", "description": "Administrator access"},
            {"name": "Events", "description": "Create, browse and manage events"},
            {"name": "Registrations", "description": "Register and manage attendees"},
        ],
    )
    # Bundle Swagger assets locally, so /docs does not need internet access.
    app.mount("/static", StaticFiles(directory=FilePath(__file__).parent / "static" / "swagger"), name="static")

    @app.get("/docs", include_in_schema=False)
    async def swagger_docs():
        """Serve interactive API documentation."""
        return get_swagger_ui_html(
            openapi_url=app.openapi_url, title=f"{app.title} - Swagger UI",
            swagger_js_url="/static/swagger-ui-bundle.js",
            swagger_css_url="/static/swagger-ui.css",
            swagger_favicon_url="/static/favicon-32x32.png",
        )

    @app.post("/login", tags=["Authentication"], response_model=TokenResponse,
              responses=errors(401), summary="Log in as an administrator")
    async def login(data: LoginRequest, request: Request):
        """Return a 30-minute JWT; paste it into Swagger's Authorize dialog."""
        return await auth.login(data, request.app.state.settings)

    @app.post("/events", tags=["Events"], response_model=EventResponse,
              status_code=201, dependencies=Admin, responses=errors(401),
              summary="Create an event")
    async def create_event(data: EventCreate, db: DB):
        """Create a corporate event (administrator only)."""
        return await services.create_event(db, data)

    @app.get("/events", tags=["Events"], response_model=list[EventResponse],
             summary="List and search events")
    async def list_events(
        db: DB, skip: Skip = 0, limit: Limit = 10,
        title: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
        date: Annotated[date | None, Query(description="Exact date (YYYY-MM-DD)")] = None,
    ):
        """List events with optional case-insensitive title and exact date filters."""
        return await services.list_events(db, skip, limit, title, date)

    @app.get("/events/{event_id}", tags=["Events"], response_model=EventResponse,
             responses=errors(404), summary="Get a single event")
    async def get_event(event_id: ID, db: DB):
        """Find one event by its integer ID."""
        return await services.get_event(db, event_id)

    @app.put("/events/{event_id}", tags=["Events"], response_model=EventResponse,
             dependencies=Admin, responses=errors(401, 404, 409),
             summary="Update an event")
    async def update_event(event_id: ID, data: EventUpdate, db: DB):
        """Replace event details; capacity cannot be lower than current registrations."""
        return await services.update_event(db, event_id, data)

    @app.delete("/events/{event_id}", tags=["Events"], status_code=204,
                dependencies=Admin, responses=errors(401, 404),
                summary="Delete an event")
    async def delete_event(event_id: ID, db: DB):
        """Remove an event and its registrations; return no response body."""
        await services.delete_event(db, event_id)
        return Response(status_code=204)

    @app.post("/events/{event_id}/registrations", tags=["Registrations"],
              response_model=RegistrationResponse, status_code=201,
              responses=errors(404, 409), summary="Register an attendee")
    async def register_attendee(event_id: ID, data: RegistrationCreate, db: DB):
        """Register publicly, with capacity and duplicate email checks."""
        return await services.register_attendee(db, event_id, data)

    @app.get("/events/{event_id}/registrations", tags=["Registrations"],
             response_model=list[RegistrationResponse], dependencies=Admin,
             responses=errors(401, 404), summary="List event registrations")
    async def list_registrations(event_id: ID, db: DB, skip: Skip = 0, limit: Limit = 10):
        """List attendees (administrator only, because emails are personal data)."""
        return await services.list_registrations(db, event_id, skip, limit)

    @app.delete("/registrations/{registration_id}", tags=["Registrations"],
                status_code=204, dependencies=Admin, responses=errors(401, 404),
                summary="Cancel a registration")
    async def cancel_registration(registration_id: ID, db: DB):
        """Remove a registration and release its place (administrator only)."""
        await services.cancel_registration(db, registration_id)
        return Response(status_code=204)

    return app


app = create_app()
