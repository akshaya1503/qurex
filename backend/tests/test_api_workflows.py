import asyncio
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace

from fastapi import FastAPI, HTTPException, WebSocketDisconnect
from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.routers import auth as auth_router
from app.routers import tokens as token_router
from app.routers import websocket as websocket_router
from app.core.security import create_access_token
from app.schemas.common import StatusUpdate
from app.services import auth as auth_service


class FakeUsers:
    def __init__(self):
        self.documents = {}

    async def find_one(self, query):
        if "email" in query:
            return self.documents.get(query["email"])
        return next((item for item in self.documents.values() if item["_id"] == query.get("_id")), None)

    async def insert_one(self, document):
        self.documents[document["email"]] = document


class FakeTokens:
    def __init__(self, token):
        self.token = token

    async def find_one(self, query):
        return self.token if self.token["_id"] == query["_id"] else None

    async def update_one(self, query, update):
        if self.token["_id"] != query["_id"] or self.token["status"] != query["status"]:
            return SimpleNamespace(modified_count=0)
        self.token.update(update["$set"])
        return SimpleNamespace(modified_count=1)


class FakeHistory:
    def __init__(self):
        self.documents = []

    async def insert_one(self, document):
        self.documents.append(document)


def test_registration_login_and_me(monkeypatch):
    database = SimpleNamespace(users=FakeUsers())
    monkeypatch.setattr(auth_router, "get_database", lambda: database)
    monkeypatch.setattr(auth_service, "get_database", lambda: database)
    test_app = FastAPI()
    test_app.include_router(auth_router.router)

    with TestClient(test_app) as client:
        registration = client.post("/auth/register", json={
            "name": "Queue Customer",
            "email": "customer@example.com",
            "password": "secure password 123",
        })
        assert registration.status_code == 201
        account = registration.json()
        assert account["user"]["role"] == "customer"
        assert account["user"]["center_id"] is None
        assert database.users.documents["customer@example.com"]["password_hash"] != "secure password 123"

        duplicate = client.post("/auth/register", json={
            "name": "Queue Customer",
            "email": "customer@example.com",
            "password": "secure password 123",
        })
        assert duplicate.status_code == 409
        login = client.post("/auth/login", json={
            "email": "customer@example.com",
            "password": "secure password 123",
        })
        assert login.status_code == 200
        assert login.json()["user"]["id"] == account["user"]["id"]
        assert client.get("/auth/me", headers={
            "Authorization": f"Bearer {login.json()['access_token']}",
        }).json()["email"] == "customer@example.com"


def test_registration_rejects_password_over_bcrypt_byte_limit(monkeypatch):
    database = SimpleNamespace(users=FakeUsers())
    monkeypatch.setattr(auth_router, "get_database", lambda: database)
    test_app = FastAPI()
    test_app.include_router(auth_router.router)
    with TestClient(test_app) as client:
        response = client.post("/auth/register", json={
            "name": "Queue Customer",
            "email": "customer@example.com",
            "password": "a" * 73,
        })
    assert response.status_code == 422


def test_customer_can_only_cancel_own_waiting_token(monkeypatch):
    token = {
        "_id": "token-123", "customer_id": "customer-1", "center_id": "center-1",
        "service_id": "service-1", "status": "waiting",
        "created_at": datetime.now(timezone.utc) - timedelta(minutes=8),
    }
    history = FakeHistory()
    database = SimpleNamespace(tokens=FakeTokens(token), queue_history=history)
    monkeypatch.setattr(token_router, "get_database", lambda: database)
    async def no_broadcast(_):
        return None
    monkeypatch.setattr(token_router, "broadcast_snapshot", no_broadcast)

    response = asyncio.run(token_router.update_token_status(
        "token-123",
        StatusUpdate(status="cancelled"),
        {"_id": "customer-1", "role": "customer"},
    ))
    assert response == {"id": "token-123", "status": "cancelled"}
    assert history.documents[0]["status"] == "cancelled"
    assert history.documents[0]["wait_minutes"] >= 8


def test_customer_cannot_cancel_another_customers_token(monkeypatch):
    token = {
        "_id": "token-123", "customer_id": "customer-1", "center_id": "center-1",
        "service_id": "service-1", "status": "waiting",
        "created_at": datetime.now(timezone.utc),
    }
    database = SimpleNamespace(tokens=FakeTokens(token), queue_history=FakeHistory())
    monkeypatch.setattr(token_router, "get_database", lambda: database)

    with pytest.raises(HTTPException) as error:
        asyncio.run(token_router.update_token_status(
            "token-123",
            StatusUpdate(status="cancelled"),
            {"_id": "customer-2", "role": "customer"},
        ))
    assert error.value.status_code == 403


def test_production_settings_reject_a_weak_jwt_secret():
    with pytest.raises(ValidationError, match="Production requires"):
        Settings(environment="production", jwt_secret="short")


def test_websocket_authenticates_with_token_before_sending_queue_data(monkeypatch):
    class FakeQueue:
        async def find_one(self, *_args, **_kwargs):
            return None

        async def count_documents(self, _query):
            return 0

    class FakeCounters:
        async def count_documents(self, _query):
            return 2

    user = {"_id": "staff-1", "role": "staff", "center_id": "center-1", "is_active": True}

    class FakeUsers:
        async def find_one(self, query):
            return user if query.get("_id") == user["_id"] else None

    database = SimpleNamespace(tokens=FakeQueue(), counters=FakeCounters(), users=FakeUsers())
    monkeypatch.setattr(websocket_router, "get_database", lambda: database)
    test_app = FastAPI()
    test_app.include_router(websocket_router.router)

    with TestClient(test_app) as client:
        with client.websocket_connect("/ws/centers/center-1") as socket:
            socket.send_json({"token": create_access_token("staff-1", "staff")})
            snapshot = socket.receive_json()
            assert snapshot["type"] == "queue.snapshot"
            assert snapshot["waiting_count"] == 0
            assert snapshot["active_counters"] == 2


def test_websocket_rejects_an_invalid_access_token():
    test_app = FastAPI()
    test_app.include_router(websocket_router.router)

    with TestClient(test_app) as client:
        with client.websocket_connect("/ws/centers/center-1") as socket:
            socket.send_json({"token": "invalid"})
            with pytest.raises(WebSocketDisconnect) as error:
                socket.receive_json()
    assert error.value.code == 4401
