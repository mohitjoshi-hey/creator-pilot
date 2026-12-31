"""Runtime configuration for Creator Pilot."""

from __future__ import annotations

from pathlib import Path

AS_OF_DATE = "2024-12-10"
AS_OF_DATE_NOTE = (
    "All data retrieval, feature engineering, predictions, trend forecasts and "
    "explanations are restricted to information available on or before this date."
)

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
REPO_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "app" / "data"
CATALOG_PATH = DATA_DIR / "demo_creators.json"
TREND_SNAPSHOT_PATH = DATA_DIR / "trend_snapshot.json"
MODEL_ARTIFACT_PATH = BACKEND_DIR / "models" / "creator_pilot_model.joblib"
MODEL_METRICS_PATH = REPO_DIR / "docs" / "research" / "model_eval.json"

DEMO_BUDGET_INR = 1_000_000.0
INTERVAL_LEVEL = 0.8
PRICING_LABEL = "SIMULATED"
APPROXIMATE_TARGET_LABEL = "APPROXIMATE DAY-7 PROXY"
TOTAL_RANGE_NOTE = "Plain sum of per-creator 80% bounds; not a joint 80% plan interval."
