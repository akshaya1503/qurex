from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import EmailStr, Field
from pydantic import field_validator
from pymongo.errors import DuplicateKeyError

from app.core.security import hash_password
from app.database.mongodb import get_database
from app.schemas.common import APIModel, UserPublic, serialize_document
from app.services.auth import require_roles

router = APIRouter(prefix="/users", tags=["users"])


class StaffCreate(APIModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    center_id: str
    counter_ids: list[str] = Field(default_factory=list)

    @field_validator("password")
    @classmethod
    def bcrypt_password_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


@router.get("")
async def list_users(user: dict = Depends(require_roles("admin"))):
    cursor = get_database().users.find({}, {"password_hash": 0})
    return [serialize_document(item) async for item in cursor]


@router.post("/staff", response_model=UserPublic, status_code=201)
async def create_staff(payload: StaffCreate, user: dict = Depends(require_roles("admin"))):
    db = get_database()
    email = payload.email.lower()
    center = await db.service_centers.find_one({"_id": payload.center_id, "active": True})
    if not center:
        raise HTTPException(status_code=404, detail="Service center not found")
    if payload.counter_ids:
        assigned = await db.counters.count_documents({
            "_id": {"$in": payload.counter_ids}, "center_id": payload.center_id, "active": True,
        })
        if assigned != len(set(payload.counter_ids)):
            raise HTTPException(status_code=422, detail="Every assigned counter must belong to this service center")
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    staff = {
        "_id": str(uuid4()), "name": payload.name, "email": email,
        "password_hash": hash_password(payload.password), "role": "staff",
        "center_id": payload.center_id, "counter_ids": payload.counter_ids,
        "is_active": True, "created_at": datetime.now(timezone.utc),
    }
    try:
        await db.users.insert_one(staff)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="An account with this email already exists") from exc
    return UserPublic(
        id=staff["_id"], name=staff["name"], email=email, role="staff",
        center_id=staff["center_id"], counter_ids=staff["counter_ids"],
    )


@router.patch("/{user_id}/active")
async def set_user_active(user_id: str, active: bool, user: dict = Depends(require_roles("admin"))):
    result = await get_database().users.update_one({"_id": user_id, "role": {"$ne": "admin"}}, {"$set": {"is_active": active}})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found or cannot be changed")
    return {"id": user_id, "is_active": active}
