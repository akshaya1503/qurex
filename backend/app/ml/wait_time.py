from pathlib import Path
from threading import Lock
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

FEATURES = [
    "people_waiting",
    "active_counters",
    "average_service_duration",
    "current_hour",
    "day_of_week",
    "customers_being_served",
    "historical_waiting_time",
    "service_category",
]
NUMERIC_FEATURES = [feature for feature in FEATURES if feature != "service_category"]
TARGET = "waiting_time_minutes"
DATA_SOURCE_SYNTHETIC = "synthetic_development_data"


def build_synthetic_dataset(rows: int = 1800, seed: int = 42) -> pd.DataFrame:
    """Create clearly-labelled development data; this is never presented as customer history."""
    rng = np.random.default_rng(seed)
    people_waiting = rng.integers(0, 80, rows)
    active_counters = rng.integers(1, 10, rows)
    duration = rng.uniform(3, 35, rows)
    current_hour = rng.integers(8, 21, rows)
    day = rng.integers(0, 7, rows)
    being_served = rng.integers(0, 10, rows)
    history = rng.uniform(0, 100, rows)
    categories = rng.choice(["General", "Payments", "Admissions", "Consultation", "Documents"], rows)
    category_factor = pd.Series(categories).map({
        "General": 1.0, "Payments": 0.8, "Admissions": 1.15,
        "Consultation": 1.3, "Documents": 0.9,
    }).to_numpy()
    peak_factor = np.where((current_hour >= 11) & (current_hour <= 14), 1.2, 1.0)
    workload = (people_waiting + being_served * 0.55) * duration / active_counters
    target = np.maximum(0, workload * category_factor * peak_factor * 0.67 + history * 0.16 + rng.normal(0, 3.2, rows))
    return pd.DataFrame({
        "people_waiting": people_waiting,
        "active_counters": active_counters,
        "average_service_duration": duration,
        "current_hour": current_hour,
        "day_of_week": day,
        "customers_being_served": being_served,
        "historical_waiting_time": history,
        "service_category": categories,
        TARGET: target,
    })


def _pipeline(model: Any) -> Pipeline:
    preprocess = ColumnTransformer([
        ("numeric", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]), NUMERIC_FEATURES),
        ("category", Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("one_hot", OneHotEncoder(handle_unknown="ignore")),
        ]), ["service_category"]),
    ])
    return Pipeline([("preprocess", preprocess), ("model", model)])


def train_and_save_model(model_path: str | Path, dataset: pd.DataFrame | None = None) -> dict[str, Any]:
    data = dataset.copy() if dataset is not None else build_synthetic_dataset()
    data = data.dropna(subset=[TARGET])
    for column in NUMERIC_FEATURES:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    data["service_category"] = data["service_category"].where(data["service_category"].notna(), np.nan).astype(object)
    if len(data) < 20:
        raise ValueError("At least 20 usable examples are required to train the waiting-time model")
    X, y = data[FEATURES], data[TARGET].astype(float)
    X_train_validation, X_test, y_train_validation, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42,
    )
    X_train, X_validation, y_train, y_validation = train_test_split(
        X_train_validation, y_train_validation, test_size=0.25, random_state=42,
    )
    candidates = {
        "Linear Regression": LinearRegression(),
        "Random Forest Regressor": RandomForestRegressor(n_estimators=140, min_samples_leaf=2, random_state=42, n_jobs=-1),
        "Gradient Boosting Regressor": GradientBoostingRegressor(random_state=42),
    }
    validation_metrics: dict[str, dict[str, float]] = {}
    results: dict[str, dict[str, dict[str, float]]] = {}
    trained: dict[str, Pipeline] = {}
    for name, estimator in candidates.items():
        pipeline = _pipeline(estimator)
        pipeline.fit(X_train, y_train)
        predictions = pipeline.predict(X_validation)
        validation_metrics[name] = {
            "mae": float(mean_absolute_error(y_validation, predictions)),
            "rmse": float(np.sqrt(mean_squared_error(y_validation, predictions))),
            "r2": float(r2_score(y_validation, predictions)),
        }
        trained[name] = pipeline
    winner = min(validation_metrics, key=lambda name: validation_metrics[name]["rmse"])
    for name, pipeline in trained.items():
        predictions = pipeline.predict(X_test)
        results[name] = {
            "validation": validation_metrics[name],
            "test": {
                "mae": float(mean_absolute_error(y_test, predictions)),
                "rmse": float(np.sqrt(mean_squared_error(y_test, predictions))),
                "r2": float(r2_score(y_test, predictions)),
            },
        }
    selected_model = _pipeline(candidates[winner])
    selected_model.fit(X_train_validation, y_train_validation)
    model_path = Path(model_path)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "model": selected_model,
        "model_name": winner,
        "metrics": results,
        "data_source": "provided_training_dataset" if dataset is not None else DATA_SOURCE_SYNTHETIC,
    }, model_path)
    return {"selected_model": winner, "metrics": results, "data_source": "provided_training_dataset" if dataset is not None else DATA_SOURCE_SYNTHETIC}


class WaitTimePredictor:
    def __init__(self, model_path: str | Path):
        self.model_path = Path(model_path)
        self.bundle: dict[str, Any] | None = None
        self._load_lock = Lock()

    def ensure_ready(self) -> None:
        if self.bundle is not None:
            return
        with self._load_lock:
            if self.bundle is None:
                if not self.model_path.exists():
                    train_and_save_model(self.model_path)
                self.bundle = joblib.load(self.model_path)

    def predict(self, features: dict[str, Any]) -> dict[str, Any]:
        return self.predict_many([features])[0]

    def predict_many(self, feature_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        self.ensure_ready()
        rows = pd.DataFrame([{name: features[name] for name in FEATURES} for features in feature_rows])
        predictions = self.bundle["model"].predict(rows)
        return [{
            "estimated_wait_minutes": round(max(0.0, float(prediction)), 1),
            "model_name": self.bundle["model_name"],
            "data_source": self.bundle["data_source"],
        } for prediction in predictions]

    def metrics(self) -> dict[str, Any]:
        self.ensure_ready()
        return {"selected_model": self.bundle["model_name"], "metrics": self.bundle["metrics"], "data_source": self.bundle["data_source"]}
