from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.config import settings

engine = create_async_engine( #database bağlantıları için
    url = settings.DATABASE_URL,
    echo = False, #hard codelamadık
    pool_pre_ping = True
)

AsyncSessionLocal = async_sessionmaker( #birbirinden bağımsız senaryolar için
    bind = engine,
    expire_on_commit = False,
    autoflush = True
)

async def get_db(): #lifecycle

    async with AsyncSessionLocal() as session:          #with open("example.txt", "r") as file:
        yield session                                   #content = file.read()