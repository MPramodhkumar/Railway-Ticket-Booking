import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.database.base import Base
from app.database.session import get_db
from app.main import app

engine=create_async_engine("sqlite+aiosqlite:///./test.db")
TestingSession=async_sessionmaker(engine,expire_on_commit=False,class_=AsyncSession)

async def override_db():
    async with TestingSession() as session:
        yield session

@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app.dependency_overrides[get_db]=override_db
    yield
    app.dependency_overrides.clear()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app,raise_app_exceptions=True),base_url="http://test") as c:
        yield c
