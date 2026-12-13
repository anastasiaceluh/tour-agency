import asyncio

from app.database import engine
from app.tables import metadata


#создание таблиц базы данных
async def create_schema():
    async with engine.begin() as conn:
        await conn.run_sync(metadata.create_all)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(create_schema())
