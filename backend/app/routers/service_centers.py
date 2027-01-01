from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from app.database.mongodb import get_database
from app.schemas.common import CenterCreate, serialize_document
from app.services.auth import get_current_user, require_roles

router = APIRouter(prefix="/centers", tags=["service centers"])


@router.get("")
async def list_centers(user: dict = Depends(get_current_user)):
    return [serialize_document(item) async for item in get_database().service_centers.find({"active": True})]


@router.get("/{center_id}")
async def get_center(center_id: str, user: dict = Depends(get_current_user)):
    center = await get_database().service_centers.find_one({"_id": center_id, "active": True})
    if not center:
        raise HTTPException(status_code=404, detail="Service center not found")
    return serialize_document(center)


@router.post("", status_code=201)
async def create_center(payload: CenterCreate, user: dict = Depends(require_roles("admin"))):
    center = {
        "_id": str(uuid4()), **payload.model_dump(), "active": True,
        "created_at": datetime.now(timezone.utc),
    }
    await get_database().service_centers.insert_one(center)
    return serialize_document(center)


@router.patch("/{center_id}")
async def update_center(center_id: str, payload: CenterCreate, user: dict = Depends(require_roles("admin"))):
    result = await get_database().service_centers.update_one({"_id": center_id}, {"$set": payload.model_dump()})
    if not result.matched_count:
        raise HTTPException(status_code=404, detail="Service center not found")
    return {"id": center_id, **payload.model_dump()}
