"""Validate Candidate B (Zenodo 14602718) inside the isolated sandbox.

Only aggregate statistics are emitted. Creator names, channel titles, video
titles and raw channel/video identifiers never appear in the output.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import pickletools
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

EXPECTED_MD5 = "c87a70e4ff0c437d58513f5e60830225"
ALLOWED_GLOBALS = {
    "_new_Index.Index",
    "builtins.slice",
    "datetime.datetime",
    "datetime.timezone",
    "ndarray.dtype",
    "numpy._core.multiarray._reconstruct",
    "numpy.ndarray",
    "pandas._libs.internals._unpickle_block",
    "pandas.core.frame.DataFrame",
    "pandas.core.indexes.base._new_Index",
    "pandas.core.indexes.range.RangeIndex",
    "pandas.core.internals.managers.BlockManager",
    "timezone.timedelta",
}

SPLITS = {
    "train": (date(2024, 9, 30), date(2024, 11, 10)),
    "calibration": (date(2024, 11, 17), date(2024, 11, 23)),
    "test": (date(2024, 11, 30), date(2024, 12, 4)),
}

CATEGORY_NAMES = {
    "1": "Film & Animation",
    "2": "Autos & Vehicles",
    "10": "Music",
    "15": "Pets & Animals",
    "17": "Sports",
    "19": "Travel & Events",
    "20": "Gaming",
    "22": "People & Blogs",
    "23": "Comedy",
    "24": "Entertainment",
    "25": "News & Politics",
    "26": "Howto & Style",
    "27": "Education",
    "28": "Science & Technology",
    "29": "Nonprofits & Activism",
}


def md5sum(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_opcodes(path: Path) -> dict:
    globals_seen: Counter[str] = Counter()
    reducers: Counter[str] = Counter()
    strings: list[str] = []
    with path.open("rb") as handle:
        for op, arg, _ in pickletools.genops(handle):
            name = op.name
            if name == "GLOBAL":
                globals_seen[arg] += 1
            elif name in ("SHORT_BINUNICODE", "BINUNICODE", "UNICODE"):
                strings.append(arg)
                strings = strings[-2:]
            elif name == "STACK_GLOBAL":
                if len(strings) >= 2:
                    globals_seen[f"{strings[-2]}.{strings[-1]}"] += 1
            elif name in ("REDUCE", "INST", "OBJ", "NEWOBJ", "NEWOBJ_EX"):
                reducers[name] += 1
    unexpected = sorted(set(globals_seen) - ALLOWED_GLOBALS)
    if unexpected:
        raise RuntimeError(f"Unexpected pickle globals: {unexpected}")
    return {"globals": dict(sorted(globals_seen.items())), "reducers": dict(reducers)}


def parse_duration(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        numeric = float(value)
        return numeric if math.isfinite(numeric) else None
    return None


def main() -> int:
    if os.environ.get("CP_SANDBOX") != "1":
        print(
            "Refusing to load pickle outside sandbox. Run via scripts/run_sandboxed.py.",
            file=sys.stderr,
        )
        return 1

    repo = Path(__file__).resolve().parent.parent
    pickle_path = repo / "backend/data/raw/candidate_b/videos.pkl"
    output_path = repo / "docs/research/dataset_validation.json"

    checksum = md5sum(pickle_path)
    if checksum != EXPECTED_MD5:
        raise RuntimeError(f"Checksum mismatch: {checksum} != {EXPECTED_MD5}")
    opcode_scan = scan_opcodes(pickle_path)

    import numpy as np
    import pandas as pd

    df = pd.read_pickle(pickle_path)
    out: dict = {
        "source": {
            "zenodo_record": 14602718,
            "doi": "10.5281/zenodo.14602718",
            "file": "videos.pkl",
            "size_bytes": pickle_path.stat().st_size,
            "md5_expected": EXPECTED_MD5,
            "md5_actual": checksum,
            "checksum_verified": True,
            "opcode_scan": opcode_scan,
            "loaded_in_sandbox": True,
            "sandbox": "bwrap --unshare-net --unshare-pid, env -i, read-only repo bind",
            "credentials_present": False,
        },
        "schema": {
            "rows": int(df.shape[0]),
            "columns": list(df.columns),
            "has_upload_date_column": False,
            "non_null_counts": {c: int(df[c].notna().sum()) for c in df.columns},
        },
    }

    # Pseudonymous grouping only inside this process; no identifiers emitted.
    channel_keys = [hashlib.sha256(str(v).encode()).hexdigest() for v in df["channel_title"]]
    synthetic_id = {key: f"creator_{i:05d}" for i, key in enumerate(sorted(set(channel_keys)))}
    channel_ids = [synthetic_id[k] for k in channel_keys]

    videos_per_channel = Counter(channel_ids)
    vpc_values = np.array(list(videos_per_channel.values()))
    out["creator_depth"] = {
        "unique_channels": len(videos_per_channel),
        "videos_per_channel": {
            "min": int(vpc_values.min()),
            "median": float(np.median(vpc_values)),
            "mean": float(vpc_values.mean()),
            "max": int(vpc_values.max()),
        },
        "channels_with_at_least": {
            str(t): int((vpc_values >= t).sum()) for t in (1, 2, 3, 5, 10, 20)
        },
    }

    records: list[dict] = []
    gap_counts: Counter[int] = Counter()
    readings: list[int] = []
    first_dates: list[date] = []
    last_dates: list[date] = []
    duration_seconds = []
    blacklisted_true = 0
    subscriber_after_upload_note = (
        "subscribers is captured in the same fetch as the first view reading "
        "(the day after upload in the author's collector), so it is a "
        "post-upload observation and not a historical as-of-upload snapshot."
    )

    for i in range(len(df)):
        ts = df["view_timeseries"].iloc[i]
        dates = [d.date() for _, d in ts]
        views = [int(v) for v, _ in ts]
        d0 = dates[0]
        delta_to_views = {(d - d0).days: v for d, v in zip(dates, views, strict=False)}
        exact = delta_to_views.get(6)
        near = exact
        if near is None:
            near = delta_to_views.get(5, delta_to_views.get(7))
        readings.append(len(dates))
        first_dates.append(d0)
        last_dates.append(dates[-1])
        if len(dates) > 1:
            deltas = [(dates[j + 1] - dates[j]).days for j in range(len(dates) - 1)]
            gap_counts.update(deltas)
        bl = df["blacklisted"].iloc[i]
        if bl is True:
            blacklisted_true += 1
        duration_seconds.append(parse_duration(df["duration"].iloc[i]))
        records.append(
            {
                "channel": channel_ids[i],
                "d0": d0,
                "d0n": d0.toordinal(),
                "exact": exact,
                "near": near,
                "blacklisted": bl is True,
            }
        )

    readings_arr = np.array(readings)
    out["observations"] = {
        "first_reading_date_min": str(min(first_dates)),
        "first_reading_date_max": str(max(first_dates)),
        "last_reading_date_max": str(max(last_dates)),
        "distinct_first_reading_dates": len(set(first_dates)),
        "first_readings_by_month": dict(
            sorted(Counter(d.strftime("%Y-%m") for d in first_dates).items())
        ),
        "readings_per_video": {
            "min": int(readings_arr.min()),
            "median": float(np.median(readings_arr)),
            "mean": float(readings_arr.mean()),
            "max": int(readings_arr.max()),
            "at_least_7": int((readings_arr >= 7).sum()),
            "at_least_8": int((readings_arr >= 8).sum()),
            "at_least_15": int((readings_arr >= 15).sum()),
            "at_least_30": int((readings_arr >= 30).sum()),
        },
        "consecutive_gaps_days": {
            "total": int(sum(gap_counts.values())),
            "gap_1": int(gap_counts[1]),
            "gap_2": int(gap_counts[2]),
            "gap_gt_1": int(sum(v for k, v in gap_counts.items() if k > 1)),
            "max_gap": int(max(gap_counts)),
        },
        "approx_day7_proxy": {
            "definition": "views at calendar delta day 6 from first reading",
            "exact_delta6_available": int(sum(1 for r in records if r["exact"] is not None)),
            "nearest_delta5_or_7_fallback": int(
                sum(1 for r in records if r["exact"] is None and r["near"] is not None)
            ),
            "within_1_day_available": int(sum(1 for r in records if r["near"] is not None)),
            "verified_day7_outcome": False,
            "note": (
                "No upload timestamp is present. Author collector selects videos "
                "uploaded the previous day, so delta-6 from first reading is an "
                "approximate day-7 proxy (roughly +/-1 day age uncertainty), "
                "not a verified day-7 outcome."
            ),
        },
    }

    out["blacklisted"] = {
        "true_count": blacklisted_true,
        "true_share": blacklisted_true / len(df),
        "not_blacklisted_or_missing": int(len(df) - blacklisted_true),
        "handling": "exclude rows with blacklisted == True from modelling",
    }

    dur_arr = np.array([d for d in duration_seconds if d is not None], dtype=float)
    out["duration_seconds"] = {
        "non_null": int(len(dur_arr)),
        "missing": int(len(df) - len(dur_arr)),
        "min": float(dur_arr.min()),
        "p10": float(np.percentile(dur_arr, 10)),
        "median": float(np.median(dur_arr)),
        "p90": float(np.percentile(dur_arr, 90)),
        "max": float(dur_arr.max()),
        "le_60s": int((dur_arr <= 60).sum()),
        "gt_60s": int((dur_arr > 60).sum()),
        "gt_600s": int((dur_arr > 600).sum()),
        "handling": "log1p-transformed feature plus missing indicator; outliers retained",
    }

    subs = pd.to_numeric(df["subscribers"], errors="coerce")
    out["subscribers"] = {
        "non_null": int(subs.notna().sum()),
        "median": float(subs.median()),
        "min": float(subs.min()),
        "max": float(subs.max()),
        "capture_timing": subscriber_after_upload_note,
    }
    out["category_distribution"] = {
        CATEGORY_NAMES.get(str(k), f"category_{k}"): int(v)
        for k, v in df["category"].astype(str).value_counts().items()
    }

    # Temporal split and usable-history counts under the leakage rule.
    exact_history: dict[str, list[int]] = defaultdict(list)
    for r in records:
        if r["exact"] is not None:
            exact_history[r["channel"]].append(r["d0n"])

    split_out = {}
    for name, (start, end) in SPLITS.items():
        rows = [r for r in records if start <= r["d0"] <= end]
        ge1_creators = set()
        ge3_creators = set()
        rows_ge1 = 0
        rows_ge3 = 0
        relationships = 0
        for r in rows:
            hist = [h for h in exact_history.get(r["channel"], []) if h + 6 < r["d0n"]]
            relationships += len(hist)
            if hist:
                rows_ge1 += 1
                ge1_creators.add(r["channel"])
            if len(hist) >= 3:
                rows_ge3 += 1
                ge3_creators.add(r["channel"])
        split_out[name] = {
            "start": str(start),
            "end": str(end),
            "outcome_window_end": str(date.fromordinal(end.toordinal() + 6)),
            "videos": len(rows),
            "creators": len({r["channel"] for r in rows}),
            "videos_with_exact_proxy_target": int(sum(1 for r in rows if r["exact"] is not None)),
            "rows_with_ge1_usable_earlier_video": rows_ge1,
            "creators_with_ge1_usable_earlier_video": len(ge1_creators),
            "rows_with_ge3_usable_earlier_videos": rows_ge3,
            "creators_with_ge3_usable_earlier_videos": len(ge3_creators),
            "usable_history_relationships": relationships,
        }

    split_out["purge_gaps"] = {
        "train_to_calibration_days": (SPLITS["calibration"][0] - SPLITS["train"][1]).days,
        "calibration_to_test_days": (SPLITS["test"][0] - SPLITS["calibration"][1]).days,
        "rule": "next period starts after previous period's last outcome window ends",
    }
    out["temporal_splits"] = split_out

    gate_creators = split_out["test"]["creators_with_ge3_usable_earlier_videos"]
    out["dataset_gate"] = {
        "rule": "test period must have >= 100 creators with >= 3 usable earlier videos",
        "test_creators_with_ge3_usable_earlier_videos": gate_creators,
        "threshold": 100,
        "passed": gate_creators >= 100,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(out, indent=2))

    print(f"MD5 verified: {checksum}")
    print(f"Rows: {len(df)}, columns: {len(df.columns)}")
    print(
        f"Temporal split gate: {gate_creators} test creators with >=3 usable histories -> "
        f"{'PASS' if gate_creators >= 100 else 'FAIL'}"
    )
    print(f"Wrote {output_path.relative_to(repo)}")
    return 0 if gate_creators >= 100 else 3


if __name__ == "__main__":
    raise SystemExit(main())
