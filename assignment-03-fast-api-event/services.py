"""Database operations and business rules used by the HTTP routes."""

from datetime import date

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models import Event, Registration
from schemas import EventCreate, EventUpdate, RegistrationCreate


async def get_event(db: AsyncSession, event_id: int, *, lock: bool = False) -> Event:
    """Find an event or raise 404; optionally lock its row until commit."""
    query = select(Event).where(Event.id == event_id)
    if lock:
        query = query.with_for_update()
    event = await db.scalar(query)
    if event is None:
        raise HTTPException(404, "Event not found")
    return event


async def create_event(db: AsyncSession, data: EventCreate) -> Event:
    """Insert and return a new event."""
    event = Event(**data.model_dump())
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event


async def list_events(
    db: AsyncSession, skip: int, limit: int,
    title: str | None = None, event_date: date | None = None,
) -> list[Event]:
    """Apply optional filters before returning a stable, paginated list."""
    query = select(Event)
    if title:
        # autoescape treats '%' and '_' as literal search characters.
        query = query.where(Event.title.icontains(title, autoescape=True))
    if event_date:
        query = query.where(Event.date == event_date)
    query = query.order_by(Event.id).offset(skip).limit(limit)
    return list((await db.scalars(query)).all())


async def registration_count(db: AsyncSession, event_id: int) -> int:
    """Count the registrations that currently occupy event places."""
    query = select(func.count()).select_from(Registration).where(
        Registration.event_id == event_id
    )
    return int(await db.scalar(query) or 0)


async def update_event(db: AsyncSession, event_id: int, data: EventUpdate) -> Event:
    """Replace event fields without reducing capacity below current attendance."""
    event = await get_event(db, event_id, lock=True)
    if data.max_capacity < await registration_count(db, event_id):
        raise HTTPException(409, "Capacity cannot be below existing registrations")
    for key, value in data.model_dump().items():
        setattr(event, key, value)
    await db.commit()
    await db.refresh(event)
    return event


async def delete_event(db: AsyncSession, event_id: int) -> None:
    """Delete an event; PostgreSQL also deletes its registrations."""
    event = await get_event(db, event_id, lock=True)
    await db.delete(event)
    await db.commit()


async def register_attendee(
    db: AsyncSession, event_id: int, data: RegistrationCreate
) -> Registration:
    """Register an attendee only if the event exists, is not full and is unique."""
    # Lock the parent event so concurrent registrations cannot oversell capacity.
    event = await get_event(db, event_id, lock=True)
    existing = await db.scalar(
        select(Registration.id).where(
            Registration.event_id == event_id, Registration.email == data.email
        )
    )
    if existing is not None:
        raise HTTPException(409, "This email is already registered for the event")
    if await registration_count(db, event_id) >= event.max_capacity:
        raise HTTPException(409, "Event is at full capacity")

    registration = Registration(event_id=event_id, **data.model_dump())
    db.add(registration)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        # The unique database constraint is an additional duplicate safeguard.
        raise HTTPException(409, "Registration conflicts with existing data") from exc
    await db.refresh(registration)
    return registration


async def list_registrations(
    db: AsyncSession, event_id: int, skip: int, limit: int
) -> list[Registration]:
    """Return paginated attendees for an existing event."""
    await get_event(db, event_id)
    query = (
        select(Registration)
        .where(Registration.event_id == event_id)
        .order_by(Registration.id)
        .offset(skip)
        .limit(limit)
    )
    return list((await db.scalars(query)).all())


async def cancel_registration(db: AsyncSession, registration_id: int) -> None:
    """Cancel an existing registration and free its event place."""
    registration = await db.get(Registration, registration_id)
    if registration is None:
        raise HTTPException(404, "Registration not found")
    # Use the same event lock as registration and capacity changes.
    await get_event(db, registration.event_id, lock=True)
    registration = await db.scalar(
        select(Registration).where(Registration.id == registration_id)
        .with_for_update()
    )
    if registration is None:
        raise HTTPException(404, "Registration not found")
    await db.delete(registration)
    await db.commit()
