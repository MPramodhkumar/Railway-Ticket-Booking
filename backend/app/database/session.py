from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession
from app.core.config import settings
from app.database.base import Base

engine = create_async_engine(settings.DATABASE_URL, echo=False, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def get_db():
    async with SessionLocal() as session:
        yield session

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if engine.dialect.name == "sqlite":
            await conn.execute(text("PRAGMA foreign_keys=OFF"))
            await conn.run_sync(migrate_legacy_sqlite_reservations)
            await conn.execute(text("PRAGMA foreign_keys=ON"))
            await conn.execute(text("""
                CREATE TRIGGER IF NOT EXISTS tr_booking_seats_no_overlap_insert
                BEFORE INSERT ON booking_seats
                WHEN NEW.active_booking_marker = '1' AND EXISTS (
                    SELECT 1 FROM booking_seats existing
                    WHERE existing.schedule_id = NEW.schedule_id
                      AND existing.seat_id = NEW.seat_id
                      AND existing.active_booking_marker = '1'
                      AND MAX(existing.start_sequence, NEW.start_sequence) < MIN(existing.end_sequence, NEW.end_sequence)
                )
                BEGIN SELECT RAISE(ABORT, 'Seat is already reserved for an overlapping route segment'); END
            """))
            await conn.execute(text("""
                CREATE TRIGGER IF NOT EXISTS tr_booking_seats_no_overlap_update
                BEFORE UPDATE OF schedule_id, seat_id, active_booking_marker, start_sequence, end_sequence ON booking_seats
                WHEN NEW.active_booking_marker = '1' AND EXISTS (
                    SELECT 1 FROM booking_seats existing
                    WHERE existing.id != NEW.id AND existing.schedule_id = NEW.schedule_id
                      AND existing.seat_id = NEW.seat_id
                      AND existing.active_booking_marker = '1'
                      AND MAX(existing.start_sequence, NEW.start_sequence) < MIN(existing.end_sequence, NEW.end_sequence)
                )
                BEGIN SELECT RAISE(ABORT, 'Seat is already reserved for an overlapping route segment'); END
            """))
        else:
            await conn.execute(text("ALTER TABLE booking_seats ADD COLUMN IF NOT EXISTS start_sequence INTEGER NOT NULL DEFAULT 0"))
            await conn.execute(text("ALTER TABLE booking_seats ADD COLUMN IF NOT EXISTS end_sequence INTEGER NOT NULL DEFAULT 1"))
            await conn.execute(text("ALTER TABLE booking_seats DROP CONSTRAINT IF EXISTS uq_active_reservation"))
            await conn.execute(text("""
                UPDATE booking_seats bs SET
                    start_sequence = COALESCE((SELECT tr.sequence FROM bookings b
                        JOIN train_schedules ts ON ts.id = b.schedule_id
                        JOIN train_routes tr ON tr.train_id = ts.train_id AND tr.station_id = b.source_station_id
                        WHERE b.id = bs.booking_id), 0),
                    end_sequence = COALESCE((SELECT tr.sequence FROM bookings b
                        JOIN train_schedules ts ON ts.id = b.schedule_id
                        JOIN train_routes tr ON tr.train_id = ts.train_id AND tr.station_id = b.destination_station_id
                        WHERE b.id = bs.booking_id), 1)
            """))
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS btree_gist"))
            await conn.execute(text("""
                DO $$ BEGIN
                  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ex_booking_seats_no_overlap') THEN
                    ALTER TABLE booking_seats ADD CONSTRAINT ex_booking_seats_no_overlap
                    EXCLUDE USING gist (
                      schedule_id WITH =, seat_id WITH =,
                      int4range(start_sequence, end_sequence, '[)') WITH &&
                    ) WHERE (active_booking_marker = '1');
                  END IF;
                END $$
            """))

def migrate_legacy_sqlite_reservations(connection):
    from sqlalchemy import inspect
    inspector = inspect(connection)
    if "booking_seats" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("booking_seats")}
    if "start_sequence" not in columns:
        connection.exec_driver_sql("ALTER TABLE booking_seats ADD COLUMN start_sequence INTEGER NOT NULL DEFAULT 0")
    if "end_sequence" not in columns:
        connection.exec_driver_sql("ALTER TABLE booking_seats ADD COLUMN end_sequence INTEGER NOT NULL DEFAULT 1")
    unique_constraints = inspector.get_unique_constraints("booking_seats")
    if not any(item.get("name") == "uq_active_reservation" for item in unique_constraints):
        return
    connection.exec_driver_sql("""
        UPDATE booking_seats SET
          start_sequence = COALESCE((SELECT tr.sequence FROM bookings b
            JOIN train_schedules ts ON ts.id=b.schedule_id
            JOIN train_routes tr ON tr.train_id=ts.train_id AND tr.station_id=b.source_station_id
            WHERE b.id=booking_seats.booking_id), 0),
          end_sequence = COALESCE((SELECT tr.sequence FROM bookings b
            JOIN train_schedules ts ON ts.id=b.schedule_id
            JOIN train_routes tr ON tr.train_id=ts.train_id AND tr.station_id=b.destination_station_id
            WHERE b.id=booking_seats.booking_id), 1)
    """)
    connection.exec_driver_sql("ALTER TABLE booking_seats RENAME TO booking_seats_legacy")
    connection.exec_driver_sql("""
        CREATE TABLE booking_seats (
          id INTEGER NOT NULL PRIMARY KEY,
          booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
          schedule_id INTEGER NOT NULL REFERENCES train_schedules(id) ON DELETE CASCADE,
          seat_id INTEGER NOT NULL REFERENCES seats(id) ON DELETE RESTRICT,
          active_booking_marker VARCHAR(1) NOT NULL,
          start_sequence INTEGER NOT NULL,
          end_sequence INTEGER NOT NULL,
          created_at DATETIME NOT NULL,
          updated_at DATETIME NOT NULL,
          CONSTRAINT ck_booking_seat_route_range CHECK (end_sequence > start_sequence)
        )
    """)
    connection.exec_driver_sql("""
        INSERT INTO booking_seats
          (id,booking_id,schedule_id,seat_id,active_booking_marker,start_sequence,end_sequence,created_at,updated_at)
        SELECT id,booking_id,schedule_id,seat_id,active_booking_marker,start_sequence,end_sequence,created_at,updated_at
        FROM booking_seats_legacy
    """)
    connection.exec_driver_sql("DROP TABLE booking_seats_legacy")
    connection.exec_driver_sql("CREATE INDEX ix_booking_seats_booking_id ON booking_seats (booking_id)")
    connection.exec_driver_sql("CREATE INDEX ix_booking_seats_schedule_id ON booking_seats (schedule_id)")
    connection.exec_driver_sql("CREATE INDEX ix_booking_seats_seat_id ON booking_seats (seat_id)")
    connection.exec_driver_sql("CREATE INDEX ix_booking_seats_schedule_seat ON booking_seats (schedule_id, seat_id)")
