from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.database.mongodb import close_mongo_connection, connect_to_mongo
from app.routers import analytics, auth, counters, notifications, predictions, service_centers, services, tokens, users, websocket


@asynccontextmanager
async def lifespan(_: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()


app = FastAPI(title="QUREX Queue Management API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
for route in (
    auth.router, users.router, service_centers.router, services.router, counters.router,
    tokens.router, predictions.router, analytics.router, notifications.router, websocket.router,
):
    app.include_router(route, prefix="/api")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "qurex-api"}


frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
assets_dir = frontend_dist / "assets"
if assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def frontend(full_path: str):
    if not frontend_dist.is_dir():
        return JSONResponse(status_code=404, content={"detail": "Frontend build not found"})

    requested_file = (frontend_dist / full_path).resolve()
    if requested_file.is_relative_to(frontend_dist.resolve()) and requested_file.is_file():
        return FileResponse(requested_file)

    index_file = frontend_dist / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return JSONResponse(status_code=404, content={"detail": "Frontend build not found"})


@app.exception_handler(Exception)
async def unexpected_error_handler(_: Request, exc: Exception):
    if settings.environment == "development":
        detail = str(exc)
    else:
        detail = "An unexpected server error occurred"
    return JSONResponse(status_code=500, content={"detail": detail})
