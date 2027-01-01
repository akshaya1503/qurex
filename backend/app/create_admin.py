import asyncio
import os
import sys
from uuid import uuid4

from app.core.security import hash_password
from app.database.mongodb import close_mongo_connection, connect_to_mongo, get_database


async def main() -> None:
    email = os.getenv("QUREX_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("QUREX_ADMIN_PASSWORD", "")
    name = os.getenv("QUREX_ADMIN_NAME", "QUREX Administrator").strip()
    if not email or len(password) < 12:
        raise SystemExit("Set QUREX_ADMIN_EMAIL and a QUREX_ADMIN_PASSWORD of at least 12 characters.")
    await connect_to_mongo()
    try:
        db = get_database()
        existing = await db.users.find_one({"email": email})
        if existing:
            raise SystemExit("An account already uses QUREX_ADMIN_EMAIL.")
        await db.users.insert_one({
            "_id": str(uuid4()), "name": name, "email": email,
            "password_hash": hash_password(password), "role": "admin",
            "is_active": True,
        })
    finally:
        await close_mongo_connection()
    print("Administrator account created.")


if __name__ == "__main__":
    asyncio.run(main())
