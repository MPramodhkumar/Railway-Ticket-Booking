from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database.session import get_db
from app.database.models import *
from app.core.dependencies import require_admin
from app.schemas import TrainCreate, StationCreate

router = APIRouter(prefix="/api/admin", tags=["Administration"], dependencies=[Depends(require_admin)])

@router.get("/dashboard")
async def dashboard(db: AsyncSession = Depends(get_db)):
    counts = {}
    for name, model in [("users",User),("trains",Train),("stations",Station),("bookings",Booking)]:
        counts[name] = (await db.execute(select(func.count()).select_from(model))).scalar_one()
    counts["confirmed"] = (await db.execute(select(func.count()).select_from(Booking).where(Booking.status=="CONFIRMED"))).scalar_one()
    counts["cancelled"] = (await db.execute(select(func.count()).select_from(Booking).where(Booking.status=="CANCELLED"))).scalar_one()
    return counts

@router.get("/users")
async def users(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return [{"id":u.id,"full_name":u.full_name,"email":u.email,"phone":u.phone,"role":u.role,"is_active":u.is_active} for u in result.scalars()]

@router.post("/trains", status_code=201)
async def add_train(payload: TrainCreate, db: AsyncSession = Depends(get_db)):
    if (await db.execute(select(Train).where(Train.number == payload.number))).scalar_one_or_none():
        raise HTTPException(409,"Train number already exists")
    train = Train(number=payload.number,name=payload.name,train_type=payload.train_type,is_active=payload.is_active)
    db.add(train); await db.commit(); await db.refresh(train)
    return {"id":train.id,"number":train.number,"name":train.name,"train_type":train.train_type,"is_active":train.is_active}

@router.patch("/trains/{train_id}")
async def update_train(train_id:int, payload:dict, db:AsyncSession=Depends(get_db)):
    train=await db.get(Train,train_id)
    if not train: raise HTTPException(404,"Train not found")
    for key in ("name","train_type","is_active","number"):
        if key in payload: setattr(train,key,payload[key])
    await db.commit(); await db.refresh(train)
    return {"id":train.id,"number":train.number,"name":train.name,"train_type":train.train_type,"is_active":train.is_active}

@router.delete("/trains/{train_id}",status_code=204)
async def delete_train(train_id:int, db:AsyncSession=Depends(get_db)):
    train=await db.get(Train,train_id)
    if not train: raise HTTPException(404,"Train not found")
    await db.delete(train); await db.commit()

@router.get("/stations")
async def admin_stations(db:AsyncSession=Depends(get_db)):
    result=await db.execute(select(Station).order_by(Station.code))
    return [{"id":s.id,"code":s.code,"name":s.name,"city":s.city,"state":s.state,"is_active":s.is_active} for s in result.scalars()]

@router.post("/stations",status_code=201)
async def add_station(payload:StationCreate,db:AsyncSession=Depends(get_db)):
    if (await db.execute(select(Station).where((Station.code==payload.code.upper())|(Station.name==payload.name)))).scalar_one_or_none():
        raise HTTPException(409,"Station already exists")
    station=Station(code=payload.code.upper(),name=payload.name,city=payload.city,state=payload.state)
    db.add(station); await db.commit(); await db.refresh(station)
    return {"id":station.id,"code":station.code,"name":station.name,"city":station.city,"state":station.state}

@router.get("/bookings")
async def all_bookings(pnr:str|None=None, db:AsyncSession=Depends(get_db)):
    query=select(Booking)
    if pnr: query=query.where(Booking.pnr==pnr.upper())
    query=query.options(selectinload(Booking.passengers),selectinload(Booking.booking_seats).selectinload(BookingSeat.seat).selectinload(Seat.coach),
                        selectinload(Booking.schedule).selectinload(TrainSchedule.train).selectinload(Train.routes),
                        selectinload(Booking.source_station),selectinload(Booking.destination_station)).order_by(Booking.created_at.desc())
    result=await db.execute(query)
    from app.routers.bookings import serialize_booking
    return [serialize_booking(b) for b in result.scalars()]
