import pytest
from sqlalchemy import text
from app.database import engine


@pytest.mark.asyncio
async def test_database_connection():

    try:
        async with engine.connect() as connection:

            result = await connection.execute(text("SELECT 1"))


            scalar_result = result.scalar()
            assert scalar_result == 1

    finally:
    
        await engine.dispose()