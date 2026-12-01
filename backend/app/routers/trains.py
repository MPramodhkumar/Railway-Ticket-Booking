from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database.session import get_db
from app.database.models import Booking, BookingSeat, Coach, Seat, Station, Train, TrainRoute, TrainSchedule

router = APIRouter(prefix="/api", tags=["Trains"])

TRAVEL_CLASSES = {
    "1A": {"name": "AC First Class", "type": "AC"},
    "2A": {"name": "AC 2 Tier", "type": "AC"},
    "3A": {"name": "AC 3 Tier", "type": "AC"},
    "3E": {"name": "AC 3 Economy", "type": "AC"},
    "SL": {"name": "Sleeper", "type": "NON-AC"},
    "CC": {"name": "AC Chair Car", "type": "AC"},
    "EC": {"name": "Executive Chair Car", "type": "AC"},
    "2S": {"name": "Second Sitting", "type": "NON-AC"},
}
LEGACY_CLASS_CODES = {
    "AC 1ST": "1A", "AC 2 TIER": "2A", "AC 3 TIER": "3A",
    "AC 3 ECONOMY": "3E", "SLEEPER": "SL", "AC CHAIR CAR": "CC",
    "EXECUTIVE CHAIR CAR": "EC", "SECOND SITTING": "2S",
}
CITY_ALIASES = {
    "bang": "bengaluru",
    "bangalore": "bengaluru", "bombay": "mumbai", "calcutta": "kolkata",
    "madras": "chennai", "baroda": "vadodara", "cochin": "kochi",
}

def normalize_city_query(term: str):
    if len(term) >= 3 and term.casefold().startswith("bang"):
        return "Bengaluru"
    normalized = CITY_ALIASES.get(term.casefold(), term)
    if normalized == term:
        for city in ("Bengaluru", "Visakhapatnam", "Thiruvananthapuram"):
            if len(term) >= 3 and city.casefold().startswith(term.casefold()):
                return city
    return normalized

def class_code(value: str) -> str:
    upper = value.strip().upper()
    return LEGACY_CLASS_CODES.get(upper, upper)

def station_output(station: Station):
    return {"id": station.id, "code": station.code, "name": station.name,
            "city": station.city, "state": station.state,
            "label": f"{station.city} - {station.name} ({station.code})"}

@router.get("/stations")
async def stations(q: str | None = None, limit: int = 20, db: AsyncSession = Depends(get_db)):
    query = select(Station).where(Station.is_active.is_(True))
    if q and q.strip():
        term = q.strip()
        normalized = normalize_city_query(term)
        query = query.where(or_(
            Station.code.ilike(f"{term}%"),
            Station.name.ilike(f"%{term}%"),
            Station.city.ilike(f"%{normalized}%"),
            Station.state.ilike(f"%{term}%"),
        ))
    result = await db.execute(query.order_by(Station.city, Station.name).limit(max(1, min(limit, 50))))
    return [station_output(station) for station in result.scalars()]

async def resolve_station_query(db: AsyncSession, query: str):
    term = query.strip()
    exact_code = await db.execute(select(Station).where(Station.code.ilike(term), Station.is_active.is_(True)))
    station = exact_code.scalar_one_or_none()
    if station:
        return [station]
    normalized = normalize_city_query(term)
    result = await db.execute(select(Station).where(
        Station.is_active.is_(True),
        or_(Station.name.ilike(f"%{term}%"), Station.city.ilike(f"%{normalized}%"))
    ).order_by(Station.city, Station.name))
    return result.scalars().all()

def time_minutes(value: str | None):
    if not value:
        return None
    hour, minute = map(int, value.split(":"))
    return hour * 60 + minute

def segment_duration(departure: str | None, arrival: str | None):
    start, end = time_minutes(departure), time_minutes(arrival)
    if start is None or end is None:
        return None
    duration = (end - start) % (24 * 60)
    return {"minutes": duration, "text": f"{duration // 60}h {duration % 60:02d}m"}

def route_output(routes):
    return [{
        "sequence": route.sequence,
        "station_id": route.station_id,
        "code": route.station.code,
        "name": route.station.name,
        "city": route.station.city,
        "arrival": route.arrival_time,
        "departure": route.departure_time,
        "distance_km": route.distance_km,
    } for route in routes]

async def reserved_seat_ids(db: AsyncSession, schedule_id: int, routes, source_sequence: int, destination_sequence: int):
    result = await db.execute(select(BookingSeat, Booking).join(
        Booking, Booking.id == BookingSeat.booking_id
    ).where(BookingSeat.schedule_id == schedule_id, BookingSeat.active_booking_marker == "1"))
    route_order = {route.station_id: route.sequence for route in routes}
    reserved = set()
    for link, booking in result:
        booked_from = route_order.get(booking.source_station_id)
        booked_to = route_order.get(booking.destination_station_id)
        if booked_from is None or booked_to is None:
            continue
        if max(source_sequence, booked_from) < min(destination_sequence, booked_to):
            reserved.add(link.seat_id)
    return reserved

def segment_fare(base_fare: float, routes, source_sequence: int, destination_sequence: int):
    if not routes:
        return round(base_fare, 2), 0
    by_sequence = {route.sequence: route for route in routes}
    start_distance = by_sequence[source_sequence].distance_km
    end_distance = by_sequence[destination_sequence].distance_km
    distance = max(0, end_distance - start_distance)
    full_distance = max(1, routes[-1].distance_km - routes[0].distance_km)
    return round(max(1, base_fare * distance / full_distance), 2), distance

async def class_availability(db: AsyncSession, schedule_id: int, train: Train, routes,
                             source_sequence: int, destination_sequence: int, requested_class: str | None = None):
    reserved = await reserved_seat_ids(db, schedule_id, routes, source_sequence, destination_sequence)
    selected_code = class_code(requested_class) if requested_class else None
    coaches = [coach for coach in train.coaches
               if selected_code is None or class_code(coach.travel_class) == selected_code]
    result = []
    for coach in coaches:
        code = class_code(coach.travel_class)
        metadata = TRAVEL_CLASSES.get(code, {"name": coach.travel_class, "type": "AC" if "AC" in coach.travel_class.upper() else "NON-AC"})
        seats = [seat for seat in coach.seats if seat.is_active]
        available = sum(1 for seat in seats if seat.id not in reserved)
        fare, distance = segment_fare(float(coach.base_fare), routes, source_sequence, destination_sequence)
        result.append({
            "class": code, "class_name": metadata["name"], "type": metadata["type"],
            "available": available, "total_seats": len(seats), "fare": fare, "distance_km": distance,
            "status": "AVAILABLE" if available > 3 else ("RAC" if available else "WAITLIST"),
            "rac": available if 0 < available <= 3 else 0,
            "waiting_list": 0 if available else 1,
        })
    return result

@router.get("/trains")
async def list_trains(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Train).where(Train.is_active.is_(True)).options(
        selectinload(Train.routes).selectinload(TrainRoute.station), selectinload(Train.coaches)))
    return [train_summary(train) for train in result.scalars()]

def train_summary(train):
    routes = sorted(train.routes, key=lambda route: route.sequence)
    return {
        "id": train.id, "number": train.number, "name": train.name, "train_type": train.train_type,
        "source": routes[0].station.name if routes else "", "destination": routes[-1].station.name if routes else "",
        "departure": routes[0].departure_time if routes else None, "arrival": routes[-1].arrival_time if routes else None,
        "classes": sorted({class_code(coach.travel_class) for coach in train.coaches}),
    }

@router.get("/trains/search")
async def search_trains(source: str, destination: str, journey_date: date,
                        travel_class: str | None = None, db: AsyncSession = Depends(get_db)):
    if source.strip().casefold() == destination.strip().casefold():
        raise HTTPException(422, "Source and destination must be different")
    if journey_date < date.today():
        raise HTTPException(422, "Journey date cannot be in the past")
    source_stations = await resolve_station_query(db, source)
    destination_stations = await resolve_station_query(db, destination)
    if not source_stations or not destination_stations:
        raise HTTPException(404, "Invalid source or destination station")
    result = await db.execute(select(TrainSchedule).options(
        selectinload(TrainSchedule.train).selectinload(Train.routes).selectinload(TrainRoute.station),
        selectinload(TrainSchedule.train).selectinload(Train.coaches).selectinload(Coach.seats)
    ).where(TrainSchedule.journey_date == journey_date, TrainSchedule.status == "SCHEDULED"))
    matches = []
    for schedule in result.scalars():
        train = schedule.train
        routes = sorted(train.routes, key=lambda route: route.sequence)
        route_by_station = {route.station_id: route for route in routes}
        station_pairs = [
            (route_by_station[source_station.id], route_by_station[destination_station.id])
            for source_station in source_stations for destination_station in destination_stations
            if source_station.id in route_by_station and destination_station.id in route_by_station
            and route_by_station[source_station.id].sequence < route_by_station[destination_station.id].sequence
        ]
        for source_route, destination_route in station_pairs:
            source_sequence, destination_sequence = source_route.sequence, destination_route.sequence
            classes = await class_availability(db, schedule.id, train, routes, source_sequence,
                                               destination_sequence, travel_class)
            if not classes:
                continue
            duration = segment_duration(source_route.departure_time, destination_route.arrival_time)
            fare_values = [item["fare"] for item in classes]
            matches.append({
                "schedule_id": schedule.id, "train_id": train.id, "number": train.number,
                "name": train.name, "train_type": train.train_type,
                "source": source_route.station.name, "source_code": source_route.station.code,
                "destination": destination_route.station.name, "destination_code": destination_route.station.code,
                "departure": source_route.departure_time, "arrival": destination_route.arrival_time,
                "duration": duration, "distance_km": max(0, destination_route.distance_km - source_route.distance_km),
                "journey_date": journey_date.isoformat(), "route": route_output(routes),
                "availability": classes, "starting_fare": min(fare_values) if fare_values else None,
                "simulated": True,
            })
    return matches

@router.get("/trains/{train_id}")
async def train_detail(train_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Train).where(Train.id == train_id).options(
        selectinload(Train.routes).selectinload(TrainRoute.station), selectinload(Train.coaches).selectinload(Coach.seats)))
    train = result.scalar_one_or_none()
    if not train:
        raise HTTPException(404, "Train not found")
    return {
        **train_summary(train),
        "routes": route_output(sorted(train.routes, key=lambda route: route.sequence)),
        "coaches": [{"id": coach.id, "code": coach.code, "travel_class": class_code(coach.travel_class),
                     "class_name": TRAVEL_CLASSES.get(class_code(coach.travel_class), {}).get("name", coach.travel_class),
                     "base_fare": float(coach.base_fare), "seat_count": len(coach.seats)}
                    for coach in sorted(train.coaches, key=lambda coach: coach.code)]
    }

@router.get("/trains/{train_id}/routes")
async def train_routes(train_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(TrainRoute).where(TrainRoute.train_id == train_id)
                              .options(selectinload(TrainRoute.station)).order_by(TrainRoute.sequence))
    return route_output(result.scalars())

@router.get("/trains/{train_id}/availability")
async def availability(train_id: int, schedule_id: int, source_station_id: int | None = None,
                       destination_station_id: int | None = None, travel_class: str | None = None,
                       db: AsyncSession = Depends(get_db)):
    schedule_result = await db.execute(select(TrainSchedule).where(
        TrainSchedule.id == schedule_id, TrainSchedule.train_id == train_id
    ).options(selectinload(TrainSchedule.train).selectinload(Train.coaches).selectinload(Coach.seats)))
    schedule = schedule_result.scalar_one_or_none()
    if not schedule:
        raise HTTPException(404, "Schedule not found for this train")
    routes_result = await db.execute(select(TrainRoute).where(TrainRoute.train_id == train_id)
                                     .options(selectinload(TrainRoute.station)).order_by(TrainRoute.sequence))
    routes = routes_result.scalars().all()
    route_by_station = {route.station_id: route for route in routes}
    source_route = route_by_station.get(source_station_id) if source_station_id else routes[0]
    destination_route = route_by_station.get(destination_station_id) if destination_station_id else routes[-1]
    if not source_route or not destination_route or source_route.sequence >= destination_route.sequence:
        raise HTTPException(422, "Choose a destination station after the boarding station")
    selected_code = class_code(travel_class) if travel_class else None
    reserved = await reserved_seat_ids(db, schedule_id, routes, source_route.sequence, destination_route.sequence)
    seats = []
    for coach in schedule.train.coaches:
        code = class_code(coach.travel_class)
        if selected_code and code != selected_code:
            continue
        metadata = TRAVEL_CLASSES.get(code, {"name": coach.travel_class, "type": "NON-AC"})
        fare, distance = segment_fare(float(coach.base_fare), routes, source_route.sequence, destination_route.sequence)
        for seat in coach.seats:
            if seat.is_active:
                seats.append({"id": seat.id, "seat_number": seat.seat_number, "coach_code": coach.code,
                              "travel_class": code, "class_name": metadata["name"], "type": metadata["type"],
                              "fare": fare, "available": seat.id not in reserved})
    return {"schedule_id": schedule_id, "journey_date": schedule.journey_date.isoformat(),
            "source": station_output(source_route.station), "destination": station_output(destination_route.station),
            "departure": source_route.departure_time, "arrival": destination_route.arrival_time,
            "duration": segment_duration(source_route.departure_time, destination_route.arrival_time),
            "distance_km": max(0, destination_route.distance_km - source_route.distance_km), "seats": seats}
