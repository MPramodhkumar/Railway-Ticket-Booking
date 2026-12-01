from datetime import datetime, date
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base

class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="USER", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    bookings: Mapped[list["Booking"]] = relationship(back_populates="user")

class Station(Base, TimestampMixin):
    __tablename__ = "stations"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

class Train(Base, TimestampMixin):
    __tablename__ = "trains"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(10), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    train_type: Mapped[str] = mapped_column(String(40), default="Express", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    routes: Mapped[list["TrainRoute"]] = relationship(back_populates="train", cascade="all, delete-orphan")
    coaches: Mapped[list["Coach"]] = relationship(back_populates="train", cascade="all, delete-orphan")
    schedules: Mapped[list["TrainSchedule"]] = relationship(back_populates="train", cascade="all, delete-orphan")

class TrainRoute(Base):
    __tablename__ = "train_routes"
    __table_args__ = (UniqueConstraint("train_id", "sequence", name="uq_train_route_sequence"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="CASCADE"), index=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("stations.id", ondelete="RESTRICT"), index=True)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_km: Mapped[int] = mapped_column(Integer, nullable=False)
    departure_time: Mapped[str] = mapped_column(String(5), nullable=True)
    arrival_time: Mapped[str] = mapped_column(String(5), nullable=True)
    train: Mapped["Train"] = relationship(back_populates="routes")
    station: Mapped["Station"] = relationship()

class TrainSchedule(Base, TimestampMixin):
    __tablename__ = "train_schedules"
    __table_args__ = (UniqueConstraint("train_id", "journey_date", name="uq_train_journey_date"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="CASCADE"), index=True)
    journey_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="SCHEDULED", nullable=False)
    train: Mapped["Train"] = relationship(back_populates="schedules")

class Coach(Base, TimestampMixin):
    __tablename__ = "coaches"
    id: Mapped[int] = mapped_column(primary_key=True)
    train_id: Mapped[int] = mapped_column(ForeignKey("trains.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(10), nullable=False)
    travel_class: Mapped[str] = mapped_column(String(20), nullable=False)
    base_fare: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    train: Mapped["Train"] = relationship(back_populates="coaches")
    seats: Mapped[list["Seat"]] = relationship(back_populates="coach", cascade="all, delete-orphan")
    __table_args__ = (UniqueConstraint("train_id", "code", name="uq_train_coach"),)

class Seat(Base, TimestampMixin):
    __tablename__ = "seats"
    id: Mapped[int] = mapped_column(primary_key=True)
    coach_id: Mapped[int] = mapped_column(ForeignKey("coaches.id", ondelete="CASCADE"), index=True)
    seat_number: Mapped[str] = mapped_column(String(10), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    coach: Mapped["Coach"] = relationship(back_populates="seats")
    __table_args__ = (UniqueConstraint("coach_id", "seat_number", name="uq_coach_seat"),)

class Booking(Base, TimestampMixin):
    __tablename__ = "bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    pnr: Mapped[str] = mapped_column(String(12), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("train_schedules.id", ondelete="RESTRICT"), index=True)
    source_station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"))
    destination_station_id: Mapped[int] = mapped_column(ForeignKey("stations.id"))
    status: Mapped[str] = mapped_column(String(20), default="CONFIRMED", nullable=False)
    total_fare: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    user: Mapped["User"] = relationship(back_populates="bookings")
    schedule: Mapped["TrainSchedule"] = relationship()
    source_station: Mapped["Station"] = relationship(foreign_keys=[source_station_id])
    destination_station: Mapped["Station"] = relationship(foreign_keys=[destination_station_id])
    passengers: Mapped[list["Passenger"]] = relationship(back_populates="booking", cascade="all, delete-orphan")
    booking_seats: Mapped[list["BookingSeat"]] = relationship(back_populates="booking", cascade="all, delete-orphan")

class Passenger(Base):
    __tablename__ = "passengers"
    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(20), nullable=False)
    booking: Mapped["Booking"] = relationship(back_populates="passengers")

class BookingSeat(Base, TimestampMixin):
    __tablename__ = "booking_seats"
    __table_args__ = (
        Index("ix_booking_seats_schedule_seat", "schedule_id", "seat_id"),
        CheckConstraint("end_sequence > start_sequence", name="ck_booking_seat_route_range"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"), index=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("train_schedules.id", ondelete="CASCADE"), index=True)
    seat_id: Mapped[int] = mapped_column(ForeignKey("seats.id", ondelete="RESTRICT"), index=True)
    active_booking_marker: Mapped[str] = mapped_column(String(1), default="1", nullable=False)
    start_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    end_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    booking: Mapped["Booking"] = relationship(back_populates="booking_seats")
    seat: Mapped["Seat"] = relationship()
