import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database.mongodb import get_database
from app.ml.wait_time import WaitTimePredictor
from app.schemas.common import QueueTokenCreate, StatusUpdate, serialize_document
from app.services.auth import get_current_user
from app.services.websocket import manager
from app.core.config import settings
from app.routers.counters import ensure_counter_access

router = APIRouter(prefix="/tokens", tags=["queue tokens"])
predictor = WaitTimePredictor(settings.ml_model_path)
ALLOWED_TRANSITIONS = {
    "waiting": {"serving", "skipped", "cancelled"},
    "serving": {"completed", "skipped"},
}


async def broadcast_snapshot(center_id: str) -> None:
    db = get_database()
    waiting_tokens = await db.tokens.find(
        {"center_id": center_id, "status": "waiting"},
    ).sort("created_at", 1).to_list(length=2000)
    waiting = len(waiting_tokens)
    serving = await db.tokens.find_one({"center_id": center_id, "status": "serving"}, sort=[("serving_started_at", 1)])
    counters = await db.counters.count_documents({"center_id": center_id, "active": True, "paused": False})
    services = {
        service["_id"]: service async for service in db.services.find({"center_id": center_id, "active": True})
    }
    serving_rows = await db.tokens.aggregate([
        {"$match": {"center_id": center_id, "status": "serving"}},
        {"$group": {"_id": "$service_id", "count": {"$sum": 1}}},
    ]).to_list(length=500)
    serving_counts = {item["_id"]: item["count"] for item in serving_rows}
    service_waiting: dict[str, list[dict]] = {}
    for token in waiting_tokens:
        service_waiting.setdefault(token["service_id"], []).append(token)
    predictions: list[tuple[str, dict]] = []
    now = datetime.now(timezone.utc)
    for service_id, tokens in service_waiting.items():
        service = services.get(service_id)
        if not service:
            continue
        service_counters = await db.counters.count_documents({
            "center_id": center_id, "active": True, "paused": False,
            "$or": [{"service_ids": {"$size": 0}}, {"service_ids": service_id}],
        })
        for position, token in enumerate(tokens):
            predictions.append((token["_id"], {
                "people_waiting": len(tokens) - position - 1,
                "active_counters": max(1, service_counters),
                "average_service_duration": service["average_duration_minutes"],
                "current_hour": now.hour,
                "day_of_week": now.weekday(),
                "customers_being_served": serving_counts.get(service_id, 0),
                "historical_waiting_time": token.get("estimated_wait_minutes", service["average_duration_minutes"]),
                "service_category": service["name"],
            }))
    if predictions:
        estimates = await asyncio.to_thread(predictor.predict_many, [item[1] for item in predictions])
        for (token_id, _), estimate in zip(predictions, estimates):
            await db.tokens.update_one(
                {"_id": token_id, "status": "waiting"},
                {"$set": {"estimated_wait_minutes": estimate["estimated_wait_minutes"], "updated_at": now}},
            )
    for token in waiting_tokens[:2]:
        result = await db.tokens.update_one(
            {"_id": token["_id"], "approach_notified": {"$ne": True}},
            {"$set": {"approach_notified": True}},
        )
        if result.modified_count:
            await db.notifications.insert_one({
                "_id": str(uuid4()), "user_id": token["customer_id"], "center_id": center_id,
                "title": "Your turn is approaching",
                "message": f"Token {token['token_number']} is near the front of the queue.",
                "read": False, "created_at": now,
            })
    await manager.broadcast(center_id, {
        "type": "queue.snapshot",
        "waiting_count": waiting,
        "current_serving_token": serving.get("token_number") if serving else None,
        "active_counters": counters,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    })


@router.post("", status_code=201)
async def create_token(payload: QueueTokenCreate, user: dict = Depends(get_current_user)):
    db = get_database()
    if user["role"] != "customer":
        raise HTTPException(status_code=403, detail="Only customers can create queue tokens")
    center = await db.service_centers.find_one({"_id": payload.center_id, "active": True})
    service = await db.services.find_one({"_id": payload.service_id, "center_id": payload.center_id, "active": True})
    if not center or not service:
        raise HTTPException(status_code=404, detail="Service center or service was not found")
    waiting = await db.tokens.count_documents({
        "center_id": payload.center_id, "service_id": payload.service_id, "status": "waiting",
    })
    active_counters = await db.counters.count_documents({
        "center_id": payload.center_id, "active": True, "paused": False,
        "$or": [{"service_ids": {"$size": 0}}, {"service_ids": payload.service_id}],
    })
    if active_counters == 0:
        raise HTTPException(status_code=409, detail="This service has no active counters right now")
    serving = await db.tokens.count_documents({
        "center_id": payload.center_id, "service_id": payload.service_id, "status": "serving",
    })
    now = datetime.now(timezone.utc)
    day_key = now.strftime("%Y%m%d")
    sequence = await db.sequences.find_one_and_update(
        {"_id": f"{payload.center_id}:{payload.service_id}:{day_key}"},
        {"$inc": {"value": 1}}, upsert=True, return_document=True,
    )
    historical = await db.queue_history.aggregate([
        {"$match": {"center_id": payload.center_id, "service_id": payload.service_id, "wait_minutes": {"$gte": 0}}},
        {"$group": {"_id": None, "average_wait": {"$avg": "$wait_minutes"}}},
    ]).to_list(length=1)
    historical_wait = (
        float(historical[0]["average_wait"])
        if historical and historical[0].get("average_wait") is not None
        else float(service["average_duration_minutes"])
    )
    conditions = {
        "people_waiting": waiting, "active_counters": active_counters,
        "average_service_duration": service["average_duration_minutes"],
        "current_hour": now.hour, "day_of_week": now.weekday(),
        "customers_being_served": serving, "historical_waiting_time": historical_wait,
        "service_category": service["name"],
    }
    estimate = await asyncio.to_thread(predictor.predict, conditions)
    token = {
        "_id": str(uuid4()), "token_number": f"{service['name'][:3].upper()}-{sequence['value']:03d}",
        "center_id": payload.center_id, "service_id": payload.service_id,
        "customer_id": user["_id"], "status": "waiting",
        "estimated_wait_minutes": estimate["estimated_wait_minutes"],
        "prediction_source": estimate["data_source"], "counter_id": None,
        "center_name": center["name"], "service_name": service["name"],
        "created_at": now, "updated_at": now,
    }
    await db.tokens.insert_one(token)
    await db.predictions.insert_one({
        "_id": str(uuid4()), "token_id": token["_id"], "center_id": payload.center_id,
        **conditions, **estimate, "created_at": now,
    })
    await broadcast_snapshot(payload.center_id)
    return serialize_document(token)


@router.get("/mine")
async def my_tokens(status_filter: str | None = Query(default=None, alias="status"), user: dict = Depends(get_current_user)):
    query = {"customer_id": user["_id"]}
    if status_filter:
        if status_filter not in {"waiting", "serving", "completed", "skipped", "cancelled"}:
            raise HTTPException(status_code=422, detail="Unsupported token status")
        query["status"] = status_filter
    return [serialize_document(item) async for item in get_database().tokens.find(query).sort("created_at", -1).limit(100)]


@router.get("/center/{center_id}")
async def center_queue(center_id: str, user: dict = Depends(get_current_user)):
    query = {"center_id": center_id, "status": {"$in": ["waiting", "serving"]}}
    if user["role"] == "customer":
        query["customer_id"] = user["_id"]
    elif user["role"] == "staff" and user.get("center_id") != center_id:
        raise HTTPException(status_code=403, detail="This service center is not assigned to you")
    return [serialize_document(item) async for item in get_database().tokens.find(query).sort("created_at", 1).limit(200)]


@router.patch("/{token_id}/status")
async def update_token_status(token_id: str, payload: StatusUpdate, user: dict = Depends(get_current_user)):
    if payload.status not in {"serving", "completed", "skipped", "cancelled"}:
        raise HTTPException(status_code=422, detail="Unsupported token status")
    db = get_database()
    token = await db.tokens.find_one({"_id": token_id})
    if not token:
        raise HTTPException(status_code=404, detail="Token not found")
    if user["role"] == "customer":
        if token["customer_id"] != user["_id"] or payload.status != "cancelled":
            raise HTTPException(status_code=403, detail="Customers may only cancel their own waiting tokens")
    elif user["role"] in {"staff", "admin"}:
        if user["role"] == "staff":
            counter = await db.counters.find_one({"_id": token.get("counter_id")}) if token.get("counter_id") else None
            if not counter:
                if user.get("center_id") != token["center_id"]:
                    raise HTTPException(status_code=403, detail="This queue is not assigned to you")
            else:
                await ensure_counter_access(counter, user)
        if payload.status == "cancelled":
            raise HTTPException(status_code=403, detail="Staff cannot cancel customer tokens")
    else:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if payload.status not in ALLOWED_TRANSITIONS.get(token["status"], set()):
        raise HTTPException(status_code=409, detail=f"Cannot change token from {token['status']} to {payload.status}")
    now = datetime.now(timezone.utc)
    result = await db.tokens.update_one(
        {"_id": token_id, "status": token["status"]},
        {"$set": {"status": payload.status, "updated_at": now}},
    )
    if not result.modified_count:
        raise HTTPException(status_code=409, detail="Token status changed; refresh the queue and try again")
    if payload.status in {"completed", "skipped", "cancelled"}:
        if token.get("counter_id"):
            await db.counters.update_one(
                {"_id": token["counter_id"], "current_token_id": token_id},
                {"$set": {"current_token_id": None}},
            )
        actual_wait = token.get("serving_started_at", now) - token["created_at"]
        await db.queue_history.insert_one({
            "_id": str(uuid4()), "token_id": token_id, "center_id": token["center_id"],
            "service_id": token["service_id"], "customer_id": token["customer_id"],
            "status": payload.status, "wait_minutes": max(0.0, actual_wait.total_seconds() / 60),
            "created_at": now,
        })
    await broadcast_snapshot(token["center_id"])
    return {"id": token_id, "status": payload.status}
