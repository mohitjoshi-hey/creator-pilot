"""Fetch Wikipedia pageview history up to the campaign as-of date.

Wikipedia daily pageviews are a public attention proxy, not creator growth.
No pageviews after the as-of date are requested or stored. Every fixed creator
topic gets a forecast and a rolling-origin 14-day backtest against a naive
"same as last 14 days" baseline on earlier windows.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPTS_DIR.parent
BACKEND_DIR = REPO_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import AS_OF_DATE  # noqa: E402
from app.services.trend_forecast import (  # noqa: E402
    BACKTEST_STEP_DAYS,
    HORIZON_DAYS,
    MIN_RECENT_DAYS,
    MIN_TRAIN_DAYS,
    TREND_TOPICS,
    backtest_topic,
)

ENDPOINT = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "en.wikipedia/all-access/user/{article}/daily/{start}/{end}"
)


def _request_json(url: str, *, retries: int = 4) -> dict:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "CreatorPilot/0.1 (research; public pageviews)"},
    )
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode())
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as exc:
            last_error = exc
            if attempt < retries - 1:
                time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"Wikimedia request failed after {retries} attempts: {last_error}")


def fetch_topic(article: str, start: date, end: date) -> tuple[list[str], list[int]]:
    url = ENDPOINT.format(
        article=urllib.parse.quote(article),
        start=start.strftime("%Y%m%d"),
        end=end.strftime("%Y%m%d"),
    )
    payload = _request_json(url)
    views_by_date = {}
    for item in payload.get("items", []):
        ts = item["timestamp"]
        day = date(int(ts[0:4]), int(ts[4:6]), int(ts[6:8]))
        if day <= end:
            views_by_date[day] = int(item["views"])
    dates = []
    views = []
    cursor = start
    while cursor <= end:
        dates.append(cursor.isoformat())
        views.append(views_by_date.get(cursor, 0))
        cursor += timedelta(days=1)
    return dates, views


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--as-of", default=AS_OF_DATE)
    parser.add_argument("--days", type=int, default=126)
    parser.add_argument("--out", default="backend/app/data/trend_snapshot.json")
    parser.add_argument("--sleep", type=float, default=1.0)
    args = parser.parse_args()

    end = date.fromisoformat(args.as_of)
    start = end - timedelta(days=args.days - 1)
    topics = []
    for index, topic in enumerate(TREND_TOPICS):
        dates, views = fetch_topic(topic["article"], start, end)
        backtest = backtest_topic(dates, views, end.isoformat())
        topics.append({**topic, "dates": dates, "views": views, "backtest": backtest})
        if backtest:
            print(
                f"{topic['label']}: {len(dates)} days, last={views[-1]}, "
                f"backtest model MAE(log1p)={backtest['model_mae_log1p']} vs "
                f"naive={backtest['naive_mae_log1p']} over {backtest['window_count']} windows"
            )
        else:
            print(f"{topic['label']}: {len(dates)} days, last={views[-1]}, backtest unavailable")
        if index < len(TREND_TOPICS) - 1 and args.sleep > 0:
            time.sleep(args.sleep)

    scored = [topic["backtest"] for topic in topics if topic["backtest"]]
    backtest_summary = None
    if scored:
        backtest_summary = {
            "topic_count": len(scored),
            "window_count_total": sum(item["window_count"] for item in scored),
            "mean_model_mae_log1p": round(
                sum(item["model_mae_log1p"] for item in scored) / len(scored), 4
            ),
            "mean_naive_mae_log1p": round(
                sum(item["naive_mae_log1p"] for item in scored) / len(scored), 4
            ),
            "mean_model_rmse_log1p": round(
                sum(item["model_rmse_log1p"] for item in scored) / len(scored), 4
            ),
            "mean_naive_rmse_log1p": round(
                sum(item["naive_rmse_log1p"] for item in scored) / len(scored), 4
            ),
            "model_wins": sum(item["model_wins"] for item in scored),
            "naive_wins": sum(item["naive_wins"] for item in scored),
            "horizon_days": HORIZON_DAYS,
            "min_train_days": MIN_TRAIN_DAYS,
            "step_days": BACKTEST_STEP_DAYS,
            "min_recent_days": MIN_RECENT_DAYS,
            "note": (
                "Rolling-origin backtests on earlier contiguous windows ending on or before "
                "the as-of date; each test window follows its training window. Lower error is "
                "better. Baseline predicts each of the next 14 days as the mean of the last "
                "14 training days."
            ),
        }
    forecast_end = end + timedelta(days=HORIZON_DAYS)
    out = {
        "source": "Wikimedia Pageviews API (en.wikipedia, user access, daily)",
        "as_of_date": end.isoformat(),
        "start_date": start.isoformat(),
        "forecast_horizon_days": HORIZON_DAYS,
        "forecast_window_start": (end + timedelta(days=1)).isoformat(),
        "forecast_window_end": forecast_end.isoformat(),
        "proxy_note": (
            "Wikipedia attention is only a proxy for creator opportunity; "
            "it is not measured creator growth."
        ),
        "backtest_summary": backtest_summary,
        "topics": topics,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2))
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
