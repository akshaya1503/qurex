from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.database.mongodb import get_database
from app.services.auth import get_current_user, require_roles

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard")
async def dashboard(center_id: str | None = None, user: dict = Depends(require_roles("admin", "staff"))):
    db = get_database()
    if user["role"] == "staff":
        if center_id and center_id != user.get("center_id"):
            raise HTTPException(status_code=403, detail="This service center is not assigned to you")
        center_id = user.get("center_id")
    query = {"center_id": center_id} if center_id else {}
    total_tokens = await db.tokens.count_documents(query)
    waiting = await db.tokens.count_documents({**query, "status": "waiting"})
    serving = await db.tokens.count_documents({**query, "status": "serving"})
    completed = await db.tokens.count_documents({**query, "status": "completed"})
    active_counters = await db.counters.count_documents({**query, "active": True, "paused": False})
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    history_query = {**query, "created_at": {"$gte": cutoff}}
    pipeline = [
        {"$match": history_query},
        {"$group": {"_id": None, "average_wait_minutes": {"$avg": "$wait_minutes"}, "no_shows": {"$sum": {"$cond": [{"$eq": ["$status", "skipped"]}, 1, 0]}}, "completed": {"$sum": {"$cond": [{"$eq": ["$status", "completed"]}, 1, 0]}}}},
    ]
    history = await db.queue_history.aggregate(pipeline).to_list(length=1)
    average_wait = round(history[0]["average_wait_minutes"], 1) if history and history[0]["average_wait_minutes"] else 0
    by_hour = await db.tokens.aggregate([
        {"$match": {**query, "created_at": {"$gte": cutoff}}},
        {"$group": {"_id": {"$hour": "$created_at"}, "count": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
    ]).to_list(length=24)
    by_service = await db.tokens.aggregate([
        {"$match": {**query, "created_at": {"$gte": cutoff}}},
        {"$group": {"_id": "$service_id", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]).to_list(length=20)
    centers = await db.service_centers.count_documents({"active": True})
    service_ids = [item["_id"] for item in by_service]
    service_names = {
        service["_id"]: service["name"]
        async for service in db.services.find({"_id": {"$in": service_ids}})
    } if service_ids else {}
    return {
        "total_customers": await db.users.count_documents({"role": "customer", "is_active": True}),
        "total_tokens": total_tokens, "waiting_customers": waiting,
        "currently_serving": serving, "active_counters": active_counters,
        "completed_services": completed, "average_wait_minutes": average_wait,
        "no_show_count": history[0]["no_shows"] if history else 0,
        "no_show_rate": round(history[0]["no_shows"] / max(1, history[0]["no_shows"] + history[0]["completed"]), 3) if history else 0,
        "service_centers": centers,
        "peak_hours": [{"hour": item["_id"], "count": item["count"]} for item in by_hour],
        "service_performance": [
            {"service_id": item["_id"], "service_name": service_names.get(item["_id"], "Other service"), "tokens": item["count"]}
            for item in by_service
        ],
    }


@router.get("/centers")
async def compare_centers(user: dict = Depends(require_roles("admin"))):
    db = get_database()
    centers = await db.service_centers.find({"active": True}).to_list(length=500)
    if not centers:
        return []
    center_ids = [center["_id"] for center in centers]
    token_rows = await db.tokens.aggregate([
        {"$match": {"center_id": {"$in": center_ids}}},
        {"$group": {
            "_id": "$center_id",
            "total_tokens": {"$sum": 1},
            "waiting": {"$sum": {"$cond": [{"$eq": ["$status", "waiting"]}, 1, 0]}},
            "serving": {"$sum": {"$cond": [{"$eq": ["$status", "serving"]}, 1, 0]}},
            "completed": {"$sum": {"$cond": [{"$eq": ["$status", "completed"]}, 1, 0]}},
        }},
    ]).to_list(length=500)
    counter_rows = await db.counters.aggregate([
        {"$match": {"center_id": {"$in": center_ids}, "active": True, "paused": False}},
        {"$group": {"_id": "$center_id", "active_counters": {"$sum": 1}}},
    ]).to_list(length=500)
    wait_rows = await db.queue_history.aggregate([
        {"$match": {"center_id": {"$in": center_ids}, "created_at": {"$gte": datetime.now(timezone.utc) - timedelta(days=30)}}},
        {"$group": {"_id": "$center_id", "average_wait_minutes": {"$avg": "$wait_minutes"}}},
    ]).to_list(length=500)
    token_map = {row["_id"]: row for row in token_rows}
    counter_map = {row["_id"]: row["active_counters"] for row in counter_rows}
    wait_map = {row["_id"]: row["average_wait_minutes"] for row in wait_rows}
    return [{
        "center_id": center["_id"], "name": center["name"],
        "total_tokens": token_map.get(center["_id"], {}).get("total_tokens", 0),
        "waiting": token_map.get(center["_id"], {}).get("waiting", 0),
        "serving": token_map.get(center["_id"], {}).get("serving", 0),
        "completed": token_map.get(center["_id"], {}).get("completed", 0),
        "active_counters": counter_map.get(center["_id"], 0),
        "average_wait_minutes": round(wait_map.get(center["_id"], 0) or 0, 1),
    } for center in centers]


@router.get("/recommendations")
async def recommendations(center_id: str | None = None, user: dict = Depends(require_roles("admin"))):
    db = get_database()
    match = {"center_id": center_id} if center_id else {}
    waiting = await db.tokens.aggregate([
        {"$match": {**match, "status": "waiting"}},
        {"$group": {"_id": "$center_id", "count": {"$sum": 1}}},
    ]).to_list(length=100)
    counter_rows = await db.counters.aggregate([
        {"$match": {**match, "active": True, "paused": False}},
        {"$group": {"_id": "$center_id", "count": {"$sum": 1}}},
    ]).to_list(length=100)
    counters_by_center = {item["_id"]: item["count"] for item in counter_rows}
    suggestions = []
    for queue in waiting:
        counters = counters_by_center.get(queue["_id"], 0)
        if queue["count"] >= max(8, counters * 5):
            suggestions.append({
                "center_id": queue["_id"], "type": "counter_capacity",
                "priority": "high" if queue["count"] >= max(16, counters * 9) else "medium",
                "message": f"{queue['count']} customers are waiting; review whether an additional counter should be opened.",
                "requires_admin_approval": True,
            })
    return {"recommendations": suggestions, "generated_at": datetime.now(timezone.utc)}


@router.get("/reports")
async def queue_report(
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    center_id: str | None = None,
    user: dict = Depends(require_roles("admin")),
):
    now = datetime.now(timezone.utc)
    start = from_date or now - timedelta(days=7)
    end = to_date or now
    if start > end:
        raise HTTPException(status_code=422, detail="from_date must be earlier than to_date")
    query = {"created_at": {"$gte": start, "$lte": end}}
    if center_id:
        query["center_id"] = center_id
    return await get_database().queue_history.find(query, {"_id": 0}).sort("created_at", -1).limit(1000).to_list(length=1000)
