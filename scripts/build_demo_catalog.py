"""Build a pseudonymous creator catalog from Candidate B.

Includes every eligible test-period creator using aggregate features only.
Creator names, channel titles, video titles and raw channel/video identifiers
are never emitted. Creator topics are classified offline from video titles with
deterministic keyword rules. For unclear creators, titles are exported to a
temporary git-ignored file for resumable outside-sandbox Gemini batches; only
the topic label and confidence are stored.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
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
TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "skincare": (
        "skincare",
        "skin care",
        "sunscreen",
        "sunblock",
        "spf",
        "acne",
        "pimple",
        "pimples",
        "moisturizer",
        "moisturiser",
        "serum",
        "cleanser",
        "face wash",
        "facewash",
        "retinol",
        "niacinamide",
        "toner",
        "dermatologist",
        "glow",
        "wrinkle",
        "wrinkles",
        "pigmentation",
        "blackhead",
        "blackheads",
        "whitehead",
        "exfoliate",
        "exfoliator",
        "face mask",
        "lip balm",
        "dark circles",
        "ceramide",
        "hyaluronic",
        "salicylic",
        "vitamin c serum",
        "skin routine",
        "skin type",
    ),
    "beauty": (
        "makeup",
        "make up",
        "beauty",
        "cosmetic",
        "cosmetics",
        "lipstick",
        "lip gloss",
        "foundation",
        "concealer",
        "eyeliner",
        "eyeshadow",
        "mascara",
        "blush",
        "hair",
        "hairstyle",
        "hairstyles",
        "haircare",
        "salon",
        "nails",
        "nail art",
        "mehndi",
        "bridal",
        "eyebrow",
        "grooming",
        "eyebrows",
        "lashes",
        "haircut",
        "hair color",
        "hair style",
        "skin",
        "glam",
        "grwm",
        "get ready with me",
    ),
    "student life": (
        "college",
        "university",
        "campus",
        "student",
        "students",
        "student life",
        "hostel",
        "dorm",
        "school life",
        "exam week",
        "college life",
        "school",
        "classroom",
        "freshers",
        "graduation",
        "convocation",
        "college vlog",
        "school vlog",
        "university life",
        "student vlog",
        "college student",
        "high school",
        "middle school",
        "student council",
        "prom night",
        "semester",
        "batchmates",
        "fresher",
    ),
    "study": (
        "study",
        "studying",
        "exam",
        "exams",
        "revision",
        "revise",
        "tutorial",
        "lesson",
        "lecture",
        "learn",
        "learning",
        "homework",
        "assignment",
        "math",
        "maths",
        "physics",
        "chemistry",
        "biology",
        "history",
        "geography",
        "economics",
        "neet",
        "jee",
        "upsc",
        "cbse",
        "icse",
        "notes",
        "flashcards",
        "quiz",
        "education",
        "educational",
        "algebra",
        "calculus",
        "geometry",
        "trigonometry",
        "science",
        "english grammar",
        "english speaking",
        "vocabulary",
        "teacher",
        "teaching",
        "professor",
        "test paper",
        "question paper",
        "syllabus",
        "study with me",
        "study motivation",
        "study tips",
        "study vlog",
        "handwriting",
        "essay",
        "thesis",
        "research paper",
        "gate exam",
        "cat exam",
        "ielts",
        "toefl",
    ),
    "tech": (
        "tech",
        "technology",
        "ai",
        "artificial intelligence",
        "chatgpt",
        "openai",
        "gemini",
        "software",
        "coding",
        "code",
        "programming",
        "python",
        "javascript",
        "java",
        "html",
        "css",
        "react",
        "developer",
        "android",
        "iphone",
        "ios",
        "laptop",
        "computer",
        "pc",
        "gadget",
        "gadgets",
        "smartphone",
        "app",
        "apps",
        "unboxing",
        "review",
        "future",
        "robot",
        "robotics",
        "data",
        "cyber",
        "internet",
        "website",
        "linux",
        "windows",
        "macbook",
        "ipad",
        "smartwatch",
        "technology review",
        "tech review",
        "phone",
        "camera",
        "apple",
        "samsung",
        "google pixel",
        "oneplus",
        "xiaomi",
        "hardware",
        "server",
        "cloud",
        "devops",
        "github",
        "git",
        "api",
        "database",
        "sql",
        "machine learning",
        "deep learning",
        "data science",
        "cybersecurity",
        "hacking",
        "hacker",
        "electronics",
        "drone",
        "vr",
        "ar",
        "metaverse",
        "web3",
        "blockchain",
    ),
    "fitness": (
        "fitness",
        "workout",
        "workouts",
        "gym",
        "exercise",
        "exercises",
        "yoga",
        "abs",
        "weight loss",
        "weightloss",
        "muscle",
        "bodybuilding",
        "cardio",
        "running",
        "run",
        "health",
        "wellness",
        "diet",
        "nutrition",
        "stretch",
        "stretching",
        "calisthenics",
        "home workout",
        "training",
        "body",
        "fat loss",
        "fat burn",
        "belly fat",
        "six pack",
        "pushup",
        "pullup",
        "squat",
        "deadlift",
        "bench press",
        "strength",
        "cardio workout",
        "hiit",
        "pilates",
        "meditation",
        "mental health",
        "healthy",
    ),
    "gaming": (
        "game",
        "games",
        "gaming",
        "gameplay",
        "gamer",
        "gamers",
        "fortnite",
        "minecraft",
        "roblox",
        "pubg",
        "bgmi",
        "gta",
        "valorant",
        "call of duty",
        "fifa",
        "nba 2k",
        "mario",
        "sonic",
        "pokemon",
        "zelda",
        "playstation",
        "xbox",
        "nintendo",
        "steam",
        "esports",
        "speedrun",
        "walkthrough",
        "lets play",
        "let's play",
        "no commentary",
        "boss fight",
        "multiplayer",
        "mod",
        "among us",
        "free fire",
        "clash royale",
        "clash of clans",
        "league of legends",
        "dota",
        "overwatch",
        "elden ring",
        "spiderman",
        "gta v",
        "gta 5",
        "warzone",
        "apex legends",
        "rocket league",
        "subway surfers",
        "candy crush",
        "temple run",
        "ludo",
        "chess",
        "board game",
        "card game",
        "gameplay part",
        "gaming video",
        "gamer life",
        "funny gaming",
        "gaming moments",
    ),
    "finance": (
        "finance",
        "financial",
        "money",
        "invest",
        "investing",
        "investment",
        "stock",
        "stocks",
        "share market",
        "stock market",
        "crypto",
        "cryptocurrency",
        "bitcoin",
        "loan",
        "loans",
        "tax",
        "taxes",
        "bank",
        "banking",
        "trading",
        "trade",
        "mutual fund",
        "sip",
        "insurance",
        "credit card",
        "budget",
        "budgeting",
        "savings",
        "salary",
        "business",
        "entrepreneur",
        "startup",
        "passive income",
        "wealth",
        "rich",
        "real estate",
        "property",
        "gold",
        "nifty",
        "sensex",
        "ipo",
        "demat",
        "broker",
        "dividend",
        "profit",
        "loss",
        "accounting",
        "gst",
        "emi",
        "pension",
        "retirement",
        "financial freedom",
        "money management",
        "personal finance",
        "earn money",
        "make money",
    ),
    "food": (
        "food",
        "foodie",
        "recipe",
        "recipes",
        "cooking",
        "cook",
        "bake",
        "baking",
        "cake",
        "kitchen",
        "restaurant",
        "meal",
        "meals",
        "breakfast",
        "lunch",
        "dinner",
        "snack",
        "snacks",
        "street food",
        "chicken",
        "paneer",
        "biryani",
        "dessert",
        "coffee",
        "tea",
        "vegan",
        "vegetarian",
        "eat",
        "eating",
        "mukbang",
        "taste",
        "tasty",
        "curry",
        "dal",
        "rice",
        "roti",
        "chapati",
        "burger",
        "pizza",
        "pasta",
        "noodles",
        "sandwich",
        "salad",
        "soup",
        "sweet",
        "sweets",
        "chocolate",
        "ice cream",
        "juice",
        "smoothie",
        "cafe",
        "food vlog",
        "food review",
        "cooking show",
        "homemade",
        "recipie",
    ),
    "travel": (
        "travel",
        "trip",
        "tour",
        "tourism",
        "vlog",
        "vlogs",
        "hotel",
        "flight",
        "flights",
        "destination",
        "vacation",
        "holiday",
        "honeymoon",
        "backpacking",
        "road trip",
        "trek",
        "trekking",
        "beach",
        "mountain",
        "city tour",
        "explore",
        "exploring",
        "airport",
        "tourist",
        "travel vlog",
        "travel video",
        "travelling",
        "traveling",
        "journey",
        "adventure",
        "camping",
        "hiking",
        "sightseeing",
        "resort",
        "island",
        "hill station",
        "goa",
        "manali",
        "kashmir",
        "kerala",
        "rajasthan",
        "himachal",
        "uttarakhand",
        "international trip",
        "visa",
        "passport",
        "travel tips",
        "travel guide",
        "world tour",
        "countryside",
        "sunset",
        "nature",
        "waterfall",
        "lake",
        "desert",
    ),
}
AS_OF = date(2024, 12, 10)
TEST_START = date(2024, 11, 30)
TEST_END = date(2024, 12, 4)
LLM_UNCLEAR_CONFIDENCE_THRESHOLD = 0.4
MAX_TITLE_EXAMPLES_PER_CREATOR = 20
PROCESSED_DIR = Path(__file__).resolve().parent.parent / "backend/data/processed"
UNCLEAR_TITLES_PATH = PROCESSED_DIR / "unclear_titles.json"
UNCLEAR_LABELS_PATH = PROCESSED_DIR / "unclear_topic_labels.json"


def _compile_keyword(keyword: str) -> re.Pattern[str]:
    tokens = [token for token in re.split(r"[\s-]+", keyword.lower().strip()) if token]
    parts: list[str] = []
    for index, token in enumerate(tokens):
        if index == len(tokens) - 1:
            if token.endswith("y") and len(token) > 1 and token[-2] not in "aeiou":
                part = re.escape(token[:-1]) + r"(?:y|ies)"
            elif token.endswith(("x", "z", "ch", "sh")):
                part = re.escape(token) + r"(?:es)?"
            elif token.endswith("s"):
                part = re.escape(token)
            else:
                part = re.escape(token) + r"s?"
        else:
            part = re.escape(token)
        parts.append(part)
    phrase = r"(?:[\s-]+)".join(parts)
    return re.compile(rf"(?<![A-Za-z0-9_]){phrase}(?![A-Za-z0-9_])", re.IGNORECASE)


TOPIC_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    topic: tuple(_compile_keyword(keyword) for keyword in keywords)
    for topic, keywords in TOPIC_KEYWORDS.items()
}


def classify_titles(titles: list[str]) -> tuple[str, float]:
    """Return one fixed topic label and a confidence in [0, 1] from video titles."""
    title_hits: Counter[str] = Counter()
    keyword_hits: Counter[str] = Counter()
    for title in titles:
        for topic in FIXED_TOPICS:
            if topic == "other":
                continue
            patterns = TOPIC_PATTERNS[topic]
            matched_keywords = sum(1 for pattern in patterns if pattern.search(title))
            if matched_keywords:
                title_hits[topic] += 1
                keyword_hits[topic] += matched_keywords
    if not title_hits:
        return "other", 0.0
    ranked = sorted(
        title_hits.items(),
        key=lambda item: (
            -item[1],
            -keyword_hits[item[0]],
            0 if item[0] == "skincare" else 1,
        ),
    )
    top_topic, top_score = ranked[0]
    total_score = sum(title_hits.values())
    confidence = top_score / max(total_score, 1)
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        confidence *= 0.5
    return top_topic, round(max(0.05, min(1.0, confidence)), 2)


def is_unclear_label(topic: str, confidence: float) -> bool:
    return topic == "other" or confidence < LLM_UNCLEAR_CONFIDENCE_THRESHOLD


def select_unclear_creator_ids(
    keyword_labels: dict[str, tuple[str, float]],
    already_labelled: set[str] | None = None,
) -> list[str]:
    labelled = already_labelled or set()
    return sorted(
        creator_id
        for creator_id, (topic, confidence) in keyword_labels.items()
        if is_unclear_label(topic, confidence) and creator_id not in labelled
    )


def load_saved_labels(
    path: Path = UNCLEAR_LABELS_PATH,
) -> dict[str, tuple[str, float]]:
    """Load only pseudonymous label/confidence pairs from the outside-sandbox file."""
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return {}
    raw_labels = payload.get("labels", {}) if isinstance(payload, dict) else {}
    if not isinstance(raw_labels, dict):
        return {}
    labels: dict[str, tuple[str, float]] = {}
    for creator_id, entry in raw_labels.items():
        if not isinstance(entry, dict):
            continue
        topic = str(entry.get("topic", "")).strip().lower()
        if topic not in FIXED_TOPICS:
            continue
        try:
            confidence = float(entry.get("confidence", 0.5))
        except TypeError, ValueError:
            confidence = 0.5
        labels[str(creator_id)] = (
            topic,
            round(max(0.05, min(1.0, confidence)), 2),
        )
    return labels


def write_unclear_titles(
    path: Path,
    creators: list[dict[str, object]],
) -> None:
    """Write temporary titles for unclear creators only; never log their contents."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "as_of_date": AS_OF.isoformat(),
        "fixed_topics": list(FIXED_TOPICS),
        "creators": creators,
    }
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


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
    as_of_n = AS_OF.toordinal()

    # First pass: per-video aggregates and eligible history, no identifiers retained in output.
    records = []
    exact_history: dict[str, list[tuple[int, float]]] = defaultdict(list)
    titles_by_channel: dict[str, list[str]] = defaultdict(list)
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
        record = {
            "channel": channel_hash[i],
            "d0": d0,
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
        records.append(record)
        if TEST_START <= d0 <= TEST_END and target is not None and not record["blacklisted"]:
            titles_by_channel[record["channel"]].append(title)

    # Pool every eligible test-period creator.
    pool: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        if TEST_START <= r["d0"] <= TEST_END and r["target"] is not None and not r["blacklisted"]:
            pool[r["channel"]].append(r)

    keyword_labels = {cid: classify_titles(titles_by_channel[cid]) for cid in pool}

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
        # Only completed approximate day-7 windows strictly before the as-of date.
        hist_entries = sorted(exact_history.get(cid, []), key=lambda item: item[0])
        hist = [logv for d0n, logv in hist_entries if d0n + 6 < as_of_n]
        recent_hist = hist[-5:]
        durations_clean = [r["duration"] for r in rows if r["duration"] is not None]
        topic, topic_confidence = keyword_labels[cid]
        creators.append(
            {
                "channel": cid,
                "category_id": category,
                "category_name": CATEGORY_NAMES[category],
                "tags": CATEGORY_TAGS[category],
                "primary_topic": topic,
                "topic_confidence": topic_confidence,
                "subscribers": float(np.median([r["subscribers"] for r in rows])),
                "median_duration_seconds": float(np.median(durations_clean))
                if durations_clean
                else 0.0,
                "median_title_chars": float(np.median([r["title_chars"] for r in rows])),
                "median_title_words": float(np.median([r["title_words"] for r in rows])),
                "history_count": len(hist),
                "history_avg_log1p_views": float(np.mean(hist)) if hist else None,
                "history_avg_views_proxy": float(np.expm1(np.mean(hist))) if hist else None,
                "history_recent_avg_views_proxy": float(np.expm1(np.mean(recent_hist)))
                if recent_hist
                else None,
                "audit_metrics": {
                    "median_growth_ratio_d0_to_d6": float(np.median(growth_ratios)),
                    "max_day_over_day_jump": float(max(jumps)) if jumps else 1.0,
                    "median_day_completeness_0_to_6": float(np.median(completeness)),
                    "test_window_videos": len(rows),
                },
            }
        )

    # Deterministic shuffle for pseudonymous IDs.
    creators.sort(key=lambda c: int(hashlib.sha256(c["channel"].encode()).hexdigest()[:8], 16))
    channel_to_id = {c["channel"]: f"CP-{i:03d}" for i, c in enumerate(creators, start=1)}
    id_to_channel = {creator_id: channel for channel, creator_id in channel_to_id.items()}
    keyword_labels_by_id = {
        creator_id: keyword_labels[channel] for creator_id, channel in id_to_channel.items()
    }
    keyword_topic_counts = Counter(topic for topic, _ in keyword_labels_by_id.values())
    saved_labels = {
        creator_id: label
        for creator_id, label in load_saved_labels().items()
        if creator_id in keyword_labels_by_id
    }
    final_labels = {**keyword_labels_by_id, **saved_labels}
    llm_labelled_creators = len(saved_labels)
    base_unclear_ids = select_unclear_creator_ids(keyword_labels_by_id)
    unclear_remaining_ids = select_unclear_creator_ids(keyword_labels_by_id, set(saved_labels))
    exported_unclear_count = 0
    if unclear_remaining_ids:
        export_rows: list[dict[str, object]] = []
        for creator_id in unclear_remaining_ids:
            channel = id_to_channel[creator_id]
            keyword_topic, keyword_confidence = keyword_labels_by_id[creator_id]
            export_rows.append(
                {
                    "creator_id": creator_id,
                    "keyword_topic": keyword_topic,
                    "keyword_confidence": keyword_confidence,
                    "titles": titles_by_channel[channel][:MAX_TITLE_EXAMPLES_PER_CREATOR],
                }
            )
        write_unclear_titles(UNCLEAR_TITLES_PATH, export_rows)
        exported_unclear_count = len(export_rows)

    if llm_labelled_creators and not unclear_remaining_ids:
        llm_note = (
            f"Applied {llm_labelled_creators} Gemini label(s) from outside-sandbox batch "
            "labelling; temporary title file and label checkpoint deleted after build."
        )
    elif llm_labelled_creators:
        llm_note = (
            f"Applied {llm_labelled_creators} saved Gemini label(s); "
            f"{len(unclear_remaining_ids)} unclear creator(s) remain exported for resumable "
            "outside-sandbox labelling."
        )
    elif base_unclear_ids:
        llm_note = (
            f"Exported {exported_unclear_count} unclear creator title set(s) from the isolated "
            "sandbox to a temporary git-ignored file for outside-sandbox Gemini batch "
            "labelling; keyword-only build until labels are applied."
        )
    else:
        llm_note = "Keyword rules labelled all creators; no LLM calls were needed."

    out_creators = []
    for i, c in enumerate(creators, start=1):
        creator_id = f"CP-{i:03d}"
        topic, topic_confidence = final_labels[creator_id]
        out_creators.append(
            {
                "id": creator_id,
                "category_id": c["category_id"],
                "category_name": c["category_name"],
                "tags": c["tags"],
                "primary_topic": topic,
                "topic_confidence": topic_confidence,
                "subscribers": round(c["subscribers"]),
                "median_duration_seconds": round(c["median_duration_seconds"], 1),
                "median_title_chars": round(c["median_title_chars"], 1),
                "median_title_words": round(c["median_title_words"], 1),
                "history_count": c["history_count"],
                "history_avg_views_proxy": round(c["history_avg_views_proxy"], 1)
                if c["history_avg_views_proxy"] is not None
                else None,
                "history_recent_avg_views_proxy": round(c["history_recent_avg_views_proxy"], 6)
                if c["history_recent_avg_views_proxy"] is not None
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

    topic_counts = Counter(c["primary_topic"] for c in out_creators)
    out = {
        "as_of_date": AS_OF.isoformat(),
        "source_note": (
            "Aggregate features for every eligible Candidate B test-period creator "
            "(2024-11-30 to 2024-12-04). Names, titles and raw IDs removed; creator IDs "
            "are sequential pseudonyms assigned after deterministic shuffling. View-based "
            "history only includes completed approximate day-7 windows before the as-of "
            "date. Topics use offline keyword rules on video titles, then optional Gemini "
            "batches for low-confidence creators through a split sandbox export and "
            "outside-sandbox label workflow; only labels and confidence are stored."
        ),
        "topic_classification": {
            "fixed_topics": list(FIXED_TOPICS),
            "method": "keyword_rules_then_gemini_unclear_batches"
            if llm_labelled_creators
            else "keyword_rules",
            "keyword_labelled_creators": len(out_creators) - llm_labelled_creators,
            "llm_labelled_creators": llm_labelled_creators,
            "llm_note": llm_note,
            "keyword_topic_counts": {
                topic: keyword_topic_counts.get(topic, 0) for topic in FIXED_TOPICS
            },
            "topic_counts": {topic: topic_counts.get(topic, 0) for topic in FIXED_TOPICS},
            "unclear_creators": len(base_unclear_ids),
            "unclear_remaining_creators": len(unclear_remaining_ids),
            "unclear_titles_exported": exported_unclear_count,
        },
        "pricing_note": "All creator prices in the app are SIMULATED, not market quotes.",
        "creators": out_creators,
    }
    out_path = repo / "backend/app/data/demo_creators.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2))
    cleaned_temp_files: list[str] = []
    if not unclear_remaining_ids:
        for temporary_path in (UNCLEAR_TITLES_PATH, UNCLEAR_LABELS_PATH):
            if temporary_path.exists():
                temporary_path.unlink()
                cleaned_temp_files.append(str(temporary_path.relative_to(repo)))
    flagged_count = sum(
        1
        for c in out_creators
        if c["audit_metrics"]["median_growth_ratio_d0_to_d6"] > 40
        or c["audit_metrics"]["max_day_over_day_jump"] > 8
    )
    print(f"Wrote {out_path.relative_to(repo)} with {len(out_creators)} creators")
    print(f"Topic counts before LLM labels: {dict(keyword_topic_counts)}")
    print(f"Topic counts after labels: {dict(topic_counts)}")
    print(f"LLM-labelled creators applied: {llm_labelled_creators}")
    print(f"Unclear creators remaining: {len(unclear_remaining_ids)}")
    print(f"Exported unclear title sets: {exported_unclear_count}")
    print(f"Deleted temporary files: {cleaned_temp_files}")
    print(f"Audit-flagged profiles: {flagged_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
