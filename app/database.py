import os

from sqlalchemy import URL
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool


#подключение к postgresql через asyncpg без orm
url = URL.create(
    "postgresql+asyncpg", username="tour", password=os.getenv("POSTGRES_PASSWORD", ""),
    host=os.getenv("POSTGRES_HOST", "db"), database="tour"
)
engine = create_async_engine(url, poolclass=NullPool)
