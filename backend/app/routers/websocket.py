from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt

from app.core.config import settings
from app.database.mongodb import get_database
from app.services.websocket import manager

router = APIRouter(tags=["real-time"])


@router.websocket("/ws/centers/{center_id}")
async def center_queue_socket(websocket: WebSocket, center_id: str):
    await websocket.accept()
    try:
        credentials = await websocket.receive_json()
    except WebSocketDisconnect:
        return
    except ValueError:
        await websocket.close(code=4401)
        return
    try:
        token = credentials.get("token") if isinstance(credentials, dict) else None
        if not isinstance(token, str) or not token:
            await websocket.close(code=4401)
            return
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        user = await get_database().users.find_one({"_id": payload.get("sub"), "is_active": True})
        if not user:
            await websocket.close(code=4401)
            return
        if user["role"] == "staff" and user.get("center_id") != center_id:
            await websocket.close(code=4403)
            return
    except (JWTError, RuntimeError):
        await websocket.close(code=4401)
        return
    await manager.connect(center_id, websocket)
    try:
        db = get_database()
        serving = await db.tokens.find_one(
            {"center_id": center_id, "status": "serving"},
            sort=[("serving_started_at", 1)],
        )
        await websocket.send_json({
            "type": "queue.snapshot",
            "center_id": center_id,
            "waiting_count": await db.tokens.count_documents({"center_id": center_id, "status": "waiting"}),
            "current_serving_token": serving.get("token_number") if serving else None,
            "active_counters": await db.counters.count_documents({
                "center_id": center_id, "active": True, "paused": False,
            }),
        })
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(center_id, websocket)
