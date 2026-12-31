"""Runtime configuration for Creator Pilot."""

from __future__ import annotations

import os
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

DEFAULT_CAMPAIGN_DB_PATH = BACKEND_DIR / "data" / "campaigns.sqlite3"


def campaign_db_path() -> str:
    """Return the configured SQLite path from DATABASE_URL.

    Supports ``sqlite:///relative.db``, ``sqlite:////absolute/path.db`` and
    ``:memory:``. When DATABASE_URL is unset, campaigns persist to a local
    sqlite file under backend/data.
    """
    value = os.environ.get("DATABASE_URL", "").strip()
    if not value:
        return str(DEFAULT_CAMPAIGN_DB_PATH)
    if value.startswith("sqlite:///"):
        path = value[len("sqlite:///") :]
        return ":memory:" if path == ":memory:" else path
    if value in (":memory:", "sqlite:///:memory:"):
        return ":memory:"
    return value


def frontend_origins() -> list[str]:
    """Parse allowed frontend origins; never returns a wildcard by default."""
    raw = os.environ.get("FRONTEND_URL", "").strip()
    if not raw:
        raw = (
            "http://localhost:5173,http://127.0.0.1:5173,"
            "http://localhost:5174,http://127.0.0.1:5174,"
            "http://localhost:4173,http://127.0.0.1:4173"
        )
    origins: list[str] = []
    for item in raw.split(","):
        origin = item.strip().rstrip("/")
        if origin and origin not in origins:
            origins.append(origin)
    return origins
