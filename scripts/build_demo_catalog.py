"""Build a small pseudonymous demo creator catalog from Candidate B.

Only aggregate features are written. Creator names, channel titles, video
titles and raw channel/video identifiers are never emitted. Profiles are
selected deterministically from the test-period window.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

CATEGORY_NAMES = {
    1: "Film & Animation",
    2: "Autos & Vehicles",
    10: "Music",
    15: "Pets & Animals",
    17: "Sports",
    19: "Travel & Events",
    20: "Gaming",
    22: "People & Blogs",
    23: "Comedy",
    24: "Entertainment",
    25: "News & Politics",
    26: "Howto & Style",
    27: "Education",
    28: "Science & Technology",
    29: "Nonprofits & Activism",
}
CATEGORY_TAGS = {
    1: ["film", "animation", "entertainment"],
    2: ["auto", "vehicles", "ev"],
    10: ["music", "entertainment"],
    15: ["pets", "animals"],
    17: ["sports", "fitness", "health"],
    19: ["travel", "lifestyle"],
    20: ["gaming", "games", "entertainment"],
    22: ["people", "blogs", "lifestyle"],
    23: ["comedy", "entertainment"],
    24: ["entertainment", "lifestyle"],
    25: ["news", "politics", "finance"],
    26: ["howto", "style", "finance", "lifestyle"],
    27: ["education", "howto", "finance"],
    28: ["science", "technology", "ai", "software"],
    29: ["nonprofit", "activism", "education"],
}
FOCUS_CATEGORIES = [27, 26, 28, 20, 17, 2, 24, 25]
AS_OF = date(2024, 12, 10)
TEST_START = date(2024, 11, 30)
TEST_END = date(2024, 12, 4)


def main() -> int:
    if os.environ.get("CP_SANDBOX") != "1":
        print(
            "Refusing to load pickle outside sandbox. Run via scripts/run_sandboxed.py.",
            file=sys.stderr,
        )
        return 1

    import numpy as np
    import pandas as pd

    repo = Path(__file__).resolve().parent.parent
    df = pd.read_pickle(repo / "backend/data/raw/candidate_b/videos.pkl")

    subs = pd.to_numeric(df["subscribers"], errors="coerce")
    durations = pd.to_numeric(df["duration"], errors="coerce")
    raw_channels = df["channel_title"].astype(str).tolist()
    channel_hash = [hashlib.sha256(v.encode()).hexdigest() for v in raw_channels]

    # First pass: per-video records, no identifiers retained in output.
    records = []
    exact_history: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for i in range(len(df)):
        ts = df["view_timeseries"].iloc[i]
        dates = [d.date() for _, d in ts]
        views = [int(v) for v, _ in ts]
        d0 = dates[0]
        delta = {(d - d0).days: v for d, v in zip(dates, views, strict=False)}
        target = delta.get(6)
        if target is not None:
            exact_history[channel_hash[i]].append((d0.toordinal(), float(np.log1p(target))))
        title = str(df["title"].iloc[i])
        records.append(
            {
                "channel": channel_hash[i],
                "d0": d0,
                "d0n": d0.toordinal(),
                "category": int(float(df["category"].iloc[i]))
                if str(df["category"].iloc[i]) not in ("", "nan")
                else 0,
                "subscribers": float(subs.iloc[i]) if pd.notna(subs.iloc[i]) else 0.0,
                "duration": float(durations.iloc[i]) if pd.notna(durations.iloc[i]) else None,
                "title_chars": float(len(title)),
                "title_words": float(len(title.split())),
                "target": target,
                "delta": delta,
                "blacklisted": df["blacklisted"].iloc[i] is True,
            }
        )

    # Pool creator aggregates for test-period rows with exact target.
    pool: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        if TEST_START <= r["d0"] <= TEST_END and r["target"] is not None and not r["blacklisted"]:
            pool[r["channel"]].append(r)

    creators = []
    for cid, rows in pool.items():
        categories = [r["category"] for r in rows if r["category"]]
        category = max(set(categories), key=categories.count) if categories else 0
        if category not in CATEGORY_NAMES:
            continue
        growth_ratios = []
        jumps = []
        completeness = []
        for r in rows:
            d = r["delta"]
            v0 = max(float(d.get(0, 0)), 1.0)
            v6 = float(d.get(6, r["target"]))
            growth_ratios.append(v6 / v0)
            present = [d.get(k) for k in range(7) if k in d]
            completeness.append(len(present) / 7.0)
            if len(present) >= 2:
                ratios = [
                    max(float(present[j]), 1.0) / max(float(present[j - 1]), 1.0)
                    for j in range(1, len(present))
                ]
                jumps.extend(ratios)
        # History as of 2024-12-10: completed approximate day-7 windows strictly before as_of.
        as_of_n = AS_OF.toordinal()
        hist = [logv for d0n, logv in exact_history.get(cid, []) if d0n + 6 < as_of_n]
        durations_clean = [r["duration"] for r in rows if r["duration"] is not None]
        creators.append(
            {
                "channel": cid,
                "category_id": category,
                "category_name": CATEGORY_NAMES[category],
                "tags": CATEGORY_TAGS[category],
                "subscribers": float(np.median([r["subscribers"] for r in rows])),
                "median_duration_seconds": float(np.median(durations_clean))
                if durations_clean
                else 0.0,
                "median_title_chars": float(np.median([r["title_chars"] for r in rows])),
                "median_title_words": float(np.median([r["title_words"] for r in rows])),
                "history_count": len(hist),
                "history_avg_log1p_views": float(np.mean(hist)) if hist else None,
                "history_avg_views_proxy": float(np.expm1(np.mean(hist))) if hist else None,
                "audit_metrics": {
                    "median_growth_ratio_d0_to_d6": float(np.median(growth_ratios)),
                    "max_day_over_day_jump": float(max(jumps)) if jumps else 1.0,
                    "median_day_completeness_0_to_6": float(np.median(completeness)),
                    "test_window_videos": len(rows),
                },
            }
        )
        creators[-1]["_audit_flag"] = bool(
            creators[-1]["audit_metrics"]["median_growth_ratio_d0_to_d6"] > 40
            or creators[-1]["audit_metrics"]["max_day_over_day_jump"] > 8
        )

    selected = []
    selected_channels = set()
    for category in FOCUS_CATEGORIES:
        cat_pool = sorted(
            [c for c in creators if c["category_id"] == category],
            key=lambda c: (c["subscribers"], c["channel"]),
        )
        if not cat_pool:
            continue
        for q in (0.15, 0.5, 0.85):
            idx = int(round(q * (len(cat_pool) - 1)))
            candidate = cat_pool[idx]
            if candidate["channel"] not in selected_channels:
                selected.append(candidate)
                selected_channels.add(candidate["channel"])
        # Ensure flagged / high-growth example exists for conflict demonstration.
        flagged = sorted(
            cat_pool,
            key=lambda c: c["audit_metrics"]["median_growth_ratio_d0_to_d6"],
            reverse=True,
        )
        if flagged and flagged[0]["_audit_flag"] and flagged[0]["channel"] not in selected_channels:
            selected.append(flagged[0])
            selected_channels.add(flagged[0]["channel"])

    # Deterministic shuffle for pseudonymous IDs.
    selected.sort(key=lambda c: int(hashlib.sha256(c["channel"].encode()).hexdigest()[:8], 16))
    out_creators = []
    for i, c in enumerate(selected, start=1):
        out_creators.append(
            {
                "id": f"CP-{i:03d}",
                "category_id": c["category_id"],
                "category_name": c["category_name"],
                "tags": c["tags"],
                "subscribers": int(round(c["subscribers"])),
                "median_duration_seconds": round(c["median_duration_seconds"], 1),
                "median_title_chars": round(c["median_title_chars"], 1),
                "median_title_words": round(c["median_title_words"], 1),
                "history_count": c["history_count"],
                "history_avg_views_proxy": round(c["history_avg_views_proxy"], 1)
                if c["history_avg_views_proxy"] is not None
                else None,
                "audit_metrics": {
                    "median_growth_ratio_d0_to_d6": round(
                        c["audit_metrics"]["median_growth_ratio_d0_to_d6"], 2
                    ),
                    "max_day_over_day_jump": round(c["audit_metrics"]["max_day_over_day_jump"], 2),
                    "median_day_completeness_0_to_6": round(
                        c["audit_metrics"]["median_day_completeness_0_to_6"], 3
                    ),
                    "test_window_videos": c["audit_metrics"]["test_window_videos"],
                },
            }
        )

    out = {
        "as_of_date": AS_OF.isoformat(),
        "source_note": (
            "Aggregate features from Candidate B test-period videos "
            "(2024-11-30 to 2024-12-04). Names, titles and raw IDs removed; "
            "creator IDs are sequential pseudonyms assigned after deterministic "
            "shuffling. View-based history is an approximate day-7 proxy."
        ),
        "pricing_note": "All creator prices in the app are SIMULATED, not market quotes.",
        "creators": out_creators,
    }
    out_path = repo / "backend/app/data/demo_creators.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2))
    flagged_count = sum(
        1
        for c in out_creators
        if c["audit_metrics"]["median_growth_ratio_d0_to_d6"] > 40
        or c["audit_metrics"]["max_day_over_day_jump"] > 8
    )
    print(f"Wrote {out_path.relative_to(repo)} with {len(out_creators)} creators")
    print(f"Categories: {sorted(set(c['category_name'] for c in out_creators))}")
    print(f"Audit-flagged profiles: {flagged_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
