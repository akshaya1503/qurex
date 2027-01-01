import numpy as np
import pandas as pd
import pytest

from app.ml import wait_time
from app.ml.wait_time import (
    DATA_SOURCE_SYNTHETIC,
    FEATURES,
    TARGET,
    WaitTimePredictor,
    build_synthetic_dataset,
    train_and_save_model,
)


def test_synthetic_dataset_has_expected_shape_and_is_reproducible():
    first = build_synthetic_dataset(rows=80, seed=7)
    second = build_synthetic_dataset(rows=80, seed=7)
    assert first.equals(second)
    assert set(FEATURES + [TARGET]).issubset(first.columns)
    assert (first[TARGET] >= 0).all()


def test_training_compares_models_and_predicts_without_negative_wait(tmp_path):
    model_path = tmp_path / "model.joblib"
    result = train_and_save_model(model_path, build_synthetic_dataset(rows=160, seed=11))

    assert result["selected_model"] in {"Linear Regression", "Random Forest Regressor", "Gradient Boosting Regressor"}
    assert set(result["metrics"]) == {"Linear Regression", "Random Forest Regressor", "Gradient Boosting Regressor"}
    assert all(
        {"mae", "rmse", "r2"} <= set(metrics["validation"])
        and {"mae", "rmse", "r2"} <= set(metrics["test"])
        for metrics in result["metrics"].values()
    )
    prediction = WaitTimePredictor(model_path).predict({
        "people_waiting": 5,
        "active_counters": 2,
        "average_service_duration": 10,
        "current_hour": 10,
        "day_of_week": 2,
        "customers_being_served": 1,
        "historical_waiting_time": 15,
        "service_category": "General",
    })
    assert prediction["estimated_wait_minutes"] >= 0
    assert prediction["data_source"] == "provided_training_dataset"


def test_training_handles_missing_feature_values(tmp_path):
    data = build_synthetic_dataset(rows=100, seed=5)
    data.loc[0, "people_waiting"] = np.nan
    data.loc[1, "service_category"] = None
    result = train_and_save_model(tmp_path / "missing.joblib", data)
    assert result["selected_model"]


def test_training_rejects_too_little_data(tmp_path):
    with pytest.raises(ValueError, match="At least 20"):
        train_and_save_model(tmp_path / "small.joblib", pd.DataFrame({
            **{feature: [1] * 4 for feature in FEATURES},
            TARGET: [1, 2, 3, 4],
        }))


def test_default_training_data_source_is_explicit(tmp_path, monkeypatch):
    monkeypatch.setattr(wait_time, "build_synthetic_dataset", lambda: build_synthetic_dataset(rows=100))
    result = train_and_save_model(tmp_path / "synthetic.joblib")
    assert result["data_source"] == DATA_SOURCE_SYNTHETIC
