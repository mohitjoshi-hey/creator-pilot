"""Campaign Auditor agent: content, brand fit and unusual-pattern flags.

Suspicious signals are human-review flags only, never fraud accusations.
"""

from __future__ import annotations

from functools import cache
from typing import Any

from app.core.formatting import format_views
from app.schemas.campaign import AuditorOut
from app.services.intent_parser import PRIORITY_KEYWORDS, keyword_matches
from app.services.topics import topics_from_catalog_tags, topics_from_text


def classify_content(creator: dict[str, Any]) -> str:
    category = creator.get("category_name", "Unknown")
    tags = creator.get("tags", [])
    topic = str(creator.get("primary_topic", "other"))
    confidence = float(creator.get("topic_confidence", 0.0) or 0.0)
    base = f"{category} ({', '.join(tags[:2])})" if tags else str(category)
    return f"{base} · topic: {topic} (confidence {confidence:.2f})"


@cache
def _creator_metadata_topics(category_name: str, tags: tuple[str, ...]) -> frozenset[str]:
    metadata_parts = [category_name, *tags]
    return frozenset(
        topics_from_catalog_tags(metadata_parts) | topics_from_text(" ".join(metadata_parts))
    )


def metadata_support_topics(
    creator: dict[str, Any], campaign_topics: list[str] | None
) -> list[str]:
    """Return campaign topics supported by the creator's category or tags."""
    topics = [str(item) for item in (campaign_topics or []) if str(item).strip()]
    if not topics:
        return []
    metadata_topics = _creator_metadata_topics(
        str(creator.get("category_name", "Unknown")),
        tuple(str(tag) for tag in creator.get("tags", [])),
    )
    return [item for item in topics if item in metadata_topics]


def assess_brand_relevance(
    creator: dict[str, Any],
    priorities: list[str],
    campaign_topics: list[str] | None = None,
) -> tuple[float, list[str], str]:
    topic = str(creator.get("primary_topic", "other"))
    confidence = float(creator.get("topic_confidence", 0.0) or 0.0)
    topics = [str(item) for item in (campaign_topics or []) if str(item).strip()]
    if topics:
        if topic in topics:
            category = str(creator.get("category_name", "Unknown"))
            matched_metadata = metadata_support_topics(creator, topics)
            if matched_metadata:
                score = round(min(1.0, 0.7 + 0.3 * confidence), 2)
                reason = (
                    f"Brand fit: primary topic '{topic}' matches campaign topic(s) "
                    f"{', '.join(topics)} and category/tags support "
                    f"{', '.join(matched_metadata)} (topic confidence {confidence:.0%})."
                )
            else:
                score = round(min(0.65, 0.45 + 0.2 * confidence), 2)
                reason = (
                    f"Brand fit: primary topic '{topic}' matches campaign topic(s) "
                    f"{', '.join(topics)}, but category '{category}' and tags do not "
                    f"indicate those topics (topic confidence {confidence:.0%})."
                )
            return score, [reason], reason
        score = round(min(0.25, 0.1 + 0.15 * confidence), 2)
        reason = (
            f"Brand fit: primary topic '{topic}' is outside campaign topic(s) "
            f"{', '.join(topics)} (topic confidence {confidence:.0%})."
        )
        return score, [reason], reason

    if not priorities:
        reason = "Brand fit: no campaign priorities or topics supplied; neutral assumption."
        return 0.5, [reason], reason
    tags = [str(t).lower() for t in creator.get("tags", [])]
    haystack = " ".join([str(creator.get("category_name", "")).lower(), *tags])
    matched = []
    missed = []
    for priority in priorities:
        synonyms = PRIORITY_KEYWORDS.get(priority.lower(), [priority.lower()])
        if any(keyword_matches(syn, haystack) for syn in synonyms):
            matched.append(priority)
        else:
            missed.append(priority)
    score = 0.25 + 0.75 * (len(matched) / max(len(priorities), 1))
    reasons = []
    if matched:
        reasons.append(f"Matches priorities: {', '.join(matched)}.")
    if missed:
        reasons.append(f"Weaker/indirect match for: {', '.join(missed)}.")
    if not reasons:
        reasons.append("Brand fit derived from category and tag match.")
    return round(min(score, 1.0), 2), reasons, " ".join(reasons)


def audit_creator(
    creator: dict[str, Any],
    priorities: list[str],
    campaign_topics: list[str] | None = None,
) -> AuditorOut:
    metrics_raw = creator.get("audit_metrics", {})
    metrics = {
        "median_growth_ratio_d0_to_d6": float(metrics_raw.get("median_growth_ratio_d0_to_d6", 1.0)),
        "max_day_over_day_jump": float(metrics_raw.get("max_day_over_day_jump", 1.0)),
        "median_day_completeness_0_to_6": float(
            metrics_raw.get("median_day_completeness_0_to_6", 1.0)
        ),
        "test_window_videos": int(metrics_raw.get("test_window_videos", 0)),
    }
    flags: list[str] = []
    growth_ratio = metrics["median_growth_ratio_d0_to_d6"]
    day_jump = metrics["max_day_over_day_jump"]
    if growth_ratio > 40.0 or day_jump > 8.0:
        if day_jump > 8.0:
            headline = f"Views jumped {format_views(round(day_jump))}x in a day"
        else:
            headline = f"Views grew {format_views(round(growth_ratio))}x over six days"
        flags.append(f"{headline}. Flagged for human review; not an accusation.")
    if metrics["median_day_completeness_0_to_6"] < 0.7:
        flags.append(
            "Daily view data is incomplete "
            f"({metrics['median_day_completeness_0_to_6']:.0%} of days 0-6 present). "
            "Flagged for human review; not an accusation."
        )
    brand_score, brand_reasons, brand_fit_reason = assess_brand_relevance(
        creator, priorities, campaign_topics
    )
    history_count = int(creator.get("history_count", 0))
    observation_completeness = max(0.0, min(1.0, metrics["median_day_completeness_0_to_6"]))
    history_completeness = min(1.0, history_count / 3.0)
    data_completeness = round(0.7 * observation_completeness + 0.3 * history_completeness, 3)
    data_completeness_note = (
        f"{observation_completeness:.0%} of days 0-6 observed across "
        f"{metrics['test_window_videos']} eligible test-window video(s); "
        f"{history_count} earlier completed approximate day-7 outcome(s) available."
    )
    review_required = bool(flags)
    assessment = (
        "Verify before paying: unusual pattern requires human review; no fraud conclusion is drawn."
        if review_required
        else "No unusual pattern flagged by current checks."
    )
    return AuditorOut(
        content_classification=classify_content(creator),
        primary_topic=str(creator.get("primary_topic", "other")),
        topic_confidence=float(creator.get("topic_confidence", 0.0) or 0.0),
        brand_relevance=brand_score,
        brand_relevance_reasons=brand_reasons,
        brand_fit_reason=brand_fit_reason,
        flags=flags,
        review_required=review_required,
        assessment=assessment,
        data_completeness=data_completeness,
        data_completeness_note=data_completeness_note,
        metrics=metrics,
    )
