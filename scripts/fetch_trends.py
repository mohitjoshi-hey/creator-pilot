"""Fetch Wikipedia pageview history up to the campaign as-of date.

Wikipedia daily pageviews are a public attention proxy, not creator growth.
No pageviews after the as-of date are requested or stored.
"""

from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

TOPICS = [
    {
        "key": "ai",
        "label": "Artificial intelligence",
        "article": "Artificial_intelligence",
        "categories": ["Science & Technology", "Education"],
        "tags": ["ai", "technology", "software", "education"],
    },
    {
        "key": "personal_finance",
        "label": "Personal finance",
        "article": "Personal_finance",
        "categories": ["Education", "Howto & Style", "News & Politics"],
        "tags": ["finance", "money", "investing", "education"],
    },
    {
        "key": "electric_vehicle",
        "label": "Electric vehicle",
        "article": "Electric_vehicle",
        "categories": ["Autos & Vehicles", "Science & Technology"],
        "tags": ["auto", "ev", "technology"],
    },
    {
        "key": "fitness",
        "label": "Physical fitness",
        "article": "Physical_fitness",
        "categories": ["Sports", "Howto & Style"],
        "tags": ["fitness", "health", "lifestyle"],
    },
    {
        "key": "gaming",
        "label": "Video game",
        "article": "Video_game",
        "categories": ["Gaming"],
        "tags": ["gaming", "games", "entertainment"],
    },
]

ENDPOINT = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "en.wikipedia/all-access/user/{article}/daily/{start}/{end}"
)


def fetch_topic(article: str, start: date, end: date) -> tuple[list[str], list[int]]:
    url = ENDPOINT.format(
        article=urllib.parse.quote(article),
        start=start.strftime("%Y%m%d"),
        end=end.strftime("%Y%m%d"),
    )
    request = urllib.request.Request(url, headers={"User-Agent": "CreatorPilot/0.1 (research)"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode())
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
    parser.add_argument("--as-of", default="2024-12-04")
    parser.add_argument("--days", type=int, default=126)
    parser.add_argument("--out", default="backend/app/data/trend_snapshot.json")
    args = parser.parse_args()

    end = date.fromisoformat(args.as_of)
    start = end - timedelta(days=args.days - 1)
    topics = []
    for topic in TOPICS:
        dates, views = fetch_topic(topic["article"], start, end)
        topics.append({**topic, "dates": dates, "views": views})
        print(f"{topic['label']}: {len(dates)} days, last={views[-1]}")

    out = {
        "source": "Wikimedia Pageviews API (en.wikipedia, user access, daily)",
        "as_of_date": end.isoformat(),
        "start_date": start.isoformat(),
        "proxy_note": (
            "Wikipedia attention is only a proxy for creator opportunity; "
            "it is not measured creator growth."
        ),
        "topics": topics,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2))
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
