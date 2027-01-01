from fastapi import APIRouter, Depends, HTTPException

from app.database.mongodb import get_database
from app.schemas.common import serialize_document
from app.services.auth import get_current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(user: dict = Depends(get_current_user)):
    return [serialize_document(item) async for item in get_database().notifications.find({"user_id": user["_id"]}).sort("created_at", -1).limit(100)]


@router.patch("/{notification_id}/read")
async def mark_read(notification_id: str, user: dict = Depends(get_current_user)):
    result = await get_database().notifications.update_one(
        {"_id": notification_id, "user_id": user["_id"]}, {"$set": {"read": True}},
    )
    if not result.matched_count:
        raise HTTPException(status_code=404, detail="Notification not found")
    return {"id": notification_id, "read": True}
