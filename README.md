# Railway Reservation & Ticket Booking System

A complete full-stack fictional railway booking demo built with React, FastAPI, PostgreSQL, and Docker.

## Features

- Registration, login, JWT authentication, protected routes, and admin RBAC
- City/station autocomplete showing station names and codes, full route search, filters, and sorting
- Intermediate boarding/drop-off selection with segment-based time, distance, fare, and seat availability
- Simulated 1A, 2A, 3A, 3E, SL, CC, EC, and 2S fare/availability comparison
- Visual seat selection and passenger management
- Atomic, row-locking booking and cancellation transactions
- Unique PNRs and downloadable PDF tickets
- Booking history and administrator dashboard
- Repeatable fictional demo-data seeding

## Technology

React 18, TypeScript, Vite, Axios, TanStack Query, Tailwind-style custom CSS, Lucide; FastAPI, SQLAlchemy 2, Pydantic, JWT, bcrypt, PostgreSQL, Alembic, Pytest, Docker Compose.

## Run with Docker

```powershell
copy .env.example .env
docker compose up --build
```

Open the application at `http://localhost:5173`, API at `http://localhost:8000`, Swagger at `http://localhost:8000/docs`, and the n8n editor at `http://localhost:5678`.

Demo administrator: `admin@railway.demo` / `Admin@123456`

Demo traveller: `traveller@railway.demo` / `Traveller@123456`

Change demo credentials and `JWT_SECRET` before any real deployment.

## Website AI assistant

The floating Railway Assistant is available to signed-in users. It sends each new message and a stable session ID to the authenticated `POST /api/assistant/chat` endpoint; the backend forwards them to the published n8n workflow over the Docker network. n8n manages conversation context for that session, so prior turns are not resent with every message. The browser never calls n8n directly or receives an n8n credential.

The n8n workflow should contain a Chat Trigger connected to an AI Agent, the train-search HTTP tool, and a chat model. Set the trigger to **Embedded Chat**, enable **Make Chat Publicly Available**, and publish the workflow. The Compose setup binds the n8n editor/webhook port to `127.0.0.1`; keep it off public interfaces so chat access goes through the backend's JWT-protected endpoint. The backend's `N8N_CHAT_WEBHOOK_URL` must match the published Chat Trigger URL.

The current workflow uses Google Gemini. Alternatively, Ollama can provide a local model. The Compose setup includes Ollama; download the model once with:

```powershell
docker compose up -d ollama
docker compose exec ollama ollama pull qwen2.5:1.5b
```

In n8n, connect an **Ollama Chat Model** node configured with host `http://ollama:11434` to the AI Agent's **Chat Model** input. Model files persist in the `ollama_data` Docker volume.

## Database tables

`users`, `stations`, `trains`, `train_routes`, `train_schedules`, `coaches`, `seats`, `bookings`, `passengers`, and `booking_seats`.

Availability is journey-specific: a `booking_seats` row links a booking to a schedule and seat. Cancelling sets its active marker to `0`, which releases the seat while preserving history.
Active seat reservations also record route sequence bounds, allowing a seat to be booked on non-overlapping portions of the same train journey. PostgreSQL uses a range exclusion constraint; SQLite uses overlap triggers.

The sample station list spans major Indian cities and includes multiple Bengaluru stations. The fictional Bengaluru–Tirupati corridor has three demo services and the intermediate stops Chikkaballapur, Hindupur, Dharmavaram, and Anantapur. All times, fares, availability, RAC, and waitlist indicators are simulated, not live railway data.

## API overview

- `POST /api/auth/register`, `/api/auth/login`, `/api/auth/refresh`, `/api/auth/logout`, `GET /api/auth/me`
- `GET /api/stations`, `GET /api/trains`, `GET /api/trains/search`
- `GET /api/trains/{id}`, `/routes`, `/availability`
- `POST /api/bookings`, `GET /api/bookings`, `GET /api/bookings/{id}`, `GET /api/bookings/pnr/{pnr}`
- `POST /api/bookings/{id}/cancel`, `GET /api/bookings/{id}/pdf`
- `POST /api/assistant/chat` (signed-in users; proxies to the n8n Railway Assistant)
- `/api/admin/dashboard`, `/users`, `/trains`, `/stations`, `/bookings`

## Local development

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

```powershell
cd frontend
npm install
npm run dev
```

## Tests

```powershell
cd backend
pytest -q
```

Tests use an isolated SQLite database and cover registration, login, protected access, route search, booking validation, duplicate-seat prevention, cancellation, and reavailability.

## Booking and cancellation

Booking starts a transaction, locks the selected schedule and seat records, validates the route and seat ownership, creates passengers and booking-seat links, and commits once. Duplicate active links and transaction locks prevent concurrent double booking.

Cancellation locks the booking and associated reservation rows, changes the booking to `CANCELLED`, and marks reserved seats inactive. Repeated cancellation returns `409`.

## Architecture

```mermaid
flowchart LR
  Browser[React UI] -->|Axios / JWT| API[FastAPI]
  API --> ORM[SQLAlchemy]
  ORM --> DB[(PostgreSQL)]
  API --> PDF[PDF Ticket]
```

```mermaid
sequenceDiagram
  participant U as User
  participant A as API
  participant D as Database
  U->>A: Submit seats and passengers
  A->>D: Begin transaction and lock schedule/seats
  D-->>A: Availability confirmed
  A->>D: Create booking, passengers, seat links
  D-->>A: Commit
  A-->>U: PNR and confirmation
```

## Limitations

- The payment flow is simulated; no money is collected.
- Stations, trains, and tickets are fictional demo records.
- n8n runs as a separate editor service; its workflows still need to be configured and connected to the application API.
- Refresh tokens are returned for API use and kept by the browser demo client; production deployments should prefer secure HttpOnly refresh cookies.
