from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.core.security import create_access_token, hash_password, verify_password
from app.database.mongodb import get_database
from app.schemas.common import TokenResponse, UserCreate, UserLogin, UserPublic
from app.services.auth import get_current_user

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate):
    db = get_database()
    email = payload.email.lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = {
        "_id": str(uuid4()), "name": payload.name, "email": email,
        "password_hash": hash_password(payload.password), "role": "customer",
        "is_active": True, "created_at": datetime.now(timezone.utc),
    }
    try:
        await db.users.insert_one(user)
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="An account with this email already exists") from exc
    public = UserPublic(
        id=user["_id"], name=user["name"], email=email, role=user["role"],
        center_id=user.get("center_id"), counter_ids=user.get("counter_ids", []),
    )
    return TokenResponse(access_token=create_access_token(user["_id"], user["role"]), user=public)


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin):
    user = await get_database().users.find_one({"email": payload.email.lower()})
    if not user or not user.get("is_active", True) or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    public = UserPublic(
        id=user["_id"], name=user["name"], email=user["email"], role=user["role"],
        center_id=user.get("center_id"), counter_ids=user.get("counter_ids", []),
    )
    return TokenResponse(access_token=create_access_token(user["_id"], user["role"]), user=public)


@router.get("/me", response_model=UserPublic)
async def me(user: dict = Depends(get_current_user)):
    return UserPublic(
        id=user["_id"], name=user["name"], email=user["email"], role=user["role"],
        center_id=user.get("center_id"), counter_ids=user.get("counter_ids", []),
    )
