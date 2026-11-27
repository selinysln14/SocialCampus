import pytest
import redis.asyncio as redis
from app.config import settings


@pytest.mark.asyncio
async def test_redis_connection():

    client = redis.from_url(settings.REDIS_URL, decode_responses=True)

    try:

        result = await client.ping()
        assert result is True

    finally:
        
        await client.aclose()