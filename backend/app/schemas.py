from datetime import date
from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional

class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=20)
    password: str = Field(min_length=8, max_length=72)
    @field_validator("password")
    @classmethod
    def strong_password(cls, value):
        if not any(c.isupper() for c in value) or not any(c.isdigit() for c in value):
            raise ValueError("Password must contain an uppercase letter and a digit")
        return value

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    phone: str
    role: str
    model_config = {"from_attributes": True}

class StationOut(BaseModel):
    id: int
    code: str
    name: str
    city: str
    state: str
    model_config = {"from_attributes": True}

class PassengerIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    age: int = Field(ge=1, le=120)
    gender: str
    seat_id: int

class BookingIn(BaseModel):
    schedule_id: int
    source_station_id: int
    destination_station_id: int
    passengers: list[PassengerIn] = Field(min_length=1)

class SeatOut(BaseModel):
    id: int
    seat_number: str
    coach_code: str
    travel_class: str
    fare: float
    available: bool

class TrainCreate(BaseModel):
    number: str
    name: str
    train_type: str = "Express"
    is_active: bool = True

class StationCreate(BaseModel):
    code: str
    name: str
    city: str
    state: str
