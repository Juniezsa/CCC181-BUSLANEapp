from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import (CheckConstraint, DateTime, ForeignKey, Index, String,
                        UniqueConstraint, func, text, true)
from sqlalchemy.orm import Mapped, mapped_column, relationship

db = SQLAlchemy()

PRIORITY_TYPES = ("Senior Citizen", "PWD")


class Location(db.Model):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)

    origin_tickets: Mapped[list["Ticket"]] = relationship(
        back_populates="origin", foreign_keys="Ticket.origin_id"
    )
    destination_tickets: Mapped[list["Ticket"]] = relationship(
        back_populates="destination", foreign_keys="Ticket.destination_id"
    )
    origin_schedules: Mapped[list["BoardingSchedule"]] = relationship(
        back_populates="origin", foreign_keys="BoardingSchedule.origin_id"
    )
    destination_schedules: Mapped[list["BoardingSchedule"]] = relationship(
        back_populates="destination", foreign_keys="BoardingSchedule.destination_id"
    )


class Service(db.Model):
    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True)
    bus_type: Mapped[str] = mapped_column(String(20))
    trips: Mapped[str] = mapped_column(String(20))
    capacity: Mapped[int]
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    tickets: Mapped[list["Ticket"]] = relationship(back_populates="service")
    schedules: Mapped[list["BoardingSchedule"]] = relationship(back_populates="service")

    __table_args__ = (
        UniqueConstraint("bus_type", "trips", name="uq_services_bus_type_trips"),
        CheckConstraint("bus_type IN ('Air Con', 'Non-Aircon')", name="ck_services_bus_type"),
        CheckConstraint("trips IN ('Non-Stop', 'Regular Trip', '5 Stops')", name="ck_services_trips"),
        CheckConstraint("capacity > 0", name="ck_services_capacity"),
    )


class Passenger(db.Model):
    __tablename__ = "passengers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(11), unique=True)

    tickets: Mapped[list["Ticket"]] = relationship(back_populates="passenger")

    __table_args__ = (
        CheckConstraint("phone ~ '^09[0-9]{9}$'", name="ck_passengers_phone"),
    )


class BoardingSchedule(db.Model):
    __tablename__ = "boarding_schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="RESTRICT"))
    origin_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"))
    destination_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"))
    boarding_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    departure_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    bus_status: Mapped[str] = mapped_column(String(20), default="arriving", server_default="arriving")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    service: Mapped["Service"] = relationship(back_populates="schedules")
    origin: Mapped["Location"] = relationship(
        back_populates="origin_schedules", foreign_keys=[origin_id]
    )
    destination: Mapped["Location"] = relationship(
        back_populates="destination_schedules", foreign_keys=[destination_id]
    )

    __table_args__ = (
        UniqueConstraint("service_id", "origin_id", "destination_id",
                         name="uq_boarding_schedules_route"),
        CheckConstraint("destination_id <> origin_id", name="ck_boarding_schedules_route"),
        CheckConstraint("departure_time IS NULL OR departure_time > boarding_time",
                        name="ck_boarding_schedules_times"),
        CheckConstraint("bus_status IN ('arriving', 'boarding', 'en route')",
                        name="ck_boarding_schedules_bus_status"),
    )


class Ticket(db.Model):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    queue_number: Mapped[int] = mapped_column(server_default="1")
    passenger_id: Mapped[int] = mapped_column(ForeignKey("passengers.id", ondelete="RESTRICT"), index=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id", ondelete="RESTRICT"))
    origin_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"))
    destination_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"))
    passenger_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="waiting", server_default="waiting")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    passenger: Mapped["Passenger"] = relationship(back_populates="tickets")
    service: Mapped["Service"] = relationship(back_populates="tickets")
    origin: Mapped["Location"] = relationship(
        back_populates="origin_tickets", foreign_keys=[origin_id]
    )
    destination: Mapped["Location"] = relationship(
        back_populates="destination_tickets", foreign_keys=[destination_id]
    )

    @property
    def is_priority(self) -> bool:
        return self.passenger_type in PRIORITY_TYPES

    __table_args__ = (
        CheckConstraint("destination_id <> origin_id", name="ck_tickets_route"),
        CheckConstraint("queue_number > 0", name="ck_tickets_queue_number"),
        UniqueConstraint(
            "service_id", "origin_id", "destination_id", "queue_number",
            name="uq_tickets_queue_number",
        ),
        CheckConstraint(
            "passenger_type IN ('Regular', 'Student', 'Senior Citizen', 'PWD')",
            name="ck_tickets_passenger_type",
        ),
        CheckConstraint(
            "status IN ('waiting', 'called', 'on-board', 'in route', 'arrived', 'left', 'no-show')",
            name="ck_tickets_status",
        ),
        Index(
            "uq_tickets_one_open_per_trip",
            "passenger_id", "service_id", "origin_id", "destination_id",
            unique=True,
            postgresql_where=text("status IN ('waiting', 'called')"),
        ),
        Index(
         "ix_tickets_waiting",
         "service_id", "created_at", "id",
         postgresql_where=text("status = 'waiting'"),
        ),
        Index(
            "ix_tickets_created_at", 
            "created_at"
        ),
    )