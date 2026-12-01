import pytest
from datetime import date, timedelta
from app.database.models import *
from tests.conftest import TestingSession
from app.routers import assistant

async def seed_train():
    async with TestingSession() as db:
        s1=Station(code="TST1",name="Test City One",city="One",state="Demo")
        s2=Station(code="TST2",name="Test City Two",city="Two",state="Demo")
        db.add_all([s1,s2]); await db.flush()
        train=Train(number="99999",name="Test Express",is_active=True); db.add(train); await db.flush()
        db.add_all([TrainRoute(train_id=train.id,station_id=s1.id,sequence=1,distance_km=0,departure_time="08:00"),
                    TrainRoute(train_id=train.id,station_id=s2.id,sequence=2,distance_km=100,arrival_time="10:00")])
        schedule=TrainSchedule(train_id=train.id,journey_date=date.today()+timedelta(days=1),status="SCHEDULED"); db.add(schedule)
        coach=Coach(train_id=train.id,code="S1",travel_class="Sleeper",base_fare=500); db.add(coach); await db.flush()
        seats=[Seat(coach_id=coach.id,seat_number=f"{n}",is_active=True) for n in range(1,4)]
        db.add_all(seats); await db.commit()
        return s1.id,s2.id,schedule.id,[x.id for x in seats]

@pytest.mark.asyncio
async def test_register_duplicate_and_login(client):
    data={"full_name":"Test Traveller","email":"test@example.com","phone":"1234567890","password":"Password1"}
    r=await client.post("/api/auth/register",json=data); assert r.status_code==201
    r=await client.post("/api/auth/register",json=data); assert r.status_code==409
    r=await client.post("/api/auth/login",json={"email":"test@example.com","password":"Password1"}); assert r.status_code==200
    assert r.json()["access_token"]

@pytest.mark.asyncio
async def test_protected_and_invalid_login(client):
    r=await client.get("/api/auth/me"); assert r.status_code==401
    r=await client.post("/api/auth/login",json={"email":"nobody@example.com","password":"Wrong1"}); assert r.status_code==401

@pytest.mark.asyncio
async def test_assistant_requires_login(client):
    response=await client.post("/api/assistant/chat",json={
        "chat_input":"Find trains from Bengaluru to Tirupati",
        "session_id":"test-session"
    })
    assert response.status_code==401

@pytest.mark.asyncio
async def test_assistant_forwards_only_new_message_and_returns_n8n_output(client,monkeypatch):
    headers=await register_and_login(client)
    forwarded={}

    async def fake_forward(payload):
        forwarded.update(payload)
        return type("Response",(),{
            "is_success":True,
            "json":lambda self:[{"output":"I found three trains."}]
        })()

    monkeypatch.setattr(assistant,"forward_to_n8n",fake_forward)
    long_reply="Train details: "+"x"*1500
    response=await client.post("/api/assistant/chat",headers=headers,json={
        "chat_input":"What about tomorrow?",
        "session_id":"test-session",
        "history":[
            {"role":"user","content":"Find Bengaluru to Tirupati trains"},
            {"role":"assistant","content":long_reply}
        ]
    })
    assert response.status_code==200
    assert response.json()=={"output":"I found three trains."}
    assert forwarded["sessionId"]=="test-session"
    assert forwarded["chatInput"]=="What about tomorrow?"

@pytest.mark.asyncio
async def test_search_valid_and_invalid(client):
    await seed_train()
    r=await client.get("/api/trains/search",params={"source":"TST1","destination":"TST2","journey_date":str(date.today()+timedelta(days=1))})
    assert r.status_code==200 and len(r.json())==1
    r=await client.get("/api/trains/search",params={"source":"TST1","destination":"TST1","journey_date":str(date.today()+timedelta(days=1))})
    assert r.status_code==422
    r=await client.get("/api/trains/search",params={"source":"TST2","destination":"TST1","journey_date":str(date.today()+timedelta(days=1))})
    assert r.status_code==200 and r.json()==[]

async def register_and_login(client):
    await client.post("/api/auth/register",json={"full_name":"Test Traveller","email":"book@example.com","phone":"1234567890","password":"Password1"})
    r=await client.post("/api/auth/login",json={"email":"book@example.com","password":"Password1"})
    return {"Authorization":"Bearer "+r.json()["access_token"]}

@pytest.mark.asyncio
async def test_booking_cancel_and_reavailability(client):
    s1,s2,schedule,seat_ids=await seed_train(); headers=await register_and_login(client)
    payload={"schedule_id":schedule,"source_station_id":s1,"destination_station_id":s2,"passengers":[{"full_name":"Test User","age":30,"gender":"Male","seat_id":seat_ids[0]}]}
    r=await client.post("/api/bookings",json=payload,headers=headers); assert r.status_code==201
    booking=r.json(); assert len(booking["pnr"])==10
    r=await client.post("/api/bookings",json=payload,headers=headers); assert r.status_code==409
    r=await client.post(f'/api/bookings/{booking["id"]}/cancel',headers=headers); assert r.status_code==200
    r=await client.post("/api/bookings",json=payload,headers=headers); assert r.status_code==201
    r=await client.post(f'/api/bookings/{booking["id"]}/cancel',headers=headers); assert r.status_code==409

@pytest.mark.asyncio
async def test_booking_ownership_and_invalid_seat(client):
    s1,s2,schedule,seat_ids=await seed_train(); headers=await register_and_login(client)
    r=await client.post("/api/bookings",json={"schedule_id":schedule,"source_station_id":s1,"destination_station_id":s2,"passengers":[{"full_name":"No Seat","age":30,"gender":"Female","seat_id":99999}]},headers=headers)
    assert r.status_code==422

async def seed_corridor():
    async with TestingSession() as db:
        stations=[
            Station(code="SBCX",name="Bengaluru City Demo",city="Bengaluru",state="Karnataka"),
            Station(code="CBPX",name="Chikkaballapur Demo",city="Chikkaballapur",state="Karnataka"),
            Station(code="HUPX",name="Hindupur Demo",city="Hindupur",state="Andhra Pradesh"),
            Station(code="ATPX",name="Anantapur Demo",city="Anantapur",state="Andhra Pradesh"),
            Station(code="TPTYX",name="Tirupati Demo",city="Tirupati",state="Andhra Pradesh"),
        ]
        db.add_all(stations); await db.flush()
        train=Train(number="99881",name="Demo Saptagiri",train_type="Intercity",is_active=True);db.add(train);await db.flush()
        route_data=[(0,0,None,"06:00"),(1,75,"07:10","07:12"),(2,180,"08:15","08:17"),(3,350,"10:40","10:42"),(4,500,"14:30",None)]
        for station,(sequence,distance,arrival,departure) in zip(stations,route_data):
            db.add(TrainRoute(train_id=train.id,station_id=station.id,sequence=sequence,distance_km=distance,
                              arrival_time=arrival,departure_time=departure))
        schedule=TrainSchedule(train_id=train.id,journey_date=date.today()+timedelta(days=1),status="SCHEDULED");db.add(schedule)
        coach=Coach(train_id=train.id,code="B1",travel_class="3A",base_fare=1000);db.add(coach);await db.flush()
        seats=[Seat(coach_id=coach.id,seat_number=str(i),is_active=True) for i in range(1,4)]
        db.add_all(seats);await db.commit()
        return [station.id for station in stations],schedule.id,[seat.id for seat in seats]

@pytest.mark.asyncio
async def test_partial_city_search_returns_full_route_and_segment_fare(client):
    station_ids,schedule_id,_=await seed_corridor()
    autocomplete=await client.get("/api/stations",params={"q":"Bang"})
    assert autocomplete.status_code==200
    assert any(station["code"]=="SBCX" for station in autocomplete.json())
    search=await client.get("/api/trains/search",params={
        "source":"Bang","destination":"Tirupati","journey_date":str(date.today()+timedelta(days=1))
    })
    assert search.status_code==200 and len(search.json())==1
    train=search.json()[0]
    assert [stop["code"] for stop in train["route"]]==["SBCX","CBPX","HUPX","ATPX","TPTYX"]
    segment=await client.get("/api/trains/search",params={
        "source":"HUPX","destination":"ATPX","journey_date":str(date.today()+timedelta(days=1))
    })
    assert segment.status_code==200
    assert segment.json()[0]["distance_km"]==170
    assert segment.json()[0]["availability"][0]["fare"]==340

@pytest.mark.asyncio
async def test_non_overlapping_sections_can_reuse_a_seat(client):
    station_ids,schedule_id,seat_ids=await seed_corridor()
    headers=await register_and_login(client)
    first={"schedule_id":schedule_id,"source_station_id":station_ids[0],"destination_station_id":station_ids[1],
           "passengers":[{"full_name":"First Rider","age":28,"gender":"Male","seat_id":seat_ids[0]}]}
    second={"schedule_id":schedule_id,"source_station_id":station_ids[2],"destination_station_id":station_ids[4],
            "passengers":[{"full_name":"Next Rider","age":35,"gender":"Female","seat_id":seat_ids[0]}]}
    assert (await client.post("/api/bookings",json=first,headers=headers)).status_code==201
    assert (await client.post("/api/bookings",json=second,headers=headers)).status_code==201
    conflict={"schedule_id":schedule_id,"source_station_id":station_ids[1],"destination_station_id":station_ids[3],
              "passengers":[{"full_name":"Overlap Rider","age":41,"gender":"Other","seat_id":seat_ids[0]}]}
    assert (await client.post("/api/bookings",json=conflict,headers=headers)).status_code==409
