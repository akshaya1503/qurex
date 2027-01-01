from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from app.database.mongodb import get_database
from app.schemas.common import ServiceCreate, serialize_document
from app.services.auth import get_current_user, require_roles

router = APIRouter(prefix="/services", tags=["services"])


@router.get("")
async def list_services(center_id: str | None = None, user: dict = Depends(get_current_user)):
    query = {"active": True}
    if center_id:
        query["center_id"] = center_id
    return [serialize_document(item) async for item in get_database().services.find(query)]


@router.post("", status_code=201)
async def create_service(payload: ServiceCreate, user: dict = Depends(require_roles("admin"))):
    db = get_database()
    if not await db.service_centers.find_one({"_id": payload.center_id, "active": True}):
        raise HTTPException(status_code=404, detail="Service center not found")
    service = {
        "_id": str(uuid4()), **payload.model_dump(), "active": True,
        "created_at": datetime.now(timezone.utc),
    }
    await db.services.insert_one(service)
    return serialize_document(service)


@router.delete("/{service_id}", status_code=204)
async def deactivate_service(service_id: str, user: dict = Depends(require_roles("admin"))):
    result = await get_database().services.update_one({"_id": service_id}, {"$set": {"active": False}})
    if not result.matched_count:
        raise HTTPException(status_code=404, detail="Service not found")
