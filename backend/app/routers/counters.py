from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from app.database.mongodb import get_database
from app.schemas.common import CounterCreate, CounterStateUpdate, serialize_document
from app.services.auth import get_current_user, require_roles
from app.services.websocket import manager

router = APIRouter(prefix="/counters", tags=["counters"])


async def ensure_counter_access(counter: dict, user: dict) -> None:
    if user["role"] == "admin":
        return
    if user["role"] != "staff" or user.get("center_id") != counter["center_id"]:
        raise HTTPException(status_code=403, detail="This counter is not assigned to you")
    if counter["_id"] not in user.get("counter_ids", []):
        raise HTTPException(status_code=403, detail="This counter is not assigned to you")


@router.get("")
async def list_counters(center_id: str | None = None, user: dict = Depends(get_current_user)):
    query = {}
    if center_id:
        query["center_id"] = center_id
    if user["role"] == "staff":
        query["center_id"] = user.get("center_id")
        query["_id"] = {"$in": user.get("counter_ids", [])}
    return [serialize_document(item) async for item in get_database().counters.find(query)]


@router.post("", status_code=201)
async def create_counter(payload: CounterCreate, user: dict = Depends(require_roles("admin"))):
    db = get_database()
    if not await db.service_centers.find_one({"_id": payload.center_id, "active": True}):
        raise HTTPException(status_code=404, detail="Service center not found")
    counter = {
        "_id": str(uuid4()), **payload.model_dump(), "paused": False,
        "active": True, "created_at": datetime.now(timezone.utc),
    }
    await db.counters.insert_one(counter)
    return serialize_document(counter)


@router.patch("/{counter_id}/state")
async def set_counter_state(counter_id: str, payload: CounterStateUpdate, user: dict = Depends(get_current_user)):
    db = get_database()
    counter = await db.counters.find_one({"_id": counter_id, "active": True})
    if not counter:
        raise HTTPException(status_code=404, detail="Counter not found")
    await ensure_counter_access(counter, user)
    await db.counters.update_one({"_id": counter_id}, {"$set": {"paused": payload.paused}})
    await manager.broadcast(counter["center_id"], {"type": "counter.updated", "counter_id": counter_id, "paused": payload.paused})
    from app.routers.tokens import broadcast_snapshot

    await broadcast_snapshot(counter["center_id"])
    return {"id": counter_id, "paused": payload.paused}


@router.post("/{counter_id}/next")
async def call_next(counter_id: str, user: dict = Depends(get_current_user)):
    db = get_database()
    counter = await db.counters.find_one({"_id": counter_id, "active": True})
    if not counter:
        raise HTTPException(status_code=404, detail="Counter not found")
    await ensure_counter_access(counter, user)
    if counter.get("paused"):
        raise HTTPException(status_code=409, detail="Counter is paused")
    current = await db.tokens.find_one({"counter_id": counter_id, "status": "serving"})
    if current:
        raise HTTPException(status_code=409, detail="Complete or skip the current token before calling another")
    query = {"center_id": counter["center_id"], "status": "waiting"}
    if counter.get("service_ids"):
        query["service_id"] = {"$in": counter["service_ids"]}
    token = await db.tokens.find_one_and_update(
        query,
        {"$set": {"status": "serving", "counter_id": counter_id, "serving_started_at": datetime.now(timezone.utc)}},
        sort=[("created_at", 1)],
        return_document=True,
    )
    if not token:
        raise HTTPException(status_code=404, detail="No waiting customer is available for this counter")
    await db.counters.update_one(
        {"_id": counter_id},
        {"$set": {"current_token_id": token["_id"]}},
    )
    await db.notifications.insert_one({
        "_id": str(uuid4()), "user_id": token["customer_id"], "center_id": token["center_id"],
        "title": "It's your turn", "message": f"Token {token['token_number']} is now being served.",
        "read": False, "created_at": datetime.now(timezone.utc),
    })
    from app.routers.tokens import broadcast_snapshot

    await broadcast_snapshot(counter["center_id"])
    return serialize_document(token)
