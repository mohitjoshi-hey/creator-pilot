"""Fixed creator content topics and campaign-topic inference helpers."""

from __future__ import annotations

import re
from functools import cache
from typing import Any

FIXED_TOPICS: tuple[str, ...] = (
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

PRIORITY_TO_TOPICS: dict[str, tuple[str, ...]] = {
    "education": ("study",),
    "technology": ("tech",),
    "beauty": ("skincare", "beauty"),
    "gaming": ("gaming",),
    "fitness": ("fitness",),
    "finance": ("finance",),
    "travel": ("travel",),
    "food": ("food",),
    "sports": ("fitness",),
}

CATALOG_TAG_TO_TOPICS: dict[str, tuple[str, ...]] = {
    "education": ("study",),
    "howto": ("study",),
    "technology": ("tech",),
    "ai": ("tech",),
    "software": ("tech",),
    "science": ("tech",),
    "style": ("beauty",),
    "lifestyle": ("beauty",),
    "beauty": ("beauty",),
    "gaming": ("gaming",),
    "games": ("gaming",),
    "fitness": ("fitness",),
    "health": ("fitness",),
    "finance": ("finance",),
    "travel": ("travel",),
    "food": ("food",),
}

TEXT_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "skincare": (
        "skincare",
        "skin care",
        "sunscreen",
        "sunblock",
        "spf",
        "serum",
        "moisturizer",
        "moisturiser",
        "acne",
        "cleanser",
        "dermatologist",
        "retinol",
        "niacinamide",
        "vitamin c",
        "face wash",
        "pigmentation",
        "anti aging",
        "anti-ageing",
    ),
    "beauty": (
        "makeup",
        "make up",
        "cosmetics",
        "lipstick",
        "beauty",
        "haircare",
        "hair care",
        "salon",
        "nail art",
        "bridal",
        "grooming",
        "skincare",
    ),
    "student life": (
        "college",
        "university",
        "campus",
        "student",
        "students",
        "student life",
        "hostel",
        "school life",
        "dorm",
        "fresher",
        "freshers",
        "graduation",
    ),
    "study": (
        "study",
        "studying",
        "exam",
        "exams",
        "education",
        "educational",
        "learning",
        "tutorial",
        "course",
        "revision",
        "homework",
        "lecture",
        "lectures",
        "coaching",
        "upsc",
        "neet",
        "jee",
        "cbse",
        "math",
        "maths",
    ),
    "tech": (
        "ai",
        "artificial intelligence",
        "app",
        "apps",
        "software",
        "saas",
        "technology",
        "tech",
        "productivity",
        "coding",
        "programming",
        "computer",
        "laptop",
        "smartphone",
        "gadget",
        "gadgets",
        "robot",
        "robotics",
        "data",
        "cybersecurity",
        "cloud",
        "chatgpt",
        "automation",
    ),
    "fitness": (
        "fitness",
        "workout",
        "gym",
        "exercise",
        "yoga",
        "wellness",
        "health",
        "nutrition",
        "diet",
        "weight loss",
        "bodybuilding",
        "running",
        "running shoes",
        "running shoe",
        "sneakers",
        "meditation",
    ),
    "gaming": (
        "gaming",
        "game",
        "games",
        "esports",
        "gamer",
        "fortnite",
        "minecraft",
        "pubg",
        "bgmi",
        "valorant",
        "playstation",
        "xbox",
        "nintendo",
    ),
    "finance": (
        "finance",
        "fintech",
        "financial",
        "money",
        "investing",
        "investment",
        "stock",
        "stocks",
        "crypto",
        "banking",
        "loan",
        "insurance",
        "tax",
        "mutual fund",
        "budgeting",
        "savings",
        "savings account",
        "bank account",
        "checking account",
        "current account",
        "fixed deposit",
        "recurring deposit",
        "wealth",
    ),
    "food": (
        "food",
        "foodie",
        "recipe",
        "cooking",
        "kitchen",
        "restaurant",
        "meal",
        "snack",
        "beverage",
        "coffee",
        "tea",
        "baking",
    ),
    "travel": (
        "travel",
        "trip",
        "tourism",
        "vacation",
        "holiday",
        "hotel",
        "flight",
        "trek",
        "backpacking",
        "destination",
        "road trip",
    ),
}

TOPIC_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "skincare": ("skincare", "beauty"),
    "beauty": ("beauty", "skincare"),
}


@cache
def _keyword_regex(keyword: str) -> re.Pattern[str]:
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


def keyword_matches(keyword: str, text: str) -> bool:
    return bool(_keyword_regex(keyword).search(text))


def topics_from_text(text: str) -> set[str]:
    found: set[str] = set()
    for topic, keywords in TEXT_TOPIC_KEYWORDS.items():
        if any(keyword_matches(keyword, text) for keyword in keywords):
            found.update(TOPIC_EXPANSIONS.get(topic, (topic,)))
    return found


def fixed_topic_labels_for_term(term: str) -> list[str]:
    """Map an avoid/allow phrase to canonical fixed topic label(s)."""
    cleaned = " ".join(str(term).strip().lower().split())
    if not cleaned:
        return []
    if cleaned in FIXED_TOPICS:
        return [cleaned]
    found: set[str] = set()
    for topic, keywords in TEXT_TOPIC_KEYWORDS.items():
        if any(keyword_matches(keyword, cleaned) for keyword in keywords):
            found.add(topic)
    for keyword, topics in TOPICS_BY_KEYWORD.items():
        if keyword_matches(keyword, cleaned):
            found.update(topics)
    for tag, topics in CATALOG_TAG_TO_TOPICS.items():
        if keyword_matches(tag, cleaned):
            for topic in topics:
                found.update(TOPIC_EXPANSIONS.get(topic, (topic,)))
    for priority, topics in PRIORITY_TO_TOPICS.items():
        if keyword_matches(priority, cleaned):
            for topic in topics:
                found.update(TOPIC_EXPANSIONS.get(topic, (topic,)))
    return [topic for topic in FIXED_TOPICS if topic in found]


def topics_from_priorities(priorities: list[str]) -> set[str]:
    found: set[str] = set()
    for priority in priorities:
        key = str(priority).strip().lower()
        for topic in PRIORITY_TO_TOPICS.get(key, ()):
            found.update(TOPIC_EXPANSIONS.get(topic, (topic,)))
        found.update(TOPICS_BY_KEYWORD.get(key, ()))
    return found


def topics_from_catalog_tags(tags: list[str]) -> set[str]:
    found: set[str] = set()
    for tag in tags:
        key = str(tag).strip().lower()
        mapped = CATALOG_TAG_TO_TOPICS.get(key, ())
        for topic in mapped:
            found.update(TOPIC_EXPANSIONS.get(topic, (topic,)))
        found.update(TOPICS_BY_KEYWORD.get(key, ()))
    return found


# Plain-text matching is also used for free-form priority labels returned by the LLM.
TOPICS_BY_KEYWORD: dict[str, tuple[str, ...]] = {
    "education": ("study",),
    "educational": ("study",),
    "technology": ("tech",),
    "tech": ("tech",),
    "ai": ("tech",),
    "gaming": ("gaming",),
    "fitness": ("fitness",),
    "wellness": ("fitness",),
    "finance": ("finance",),
    "money": ("finance",),
    "travel": ("travel",),
    "food": ("food",),
    "cooking": ("food",),
    "beauty": ("skincare", "beauty"),
    "skincare": ("skincare", "beauty"),
    "sunscreen": ("skincare", "beauty"),
    "college": ("student life",),
    "student life": ("student life",),
    "study": ("study",),
}


def infer_campaign_topics(
    *,
    product: str = "",
    audience: str = "",
    priorities: list[str] | None = None,
    catalog_topics: list[str] | None = None,
    extra_text: str = "",
    sentence: str = "",
) -> list[str]:
    """Infer fixed campaign-relevant content topics from the whole request sentence."""
    found: set[str] = set()
    for field_text in (product, audience, sentence, extra_text):
        if field_text:
            found.update(topics_from_text(field_text))
    found.update(topics_from_priorities(list(priorities or [])))
    found.update(topics_from_catalog_tags(list(catalog_topics or [])))
    return [topic for topic in FIXED_TOPICS if topic in found and topic != "other"]


def infer_topics_from_brief(brief: Any, extra_text: str = "", sentence: str = "") -> list[str]:
    return infer_campaign_topics(
        product=str(getattr(brief, "product", "") or ""),
        audience=str(getattr(brief, "audience", "") or ""),
        priorities=list(getattr(brief, "priorities", []) or []),
        catalog_topics=list(getattr(brief, "topics", []) or []),
        extra_text=extra_text,
        sentence=sentence,
    )


def creator_matches_topics(creator: dict[str, Any], campaign_topics: list[str]) -> bool:
    if not campaign_topics:
        return True
    return str(creator.get("primary_topic", "other")) in set(campaign_topics)


def catalog_topic_counts(creators: list[dict[str, Any]]) -> dict[str, int]:
    counts = {topic: 0 for topic in FIXED_TOPICS}
    for creator in creators:
        topic = str(creator.get("primary_topic", "other"))
        if topic in counts:
            counts[topic] += 1
        else:
            counts["other"] += 1
    return counts
