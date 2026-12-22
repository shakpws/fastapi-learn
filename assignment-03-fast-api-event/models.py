"""SQLAlchemy table definitions for events and registrations."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, Text
from sqlalchemy import UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from db import Base


class Event(Base):
    """A corporate event with a fixed number of available places."""

    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("max_capacity > 0", name="positive_event_capacity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str] = mapped_column(Text)
    date: Mapped[date] = mapped_column(Date, index=True)
    location: Mapped[str] = mapped_column(String(200))
    max_capacity: Mapped[int]


class Registration(Base):
    """An attendee registered once for a particular event."""

    __tablename__ = "registrations"
    __table_args__ = (
        UniqueConstraint("event_id", "email", name="unique_event_email"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
