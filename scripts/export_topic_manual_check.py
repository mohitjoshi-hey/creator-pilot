"""Export 50 pseudonymous topic labels for manual checking.

Run inside the isolated sandbox:
    python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/export_topic_manual_check.py

Writes:
- docs/research/topic_manual_check_50.json: pseudonymous IDs, assigned topics
  and empty manual-review fields only (no titles).
- backend/data/processed/topic_manual_check_titles_50.json: git-ignored file
  with up to 10 video titles per sampled creator for the human reviewer.

The sample is deterministic and stratified across fixed topics so every topic
is represented; it is a manual checking sample, not a representative accuracy
estimate.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

AS_OF = date(2024, 12, 10)
TEST_START = date(2024, 11, 30)
TEST_END = date(2024, 12, 4)
SAMPLE_SIZE = 50
MIN_PER_TOPIC = 2
MAX_TITLES = 10
SEED = 20261231
FIXED_TOPICS = (
    "skincare",
    "beauty",
    "student life",
    "study",
    "tech",
    "fitness",
    "gaming",
    "finance",
    "food",
    "travel",
    "other",
)


def allocate_samples(topic_counts: Counter[str], sample_size: int) -> dict[str, int]:
    topics = list(FIXED_TOPICS)
    allocation = {topic: min(MIN_PER_TOPIC, topic_counts.get(topic, 0)) for topic in topics}
    remaining = sample_size - sum(allocation.values())
    if remaining <= 0:
        return allocation
    eligible = {topic: topic_counts.get(topic, 0) - allocation[topic] for topic in topics}
    total_available = sum(max(0, value) for value in eligible.values())
    if total_available <= 0:
        return allocation
    remainders = []
    for topic in topics:
        exact = remaining * max(0, eligible[topic]) / total_available
        whole = min(eligible[topic], int(exact))
        allocation[topic] += whole
        remainders.append((exact - whole, topic))
        remaining -= whole
    for _, topic in sorted(remainders, key=lambda item: (-item[0], FIXED_TOPICS.index(item[1]))):
        if remaining <= 0:
            break
        if allocation[topic] < topic_counts.get(topic, 0):
            allocation[topic] += 1
            remaining -= 1
    return allocation


def main() -> int:
    if os.environ.get("CP_SANDBOX") != "1":
        print(
            "Refusing to load pickle outside sandbox. Run via scripts/run_sandboxed.py.",
            file=sys.stderr,
        )
        return 1

    import pandas as pd

    repo = Path(__file__).resolve().parent.parent
    df = pd.read_pickle(repo / "backend/data/raw/candidate_b/videos.pkl")
    catalog = json.loads((repo / "backend/app/data/demo_creators.json").read_text(encoding="utf-8"))
    creator_by_id = {creator["id"]: creator for creator in catalog["creators"]}
    raw_channels = df["channel_title"].astype(str).tolist()
    channel_hashes = [hashlib.sha256(value.encode()).hexdigest() for value in raw_channels]

    titles_by_channel: dict[str, list[str]] = defaultdict(list)
    pool: set[str] = set()
    for i in range(len(df)):
        ts = df["view_timeseries"].iloc[i]
        dates = [d.date() for _, d in ts]
        views = [int(v) for v, _ in ts]
        d0 = dates[0]
        delta = {(d - d0).days: v for d, v in zip(dates, views, strict=False)}
        target = delta.get(6)
        if target is None or df["blacklisted"].iloc[i] is True:
            continue
        if TEST_START <= d0 <= TEST_END:
            channel = channel_hashes[i]
            pool.add(channel)
            title = str(df["title"].iloc[i]).strip()
            if title:
                titles_by_channel[channel].append(title)

    channels = sorted(
        pool, key=lambda channel: int(hashlib.sha256(channel.encode()).hexdigest()[:8], 16)
    )
    id_to_channel = {f"CP-{i:03d}": channel for i, channel in enumerate(channels, start=1)}
    if len(id_to_channel) != len(creator_by_id):
        raise RuntimeError("Catalog creator count does not match rebuilt pseudonymous pool.")

    ids_by_topic: dict[str, list[str]] = defaultdict(list)
    for creator_id in sorted(creator_by_id):
        ids_by_topic[creator_by_id[creator_id]["primary_topic"]].append(creator_id)
    topic_counts = Counter({topic: len(ids_by_topic[topic]) for topic in FIXED_TOPICS})
    allocation = allocate_samples(topic_counts, SAMPLE_SIZE)
    rng = random.Random(SEED)
    selected_ids: list[str] = []
    for topic in FIXED_TOPICS:
        candidates = ids_by_topic[topic]
        take = min(allocation[topic], len(candidates))
        selected_ids.extend(rng.sample(candidates, take))
    selected_ids = selected_ids[:SAMPLE_SIZE]
    selected_ids.sort(key=lambda creator_id: int(creator_id.split("-")[1]))

    entries = []
    title_rows = []
    for creator_id in selected_ids:
        creator = creator_by_id[creator_id]
        entries.append(
            {
                "creator_id": creator_id,
                "assigned_topic": creator["primary_topic"],
                "confidence": creator["topic_confidence"],
                "manual_topic": None,
                "manual_correct": None,
            }
        )
        titles = titles_by_channel[id_to_channel[creator_id]][:MAX_TITLES]
        title_rows.append({"creator_id": creator_id, "titles": titles})

    labels_path = repo / "docs/research/topic_manual_check_50.json"
    titles_path = repo / "backend/data/processed/topic_manual_check_titles_50.json"
    labels_payload = {
        "as_of_date": AS_OF.isoformat(),
        "status": "pending_manual_review",
        "sample_size": len(entries),
        "seed": SEED,
        "sample_design": (
            "Deterministic stratified sample across the 11 fixed topics (minimum 2 per "
            "topic when available; remaining slots allocated proportionally). This is a "
            "manual checking sample, not a representative accuracy estimate."
        ),
        "instructions": (
            "Open the git-ignored titles file listed below, compare each creator's titles "
            "with assigned_topic, then fill manual_topic and manual_correct (true/false) "
            "or report disagreements with pseudonymous creator IDs only. Never copy titles "
            "or channel names into committed docs, UI, API logs or chat reports."
        ),
        "titles_file_gitignored": str(titles_path.relative_to(repo)),
        "topics": list(FIXED_TOPICS),
        "entries": entries,
    }
    labels_path.write_text(json.dumps(labels_payload, indent=2) + "\n", encoding="utf-8")
    titles_path.parent.mkdir(parents=True, exist_ok=True)
    titles_path.write_text(
        json.dumps(
            {
                "as_of_date": AS_OF.isoformat(),
                "purpose": "gitignored manual topic check titles; never commit",
                "creators": title_rows,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {labels_path.relative_to(repo)} with {len(entries)} pseudonymous labels")
    print(f"Wrote git-ignored titles file {titles_path.relative_to(repo)}")
    print(
        "Topic sample allocation: "
        + ", ".join(f"{topic}={allocation[topic]}" for topic in FIXED_TOPICS)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
