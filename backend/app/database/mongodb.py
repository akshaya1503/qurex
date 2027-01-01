from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

client: AsyncIOMotorClient | None = None
database: AsyncIOMotorDatabase | None = None


async def connect_to_mongo() -> None:
    global client, database
    client = AsyncIOMotorClient(settings.mongodb_url, serverSelectionTimeoutMS=5000, tz_aware=True)
    await client.admin.command("ping")
    database = client[settings.database_name]
    await database.users.create_index("email", unique=True)
    await database.tokens.create_index([("center_id", 1), ("service_id", 1), ("created_at", -1)])
    await database.tokens.create_index([("customer_id", 1), ("created_at", -1)])
    await database.tokens.create_index([("center_id", 1), ("counter_id", 1), ("status", 1)])
    await database.counters.create_index([("center_id", 1), ("name", 1)], unique=True)
    await database.service_centers.create_index("name")
    await database.services.create_index([("center_id", 1), ("name", 1)], unique=True)
    await database.notifications.create_index([("user_id", 1), ("created_at", -1)])


async def close_mongo_connection() -> None:
    global client, database
    if client is not None:
        client.close()
    client = None
    database = None


def get_database() -> AsyncIOMotorDatabase:
    if database is None:
        raise RuntimeError("Database is not connected")
    return database
