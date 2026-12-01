import asyncio
from datetime import date, timedelta
from sqlalchemy import select
from app.database.session import engine, SessionLocal, init_db
from app.database.models import *
from app.core.security import hash_password
from app.core.config import settings

station_data=[
("NDLS","New Delhi","Delhi","Delhi"),("HWH","Howrah","Kolkata","West Bengal"),("CSMT","Mumbai Chhatrapati Shivaji","Mumbai","Maharashtra"),
("MAS","Chennai Central","Chennai","Tamil Nadu"),("SBC","Bengaluru City","Bengaluru","Karnataka"),("PUNE","Pune Junction","Pune","Maharashtra"),
("JP","Jaipur Junction","Jaipur","Rajasthan"),("LKO","Lucknow Junction","Lucknow","Uttar Pradesh"),("ADI","Ahmedabad Junction","Ahmedabad","Gujarat"),
("BBS","Bhubaneswar","Bhubaneswar","Odisha"),("HYB","Hyderabad Deccan","Hyderabad","Telangana"),("KGP","Kharagpur Junction","Kharagpur","West Bengal"),
("CNB","Kanpur Central","Kanpur","Uttar Pradesh"),("JHS","Jhansi Junction","Jhansi","Uttar Pradesh"),("BPL","Bhopal Junction","Bhopal","Madhya Pradesh"),
("PNBE","Patna Junction","Patna","Bihar"),("VSKP","Visakhapatnam","Visakhapatnam","Andhra Pradesh"),
("BNC","Bengaluru Cantt","Bengaluru","Karnataka"),("KJM","Krishnarajapuram","Bengaluru","Karnataka"),
("CBP","Chikkaballapur","Chikkaballapur","Karnataka"),("HUP","Hindupur","Hindupur","Andhra Pradesh"),
("DMM","Dharmavaram Junction","Dharmavaram","Andhra Pradesh"),("ATP","Anantapur","Anantapur","Andhra Pradesh"),
("TPTY","Tirupati","Tirupati","Andhra Pradesh"),("BZA","Vijayawada Junction","Vijayawada","Andhra Pradesh"),
("SC","Secunderabad Junction","Hyderabad","Telangana"),("KCG","Kacheguda","Hyderabad","Telangana"),
("ERS","Ernakulam Junction","Kochi","Kerala"),("TVC","Thiruvananthapuram Central","Thiruvananthapuram","Kerala"),
("CBE","Coimbatore Junction","Coimbatore","Tamil Nadu"),("MYS","Mysuru Junction","Mysuru","Karnataka"),
("GHY","Guwahati","Guwahati","Assam"),("AGC","Agra Cantt","Agra","Uttar Pradesh"),
("NGP","Nagpur Junction","Nagpur","Maharashtra"),("BRC","Vadodara Junction","Vadodara","Gujarat"),
("GKP","Gorakhpur Junction","Gorakhpur","Uttar Pradesh"),("ASR","Amritsar Junction","Amritsar","Punjab"),
("JAT","Jammu Tawi","Jammu","Jammu and Kashmir"),("LTT","Lokmanya Tilak Terminus","Mumbai","Maharashtra"),
("BDTS","Bandra Terminus","Mumbai","Maharashtra"),("R","Raipur Junction","Raipur","Chhattisgarh"),
("RNC","Ranchi Junction","Ranchi","Jharkhand"),("DLI","Old Delhi","Delhi","Delhi"),
("SDAH","Sealdah","Kolkata","West Bengal"),("GNT","Guntur Junction","Guntur","Andhra Pradesh"),
("TCR","Thrissur","Thrissur","Kerala"),("UDZ","Udaipur City","Udaipur","Rajasthan"),
("JBP","Jabalpur Junction","Jabalpur","Madhya Pradesh"),("BSB","Varanasi Junction","Varanasi","Uttar Pradesh"),
("DDN","Dehradun","Dehradun","Uttarakhand"),("HW","Haridwar Junction","Haridwar","Uttarakhand"),
("JU","Jodhpur Junction","Jodhpur","Rajasthan"),("ST","Surat","Surat","Gujarat"),
("RJT","Rajkot Junction","Rajkot","Gujarat"),("MAO","Madgaon Junction","Madgaon","Goa"),
("MAQ","Mangaluru Central","Mangaluru","Karnataka"),("TNA","Thane","Thane","Maharashtra"),
("KYN","Kalyan Junction","Kalyan","Maharashtra"),("PURI","Puri","Puri","Odisha"),
("VZM","Vizianagaram Junction","Vizianagaram","Andhra Pradesh"),("GWL","Gwalior Junction","Gwalior","Madhya Pradesh"),
("PRYJ","Prayagraj Junction","Prayagraj","Uttar Pradesh"),("PNVL","Panvel Junction","Panvel","Maharashtra"),
("MFP","Muzaffarpur Junction","Muzaffarpur","Bihar"),("DURG","Durg Junction","Durg","Chhattisgarh"),
("UBL","Hubballi Junction","Hubballi","Karnataka"),("TATA","Tatanagar Junction","Jamshedpur","Jharkhand"),
("BKN","Bikaner Junction","Bikaner","Rajasthan"),("HPT","Hosapete Junction","Hosapete","Karnataka")
]
train_data=[
(12951,"Rajdhani Executive","Rajdhani"),(12259,"Dakshin Express","Express"),(12627,"Karnataka Sampark","Superfast"),
(12009,"Shatabdi Premier","Shatabdi"),(12840,"Konark Deluxe","Express"),(12615,"Grand Trunk Link","Superfast"),
(12301,"Howrah Junction Superfast","Express"),(12860,"Gati Shakti","Express"),(12423,"Dibrugarh Raj","Rajdhani"),(22691,"Coastal Intercity","Intercity"),
(20901,"Demo Bengaluru Tirupati Express","Intercity"),(20603,"Demo Tirupati Intercity","Intercity"),
(20605,"Demo Saptagiri Link","Superfast")
]

async def seed():
    await init_db()
    async with SessionLocal() as db:
        stations={}
        for code,name,city,state in station_data:
            row=(await db.execute(select(Station).where(Station.code==code))).scalar_one_or_none()
            if not row:
                row=Station(code=code,name=name,city=city,state=state); db.add(row); await db.flush()
            stations[code]=row
        admin=(await db.execute(select(User).where(User.email==settings.ADMIN_EMAIL.lower()))).scalar_one_or_none()
        if not admin:
            db.add(User(full_name="Demo Administrator",email=settings.ADMIN_EMAIL.lower(),phone="9999999999",password_hash=hash_password(settings.ADMIN_PASSWORD),role="ADMIN"))
        user=(await db.execute(select(User).where(User.email=="traveller@railway.demo"))).scalar_one_or_none()
        if not user:
            db.add(User(full_name="Aarav Sharma",email="traveller@railway.demo",phone="9876543210",password_hash=hash_password("Traveller@123456"),role="USER"))
        await db.commit()
        corridors=[
            ["NDLS","CNB","LKO","PNBE","HWH"],["CSMT","PUNE","BPL","JHS","NDLS"],
            ["MAS","SBC","HYB","ADI"],["HWH","KGP","BBS","VSKP"],["NDLS","JP","ADI","PUNE","CSMT"]
        ]
        bengaluru_tirupati = [
            ("SBC", None, "06:00", 0), ("CBP", "07:10", "07:12", 75),
            ("HUP", "08:15", "08:17", 180), ("DMM", "10:00", "10:05", 315),
            ("ATP", "10:40", "10:42", 350), ("TPTY", "14:30", None, 500),
        ]
        bengaluru_tirupati_day = [
            ("SBC", None, "09:00", 0), ("CBP", "10:05", "10:07", 75),
            ("HUP", "11:10", "11:12", 180), ("DMM", "12:55", "13:00", 315),
            ("ATP", "13:35", "13:37", 350), ("TPTY", "17:25", None, 500),
        ]
        bengaluru_tirupati_evening = [
            ("SBC", None, "18:30", 0), ("CBP", "19:35", "19:37", 75),
            ("HUP", "20:40", "20:42", 180), ("DMM", "22:25", "22:30", 315),
            ("ATP", "23:05", "23:07", 350), ("TPTY", "03:00", None, 500),
        ]
        for i,(number,name,type_) in enumerate(train_data):
            train=(await db.execute(select(Train).where(Train.number==str(number)))).scalar_one_or_none()
            if not train:
                train=Train(number=str(number),name=name,train_type=type_,is_active=True); db.add(train); await db.flush()
            route_stops = [(code, None, None, seq * 180) for seq, code in enumerate(corridors[i%len(corridors)])]
            route_stops = {
                20901: bengaluru_tirupati,
                20603: bengaluru_tirupati_day,
                20605: bengaluru_tirupati_evening,
            }.get(number, route_stops)
            for seq,(code,arrival,departure,distance) in enumerate(route_stops):
                exists=(await db.execute(select(TrainRoute).where(TrainRoute.train_id==train.id,TrainRoute.sequence==seq))).scalar_one_or_none()
                if not exists:
                    if number in (20901, 20603, 20605):
                        route_arrival, route_departure = arrival, departure
                        route_distance = distance
                    else:
                        arrival_time=None if seq==0 else f"{(6+(seq*2))%24:02d}:{(10*seq)%60:02d}"
                        departure_time=None if seq==len(route_stops)-1 else f"{(7+(seq*2))%24:02d}:{(5*seq)%60:02d}"
                        route_arrival, route_departure = arrival_time, departure_time
                        route_distance = seq * 180
                    db.add(TrainRoute(train_id=train.id,station_id=stations[code].id,sequence=seq,distance_km=route_distance,
                                      arrival_time=route_arrival,departure_time=route_departure))
            for code,cls,fare,count in [
                ("A1","1A",5200,16),("A2","2A",3200,24),("B1","3A",2100,32),("M1","3E",1800,36),
                ("S1","SL",850,40),("C1","CC",1200,40),("E1","EC",2200,16),("D1","2S",450,64)
            ]:
                coach=(await db.execute(select(Coach).where(Coach.train_id==train.id,Coach.code==code))).scalar_one_or_none()
                if not coach:
                    coach=Coach(train_id=train.id,code=code,travel_class=cls,base_fare=fare); db.add(coach); await db.flush()
                    for n in range(1,count+1):
                        db.add(Seat(coach_id=coach.id,seat_number=f"{n:02d}",is_active=True))
                else:
                    coach.travel_class=cls
                    coach.base_fare=fare
            for offset in range(10):
                journey=date.today()+timedelta(days=offset)
                schedule=(await db.execute(select(TrainSchedule).where(TrainSchedule.train_id==train.id,TrainSchedule.journey_date==journey))).scalar_one_or_none()
                if not schedule:
                    db.add(TrainSchedule(train_id=train.id,journey_date=journey,status="SCHEDULED"))
        await db.commit()
        print("Database initialized and sample data seeded.")

if __name__=="__main__":
    asyncio.run(seed())
