from collections import defaultdict
import logging

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self.connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, center_id: str, websocket: WebSocket) -> None:
        self.connections[center_id].add(websocket)

    def disconnect(self, center_id: str, websocket: WebSocket) -> None:
        self.connections[center_id].discard(websocket)
        if not self.connections[center_id]:
            self.connections.pop(center_id, None)

    async def broadcast(self, center_id: str, payload: dict) -> None:
        stale: list[WebSocket] = []
        for connection in tuple(self.connections.get(center_id, ())):
            try:
                await connection.send_json(payload)
            except (WebSocketDisconnect, RuntimeError):
                stale.append(connection)
            except Exception:
                logger.exception("Unexpected error while broadcasting a queue update")
                stale.append(connection)
        for connection in stale:
            self.disconnect(center_id, connection)


manager = ConnectionManager()
