import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends

from app.core.config import settings
from app.database.mongodb import get_database
from app.ml.wait_time import WaitTimePredictor
from app.schemas.common import PredictionInput
from app.services.auth import get_current_user, require_roles

router = APIRouter(prefix="/predictions", tags=["predictions"])
predictor = WaitTimePredictor(settings.ml_model_path)


@router.post("/wait-time")
async def predict_wait_time(payload: PredictionInput, user: dict = Depends(get_current_user)):
    result = await asyncio.to_thread(predictor.predict, payload.model_dump())
    await get_database().predictions.insert_one({
        "_id": str(uuid4()), **payload.model_dump(), **result,
        "requested_by": user["_id"], "created_at": datetime.now(timezone.utc),
    })
    return result


@router.get("/model-metrics")
async def model_metrics(user: dict = Depends(require_roles("admin"))):
    return predictor.metrics()
