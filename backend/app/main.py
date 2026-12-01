from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from app.core.config import settings
from app.database.session import init_db
from app.routers import auth, trains, bookings, admin, assistant

app = FastAPI(title="Railway Reservation API", version="1.0.0",
              description="A production-style fictional railway ticket booking demo.")
app.add_middleware(CORSMiddleware,
                   allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",")],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

app.include_router(auth.router)
app.include_router(trains.router)
app.include_router(bookings.router)
app.include_router(admin.router)
app.include_router(assistant.router)

@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "The request conflicts with an existing reservation or record."})

@app.on_event("startup")
async def startup():
    await init_db()

@app.get("/api/health")
async def health():
    return {"status":"healthy","service":"railway-reservation-api"}
