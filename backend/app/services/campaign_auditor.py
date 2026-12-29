"""Campaign Auditor agent: content, brand fit and unusual-pattern flags.

Suspicious signals are human-review flags only, never fraud accusations.
"""

from __future__ import annotations

from typing import Any

from app.schemas.campaign import AuditorOut
from app.services.intent_parser import PRIORITY_KEYWORDS, keyword_matches


def classify_content(creator: dict[str, Any]) -> str:
    category = creator.get("category_name", "Unknown")
    tags = creator.get("tags", [])
    if tags:
        return f"{category} ({', '.join(tags[:2])})"
    return category


def assess_brand_relevance(
    creator: dict[str, Any], priorities: list[str]
) -> tuple[float, list[str]]:
    if not priorities:
        return 0.5, ["No campaign priorities supplied; neutral brand-fit assumption."]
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
    return round(min(score, 1.0), 2), reasons


def audit_creator(creator: dict[str, Any], priorities: list[str]) -> AuditorOut:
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
    if metrics["median_growth_ratio_d0_to_d6"] > 40.0 or metrics["max_day_over_day_jump"] > 8.0:
        flags.append(
            "Unusual view-count trajectory "
            f"(day-6/day-0 ratio {metrics['median_growth_ratio_d0_to_d6']:.1f}x, "
            f"max day-over-day jump {metrics['max_day_over_day_jump']:.1f}x). "
            "Flagged for human review; not an accusation."
        )
    if metrics["median_day_completeness_0_to_6"] < 0.7:
        flags.append(
            "Incomplete daily observation window "
            f"({metrics['median_day_completeness_0_to_6']:.0%} of days 0-6 present). "
            "Data-quality flag for review."
        )
    brand_score, brand_reasons = assess_brand_relevance(creator, priorities)
    review_required = bool(flags)
    assessment = (
        "Verify before paying: unusual pattern requires human review; no fraud conclusion is drawn."
        if review_required
        else "No unusual pattern flagged by current checks."
    )
    return AuditorOut(
        content_classification=classify_content(creator),
        brand_relevance=brand_score,
        brand_relevance_reasons=brand_reasons,
        flags=flags,
        review_required=review_required,
        assessment=assessment,
        metrics=metrics,
    )
