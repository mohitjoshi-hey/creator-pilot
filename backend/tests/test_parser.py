import pytest

from app.core.config import DEMO_BUDGET_INR
from app.services import intent_parser
from app.services.intent_parser import (
    apply_refinement,
    extract_budget,
    extract_creator_directives,
    extract_priorities,
    parse_initial_sentence,
)


def test_parse_rupee_lakh_budget_and_priorities():
    parsed = parse_initial_sentence(
        "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
        "prioritising education and technology."
    )
    assert parsed.budget_inr == 1_000_000
    assert parsed.platform == "YouTube"
    assert "education" in parsed.priorities
    assert "technology" in parsed.priorities
    assert parsed.parse_method.endswith("fallback")


def test_parse_plain_number_budget_and_missing_budget_fallback():
    parsed = parse_initial_sentence("Create a campaign with budget 600000 for gaming creators.")
    assert parsed.budget_inr == 600_000
    fallback = parse_initial_sentence("Plan a YouTube campaign for a finance app.")
    assert fallback.budget_inr == 1_000_000
    assert any("default" in warning.lower() for warning in fallback.warnings)


def test_refinement_budget_exclude_include_and_validation():
    parsed = parse_initial_sentence("Plan a campaign with ₹10 lakh for education creators.")
    updated, changes = apply_refinement(parsed, "Reduce budget to ₹6 lakh, exclude CP-010.")
    assert updated.budget_inr == 600_000
    assert "CP-010" in updated.excluded_creators
    assert any("Budget" in change for change in changes)
    updated2, changes2 = apply_refinement(updated, "Include CP-012 and prioritise trust.")
    assert "CP-012" in updated2.included_creators
    assert "trust" not in updated2.priorities
    assert any("CP-012" in change for change in changes2)
    assert not any("trust" in change.lower() and "added" in change.lower() for change in changes2)
    with pytest.raises(ValueError):
        apply_refinement(parsed, "hello there")


def test_keyword_matching_respects_word_boundaries_for_skincare_campaign(monkeypatch):
    monkeypatch.setattr(intent_parser.llm, "llm_parse_intent", lambda _: None)
    parsed = parse_initial_sentence("skincare brand campaign, 5 lakh")
    assert parsed.budget_inr == 500_000
    assert parsed.priorities == ["beauty"]


def test_keyword_matching_does_not_match_substrings_inside_other_words():
    priorities = extract_priorities("We will campaign in every region for a skincare launch.")
    assert priorities == ["beauty"]


def test_keyword_matching_supports_multi_word_phrases_and_plurals():
    assert "news" in extract_priorities("A weekly show about current affairs.")
    assert "auto" in extract_priorities("A campaign for electric vehicles.")
    assert "technology" in extract_priorities("Emerging technologies for education.")
    assert "food" in extract_priorities("Quick recipes for busy families.")


def test_include_exclude_commands_use_nearest_preceding_cue():
    excluded, included, warnings = extract_creator_directives("exclude CP-001 and include CP-002")
    assert excluded == ["CP-001"]
    assert included == ["CP-002"]
    assert warnings == []


def test_creator_directive_lists_and_keep_are_attributed_correctly():
    excluded, included, warnings = extract_creator_directives(
        "exclude CP-001, CP-003 and include CP-002 but keep CP-004"
    )
    assert excluded == ["CP-001", "CP-003"]
    assert included == ["CP-002", "CP-004"]
    assert warnings == []


def test_creator_after_include_list_keeps_the_including_cue():
    excluded, included, warnings = extract_creator_directives(
        "exclude CP-001, CP-003 and include CP-002, CP-004"
    )
    assert excluded == ["CP-001", "CP-003"]
    assert included == ["CP-002", "CP-004"]
    assert warnings == []


def test_creator_without_preceding_cue_is_ignored_with_warning():
    excluded, included, warnings = extract_creator_directives(
        "CP-001 is interesting; exclude CP-002."
    )
    assert excluded == ["CP-002"]
    assert included == []
    assert any("CP-001" in warning for warning in warnings)


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("Plan a campaign with 10 lakh", 1_000_000),
        ("Plan a campaign with Rs 6,00,000", 600_000),
        ("Plan a campaign with ₹6L", 600_000),
        ("Plan a campaign with ₹6 L", 600_000),
        ("Plan a campaign with 1.5 crore", 15_000_000),
        ("Launch in 2027 with budget 600000", 600_000),
    ],
)
def test_budget_parsing_formats_and_noise(sentence, expected):
    assert extract_budget(sentence) == expected


@pytest.mark.parametrize(
    "sentence",
    [
        "Plan a campaign launch in 2027 for skincare",
        "Plan a campaign for 18-24 year olds",
        "Reach 50,000 subscribers in 2027",
        "Target 10,000 followers and 18-24 year olds",
        "A 5 lakh subscriber channel launches in 2027",
    ],
)
def test_non_money_numbers_are_not_parsed_as_budget(sentence):
    assert extract_budget(sentence) is None


def test_non_money_numbers_fall_back_to_default_budget(monkeypatch):
    monkeypatch.setattr(intent_parser.llm, "llm_parse_intent", lambda _: None)
    parsed = parse_initial_sentence("Launch a skincare brand campaign in 2027 for 18-24 year olds.")
    assert parsed.budget_inr == DEMO_BUDGET_INR
    assert any("default" in warning.lower() for warning in parsed.warnings)


def test_refinement_handles_include_exclude_lists(monkeypatch):
    monkeypatch.setattr(intent_parser.llm, "llm_parse_intent", lambda _: None)
    parsed = parse_initial_sentence("Plan a campaign with ₹10 lakh for beauty creators.")
    updated, changes = apply_refinement(
        parsed,
        "exclude CP-001, CP-003 and include CP-002 but keep CP-004",
    )
    assert updated.excluded_creators == ["CP-001", "CP-003"]
    assert updated.included_creators == ["CP-002", "CP-004"]
    assert any("Excluded CP-001" in change for change in changes)


def test_postfix_creator_cue_after_id_is_applied():
    excluded, included, warnings = extract_creator_directives("CP-002 should be removed")
    assert excluded == ["CP-002"]
    assert included == []
    assert warnings == []


def test_mixed_prefix_and_postfix_creator_cues():
    excluded, included, warnings = extract_creator_directives(
        "keep CP-001 but CP-002 should be removed"
    )
    assert excluded == ["CP-002"]
    assert included == ["CP-001"]
    assert warnings == []


def test_creator_cue_does_not_carry_across_sentences():
    excluded, included, warnings = extract_creator_directives("drop CP-001. Is CP-002 any good?")
    assert excluded == ["CP-001"]
    assert included == []
    assert any("CP-002" in warning for warning in warnings)


def test_creator_cue_lists_still_work_within_sentence():
    excluded, included, warnings = extract_creator_directives("exclude CP-001, CP-003")
    assert excluded == ["CP-001", "CP-003"]
    assert included == []
    assert warnings == []


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("launching a 4k action camera with 10 lakh", 1_000_000),
        ("promote an 8k video with 10 lakh", 1_000_000),
        ("4k camera campaign with budget 50k", 50_000),
        ("budget 50k", 50_000),
    ],
)
def test_resolution_4k_8k_is_not_treated_as_budget(sentence, expected):
    assert extract_budget(sentence) == expected


def test_parse_initial_sentence_ignores_4k_resolution_for_budget(monkeypatch):
    monkeypatch.setattr(intent_parser.llm, "llm_parse_intent", lambda _: None)
    parsed = parse_initial_sentence("launching a 4k action camera with 10 lakh")
    assert parsed.budget_inr == 1_000_000
