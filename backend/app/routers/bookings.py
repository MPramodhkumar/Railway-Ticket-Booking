import secrets, string
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database.session import get_db
from app.database.models import *
from app.core.dependencies import get_current_user
from app.schemas import BookingIn
from io import BytesIO
from fpdf import FPDF

router = APIRouter(prefix="/api/bookings", tags=["Bookings"])

def pnr():
    return "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(10))

@router.post("", status_code=201)
async def create_booking(payload: BookingIn, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    if len(payload.passengers) != len({p.seat_id for p in payload.passengers}):
        raise HTTPException(422, "Each passenger must have a unique seat")
    async with db.begin_nested():
        schedule = await db.execute(select(TrainSchedule).where(TrainSchedule.id == payload.schedule_id).with_for_update())
        schedule = schedule.scalar_one_or_none()
        if not schedule or schedule.status != "SCHEDULED":
            raise HTTPException(422, "The selected journey is not available")
        source = await db.get(Station, payload.source_station_id)
        destination = await db.get(Station, payload.destination_station_id)
        if not source or not destination:
            raise HTTPException(422, "Invalid stations")
        routes = (await db.execute(select(TrainRoute).where(TrainRoute.train_id == schedule.train_id).order_by(TrainRoute.sequence))).scalars().all()
        order = {r.station_id: r.sequence for r in routes}
        if source.id not in order or destination.id not in order or order[source.id] >= order[destination.id]:
            raise HTTPException(422, "Destination must occur after source in the route")
        start_sequence, end_sequence = order[source.id], order[destination.id]
        seat_ids = [p.seat_id for p in payload.passengers]
        seat_result = await db.execute(select(Seat).join(Coach).where(Seat.id.in_(seat_ids), Coach.train_id == schedule.train_id).with_for_update())
        seats = seat_result.scalars().all()
        if len(seats) != len(set(seat_ids)):
            raise HTTPException(422, "One or more selected seats are invalid")
        active_result = await db.execute(select(BookingSeat, Booking).join(
            Booking, Booking.id == BookingSeat.booking_id
        ).where(BookingSeat.schedule_id == schedule.id, BookingSeat.active_booking_marker == "1"))
        active_reservations = active_result.all()
        for seat in seats:
            if not seat.is_active:
                raise HTTPException(409, f"Seat {seat.id} is unavailable")
            conflicts = False
            for existing_link, existing_booking in active_reservations:
                if existing_link.seat_id != seat.id:
                    continue
                booked_start = order.get(existing_booking.source_station_id)
                booked_end = order.get(existing_booking.destination_station_id)
                if booked_start is not None and booked_end is not None and max(start_sequence, booked_start) < min(end_sequence, booked_end):
                    conflicts = True
                    break
            if conflicts:
                raise HTTPException(409, f"Seat {seat.seat_number} was just booked")
        route_by_sequence = {route.sequence: route for route in routes}
        start_distance = route_by_sequence[start_sequence].distance_km
        end_distance = route_by_sequence[end_sequence].distance_km
        full_distance = max(1, routes[-1].distance_km - routes[0].distance_km)
        journey_ratio = max(0, end_distance - start_distance) / full_distance
        total = 0.0
        for seat in seats:
            coach = await db.get(Coach, seat.coach_id)
            total += max(1, round(float(coach.base_fare) * journey_ratio, 2))
        booking = Booking(pnr=pnr(), user_id=user.id, schedule_id=schedule.id,
                          source_station_id=source.id, destination_station_id=destination.id,
                          status="CONFIRMED", total_fare=total)
        db.add(booking)
        await db.flush()
        seat_by_id = {s.id: s for s in seats}
        for passenger in payload.passengers:
            db.add(Passenger(booking_id=booking.id, full_name=passenger.full_name,
                             age=passenger.age, gender=passenger.gender))
            db.add(BookingSeat(booking_id=booking.id, schedule_id=schedule.id,
                               seat_id=passenger.seat_id, active_booking_marker="1",
                               start_sequence=start_sequence, end_sequence=end_sequence))
    await db.commit()
    await db.refresh(booking)
    return await booking_detail(db, booking.id, user)

async def booking_detail(db: AsyncSession, booking_id: int, user: User):
    result = await db.execute(select(Booking).where(Booking.id == booking_id).options(
        selectinload(Booking.passengers), selectinload(Booking.booking_seats).selectinload(BookingSeat.seat).selectinload(Seat.coach),
        selectinload(Booking.schedule).selectinload(TrainSchedule.train).selectinload(Train.routes),
        selectinload(Booking.source_station), selectinload(Booking.destination_station)))
    b = result.scalar_one_or_none()
    if not b:
        raise HTTPException(404, "Booking not found")
    if b.user_id != user.id and user.role != "ADMIN":
        raise HTTPException(403, "You cannot access this booking")
    return serialize_booking(b)

def serialize_booking(b):
    return {
        "id": b.id, "pnr": b.pnr, "status": b.status, "total_fare": float(b.total_fare),
        "journey_date": b.schedule.journey_date.isoformat(),
        "train": {"id": b.schedule.train.id, "number": b.schedule.train.number, "name": b.schedule.train.name},
        "source": b.source_station.name, "destination": b.destination_station.name,
        "departure": next((route.departure_time for route in b.schedule.train.routes
                           if route.station_id == b.source_station_id), None),
        "arrival": next((route.arrival_time for route in b.schedule.train.routes
                         if route.station_id == b.destination_station_id), None),
        "booking_date": b.created_at.isoformat(),
        "passengers": [{"full_name": p.full_name, "age": p.age, "gender": p.gender} for p in b.passengers],
        "seats": [{"seat_number": bs.seat.seat_number, "coach_code": bs.seat.coach.code,
                   "travel_class": bs.seat.coach.travel_class} for bs in b.booking_seats],
    }

@router.get("")
async def my_bookings(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    result = await db.execute(select(Booking).where(Booking.user_id == user.id).options(
        selectinload(Booking.passengers), selectinload(Booking.booking_seats).selectinload(BookingSeat.seat).selectinload(Seat.coach),
        selectinload(Booking.schedule).selectinload(TrainSchedule.train).selectinload(Train.routes),
        selectinload(Booking.source_station), selectinload(Booking.destination_station)).order_by(Booking.created_at.desc()))
    return [serialize_booking(b) for b in result.scalars()]

@router.get("/{booking_id}")
async def get_booking(booking_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return await booking_detail(db, booking_id, user)

@router.get("/pnr/{pnr}")
async def get_by_pnr(pnr: str, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    result = await db.execute(select(Booking).where(Booking.pnr == pnr.upper()))
    b = result.scalar_one_or_none()
    if not b:
        raise HTTPException(404, "Booking not found")
    return await booking_detail(db, b.id, user)

@router.post("/{booking_id}/cancel")
async def cancel_booking(booking_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    async with db.begin_nested():
        result = await db.execute(select(Booking).where(Booking.id == booking_id).with_for_update())
        b = result.scalar_one_or_none()
        if not b:
            raise HTTPException(404, "Booking not found")
        if b.user_id != user.id and user.role != "ADMIN":
            raise HTTPException(403, "You cannot cancel this booking")
        if b.status == "CANCELLED":
            raise HTTPException(409, "Booking has already been cancelled")
        if b.status != "CONFIRMED":
            raise HTTPException(409, "Only confirmed bookings can be cancelled")
        seat_links = (await db.execute(select(BookingSeat).where(BookingSeat.booking_id == b.id).with_for_update())).scalars().all()
        for link in seat_links:
            link.active_booking_marker = "0"
        b.status = "CANCELLED"
    await db.commit()
    return await booking_detail(db, booking_id, user)

@router.get("/{booking_id}/pdf")
async def booking_pdf(booking_id: int, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    data = await booking_detail(db, booking_id, user)
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, "RAILWAY RESERVATION - DEMO TICKET", align="C", ln=1)
    pdf.set_font("Helvetica", "", 11)
    for label, value in [("PNR", data["pnr"]), ("Booking ID", str(data["id"])), ("Train", f'{data["train"]["number"]} {data["train"]["name"]}'),
                         ("Route", f'{data["source"]} to {data["destination"]}'), ("Journey date", data["journey_date"]),
                         ("Status", data["status"]), ("Total fare", f'INR {data["total_fare"]:.2f}')]:
        pdf.cell(0, 8, f"{label}: {value}", ln=1)
    pdf.ln(4)
    pdf.cell(0, 8, "Passengers and seats:", ln=1)
    for i, passenger in enumerate(data["passengers"]):
        seat = data["seats"][i]
        pdf.cell(0, 7, f'{passenger["full_name"]} | Age {passenger["age"]} | {passenger["gender"]} | {seat["coach_code"]}-{seat["seat_number"]}', ln=1)
    output = BytesIO(pdf.output())
    return StreamingResponse(output, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="ticket-{data["pnr"]}.pdf"'})
