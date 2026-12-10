import pytest_asyncio

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    create_async_engine
)

from app.config import settings
from app.database import get_db
from app.main import app


@pytest_asyncio.fixture
async def client():
    engine = create_async_engine(settings.DATABASE_URL)

    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()

            async def override_get_db():
                async with AsyncSession(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint"
                ) as session:
                    yield session

            app.dependency_overrides[get_db] = override_get_db

            try:
                async with AsyncClient(
                    transport=ASGITransport(app=app),
                    base_url="http://test"
                ) as test_client:
                    yield test_client

            finally:
                app.dependency_overrides.pop(get_db, None)
                await transaction.rollback()

    finally:
        await engine.dispose()



@pytest_asyncio.fixture
async def db_session():
    """A session inside a rolled-back transaction, shared with `chat_client`."""
    engine = create_async_engine(settings.DATABASE_URL)

    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()

            async with AsyncSession(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint"
            ) as session:
                yield session

            await transaction.rollback()

    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def chat_client(db_session):
    """Like `client`, but tests can also touch the DB through `db_session`."""
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test"
        ) as test_client:
            yield test_client

    finally:
        app.dependency_overrides.pop(get_db, None)
