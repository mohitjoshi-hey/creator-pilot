"""Plain-language campaign intent parsing with deterministic fallback."""

from __future__ import annotations

import re
from datetime import date, timedelta
from functools import cache
from typing import Literal

from app.core.config import AS_OF_DATE, DEMO_BUDGET_INR
from app.core.formatting import format_inr
from app.schemas.campaign import CampaignBrief, MessageInterpretation, ParsedIntent
from app.services import llm
from app.services.catalog import list_creators
from app.services.topics import (
    CATALOG_TAG_TO_TOPICS,
    FIXED_TOPICS,
    TEXT_TOPIC_KEYWORDS,
    TOPIC_EXPANSIONS,
    fixed_topic_labels_for_term,
    infer_campaign_topics,
    topics_from_catalog_tags,
    topics_from_text,
)

PRIORITY_KEYWORDS: dict[str, list[str]] = {
    "education": ["education", "educational", "learning", "teach", "tutorial", "howto", "how-to"],
    "finance": [
        "finance",
        "financial",
        "money",
        "investing",
        "fintech",
        "budgeting",
        "personal finance",
    ],
    "technology": ["technology", "tech", "ai", "software", "productivity", "app", "science"],
    "gaming": ["gaming", "games", "esports"],
    "fitness": ["fitness", "health", "wellness", "workout"],
    "trust": ["trust", "credibility", "transparency", "authority", "reliable"],
    "awareness": ["awareness", "reach", "visibility", "views"],
    "conversions": ["conversion", "conversions", "signups", "sales", "roi"],
    "travel": ["travel", "tourism", "trip", "vacation"],
    "food": ["food", "cooking", "recipe"],
    "beauty": [
        "beauty",
        "skincare",
        "skin care",
        "sunscreen",
        "sunblock",
        "makeup",
        "style",
        "lifestyle",
    ],
    "entertainment": ["entertainment", "comedy", "fun"],
    "auto": ["auto", "car", "vehicle", "ev", "electric vehicle"],
    "news": ["news", "politics", "current affairs"],
    "sports": ["sports", "athlete", "cricket", "football"],
}

# Maps plain-language concepts to real catalog tags. Values are tuples for stable order.
TOPIC_ALIASES: dict[str, tuple[str, ...]] = {
    "beauty": ("style", "lifestyle"),
    "skincare": ("style", "lifestyle"),
    "skin care": ("style", "lifestyle"),
    "sunscreen": ("style", "lifestyle"),
    "sunblock": ("style", "lifestyle"),
    "makeup": ("style", "lifestyle"),
    "fashion": ("style", "lifestyle"),
    "style": ("style",),
    "lifestyle": ("lifestyle",),
    "howto": ("howto",),
    "how-to": ("howto",),
    "diy": ("howto", "style"),
    "education": ("education", "howto"),
    "educational": ("education", "howto"),
    "learning": ("education", "howto"),
    "tutorial": ("howto", "education"),
    "technology": ("technology", "ai", "software", "science"),
    "tech": ("technology", "software"),
    "ai": ("ai", "software", "technology"),
    "software": ("software", "technology"),
    "productivity": ("software", "technology"),
    "science": ("science", "technology"),
    "gaming": ("gaming", "games"),
    "games": ("gaming", "games", "entertainment"),
    "esports": ("gaming", "games"),
    "fitness": ("fitness", "health"),
    "health": ("health", "fitness"),
    "wellness": ("health", "fitness", "lifestyle"),
    "finance": ("finance",),
    "money": ("finance",),
    "investing": ("finance",),
    "fintech": ("finance", "technology"),
    "budgeting": ("finance",),
    "personal finance": ("finance",),
    "auto": ("auto", "vehicles"),
    "car": ("auto", "vehicles"),
    "cars": ("auto", "vehicles"),
    "vehicle": ("vehicles", "auto"),
    "vehicles": ("vehicles", "auto"),
    "ev": ("ev", "auto", "vehicles"),
    "electric vehicle": ("ev", "auto", "vehicles"),
    "news": ("news", "politics"),
    "politics": ("politics", "news"),
    "current affairs": ("news", "politics"),
    "sports": ("sports",),
    "cricket": ("sports",),
    "football": ("sports",),
    "athlete": ("sports",),
    "entertainment": ("entertainment", "lifestyle"),
    "comedy": ("entertainment",),
    "travel": ("travel",),
    "food": ("howto", "lifestyle"),
    "cooking": ("howto", "lifestyle"),
    "recipe": ("howto", "lifestyle"),
}


@cache
def _keyword_regex(keyword: str) -> re.Pattern[str]:
    """Compile a keyword or multi-word phrase into a whole-word pattern.

    Word boundaries prevent accidental substring matches such as "ai" in
    "campaign", "car" in "skincare" or "ev" in "every". The final token also
    accepts simple English plurals ("apps", "technologies", "recipes").
    """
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
    """Return whether a keyword or phrase appears as whole word(s) in text."""
    return bool(_keyword_regex(keyword).search(text))


@cache
def _catalog_vocab() -> tuple[tuple[str, ...], tuple[str, ...], dict[str, frozenset[str]]]:
    creators = list_creators()
    categories = tuple(sorted({str(c["category_name"]) for c in creators}))
    tags = tuple(sorted({str(tag) for c in creators for tag in c.get("tags", [])}))
    category_tags: dict[str, set[str]] = {}
    for creator in creators:
        category_tags.setdefault(str(creator["category_name"]), set()).update(
            str(tag) for tag in creator.get("tags", [])
        )
    return categories, tags, {key: frozenset(value) for key, value in category_tags.items()}


def catalog_categories() -> list[str]:
    return list(_catalog_vocab()[0])


def catalog_tags() -> list[str]:
    return list(_catalog_vocab()[1])


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def map_topics_to_catalog(raw_topics: list[str]) -> tuple[list[str], list[str]]:
    """Map free-text topic labels to real catalog tags; report unmapped inputs."""
    actual_tags = set(_catalog_vocab()[1])
    mapped: list[str] = []
    unmapped: list[str] = []
    for raw in raw_topics:
        term = " ".join(str(raw).lower().split())
        if not term:
            continue
        hits: list[str] = []
        if term in actual_tags:
            hits.append(term)
        for alias, alias_tags in TOPIC_ALIASES.items():
            if keyword_matches(alias, term):
                hits.extend(tag for tag in alias_tags if tag in actual_tags)
        if hits:
            mapped.extend(hits)
        else:
            unmapped.append(str(raw))
    return _unique(mapped), unmapped


def _categories_for_tags(tags: list[str]) -> list[str]:
    wanted = set(tags)
    if not wanted:
        return []
    return [
        category
        for category, category_tags in _catalog_vocab()[2].items()
        if category_tags.intersection(wanted)
    ]


def map_categories_to_catalog(
    raw_categories: list[str], mapped_tags: list[str] | None = None
) -> tuple[list[str], list[str]]:
    """Map free-text category labels to real catalog category names."""
    categories, tags, category_tags = _catalog_vocab()
    actual_tags = set(tags)
    by_lower = {category.lower(): category for category in categories}
    mapped: list[str] = []
    unmapped: list[str] = []
    for raw in raw_categories:
        term = " ".join(str(raw).lower().split())
        if not term:
            continue
        if term in by_lower:
            mapped.append(by_lower[term])
            continue
        hits = {term} if term in actual_tags else set()
        for alias, alias_tags in TOPIC_ALIASES.items():
            if keyword_matches(alias, term):
                hits.update(tag for tag in alias_tags if tag in actual_tags)
        matches = [
            category
            for category in categories
            if hits.intersection(category_tags.get(category, frozenset()))
            or keyword_matches(term, category.lower())
        ]
        if matches:
            mapped.extend(matches)
        else:
            unmapped.append(str(raw))
    if mapped_tags:
        mapped.extend(_categories_for_tags(mapped_tags))
    return _unique(mapped), unmapped


def _ensure_catalog_values(brief: CampaignBrief) -> tuple[CampaignBrief, list[str]]:
    normalized = brief.model_copy(deep=True)
    topics, unmapped_topics = map_topics_to_catalog(normalized.topics)
    categories, unmapped_categories = map_categories_to_catalog(
        normalized.creator_categories, mapped_tags=topics
    )
    normalized.topics = topics
    normalized.creator_categories = categories
    notes: list[str] = []
    if unmapped_topics:
        notes.append("Ignored unmapped topic(s) not present in the creator catalog.")
    if unmapped_categories:
        notes.append("Ignored unmapped creator category value(s) not present in the catalog.")
    return normalized, notes


_CURRENCY = r"(?:₹|\brs(?![A-Za-z])\.?|\binr(?![A-Za-z]))"
_NUMBER = r"([0-9][0-9,]*(?:\.[0-9]+)?)"
_UNIT = r"(?:crores?|cr|lakhs?|lacs?|l|k|thousand)\b"

BUDGET_PATTERNS = [
    (re.compile(rf"{_CURRENCY}\s*{_NUMBER}(?:\s*({_UNIT}))?", re.I), "prefix"),
    (re.compile(rf"(?<![A-Za-z0-9]){_NUMBER}\s*({_UNIT})", re.I), "suffix"),
    (re.compile(rf"\b{_NUMBER}\b"), "plain"),
]

_NON_MONEY_FOLLOWERS = re.compile(
    r"\s*(?:subscribers?|views?|followers?|audience|people|users?|installs?|downloads?|"
    r"impressions?|years?(?:[- ]olds?)?|olds?|videos?|posts?|likes?|comments?|members?|"
    r"students?|employees?)\b",
    re.I,
)

_RESOLUTION_FOLLOW_RE = re.compile(
    r"\s+(?:[A-Za-z0-9-]+\s+){0,2}(?:action\s+)?(?:camera|video|videos|footage|tv|"
    r"television|display|monitor|screen|resolution|smartphone|phone|laptop|tablet|"
    r"projector|drone|recording|stream|streaming|content|ad|ads|advert|commercial|"
    r"film|movie|trailer|render|broadcast|production|device|gadget|product|tech|quality)\b",
    re.I,
)
_RESOLUTION_BEFORE_RE = re.compile(
    r"(?:\b(?:a|an|in|at|as)\s+|\b(?:shoot|shooting|film|filming|record|recording|render|"
    r"rendering|stream|streaming|promote|promoting|launch|launching|make|making|produce|"
    r"producing)\s+(?:a\s+|an\s+)?)$",
    re.I,
)

CREATOR_ID_RE = re.compile(r"\bCP-\d{3,5}\b", re.I)
_EXACT_CREATOR_COMMAND_RE = re.compile(r"^(?:Include|Exclude)\s+CP-\d{3,5}\.$", re.I)


def is_exact_creator_command(sentence: str) -> bool:
    """Exact creator Include/Exclude button commands bypass Gemini."""
    cleaned = " ".join(str(sentence).strip().split())
    return bool(_EXACT_CREATOR_COMMAND_RE.fullmatch(cleaned))


_CREATOR_CUE_RE = re.compile(
    r"(?P<exclude>\b(?:do\s+not\s+(?:include|add|keep)|don'?t\s+(?:include|add|keep)|"
    r"not\s+(?:include|add|keep)|exclud(?:e|es|ed|ing)|drop(?:s|ped|ping)?|"
    r"remov(?:e|es|ed|ing)|without|skip(?:s|ped|ping)?|avoid(?:s|ed|ing)?)\b)"
    r"|(?P<include>\b(?:includ(?:e|es|ed|ing)|add(?:s|ed|ing)?|mandatory|must|"
    r"forc(?:e|es|ed|ing)|keep(?:s|ing)?|kept|retain(?:s|ed|ing)?)\b)",
    re.I,
)

_SENTENCE_SPLIT_RE = re.compile(r"[.!?]+")
_POSTFIX_CUE_LINK_RE = re.compile(
    r"^\s*(?:"
    r"(?:should|must|shall|is|are|was|were|will|would|can|could|may|might|needs?|has|have|had)"
    r"\s+(?:to\s+)?(?:be\s+|been\s+)?"
    r"|to\s+(?:be\s+)?"
    r"|be\s+"
    r")\s*$",
    re.I,
)

_BUDGET_CUE_RE = re.compile(
    r"(?:₹|\brs\b|\binr\b|\b(?:budget|spend|spending|allocate|allocation|reduce|cut|"
    r"increase|change|set)\b|\d\s*(?:crores?|cr|lakhs?|lacs?|thousand|k|l)\b)",
    re.I,
)

_PRIORITY_CUE_RE = re.compile(
    r"\b(?:prioritis|prioritiz|focus\s+on|prefer|emphas|care\s+more\s+about)", re.I
)

_AVOID_CUE_RE = re.compile(
    r"\b(?:no|avoid(?:s|ed|ing)?|without|skip(?:s|ped|ping)?|exclude(?:s|d|ing)?|"
    r"remov(?:e|es|ed|ing)|drop(?:s|ped|ping)?|get\s+rid\s+of|"
    r"don'?t\s+want|do\s+not\s+want|not\s+interested\s+in|stop\s+using|"
    r"reduc(?:e|es|ed|ing)|lower(?:s|ed|ing)?|cut(?:s|ting)?|"
    r"decreas(?:e|es|ed|ing)|trim(?:s|med|ming)?|shrink(?:s|ing)?|shrunk)\b",
    re.I,
)
_AVOID_BREAK_RE = re.compile(
    r"\b(?:prioriti[sz]e|focus\s+on|prefer|include|add|keep|mandatory)\b", re.I
)

_ALLOW_CUE_RE = re.compile(
    r"\b(?:allow(?:s|ed|ing)?|bring\s+back|restore(?:s|d|ing)?|permit(?:s|ted|ting)?|"
    r"re-?allow|un-?exclude)\b",
    re.I,
)
_HYPOTHETICAL_BUDGET_RE = re.compile(
    r"\b(?:what\s+if|if\s+(?:the\s+|our\s+|my\s+)?budget\s+(?:was|were|is|became)|"
    r"suppose|supposing|hypothetically|what\s+would\s+happen\s+if)\b",
    re.I,
)
_ASK_FOR_BUDGET_RE = re.compile(
    r"\b(?:cheaper|too\s+expensive|(?:reduce|lower|cut|shrink)\s+(?:the\s+|my\s+|our\s+)?"
    r"(?:budget|cost|costs|spend|spending))\b",
    re.I,
)
_ADD_CATEGORY_CUE_RE = re.compile(
    r"\b(?:add|include|bring\s+in|recommend|want\s+more|need\s+more|show\s+me\s+more)\b",
    re.I,
)
_APPROVAL_WORD_RE = re.compile(
    r"\b(?:approve|approves|approving|approval|confirm|finali[sz]e|sign\s*off|"
    r"lock\s+in|looks?\s+good)\b",
    re.I,
)
_NOT_READY_APPROVAL_RE = re.compile(
    r"(?:\b(?:not\s+ready|not\s+willing|not\s+yet|later|hold\s+off|wait)\b.{0,40}"
    r"\b(?:approve|approval|confirm|finali[sz]e|sign\s*off)\b|"
    r"\b(?:approve|approval|confirm|finali[sz]e|sign\s*off)\b.{0,40}"
    r"\b(?:not\s+ready|not\s+yet|later)\b|"
    r"\b(?:don'?t|do\s+not|not)\s+(?:approve|approval|confirm|finali[sz]e)\b)",
    re.I,
)
_TRUST_WORD_RE = re.compile(r"\btrust(?:worthy|worthiness)?\b", re.I)
_TRUST_NOTE = "Trust cannot be measured by this app; no trust metric or trust score exists."
_QUESTION_OPEN_RE = re.compile(
    r"^\s*(?:why|what|how|should|is|are|am|do|does|did|when|where|which|who|whom|whose)\b",
    re.I,
)
_GO_LIVE_MENTION_RE = re.compile(
    r"\b(?:go\s+live|launch\s+date|launch\s+the\s+campaign|start\s+the\s+campaign)\b",
    re.I,
)
_GO_LIVE_HYPOTHETICAL_RE = re.compile(
    r"\b(?:what\s+if|what\s+would\s+happen\s+if|suppose|supposing|hypothetically)\b",
    re.I,
)
_GO_LIVE_QUESTION_RE = re.compile(
    r"^\s*(?:should|when|would|will|is\s+it|does\s+it)\b[^?]{0,80}\b(?:go\s+live|launch)\b",
    re.I,
)
_RELATIVE_BUDGET_DECREASE_RE = re.compile(
    r"\b(?:reduce|lower|decrease|cut|shrink|trim|slash|drop)\b[^.!?;]{0,40}\bby\b",
    re.I,
)
_RELATIVE_BUDGET_INCREASE_RE = re.compile(
    r"\b(?:increase|raise|bump|boost|grow|top\s+up)\b[^.!?;]{0,40}\bby\b",
    re.I,
)
_ADD_TO_BUDGET_RE = re.compile(
    r"\badd(?:s|ed|ing)?\b[^.!?;]{0,40}\bto\s+(?:the\s+|my\s+|our\s+)?budget\b",
    re.I,
)
_BUDGET_CONTEXT_RE = re.compile(r"\b(?:budget|spend|spending|allocation|cost)\b", re.I)
_NEGATION_BEFORE_CUE_RE = re.compile(
    r"\b(?:don'?t|do\s+not|not|never|should\s+not|shouldn'?t|must\s+not|mustn'?t|"
    r"cannot|can'?t)\s+(?:\w+\s+){0,2}$",
    re.I,
)
_NEGATED_REMOVE_RE = re.compile(
    r"\b(?:don'?t|do\s+not|not|never|should\s+not|shouldn'?t|must\s+not|mustn'?t|"
    r"cannot|can'?t)\s+(?:\w+\s+){0,2}?(?:remove|exclude|drop|skip|avoid|ban|block|"
    r"get\s+rid\s+of)\b",
    re.I,
)

_CHANGE_ACTIONS = {
    "change_budget",
    "exclude_categories",
    "allow_categories",
    "change_priorities",
    "add_categories",
    "update_brief",
}

_COMPARISON_RE = re.compile(
    r"\b(?:care\s+more\s+about|more\s+about|prefer|prioriti[sz]e|focus\s+more\s+on|value)"
    r"\s+(.+?)\s+(?:than|over|instead\s+of)\s+(.+?)(?=[,.;!?]|$)",
    re.I,
)

_LAUNCH_PRODUCT_AUDIENCE_RE = re.compile(
    r"\b(?:launching|launch|promoting|promote|advertising|advertise|selling|sell)\s+"
    r"(?:(?:an|a|the)\b)?\s*(?P<product>[^,.;]+?)\s+for\s+(?P<audience>[^,.;]+?)"
    r"(?=\s+(?:and\s+)?(?:we\s+)?(?:have|with|on|using|at|budget)\b|[,.;]|$)",
    re.I,
)
_PLAN_PRODUCT_RE = re.compile(
    r"\b(?:plan|create|build|run)\s+(?:a|an)?\s*(?:[A-Za-z]+\s+)?campaign\s+for\s+"
    r"(?:(?:an|a|the)\b)?\s*(?P<product>[^,.;]+?)"
    r"(?=\s+(?:with|targeting|prioritising|prioritizing|and|budget)\b|[,.;]|$)",
    re.I,
)
_AUDIENCE_RE = re.compile(
    r"\b(?:for|targeting|aimed\s+at)\s+(?P<audience>[^,.;]*?\b(?:college\s+students|"
    r"students|young\s+adults|professionals|parents|families|beginners|women|men|"
    r"teens|adults|users|buyers|customers)\b)",
    re.I,
)


_MAX_SHARE_RE = re.compile(
    r"(?:max(?:imum)?\s+(?:budget\s+)?share(?:\s+of\s+(?:the\s+)?budget)?"
    r"(?:\s+per\s+creator)?|share\s+per\s+creator|per[- ]creator\s+(?:budget\s+)?"
    r"(?:share|cap))[^0-9%]{0,30}(\d+(?:\.\d+)?)\s*(%|percent|per\s*cent)?",
    re.I,
)
_MIN_CREATORS_PATTERNS = (
    re.compile(
        r"(?:minimum|min(?:imum)?\s+number\s+of)\s+(?:creators?|creator\s+count)"
        r"[^0-9]{0,24}(\d+)",
        re.I,
    ),
    re.compile(
        r"\bat\s+least\s+(\d+)\s+(?:creators?|creator\s+count)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:require|need|use)\s+(?:at\s+least\s+)?(\d+)\s+creators?\b",
        re.I,
    ),
)


_GO_LIVE_CUE_RE = re.compile(
    r"\b(?:go[-\s]?live|launch(?:ing)?|start(?:ing)?(?:\s+the\s+campaign)?|"
    r"air(?:ing)?|publish(?:ing)?|campaign\s+starts?|goes\s+live)\b",
    re.I,
)
_MONTH_PATTERN = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)"
)
_ISO_DATE_RE = re.compile(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b")
_NUMERIC_DMY_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b")
_DAY_MONTH_YEAR_RE = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?:\s+of)?\s+({_MONTH_PATTERN})\s*,?\s+(20\d{{2}})\b",
    re.I,
)
_MONTH_DAY_YEAR_RE = re.compile(
    rf"\b({_MONTH_PATTERN})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d{{2}})\b",
    re.I,
)
_DAY_MONTH_NO_YEAR_RE = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?:\s+of)?\s+({_MONTH_PATTERN})\b",
    re.I,
)
_MONTH_DAY_NO_YEAR_RE = re.compile(
    rf"\b({_MONTH_PATTERN})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b",
    re.I,
)
_RELATIVE_DATE_RE = re.compile(r"\b(?:in|after|within)\s+(\d{1,3})\s+(days?|weeks?)\b", re.I)
_DATE_LIKE_RE = re.compile(
    rf"(?:\d{{1,4}}\s*[/\-.]\s*\d{{1,2}}(?:\s*[/\-.]\s*\d{{1,4}})?"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)\b"
    rf"|\b20\d{{2}}\b"
    rf"|\b{_MONTH_PATTERN}\b"
    r"|\b(?:today|tomorrow|tonight|next\s+\w+|this\s+\w+|in\s+\d+\s+\w+)\b)",
    re.I,
)
_NEGATED_GO_LIVE_PREFIX_RE = re.compile(
    r"(?:\b(?:don'?t|do\s+not|does\s+not|never|won'?t|will\s+not|should\s+not|"
    r"shouldn'?t|not)\s+(?:\w+\s+){0,3})$",
    re.I,
)
_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        parsed = date(year, month, day)
    except ValueError:
        return None
    if not 2000 <= parsed.year <= 2100:
        return None
    return parsed


def _first_date_after(month: int, day: int, reference: date) -> date | None:
    for offset in range(0, 8):
        candidate = _safe_date(reference.year + offset, month, day)
        if candidate is not None and candidate > reference:
            return candidate
    return None


def _extract_date_from_region(region: str, reference: date) -> tuple[date | None, str | None]:
    """Return (parsed date, unreadable-date issue) for one go-live clause region."""
    match = _ISO_DATE_RE.search(region)
    if match:
        parsed = _safe_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if parsed is not None:
            return parsed, None
        return None, _date_issue(match.group(0))

    match = _NUMERIC_DMY_DATE_RE.search(region)
    if match:
        parsed = _safe_date(int(match.group(3)), int(match.group(2)), int(match.group(1)))
        if parsed is not None:
            return parsed, None
        return None, _date_issue(match.group(0))

    match = _DAY_MONTH_YEAR_RE.search(region)
    if match:
        month = _MONTHS[match.group(2).lower()[:3]]
        parsed = _safe_date(int(match.group(3)), month, int(match.group(1)))
        if parsed is not None:
            return parsed, None
        return None, _date_issue(match.group(0))

    match = _MONTH_DAY_YEAR_RE.search(region)
    if match:
        month = _MONTHS[match.group(1).lower()[:3]]
        parsed = _safe_date(int(match.group(3)), month, int(match.group(2)))
        if parsed is not None:
            return parsed, None
        return None, _date_issue(match.group(0))

    match = _DAY_MONTH_NO_YEAR_RE.search(region)
    if match:
        month = _MONTHS[match.group(2).lower()[:3]]
        parsed = _first_date_after(month, int(match.group(1)), reference)
        if parsed is not None:
            return parsed, None
        return None, _date_issue(match.group(0))

    match = _MONTH_DAY_NO_YEAR_RE.search(region)
    if match:
        month = _MONTHS[match.group(1).lower()[:3]]
        parsed = _first_date_after(month, int(match.group(2)), reference)
        if parsed is not None:
            return parsed, None
        return None, _date_issue(match.group(0))

    if re.search(r"\bnext\s+week\b", region, re.I):
        return reference + timedelta(days=7), None
    match = _RELATIVE_DATE_RE.search(region)
    if match:
        amount = int(match.group(1))
        unit = match.group(2).lower()
        return reference + timedelta(days=amount * (7 if unit.startswith("week") else 1)), None

    date_like = _DATE_LIKE_RE.search(region)
    if date_like:
        return None, _date_issue(date_like.group(0))
    return None, None


def _date_issue(snippet: str) -> str:
    cleaned = " ".join(str(snippet).strip().split())
    if len(cleaned) > 60:
        cleaned = cleaned[:60].rstrip()
    return (
        f"Stated go-live date '{cleaned}' could not be read; use a clear date such as "
        "15 January, 5th Jan 2025, 15/01/2025 or 2025-01-15."
    )


def extract_go_live_date_details(
    sentence: str, *, reference_date: date | None = None
) -> tuple[date | None, str | None]:
    """Extract a manager-stated go-live date and report an unreadable stated date.

    A date without a year resolves to the first such date strictly after the as-of date.
    Negated clauses such as "Don't go live on 15 January" are ignored.
    """
    reference = reference_date or date.fromisoformat(AS_OF_DATE)
    first_issue: str | None = None
    for chunk in re.split(r"[.!?;]+", sentence):
        cues = list(_GO_LIVE_CUE_RE.finditer(chunk))
        if not cues:
            continue
        for index, cue in enumerate(cues):
            prefix = chunk[: cue.start()]
            clause_prefix = re.split(r"[,]", prefix)[-1]
            if _NEGATED_GO_LIVE_PREFIX_RE.search(clause_prefix):
                continue
            region_end = cues[index + 1].start() if index + 1 < len(cues) else len(chunk)
            region = chunk[cue.end() : region_end]
            parsed, issue = _extract_date_from_region(region, reference)
            if parsed is not None:
                return parsed, None
            if issue and first_issue is None:
                first_issue = issue
    return None, first_issue


def extract_go_live_date(sentence: str, *, reference_date: date | None = None) -> date | None:
    """Extract a manager-stated go-live date when the sentence mentions going live/launching."""
    parsed, _ = extract_go_live_date_details(sentence, reference_date=reference_date)
    return parsed


def extract_assumption_updates(sentence: str) -> tuple[float | None, int | None]:
    """Extract editable planner assumption changes stated in plain language."""
    share: float | None = None
    match = _MAX_SHARE_RE.search(sentence)
    if match:
        value = float(match.group(1))
        unit = (match.group(2) or "").lower()
        if unit.startswith("%") or unit.startswith("percent") or unit.startswith("per"):
            share = value / 100.0
        elif value > 1.0:
            share = value / 100.0
        else:
            share = value
        if not 0.01 <= share <= 1.0:
            share = None
        else:
            share = round(share, 4)
    minimum: int | None = None
    for pattern in _MIN_CREATORS_PATTERNS:
        match = pattern.search(sentence)
        if match:
            value = int(match.group(1))
            if 1 <= value <= 100:
                minimum = value
            break
    return share, minimum


def _strip_avoid_terms(text: str, avoid_terms: list[str]) -> str:
    cleaned_text = text
    for term in avoid_terms:
        cleaned_term = " ".join(str(term).strip().split())
        if cleaned_term:
            cleaned_text = re.sub(
                rf"(?<![A-Za-z0-9_]){re.escape(cleaned_term)}(?![A-Za-z0-9_])",
                " ",
                cleaned_text,
                flags=re.I,
            )
    return cleaned_text


def _campaign_topics_for(
    brief: CampaignBrief,
    priorities: list[str],
    sentence: str = "",
) -> list[str]:
    topic_text = _strip_avoid_terms(sentence, brief.things_to_avoid)
    return infer_campaign_topics(
        product=brief.product,
        audience=brief.audience,
        priorities=priorities,
        catalog_topics=brief.topics,
        sentence=topic_text,
    )


def _to_amount(number_text: str, unit: str | None) -> float:
    value = float(number_text.replace(",", ""))
    if not unit:
        return value
    unit_l = unit.lower()
    if unit_l.startswith("crore") or unit_l == "cr":
        return value * 10_000_000
    if unit_l.startswith("lakh") or unit_l.startswith("lac") or unit_l == "l":
        return value * 100_000
    if unit_l in ("k", "thousand"):
        return value * 1_000
    return value


def _is_resolution_context(
    sentence: str, match: re.Match[str], number: str, unit: str | None
) -> bool:
    if unit is None or unit.lower() != "k" or number not in {"4", "8"}:
        return False
    if _RESOLUTION_FOLLOW_RE.match(sentence, match.end()):
        return True
    return bool(_RESOLUTION_BEFORE_RE.search(sentence[: match.start()]))


def extract_budget(sentence: str) -> float | None:
    for pattern, kind in BUDGET_PATTERNS:
        for match in pattern.finditer(sentence):
            number = match.group(1)
            if kind == "plain" and "," not in number and len(number.replace(".", "")) < 5:
                continue
            if kind != "prefix" and _NON_MONEY_FOLLOWERS.match(sentence, match.end()):
                continue
            unit = match.group(2) if match.lastindex and match.lastindex >= 2 else None
            if kind != "prefix" and _is_resolution_context(sentence, match, number, unit):
                continue
            amount = _to_amount(number, unit)
            if amount > 0:
                return amount
    return None


def extract_relative_budget_delta(sentence: str) -> float | None:
    """Return a signed relative budget change stated in the sentence, if any."""
    for chunk in re.split(r"[.!?;]+", sentence):
        amount = extract_budget(chunk)
        if amount is None or amount <= 0:
            continue
        if _ADD_TO_BUDGET_RE.search(chunk) and _BUDGET_CONTEXT_RE.search(chunk):
            return float(amount)
        if not _BUDGET_CONTEXT_RE.search(chunk):
            continue
        if _RELATIVE_BUDGET_DECREASE_RE.search(chunk):
            return -float(amount)
        if _RELATIVE_BUDGET_INCREASE_RE.search(chunk):
            return float(amount)
    return None


def extract_priorities(sentence: str) -> list[str]:
    found = []
    for priority, synonyms in PRIORITY_KEYWORDS.items():
        if any(keyword_matches(synonym, sentence) for synonym in synonyms):
            found.append(priority)
    return found


def _is_trust_priority(value: str) -> bool:
    cleaned = " ".join(str(value).strip().lower().split())
    if not cleaned:
        return False
    return any(
        keyword_matches(synonym, cleaned) for synonym in PRIORITY_KEYWORDS["trust"]
    ) or keyword_matches(cleaned, "trust")


def _cue_is_negated(chunk: str, cue_start: int) -> bool:
    return bool(_NEGATION_BEFORE_CUE_RE.search(chunk[:cue_start]))


def extract_negated_remove_terms(sentence: str) -> list[str]:
    """Extract categories the manager explicitly said not to remove."""
    terms: list[str] = []
    for chunk in re.split(r"[.!?;]+", sentence):
        for match in _NEGATED_REMOVE_RE.finditer(chunk):
            tail = chunk[match.end() :]
            tail = re.split(r"\b(?:but|however|instead)\b", tail, maxsplit=1, flags=re.I)[0]
            for part in re.split(r",|\b(?:and|or)\b", tail):
                normalized, _ = normalize_avoid_terms([part])
                terms.extend(normalized)
    return _unique(terms)


def extract_priority_comparison(sentence: str) -> tuple[list[str], list[str]]:
    match = _COMPARISON_RE.search(sentence)
    if not match:
        return [], []
    preferred = extract_priorities(match.group(1))
    discouraged = [item for item in extract_priorities(match.group(2)) if item not in preferred]
    return preferred, discouraged


def _first_keyword_match(synonyms: list[str], text: str) -> re.Match[str] | None:
    matches = [_keyword_regex(synonym).search(text) for synonym in synonyms]
    valid = [match for match in matches if match is not None]
    return min(valid, key=lambda match: match.start()) if valid else None


def extract_avoid_terms(sentence: str) -> tuple[list[str], set[str]]:
    """Return fixed-topic/catalog-aligned avoid terms and avoided priority keys."""
    actual_tags = set(catalog_tags())
    terms: list[str] = []
    avoided_keys: set[str] = set()
    for chunk in re.split(r"[.!?;]+", sentence):
        cues = [
            cue for cue in _AVOID_CUE_RE.finditer(chunk) if not _cue_is_negated(chunk, cue.start())
        ]
        if not cues:
            continue
        for priority, synonyms in PRIORITY_KEYWORDS.items():
            match = _first_keyword_match(synonyms, chunk)
            if match is None:
                continue
            preceding = [cue for cue in cues if cue.start() < match.start()]
            if not preceding:
                continue
            cue = preceding[-1]
            between = chunk[cue.end() : match.start()]
            if _AVOID_BREAK_RE.search(between) or len(between.split()) > 6:
                continue
            avoided_keys.add(priority)
            fixed_labels = fixed_topic_labels_for_term(match.group(0))
            if fixed_labels:
                terms.extend(fixed_labels)
            elif priority in actual_tags:
                terms.append(priority)
            else:
                mapped, _ = map_topics_to_catalog([priority])
                terms.extend(tag for tag in mapped if tag in actual_tags)
        for topic in FIXED_TOPICS:
            match = _keyword_regex(topic).search(chunk)
            if match is None:
                continue
            if topic == "other" and not re.match(
                r"\s+(?:creators?|content|videos?|posts?|channels?)\b",
                chunk[match.end() :],
                re.I,
            ):
                continue
            preceding = [cue for cue in cues if cue.start() < match.start()]
            if not preceding:
                continue
            cue = preceding[-1]
            between = chunk[cue.end() : match.start()]
            if _AVOID_BREAK_RE.search(between) or len(between.split()) > 6:
                continue
            terms.append(topic)
    return _unique(terms), avoided_keys


def normalize_avoid_terms(raw_terms: list[str]) -> tuple[list[str], list[str]]:
    """Normalize avoid labels to fixed topics or catalog terms where possible."""
    actual_tags = set(catalog_tags())
    actual_categories = {category.lower(): category.lower() for category in catalog_categories()}
    normalized: list[str] = []
    unmapped: list[str] = []
    for raw in raw_terms:
        term = " ".join(str(raw).lower().split())
        term = re.sub(
            r"^(?:(?:no|avoid|without|skip|exclude|remove|drop|reduce|lower|cut|"
            r"decrease|trim|shrink)\s+|(?:the|any|all|some|more)\s+)+",
            "",
            term,
        )
        term = re.sub(r"\s+(?:creators?|content|videos?|posts?|channels?)$", "", term)
        if not term:
            continue
        fixed_labels = fixed_topic_labels_for_term(term)
        if fixed_labels:
            normalized.extend(fixed_labels)
        elif term in actual_tags:
            normalized.append(term)
        elif term in actual_categories:
            normalized.append(actual_categories[term])
        else:
            matched_priority = next(
                (
                    priority
                    for priority, synonyms in PRIORITY_KEYWORDS.items()
                    if keyword_matches(priority, term)
                    or any(keyword_matches(synonym, term) for synonym in synonyms)
                ),
                None,
            )
            if matched_priority and matched_priority in actual_tags:
                normalized.append(matched_priority)
            else:
                mapped, _ = map_topics_to_catalog([term])
                if mapped:
                    normalized.extend(mapped)
                else:
                    unmapped.append(str(raw))
    return _unique(normalized), unmapped


def avoid_match_reason(creator: dict, avoid_terms: list[str]) -> str | None:
    """Return why a creator matches an avoid term, or None if it does not match."""
    if not avoid_terms:
        return None
    category = str(creator.get("category_name", "")).lower()
    tags = [str(tag).lower() for tag in creator.get("tags", [])]
    haystack = " ".join([category, *tags])
    primary_topic = str(creator.get("primary_topic", "other")).lower()
    for raw_term in avoid_terms:
        term = str(raw_term).lower().strip()
        if not term:
            continue
        fixed_labels = fixed_topic_labels_for_term(term)
        avoided_topics = {
            *topics_from_text(term),
            *topics_from_catalog_tags([term]),
        }
        for label in fixed_labels:
            avoided_topics.update(TOPIC_EXPANSIONS.get(label, (label,)))
        if fixed_labels:
            priority_topics = {
                topic
                for priority, topics in (
                    ("education", ("study",)),
                    ("technology", ("tech",)),
                    ("gaming", ("gaming",)),
                    ("fitness", ("fitness",)),
                    ("finance", ("finance",)),
                    ("travel", ("travel",)),
                    ("food", ("food",)),
                    ("beauty", ("skincare", "beauty")),
                )
                if keyword_matches(priority, term) or keyword_matches(term, priority)
                for topic in topics
            }
            avoided_topics.update(priority_topics)
        if primary_topic in avoided_topics:
            return f"creator topic '{primary_topic}' matches '{term}'"
        if term == category or term in tags:
            return f"creator category/tag matches '{term}'"
        synonyms = list(PRIORITY_KEYWORDS.get(term, [term]))
        for label in fixed_labels:
            synonyms.extend(TEXT_TOPIC_KEYWORDS.get(label, ()))
            for tag, mapped_topics in CATALOG_TAG_TO_TOPICS.items():
                expanded = {
                    expanded_topic
                    for mapped in mapped_topics
                    for expanded_topic in TOPIC_EXPANSIONS.get(mapped, (mapped,))
                }
                if label in expanded:
                    synonyms.append(tag)
        if any(keyword_matches(synonym, haystack) for synonym in synonyms):
            return f"creator category/tag matches '{term}'"
        if keyword_matches(term, haystack):
            return f"creator category/tag matches '{term}'"
    return None


def creator_matches_avoid(creator: dict, avoid_terms: list[str]) -> bool:
    """Return whether a creator's topic, category or tags match any avoid term."""
    return avoid_match_reason(creator, avoid_terms) is not None


def extract_creator_directives(
    sentence: str,
) -> tuple[list[str], list[str], list[str]]:
    warnings: list[str] = []
    decisions: dict[str, str] = {}
    order: list[str] = []

    for chunk in _SENTENCE_SPLIT_RE.split(sentence):
        cues = [
            (match.start(), "exclude" if match.group("exclude") else "include")
            for match in _CREATOR_CUE_RE.finditer(chunk)
        ]
        for match in CREATOR_ID_RE.finditer(chunk):
            creator_id = match.group(0).upper()
            decision: str | None = None
            following_cue = next((cue for cue in cues if cue[0] >= match.end()), None)
            if following_cue is not None:
                between = chunk[match.end() : following_cue[0]]
                if not CREATOR_ID_RE.search(between) and _POSTFIX_CUE_LINK_RE.match(between):
                    decision = following_cue[1]
            if decision is None:
                preceding_cues = [cue for cue in cues if cue[0] < match.start()]
                if preceding_cues:
                    decision = preceding_cues[-1][1]
            if decision is None:
                warnings.append(f"Mentioned {creator_id} without an include/exclude cue; ignored.")
                continue
            if creator_id not in decisions:
                order.append(creator_id)
            decisions[creator_id] = decision

    excluded = [creator_id for creator_id in order if decisions[creator_id] == "exclude"]
    included = [creator_id for creator_id in order if decisions[creator_id] == "include"]
    return excluded, included, warnings


def infer_product_audience(sentence: str) -> tuple[str, str]:
    product = ""
    audience = ""
    launch = _LAUNCH_PRODUCT_AUDIENCE_RE.search(sentence)
    if launch:
        product = " ".join(launch.group("product").split()).strip()
        audience = " ".join(launch.group("audience").split()).strip()
    if not product:
        plan = _PLAN_PRODUCT_RE.search(sentence)
        if plan:
            product = " ".join(plan.group("product").split()).strip()
    if not audience:
        match = _AUDIENCE_RE.search(sentence)
        if match:
            audience = " ".join(match.group("audience").split()).strip()
    return product, audience


def infer_goal_metric(sentence: str) -> str:
    lowered = sentence.lower()
    conversion_re = r"\b(?:conversions?|sales|signups?|sign-ups?|installs?|downloads?|roi)\b"
    if re.search(conversion_re, lowered):
        return "conversions"
    if re.search(r"\b(?:engagement|likes?|comments?|shares?)\b", lowered):
        return "engagement"
    if re.search(r"\b(?:awareness|reach|visibility|impressions?)\b", lowered):
        return "awareness"
    return "views"


def extract_allow_terms(sentence: str) -> list[str]:
    """Extract terms from an undo instruction such as 'Allow gaming creators again'."""
    terms: list[str] = []
    for chunk in re.split(r"[.!?;]+", sentence):
        for cue in _ALLOW_CUE_RE.finditer(chunk):
            target = chunk[cue.end() :]
            target = re.split(r"\b(?:again|back)\b", target, maxsplit=1, flags=re.I)[0]
            if CREATOR_ID_RE.search(target):
                continue
            target = " ".join(target.split())
            if not target:
                continue
            normalized, _ = normalize_avoid_terms([target])
            terms.extend(normalized)
    return _unique(terms)


def extract_add_category_terms(sentence: str) -> tuple[list[str], list[str]]:
    """Extract category/topic additions from requests like 'Add more tech creators'."""
    if not _ADD_CATEGORY_CUE_RE.search(sentence):
        return [], []
    priorities = [priority for priority in extract_priorities(sentence) if priority != "trust"]
    if not priorities:
        return [], []
    categories, _ = map_categories_to_catalog(priorities)
    return _unique(categories), _unique(priorities)


def _has_change_fields(interpretation: MessageInterpretation) -> bool:
    return bool(
        interpretation.budget_inr is not None
        or interpretation.budget_delta_inr is not None
        or interpretation.avoid_add
        or interpretation.avoid_remove
        or interpretation.priorities_add
        or interpretation.priorities_remove
        or interpretation.creator_categories_add
        or interpretation.topics_add
        or interpretation.include_creator_ids
        or interpretation.exclude_creator_ids
        or interpretation.product.strip()
        or interpretation.audience.strip()
        or interpretation.goal_metric.strip()
        or interpretation.topics is not None
        or interpretation.creator_categories is not None
        or interpretation.max_budget_share_per_creator is not None
        or interpretation.minimum_creators is not None
    )


def _is_go_live_what_if(
    sentence: str, go_live_date: date | None, go_live_issue: str | None
) -> bool:
    mentions = bool(
        go_live_date is not None
        or go_live_issue is not None
        or _GO_LIVE_MENTION_RE.search(sentence)
    )
    if not mentions:
        return False
    if _GO_LIVE_HYPOTHETICAL_RE.search(sentence):
        return True
    return bool(_GO_LIVE_QUESTION_RE.match(sentence))


def _finalize_interpretation(
    interpretation: MessageInterpretation, sentence: str
) -> MessageInterpretation:
    """Apply safety rules that must hold regardless of whether Gemini or rules parsed it."""
    updated = interpretation.model_copy(deep=True)
    if updated.action == "exclude_categories":
        sentence_avoid, _ = extract_avoid_terms(sentence)
        if sentence_avoid:
            updated.avoid_add = _dedupe_limited(sentence_avoid)
    if updated.action == "allow_categories":
        sentence_allow = extract_allow_terms(sentence)
        if sentence_allow:
            updated.avoid_remove = _dedupe_limited(sentence_allow)
    negated_terms = extract_negated_remove_terms(sentence)
    if negated_terms:
        targets = {term.lower() for term in normalize_avoid_terms(negated_terms)[0]}
        kept_avoid: list[str] = []
        removed_any = False
        for raw in updated.avoid_add:
            normalized, _ = normalize_avoid_terms([raw])
            if normalized and any(term.lower() in targets for term in normalized):
                removed_any = True
                continue
            kept_avoid.append(raw)
        if removed_any:
            updated.avoid_add = kept_avoid
            updated.notes = _dedupe_limited(
                [*updated.notes, "Removal was negated by the manager; no category was removed."],
                8,
            )
        if updated.action == "exclude_categories" and not updated.avoid_add:
            updated.action = "no_change"
            updated.notes = _dedupe_limited(
                [*updated.notes, "Removal was negated by the manager; no category was removed."],
                8,
            )

    trust_added = any(_is_trust_priority(priority) for priority in updated.priorities_add)
    trust_removed = any(_is_trust_priority(priority) for priority in updated.priorities_remove)
    if trust_added or trust_removed:
        updated.priorities_add = [
            priority for priority in updated.priorities_add if not _is_trust_priority(priority)
        ]
        updated.priorities_remove = [
            priority for priority in updated.priorities_remove if not _is_trust_priority(priority)
        ]
        updated.notes = _dedupe_limited([*updated.notes, _TRUST_NOTE], 8)
        if trust_added:
            updated.priorities_remove = []
            other_change_fields = bool(
                updated.budget_inr is not None
                or updated.budget_delta_inr is not None
                or updated.avoid_add
                or updated.avoid_remove
                or updated.creator_categories_add
                or updated.topics_add
                or updated.include_creator_ids
                or updated.exclude_creator_ids
                or updated.product.strip()
                or updated.audience.strip()
                or updated.goal_metric.strip()
                or updated.topics is not None
                or updated.creator_categories is not None
                or updated.max_budget_share_per_creator is not None
                or updated.minimum_creators is not None
            )
            if not other_change_fields and not updated.priorities_add:
                updated.action = "explain_limitation"

    relative_delta = extract_relative_budget_delta(sentence)
    if relative_delta is not None and updated.action in _CHANGE_ACTIONS:
        updated.budget_delta_inr = float(relative_delta)
        updated.budget_inr = None

    go_live_date, go_live_issue = extract_go_live_date_details(sentence)
    if _is_go_live_what_if(sentence, go_live_date, go_live_issue) and not _has_change_fields(
        updated
    ):
        updated.action = "what_if_go_live"
        updated.notes = _dedupe_limited(
            [*updated.notes, "Hypothetical go-live timing only; the saved plan is not changed."]
        )
        return updated
    if (go_live_date is not None or go_live_issue is not None) and updated.action in {
        "ask_question",
        "no_change",
    }:
        updated.action = "update_brief"

    if _QUESTION_OPEN_RE.match(sentence) and updated.action in _CHANGE_ACTIONS:
        updated = MessageInterpretation(action="ask_question", notes=list(updated.notes))
    return updated


def deterministic_interpret_message(sentence: str) -> MessageInterpretation:
    """Keyword-and-rule fallback used only when Gemini is unavailable or fails."""
    cleaned = " ".join(str(sentence).strip().split())
    result = MessageInterpretation(action="ask_question")
    if not cleaned:
        return result

    budget = extract_budget(cleaned)
    budget_delta = extract_relative_budget_delta(cleaned)
    budget_change = budget is not None or budget_delta is not None
    hypothetical = budget is not None and bool(_HYPOTHETICAL_BUDGET_RE.search(cleaned))
    if hypothetical:
        result.action = "hypothetical_budget"
        result.budget_inr = float(budget)
        result.notes = ["Hypothetical budget only; the saved plan is not changed."]
        return result

    assumption_share, assumption_minimum = extract_assumption_updates(cleaned)
    assumption_change = assumption_share is not None or assumption_minimum is not None
    go_live_date, go_live_issue = extract_go_live_date_details(cleaned)
    go_live_change = go_live_date is not None or go_live_issue is not None
    negated_terms = extract_negated_remove_terms(cleaned)
    avoid_terms, avoided_keys = extract_avoid_terms(cleaned)
    allow_terms = extract_allow_terms(cleaned)
    excluded_ids, included_ids, _ = extract_creator_directives(cleaned)
    excluded_ids = [cid.upper() for cid in excluded_ids]
    included_ids = [cid.upper() for cid in included_ids]
    add_categories, add_priorities = (
        ([], []) if (excluded_ids or included_ids) else extract_add_category_terms(cleaned)
    )
    preferred, discouraged = extract_priority_comparison(cleaned)
    priority_cue = bool(_PRIORITY_CUE_RE.search(cleaned))
    found_priorities = [
        priority
        for priority in extract_priorities(cleaned)
        if priority not in avoided_keys and priority not in discouraged
    ]
    if preferred:
        found_priorities = [
            *preferred,
            *[priority for priority in found_priorities if priority not in preferred],
        ]
    ask_budget = not budget_change and bool(_ASK_FOR_BUDGET_RE.search(cleaned))
    approval_word = bool(_APPROVAL_WORD_RE.search(cleaned))
    not_ready = bool(_NOT_READY_APPROVAL_RE.search(cleaned))
    trust_requested = bool(_TRUST_WORD_RE.search(cleaned)) and (
        priority_cue
        or bool(preferred)
        or bool(
            re.search(
                r"\bmore\b.{0,20}\btrust\b|\btrust\b.{0,20}\b(?:than|over|instead)\b",
                cleaned,
                re.I,
            )
        )
    )
    go_live_what_if = _is_go_live_what_if(cleaned, go_live_date, go_live_issue)
    concrete_fields = any(
        [
            budget_change,
            bool(avoid_terms),
            bool(allow_terms),
            bool(excluded_ids),
            bool(included_ids),
            bool(add_categories),
            assumption_change,
            go_live_change,
        ]
    )

    if go_live_what_if and not any(
        [
            budget_change,
            bool(avoid_terms),
            bool(allow_terms),
            bool(excluded_ids),
            bool(included_ids),
            bool(add_categories),
            assumption_change,
        ]
    ):
        result.action = "what_if_go_live"
        result.notes = ["Hypothetical go-live timing only; the saved plan is not changed."]
        return _finalize_interpretation(result, cleaned)

    if allow_terms and not excluded_ids and not included_ids:
        result.action = "allow_categories"
        result.avoid_remove = allow_terms
    elif avoid_terms:
        result.action = "exclude_categories"
    elif add_categories and not excluded_ids and not included_ids and not budget_change:
        result.action = "add_categories"
    elif excluded_ids or included_ids:
        result.action = "update_brief"
    elif budget_change:
        result.action = "change_budget"
    elif assumption_change:
        result.action = "update_brief"
    elif go_live_change:
        result.action = "update_brief"
    elif ask_budget:
        result.action = "ask_for_budget"
    elif trust_requested and not concrete_fields:
        non_trust_preferred = [p for p in preferred if p != "trust"]
        non_trust_found = [p for p in found_priorities if p != "trust"]
        if not non_trust_preferred and not non_trust_found:
            result.action = "explain_limitation"
            result.notes = [_TRUST_NOTE]
            return result
    elif not_ready:
        result.action = "not_ready_to_approve"
    elif preferred or (priority_cue and found_priorities):
        result.action = "change_priorities"
    elif approval_word:
        result.action = "approval_mention"
    elif negated_terms and not concrete_fields:
        result.action = "no_change"
        result.notes = ["Removal was negated by the manager; no category was removed."]
    else:
        return _finalize_interpretation(result, cleaned)

    if result.action in ("not_ready_to_approve", "approval_mention"):
        return _finalize_interpretation(result, cleaned)

    if budget_delta is not None:
        result.budget_delta_inr = float(budget_delta)
    elif budget is not None:
        result.budget_inr = float(budget)
    if assumption_share is not None:
        result.max_budget_share_per_creator = assumption_share
    if assumption_minimum is not None:
        result.minimum_creators = assumption_minimum
    if avoid_terms:
        result.avoid_add = avoid_terms
    if allow_terms:
        result.avoid_remove = allow_terms
    if excluded_ids:
        result.exclude_creator_ids = excluded_ids
    if included_ids:
        result.include_creator_ids = included_ids
    if add_categories:
        result.creator_categories_add = add_categories
        result.priorities_add = list(add_priorities)
    if trust_requested:
        result.notes = _dedupe_limited([*result.notes, _TRUST_NOTE])
    if (
        result.action
        not in (
            "add_categories",
            "no_change",
            "ask_question",
        )
        and not allow_terms
    ):
        additions = list(result.priorities_add)
        if preferred or priority_cue or found_priorities:
            for priority in found_priorities:
                if priority not in additions:
                    additions.append(priority)
        result.priorities_add = _unique(additions)
        if discouraged:
            result.priorities_remove = _unique([*result.priorities_remove, *discouraged])
    return _finalize_interpretation(result, cleaned)


def interpret_message(
    sentence: str,
    current_brief: CampaignBrief | None = None,
) -> tuple[MessageInterpretation, Literal["ai", "fallback"]]:
    """Understand a chat message with Gemini first, falling back to keyword rules."""
    cleaned = " ".join(str(sentence).strip().split())
    ai = llm.llm_interpret_message(cleaned, current_brief=current_brief)
    if ai is not None:
        if ai.avoid_add:
            ai.avoid_add = _dedupe_limited(ai.avoid_add)
        if ai.avoid_remove:
            ai.avoid_remove = _dedupe_limited(ai.avoid_remove)
        return _finalize_interpretation(ai, cleaned), "ai"
    return deterministic_interpret_message(cleaned), "fallback"


def classify_message(sentence: str) -> Literal["change_plan", "answer_question", "ask_to_approve"]:
    """Route a refinement message using Gemini interpretation with keyword fallback."""
    interpretation, _ = interpret_message(sentence)
    if interpretation.action in ("approval_mention", "not_ready_to_approve"):
        return "ask_to_approve"
    if interpretation.action in _CHANGE_ACTIONS:
        return "change_plan"
    return "answer_question"


def _dedupe_limited(items: list[str], limit: int = 12) -> list[str]:
    return _unique([" ".join(str(item).split()) for item in items if str(item).strip()])[:limit]


def _fallback_brief(
    sentence: str,
    budget: float,
    excluded: list[str],
    included: list[str],
    warnings: list[str],
) -> tuple[CampaignBrief, list[str], set[str]]:
    avoid_terms, avoided_keys = extract_avoid_terms(sentence)
    preferred, discouraged = extract_priority_comparison(sentence)
    priorities = [p for p in extract_priorities(sentence) if p not in avoided_keys]
    if preferred:
        priorities = [p for p in priorities if p not in discouraged]
        priorities.extend(preferred)
    topics, _ = map_topics_to_catalog(priorities)
    categories = _categories_for_tags(topics)
    product, audience = infer_product_audience(sentence)
    goal_metric = infer_goal_metric(sentence)
    assumptions = list(warnings)
    if goal_metric != "views":
        assumptions.append(
            f"Requested goal metric '{goal_metric}' is captured for context; the optimiser "
            "ranks creators by predicted approximate day-7 views."
        )
    go_live_date, go_live_issue = extract_go_live_date_details(sentence)
    if go_live_issue:
        assumptions.append(go_live_issue)
    brief = CampaignBrief(
        product=product,
        audience=audience,
        goal_metric=goal_metric,
        budget_inr=float(budget),
        topics=topics,
        creator_categories=categories,
        things_to_avoid=avoid_terms,
        include_creators=list(included),
        exclude_creators=list(excluded),
        go_live_date=go_live_date,
        go_live_date_issue=go_live_issue,
        assumptions=_dedupe_limited(assumptions),
    )
    return brief, _unique(avoid_terms), avoided_keys


def _merge_llm_initial(
    raw: CampaignBrief,
    fallback: CampaignBrief,
    fallback_priorities: list[str],
    warnings: list[str],
    explicit_budget: float | None,
    accepted_budget: float | None,
    excluded: list[str],
    included: list[str],
) -> tuple[CampaignBrief, list[str], list[str], list[str], list[str]]:
    normalized, notes = _ensure_catalog_values(raw)
    brief = fallback.model_copy(deep=True)
    if normalized.product.strip():
        brief.product = normalized.product.strip()
    if normalized.audience.strip():
        brief.audience = normalized.audience.strip()
    if normalized.goal_metric.strip():
        brief.goal_metric = normalized.goal_metric.strip()
    brief.budget_inr = float(
        explicit_budget
        if explicit_budget is not None
        else accepted_budget
        if accepted_budget is not None
        else fallback.budget_inr
    )
    raw_topics = [topic for topic in raw.topics if str(topic).strip()]
    if normalized.topics:
        brief.topics = normalized.topics
    elif raw_topics:
        notes.append("AI topic(s) could not be mapped to catalog tags; kept fallback topics.")
    raw_categories = [category for category in raw.creator_categories if str(category).strip()]
    if normalized.creator_categories:
        brief.creator_categories = normalized.creator_categories
    elif raw_categories:
        notes.append("AI category value(s) could not be mapped; kept fallback categories.")
    if not brief.creator_categories:
        brief.creator_categories = fallback.creator_categories
    if not brief.topics:
        brief.topics = fallback.topics

    avoid_terms, unmapped_avoid = normalize_avoid_terms(raw.things_to_avoid)
    notes.extend(
        (
            f"Ignored unmapped avoid value: {item}"
            if len(str(item)) <= 40
            else "Ignored unmapped avoid."
        )
        for item in unmapped_avoid
    )
    brief.things_to_avoid = _unique([*brief.things_to_avoid, *avoid_terms])

    known_ids = {str(creator["id"]).upper() for creator in list_creators()}
    det_excluded = list(excluded)
    det_included = list(included)
    new_excluded = list(det_excluded)
    new_included = list(det_included)
    for creator_id in raw.exclude_creators:
        cid = str(creator_id).strip().upper()
        if cid not in known_ids:
            notes.append("Ignored an unrecognized creator ID from the AI brief.")
            continue
        if cid not in new_excluded:
            new_excluded.append(cid)
        if cid in new_included and cid not in det_included:
            new_included.remove(cid)
    for creator_id in raw.include_creators:
        cid = str(creator_id).strip().upper()
        if cid not in known_ids:
            notes.append("Ignored an unrecognized creator ID from the AI brief.")
            continue
        if cid not in new_included:
            new_included.append(cid)
        if cid in new_excluded and cid not in det_excluded:
            new_excluded.remove(cid)
    for cid in det_excluded:
        if cid in new_included:
            new_included.remove(cid)
    for cid in det_included:
        if cid in new_excluded:
            new_excluded.remove(cid)
    brief.exclude_creators = new_excluded
    brief.include_creators = new_included
    brief.assumptions = _dedupe_limited(
        [*brief.assumptions, *normalized.assumptions, *notes, *warnings]
    )

    priorities = list(fallback_priorities)
    avoided_terms = set(brief.things_to_avoid)
    for topic in brief.topics:
        if topic not in avoided_terms and topic not in priorities:
            priorities.append(topic)
    return brief, priorities, notes, new_excluded, new_included


def parse_initial_sentence(sentence: str) -> ParsedIntent:
    cleaned = " ".join(sentence.strip().split())
    warnings: list[str] = []
    explicit_budget = extract_budget(cleaned)
    assumption_share, assumption_minimum = extract_assumption_updates(cleaned)
    excluded, included, cue_warnings = extract_creator_directives(cleaned)
    warnings.extend(cue_warnings)
    lowered = cleaned.lower()
    if "instagram" in lowered or "tiktok" in lowered:
        warnings.append("Only YouTube is supported in this prototype; platform set to YouTube.")

    llm_raw = llm.llm_parse_brief(cleaned)
    llm_budget = None
    if llm_raw is not None and llm_raw.budget_inr is not None and llm_raw.budget_inr > 0:
        if explicit_budget is not None or _BUDGET_CUE_RE.search(cleaned):
            llm_budget = float(llm_raw.budget_inr)

    budget = explicit_budget if explicit_budget is not None else llm_budget
    if budget is None:
        budget = DEMO_BUDGET_INR
        warnings.append(
            "No budget found in the sentence; fell back to default ₹10,00,000 "
            "(simulated planning default)."
        )
    if budget <= 0:
        warnings.append("Parsed budget was non-positive; fell back to default ₹10,00,000.")
        budget = DEMO_BUDGET_INR

    fallback_brief, _, avoided_keys = _fallback_brief(
        cleaned, float(budget), excluded, included, warnings
    )
    fallback_priorities = [
        priority for priority in extract_priorities(cleaned) if priority not in avoided_keys
    ]
    preferred, discouraged = extract_priority_comparison(cleaned)
    if preferred:
        fallback_priorities = [p for p in fallback_priorities if p not in discouraged]
        for priority in preferred:
            if priority not in fallback_priorities:
                fallback_priorities.append(priority)

    brief = fallback_brief
    priorities = list(fallback_priorities)
    brief_source: Literal["ai", "fallback"] = "fallback"
    parse_method = "deterministic_fallback"
    if llm_raw is not None:
        brief, priorities, _, excluded, included = _merge_llm_initial(
            llm_raw,
            fallback_brief,
            fallback_priorities,
            warnings,
            explicit_budget,
            llm_budget,
            excluded,
            included,
        )
        brief_source = "ai"
        parse_method = "llm_structured"
    else:
        brief.assumptions = _dedupe_limited(
            [
                *brief.assumptions,
                "Deterministic fallback used; AI structured parsing was unavailable.",
            ]
        )
    fallback_notice = llm.fallback_notice()
    if fallback_notice and fallback_notice not in warnings:
        warnings.append(fallback_notice)
    brief.budget_inr = float(budget)
    brief.exclude_creators = list(excluded)
    brief.include_creators = list(included)
    brief.things_to_avoid = _unique(brief.things_to_avoid)
    brief.topics, _ = map_topics_to_catalog(brief.topics)
    brief.creator_categories = _unique(
        [*brief.creator_categories, *_categories_for_tags(brief.topics)]
    )
    if brief.go_live_date_issue and brief.go_live_date_issue not in warnings:
        warnings.append(brief.go_live_date_issue)

    return ParsedIntent(
        original_sentence=cleaned,
        goal=cleaned,
        budget_inr=float(budget),
        platform="YouTube",
        priorities=_unique(priorities),
        campaign_topics=_campaign_topics_for(brief, priorities, cleaned),
        excluded_creators=list(excluded),
        included_creators=list(included),
        max_budget_share_per_creator=assumption_share or 0.25,
        minimum_creators=assumption_minimum or 3,
        brief=brief,
        brief_source=brief_source,
        parse_method=parse_method,
        warnings=warnings,
    )


def _merge_llm_refinement(
    raw: CampaignBrief,
    existing_brief: CampaignBrief,
    budget_cue: bool,
    deterministic_budget: float | None,
    notes: list[str],
) -> tuple[CampaignBrief, bool]:
    normalized, mapping_notes = _ensure_catalog_values(raw)
    notes.extend(mapping_notes)
    brief = existing_brief.model_copy(deep=True)
    used = False
    if normalized.product.strip() and normalized.product.strip() != brief.product:
        brief.product = normalized.product.strip()
        used = True
    if normalized.audience.strip() and normalized.audience.strip() != brief.audience:
        brief.audience = normalized.audience.strip()
        used = True
    if normalized.goal_metric.strip() and normalized.goal_metric.strip() != brief.goal_metric:
        brief.goal_metric = normalized.goal_metric.strip()
        used = True
    if (
        budget_cue
        and deterministic_budget is None
        and normalized.budget_inr is not None
        and normalized.budget_inr > 0
    ):
        brief.budget_inr = float(normalized.budget_inr)
        used = True
    raw_topics = [topic for topic in raw.topics if str(topic).strip()]
    if normalized.topics and normalized.topics != brief.topics:
        brief.topics = normalized.topics
        used = True
    elif raw_topics and not normalized.topics:
        notes.append("AI topic(s) could not be mapped to catalog tags; kept current topics.")
    raw_categories = [category for category in raw.creator_categories if str(category).strip()]
    if normalized.creator_categories and normalized.creator_categories != brief.creator_categories:
        brief.creator_categories = normalized.creator_categories
        used = True
    elif raw_categories and not normalized.creator_categories:
        notes.append("AI category value(s) could not be mapped; kept current categories.")
    avoid_terms, unmapped_avoid = normalize_avoid_terms(raw.things_to_avoid)
    for item in unmapped_avoid:
        notes.append(f"Ignored unmapped avoid value: {item}" if len(str(item)) <= 40 else "")
    notes[:] = [note for note in notes if note]
    combined_avoid = _unique([*brief.things_to_avoid, *avoid_terms])
    if combined_avoid != brief.things_to_avoid:
        brief.things_to_avoid = combined_avoid
        used = True
    assumptions = _dedupe_limited([*brief.assumptions, *normalized.assumptions])
    if assumptions != brief.assumptions:
        brief.assumptions = assumptions
        used = True
    known_ids = {str(creator["id"]).upper() for creator in list_creators()}
    for creator_id in raw.exclude_creators:
        cid = str(creator_id).strip().upper()
        if cid not in known_ids:
            notes.append("Ignored an unrecognized creator ID from the AI brief.")
            continue
        if cid not in brief.exclude_creators:
            brief.exclude_creators.append(cid)
            used = True
        if cid in brief.include_creators:
            brief.include_creators.remove(cid)
    for creator_id in raw.include_creators:
        cid = str(creator_id).strip().upper()
        if cid not in known_ids:
            notes.append("Ignored an unrecognized creator ID from the AI brief.")
            continue
        if cid not in brief.include_creators:
            brief.include_creators.append(cid)
            used = True
        if cid in brief.exclude_creators:
            brief.exclude_creators.remove(cid)
    return brief, used


def apply_refinement(
    existing: ParsedIntent,
    sentence: str,
    interpretation: MessageInterpretation | None = None,
    interpretation_source: Literal["ai", "fallback"] | None = None,
) -> tuple[ParsedIntent, list[str]]:
    """Apply an interpreted plain-language change to existing constraints."""
    cleaned = " ".join(sentence.strip().split())
    if interpretation is None:
        interpretation, interpretation_source = interpret_message(cleaned, existing.brief)
    if interpretation.action in (
        "exclude_categories",
        "allow_categories",
        "change_budget",
        "change_priorities",
        "ask_question",
        "ask_for_budget",
        "hypothetical_budget",
        "what_if_go_live",
        "no_change",
        "explain_limitation",
        "approval_mention",
        "not_ready_to_approve",
    ):
        interpretation = interpretation.model_copy(
            update={
                "product": "",
                "audience": "",
                "topics": None,
                "topics_add": [],
                "creator_categories": None,
                "creator_categories_add": [],
            }
        )
    if interpretation.action == "allow_categories":
        interpretation = interpretation.model_copy(
            update={
                "budget_inr": None,
                "budget_delta_inr": None,
                "avoid_add": [],
                "priorities_add": [],
                "priorities_remove": [],
                "include_creator_ids": [],
                "exclude_creator_ids": [],
                "max_budget_share_per_creator": None,
                "minimum_creators": None,
                "goal_metric": "",
                "topics": None,
                "creator_categories": None,
                "notes": [],
            }
        )
    source: Literal["ai", "fallback"] = interpretation_source or "fallback"
    updated = existing.model_copy(deep=True)
    updated.original_sentence = cleaned
    changes: list[str] = []
    warnings: list[str] = list(updated.warnings)
    brief_before, _ = _ensure_catalog_values(existing.brief.model_copy(deep=True))
    brief_before_preferred = list(existing.preferred_categories)
    notes: list[str] = list(interpretation.notes)
    stated_go_live, stated_go_live_issue = extract_go_live_date_details(cleaned)
    if stated_go_live is not None:
        updated.brief.go_live_date_issue = None
        if updated.brief.go_live_date != stated_go_live:
            updated.brief.go_live_date = stated_go_live
            changes.append(f"Go-live date set to {stated_go_live.isoformat()}.")
    elif stated_go_live_issue:
        updated.brief.go_live_date_issue = stated_go_live_issue
        changes.append(stated_go_live_issue)

    if interpretation.budget_delta_inr is not None:
        delta = float(interpretation.budget_delta_inr)
        new_budget = float(existing.budget_inr) + delta
        if new_budget <= 0:
            raise ValueError("Budget must be greater than zero.")
        updated.budget_inr = round(new_budget, 2)
        updated.brief.budget_inr = updated.budget_inr
        direction = "increased" if delta >= 0 else "decreased"
        changes.append(
            f"Budget {direction} by {format_inr(abs(delta))} to {format_inr(updated.budget_inr)}."
        )
    elif interpretation.budget_inr is not None:
        if interpretation.budget_inr <= 0:
            raise ValueError("Budget must be greater than zero.")
        updated.budget_inr = float(interpretation.budget_inr)
        updated.brief.budget_inr = float(interpretation.budget_inr)
        changes.append(f"Budget set to {format_inr(updated.budget_inr)}.")

    if interpretation.max_budget_share_per_creator is not None:
        share = float(interpretation.max_budget_share_per_creator)
        if not 0.01 <= share <= 1.0:
            raise ValueError("Maximum budget share per creator must be between 1% and 100%.")
        updated.max_budget_share_per_creator = round(share, 4)
        changes.append(
            f"Max share of budget per creator set to {updated.max_budget_share_per_creator:.0%}."
        )
    if interpretation.minimum_creators is not None:
        minimum = int(interpretation.minimum_creators)
        if not 1 <= minimum <= 100:
            raise ValueError("Minimum number of creators must be between 1 and 100.")
        updated.minimum_creators = minimum
        changes.append(f"Minimum creators set to {minimum}.")

    if interpretation.product.strip():
        updated.brief.product = interpretation.product.strip()
    if interpretation.audience.strip():
        updated.brief.audience = interpretation.audience.strip()
    if interpretation.goal_metric.strip():
        updated.brief.goal_metric = interpretation.goal_metric.strip()

    explicit_topic_labels: list[str] = []
    if interpretation.topics is not None:
        for raw in interpretation.topics:
            explicit_topic_labels.extend(fixed_topic_labels_for_term(raw))
        explicit_topic_labels = _unique(explicit_topic_labels)
        mapped_topics, unmapped_topics = map_topics_to_catalog(interpretation.topics)
        if mapped_topics:
            updated.brief.topics = mapped_topics
        if unmapped_topics and not explicit_topic_labels:
            notes.append("Ignored unmapped topic(s) not present in the creator catalog.")

    if interpretation.creator_categories is not None:
        mapped_categories, unmapped_categories = map_categories_to_catalog(
            interpretation.creator_categories, mapped_tags=updated.brief.topics
        )
        if mapped_categories:
            updated.brief.creator_categories = mapped_categories
        if unmapped_categories:
            notes.append("Ignored unmapped creator category value(s) not present in catalog.")

    add_avoid, unmapped_avoid = normalize_avoid_terms(interpretation.avoid_add)
    for item in unmapped_avoid:
        notes.append(
            f"Ignored unmapped avoid value: {item}"
            if len(str(item)) <= 40
            else "Ignored unmapped avoid value."
        )
    for term in add_avoid:
        if term not in updated.brief.things_to_avoid:
            updated.brief.things_to_avoid.append(term)
            changes.append(f"Avoiding {term}.")

    remove_avoid, _ = normalize_avoid_terms(interpretation.avoid_remove)
    for term in remove_avoid:
        existing_terms = [
            item for item in updated.brief.things_to_avoid if item.lower() == term.lower()
        ]
        if existing_terms:
            updated.brief.things_to_avoid = [
                item for item in updated.brief.things_to_avoid if item.lower() != term.lower()
            ]
            changes.append(f"Allowing {term} creators again (removed avoid constraint).")

    known_ids = {str(creator["id"]).upper() for creator in list_creators()}
    for creator_id in interpretation.exclude_creator_ids:
        cid = str(creator_id).strip().upper()
        if cid not in known_ids:
            notes.append("Ignored an unrecognized creator ID.")
            continue
        if cid not in updated.excluded_creators:
            updated.excluded_creators.append(cid)
            changes.append(f"Excluded {cid}.")
        if cid in updated.included_creators:
            updated.included_creators.remove(cid)
            changes.append(f"Removed {cid} from mandatory inclusions.")
    for creator_id in interpretation.include_creator_ids:
        cid = str(creator_id).strip().upper()
        if cid not in known_ids:
            notes.append("Ignored an unrecognized creator ID.")
            continue
        if cid not in updated.included_creators:
            updated.included_creators.append(cid)
            changes.append(f"Included {cid}.")
        if cid in updated.excluded_creators:
            updated.excluded_creators.remove(cid)
            changes.append(f"Removed {cid} from exclusions.")

    raw_priorities_add = [
        " ".join(str(priority).strip().lower().split())
        for priority in interpretation.priorities_add
        if str(priority).strip()
    ]
    raw_priorities_remove = [
        " ".join(str(priority).strip().lower().split())
        for priority in interpretation.priorities_remove
        if str(priority).strip()
    ]
    if any(_is_trust_priority(priority) for priority in raw_priorities_add + raw_priorities_remove):
        notes.append(_TRUST_NOTE)
    priorities_add = [
        priority for priority in raw_priorities_add if not _is_trust_priority(priority)
    ]
    priorities_remove = [
        priority for priority in raw_priorities_remove if not _is_trust_priority(priority)
    ]
    raw_categories = interpretation.creator_categories_add
    if raw_categories:
        mapped_categories, unmapped_categories = map_categories_to_catalog(raw_categories)
        for item in unmapped_categories:
            notes.append(
                f"Ignored unmapped creator category value: {item}"
                if len(str(item)) <= 40
                else "Ignored unmapped creator category value."
            )
        for category in mapped_categories:
            if category not in updated.preferred_categories:
                updated.preferred_categories.append(category)
            if category not in updated.brief.creator_categories:
                updated.brief.creator_categories.append(category)
            for priority in extract_priorities(category):
                if priority not in priorities_add:
                    priorities_add.append(priority)
    for raw_topic in interpretation.topics_add:
        mapped_tags, _ = map_topics_to_catalog([raw_topic])
        for tag in mapped_tags:
            if tag not in updated.brief.topics:
                updated.brief.topics.append(tag)
                changes.append(f"Topic added: {tag}.")
    for priority in _unique(priorities_add):
        if priority not in updated.priorities:
            updated.priorities.append(priority)
            changes.append(f"Priorities updated: added {priority}.")
    for priority in _unique(priorities_remove):
        if priority in updated.priorities:
            updated.priorities.remove(priority)
            changes.append(f"Priorities updated: removed {priority}.")

    for note in notes:
        if note and note not in updated.brief.assumptions:
            updated.brief.assumptions = _dedupe_limited([*updated.brief.assumptions, note])

    updated.brief.budget_inr = float(updated.budget_inr)
    updated.brief.exclude_creators = list(updated.excluded_creators)
    updated.brief.include_creators = list(updated.included_creators)
    updated.brief.things_to_avoid = _unique(updated.brief.things_to_avoid)
    updated.brief.topics, _ = map_topics_to_catalog(updated.brief.topics)
    mapped_existing_categories, _ = map_categories_to_catalog(updated.brief.creator_categories)
    updated.brief.creator_categories = _unique(
        [*mapped_existing_categories, *_categories_for_tags(updated.brief.topics)]
    )
    updated.preferred_categories = _unique(updated.preferred_categories)
    requested_add_terms = [
        *interpretation.topics_add,
        *interpretation.creator_categories_add,
        *(interpretation.priorities_add if interpretation.action == "add_categories" else []),
    ]
    added_topics: set[str] = set()
    for raw in requested_add_terms:
        added_topics.update(fixed_topic_labels_for_term(raw))
        added_topics.update(topics_from_text(str(raw)))
    added_topics.discard("other")
    product_or_audience_changed = (
        updated.brief.product != brief_before.product
        or updated.brief.audience != brief_before.audience
    )
    topics_explicit_changed = interpretation.topics is not None and (
        updated.brief.topics != brief_before.topics or bool(explicit_topic_labels)
    )
    if product_or_audience_changed or topics_explicit_changed:
        found_topics: set[str] = set()
        if topics_explicit_changed:
            found_topics.update(explicit_topic_labels)
            if not found_topics:
                found_topics.update(topics_from_catalog_tags(updated.brief.topics))
        if product_or_audience_changed:
            found_topics.update(
                infer_campaign_topics(
                    product=updated.brief.product,
                    audience=updated.brief.audience,
                )
            )
            if not found_topics:
                topic_text = _strip_avoid_terms(cleaned, updated.brief.things_to_avoid)
                found_topics.update(topics_from_text(topic_text))
        found_topics.update(added_topics)
        updated.campaign_topics = [
            topic for topic in FIXED_TOPICS if topic in found_topics and topic != "other"
        ]
    elif added_topics:
        combined = set(updated.campaign_topics).union(added_topics)
        updated.campaign_topics = [
            topic for topic in FIXED_TOPICS if topic in combined and topic != "other"
        ]

    if updated.brief.product != brief_before.product:
        changes.append(f"Product updated to {updated.brief.product or 'not stated'}.")
    if updated.brief.audience != brief_before.audience:
        changes.append(f"Audience updated to {updated.brief.audience or 'not stated'}.")
    if updated.brief.goal_metric != brief_before.goal_metric:
        changes.append(f"Goal metric updated to {updated.brief.goal_metric}.")
    if updated.brief.topics != brief_before.topics:
        changes.append(f"Catalog topics updated: {', '.join(updated.brief.topics) or 'none'}.")
    if updated.campaign_topics != existing.campaign_topics:
        changes.append(f"Campaign topics updated: {', '.join(updated.campaign_topics) or 'none'}.")
    if updated.brief.creator_categories != brief_before.creator_categories:
        changes.append(
            f"Creator categories updated: {', '.join(updated.brief.creator_categories) or 'none'}."
        )
    if updated.preferred_categories != brief_before_preferred:
        changes.append(
            "Preferred creator categories updated: "
            + (", ".join(updated.preferred_categories) or "none")
            + "."
        )

    substantive = (
        updated.budget_inr != existing.budget_inr
        or updated.priorities != existing.priorities
        or updated.preferred_categories != existing.preferred_categories
        or updated.excluded_creators != existing.excluded_creators
        or updated.included_creators != existing.included_creators
        or updated.max_budget_share_per_creator != existing.max_budget_share_per_creator
        or updated.minimum_creators != existing.minimum_creators
        or updated.campaign_topics != existing.campaign_topics
        or stated_go_live_issue is not None
        or updated.brief.model_dump(exclude={"assumptions"})
        != brief_before.model_dump(exclude={"assumptions"})
    )
    if not substantive:
        raise ValueError(
            "Could not find a budget, priority, include or exclude instruction in that refinement."
        )
    changes = _unique(changes)
    if not changes:
        changes.append("Campaign brief updated.")
    updated.brief_source = "ai" if source == "ai" else "fallback"
    updated.parse_method = "llm_structured" if source == "ai" else "deterministic_fallback"
    updated.warnings = warnings
    return updated, changes
