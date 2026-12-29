"""Plain-language campaign intent parsing with deterministic fallback."""

from __future__ import annotations

import re
from functools import cache

from app.core.config import DEMO_BUDGET_INR
from app.schemas.campaign import ParsedIntent
from app.services import llm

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
    "travel": ["travel", "tourism"],
    "food": ["food", "cooking", "recipe"],
    "beauty": ["beauty", "skincare", "makeup"],
    "entertainment": ["entertainment", "comedy", "fun"],
    "auto": ["auto", "car", "vehicle", "ev", "electric vehicle"],
    "news": ["news", "politics", "current affairs"],
    "sports": ["sports", "athlete", "cricket", "football"],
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

CREATOR_ID_RE = re.compile(r"\bCP-\d{3}\b", re.I)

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

_PRIORITY_CUE_RE = re.compile(r"\b(?:prioritis|prioritiz|focus\s+on|prefer|emphas)", re.I)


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


def extract_priorities(sentence: str) -> list[str]:
    found = []
    for priority, synonyms in PRIORITY_KEYWORDS.items():
        if any(keyword_matches(synonym, sentence) for synonym in synonyms):
            found.append(priority)
    return found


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


def parse_initial_sentence(sentence: str) -> ParsedIntent:
    cleaned = " ".join(sentence.strip().split())
    warnings: list[str] = []
    parse_method = "deterministic_fallback"
    budget = extract_budget(cleaned)
    priorities = extract_priorities(cleaned)
    goal = cleaned
    excluded, included, cue_warnings = extract_creator_directives(cleaned)
    warnings.extend(cue_warnings)

    llm_data = llm.llm_parse_intent(cleaned)
    if llm_data:
        if budget is None and isinstance(llm_data.get("budget_inr"), (int, float)):
            if float(llm_data["budget_inr"]) > 0:
                budget = float(llm_data["budget_inr"])
        if not priorities:
            llm_priorities = llm_data.get("priorities")
            if isinstance(llm_priorities, list):
                priorities = [str(p).lower().strip() for p in llm_priorities if str(p).strip()][:6]
        if isinstance(llm_data.get("goal"), str) and llm_data["goal"].strip():
            goal = llm_data["goal"].strip()
        if llm_data and (budget is not None or priorities or goal):
            parse_method = "llm_with_deterministic_fallback"

    if budget is None:
        budget = DEMO_BUDGET_INR
        warnings.append(
            "No budget found in the sentence; fell back to default ₹10,00,000 "
            "(simulated planning default)."
        )
    if budget <= 0:
        warnings.append("Parsed budget was non-positive; fell back to default ₹10,00,000.")
        budget = DEMO_BUDGET_INR
    lowered = cleaned.lower()
    if "instagram" in lowered or "tiktok" in lowered:
        warnings.append("Only YouTube is supported in this prototype; platform set to YouTube.")

    return ParsedIntent(
        original_sentence=cleaned,
        goal=goal,
        budget_inr=float(budget),
        platform="YouTube",
        priorities=priorities,
        excluded_creators=excluded,
        included_creators=included,
        parse_method=parse_method,
        warnings=warnings,
    )


def apply_refinement(existing: ParsedIntent, sentence: str) -> tuple[ParsedIntent, list[str]]:
    """Apply a plain-language refinement sentence to existing constraints."""
    cleaned = " ".join(sentence.strip().split())
    updated = existing.model_copy(deep=True)
    updated.original_sentence = cleaned
    changes: list[str] = []
    warnings: list[str] = list(updated.warnings)

    budget = extract_budget(cleaned)
    budget_cue = bool(_BUDGET_CUE_RE.search(cleaned))
    if budget is not None and budget_cue:
        if budget <= 0:
            raise ValueError("Budget must be greater than zero.")
        updated.budget_inr = float(budget)
        changes.append(f"Budget set to ₹{budget:,.0f}.")

    priority_cue = bool(_PRIORITY_CUE_RE.search(cleaned))
    has_priority_keyword = any(
        keyword_matches(synonym, cleaned)
        for synonyms in PRIORITY_KEYWORDS.values()
        for synonym in synonyms
    )
    if priority_cue or has_priority_keyword:
        found = extract_priorities(cleaned)
        # Avoid accidental priority matches from the word "budget" in "Reduce budget to 6 lakh".
        if priority_cue or found:
            for item in found:
                if item not in updated.priorities:
                    updated.priorities.append(item)
            if found:
                changes.append(f"Priorities updated: {', '.join(found)}.")

    excluded, included, cue_warnings = extract_creator_directives(cleaned)
    warnings.extend(cue_warnings)
    for creator_id in excluded:
        if creator_id not in updated.excluded_creators:
            updated.excluded_creators.append(creator_id)
            changes.append(f"Excluded {creator_id}.")
        if creator_id in updated.included_creators:
            updated.included_creators.remove(creator_id)
            changes.append(f"Removed {creator_id} from mandatory inclusions.")
    for creator_id in included:
        if creator_id not in updated.included_creators:
            updated.included_creators.append(creator_id)
            changes.append(f"Included {creator_id}.")
        if creator_id in updated.excluded_creators:
            updated.excluded_creators.remove(creator_id)
            changes.append(f"Removed {creator_id} from exclusions.")

    if not changes:
        raise ValueError(
            "Could not find a budget, priority, include or exclude instruction in that refinement."
        )
    updated.parse_method = "deterministic_fallback"
    updated.warnings = warnings
    return updated, changes
