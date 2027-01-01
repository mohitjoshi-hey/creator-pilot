import json
import random
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.campaign import MessageInterpretation
from app.services import intent_parser
from app.services.campaign_service import CampaignService
from app.services.catalog import list_creators
from app.services.intent_parser import parse_initial_sentence
from app.services.predictor import DummyPredictor
from app.services.topics import FIXED_TOPICS

AI_APP_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education and technology."
)
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_demo_catalog as catalog_build  # noqa: E402
import label_unclear_topics as labeller  # noqa: E402


class FakeGeminiModels:
    def __init__(self) -> None:
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        prompt = kwargs["contents"]
        items = json.loads(prompt.split("Items: ", 1)[1])
        rows = [
            {"index": index, "topic": "tech", "confidence": 0.9} for index, _ in enumerate(items)
        ]
        return SimpleNamespace(text=json.dumps({"labels": rows}))


class FakeGeminiClient:
    def __init__(self, *args, **kwargs) -> None:
        self.models = FakeGeminiModels()


def test_split_topic_label_export_resume_audit_and_cleanup(tmp_path):
    keyword_labels = {
        "CP-001": ("tech", 0.9),
        "CP-002": ("other", 0.0),
        "CP-003": ("finance", 0.25),
    }
    assert catalog_build.select_unclear_creator_ids(keyword_labels) == ["CP-002", "CP-003"]
    assert catalog_build.select_unclear_creator_ids(
        keyword_labels, already_labelled={"CP-002"}
    ) == ["CP-003"]

    titles_path = tmp_path / "unclear_titles.json"
    labels_path = tmp_path / "unclear_topic_labels.json"
    rows = [
        {
            "creator_id": f"CP-{index:03d}",
            "keyword_topic": "other",
            "keyword_confidence": 0.0,
            "titles": [f"unclear title {index}"],
        }
        for index in range(1, 33)
    ]
    catalog_build.write_unclear_titles(titles_path, rows)
    labels_path.write_text(
        json.dumps({"labels": {"CP-001": {"topic": "tech", "confidence": 0.8}}}),
        encoding="utf-8",
    )

    client = FakeGeminiClient()
    first = labeller.run_labelling(
        client,
        titles_path=titles_path,
        labels_path=labels_path,
        batch_size=20,
        max_batches=1,
        audit_size=30,
        min_interval_seconds=0,
        rng=random.Random(1),
    )
    assert first["status"] == "partial"
    assert first["remaining"] == 11
    assert first["labels_added"] == 20
    assert titles_path.exists()
    saved = json.loads(labels_path.read_text(encoding="utf-8"))
    assert set(saved) == {"labels"}
    assert all(set(entry) == {"topic", "confidence"} for entry in saved["labels"].values())
    assert "unclear title" not in labels_path.read_text(encoding="utf-8")

    second = labeller.run_labelling(
        client,
        titles_path=titles_path,
        labels_path=labels_path,
        batch_size=20,
        max_batches=10,
        audit_size=30,
        audit_batch_size=10,
        min_interval_seconds=0,
        rng=random.Random(1),
    )
    assert second["status"] == "complete"
    assert second["remaining"] == 0
    assert second["labelled_total"] == 32
    assert second["audit"]["checked"] == 30
    assert second["audit"]["agreed"] == 30
    assert second["titles_deleted"] is True
    assert not titles_path.exists()
    final_saved = json.loads(labels_path.read_text(encoding="utf-8"))
    assert all(set(entry) == {"topic", "confidence"} for entry in final_saved["labels"].values())
    assert "unclear title" not in labels_path.read_text(encoding="utf-8")

    loaded = catalog_build.load_saved_labels(labels_path)
    assert loaded["CP-001"] == ("tech", 0.8)
    assert loaded["CP-032"] == ("tech", 0.9)


def test_api_campaign_payload_is_compact_and_search_and_why_not_work():
    client = TestClient(app)
    created = client.post("/api/campaigns", json={"sentence": AI_APP_SENTENCE})
    assert created.status_code == 200
    assert len(created.content) < 1_000_000
    data = created.json()
    revision = data["current_revision"]
    selected_ids = set(revision["selected_creator_ids"])
    flagged_ids = {
        item["creator_id"]
        for item in revision["items"]
        if item["auditor"]["review_required"] or item["conflict"]["active"]
    }
    item_ids = {item["creator_id"] for item in revision["items"]}
    assert selected_ids <= item_ids
    assert len(item_ids) <= len(selected_ids | flagged_ids) + 20
    assert len(revision["items"]) < revision["pool_size"]
    assert len(revision["explanations"]["why_not"]) <= 20

    campaign_id = data["campaign_id"]
    search = client.get(f"/api/campaigns/{campaign_id}/creators", params={"q": "CP-1234"})
    assert search.status_code == 200
    payload = search.json()
    assert payload["total_matches"] >= 1
    assert any(item["creator_id"] == "CP-1234" for item in payload["items"])
    assert all(not item["selected"] for item in payload["items"])
    assert payload["returned"] <= 30

    topic_search = client.get(f"/api/campaigns/{campaign_id}/creators", params={"q": "gaming"})
    assert topic_search.status_code == 200
    assert topic_search.json()["total_matches"] > 0
    assert all(
        "gaming" in " ".join([item["primary_topic"], item["category_name"], *item["tags"]]).lower()
        for item in topic_search.json()["items"]
    )

    why_not = client.post(
        f"/api/campaigns/{campaign_id}/refine",
        json={"sentence": "Why not CP-1234?"},
    )
    assert why_not.status_code == 200
    message = why_not.json()["assistant_response"]["message"]
    assert "CP-1234" in message
    assert "not present in the current creator catalog" not in message


def test_removed_creator_explanations_use_counts_and_at_most_five_examples():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(AI_APP_SENTENCE)
    full_items = service.get_campaign(campaign.campaign_id).current_revision.items
    gaming_ids = [item.creator_id for item in full_items if item.primary_topic == "gaming"]
    assert len(gaming_ids) > 5

    excluded = service.refine_campaign(campaign.campaign_id, "No gaming creators.")
    message = excluded.assistant_response.message
    avoided_ids = [
        item.creator_id
        for item in excluded.current_revision.items
        if item.selection_status == "excluded"
        and item.status_reason.startswith("Excluded by manager's avoid constraint")
    ]
    assert len(avoided_ids) > 5
    assert set(gaming_ids) <= set(avoided_ids)
    assert f"Excluded by the avoid constraint: {len(avoided_ids)} creator(s)" in message
    assert len(re.findall(r"CP-\d+", message)) <= 5
    assert "Excluded by the avoid constraint" in message

    large = service.create_campaign(
        "Plan a YouTube campaign for an AI productivity app with a budget of ₹50 lakh, "
        "prioritising education and technology."
    )
    previous_selected = set(large.current_revision.selected_creator_ids)
    assert len(previous_selected) > 7
    reduced = service.refine_campaign(large.campaign_id, "Reduce budget to ₹6 lakh.")
    given_up = reduced.current_revision.explanations.what_was_given_up
    all_dropped = previous_selected - set(reduced.current_revision.selected_creator_ids)
    assert given_up.dropped_count == len(all_dropped) > 5
    assert len(given_up.dropped_creators) == 5
    assert f"Sacrificed {len(all_dropped)} creator(s)" in given_up.summary
    assert len(re.findall(r"CP-\d+", given_up.summary)) == 5
    assert not all(creator_id in given_up.summary for creator_id in all_dropped)
    assert reduced.assistant_response.message.count("CP-") <= 5


def test_whole_sentence_topic_inference_and_no_match_message():
    savings = parse_initial_sentence(
        "Plan a YouTube campaign for a savings account with a budget of ₹10 lakh."
    )
    assert "finance" in savings.campaign_topics
    running = parse_initial_sentence(
        "Plan a YouTube campaign for running shoes with a budget of ₹10 lakh."
    )
    assert "fitness" in running.campaign_topics

    service = CampaignService(predictor=DummyPredictor())
    no_topic = service.create_campaign("Plan a YouTube campaign with a budget of ₹10 lakh.")
    assert no_topic.parsed.campaign_topics == []
    revision = no_topic.current_revision
    assert revision.relevance_filter_applied is False
    assert "no relevance filter" in revision.relevance_filter_note.lower()
    assert "no relevance filter" in revision.coverage_note.lower()
    assert revision.filtered_out_by_relevance == 0
    assert revision.relevant_candidates == revision.pool_size == len(list_creators())


MOCKED_GEMINI_REFINEMENTS = {
    "No travel creators": MessageInterpretation(
        action="exclude_categories",
        avoid_add=["travel"],
        topics=["travel"],
        product="travel",
    ),
    "No gaming creators": MessageInterpretation(
        action="exclude_categories",
        avoid_add=["gaming"],
        topics=["gaming"],
        product="gaming",
    ),
    "Allow gaming creators again": MessageInterpretation(
        action="allow_categories",
        avoid_remove=["gaming"],
        budget_inr=1,
        topics=["gaming"],
        product="gaming",
        priorities_add=["travel"],
        creator_categories_add=["Travel & Events"],
    ),
    "Cut the budget to 6 lakh": MessageInterpretation(
        action="change_budget",
        budget_inr=600_000,
        topics=["travel"],
        product="travel",
    ),
    "Cut the budget to 8 lakh": MessageInterpretation(
        action="change_budget",
        budget_inr=800_000,
        topics=["travel"],
        product="travel",
    ),
}


def _selected_topics(campaign) -> set[str]:
    return {item.primary_topic for item in campaign.current_revision.items if item.selected}


def _configure_mock_gemini(monkeypatch, mocked: bool) -> None:
    monkeypatch.setattr(intent_parser.llm, "llm_parse_brief", lambda *a, **k: None)
    monkeypatch.setattr(intent_parser.llm, "llm_compose_answer", lambda *a, **k: None)
    if mocked:
        monkeypatch.setattr(
            intent_parser.llm,
            "llm_interpret_message",
            lambda sentence, current_brief=None, **kwargs: MOCKED_GEMINI_REFINEMENTS.get(sentence),
        )
    else:
        monkeypatch.setattr(intent_parser.llm, "llm_interpret_message", lambda *a, **k: None)


@pytest.mark.parametrize("mocked_gemini", [False, True])
def test_refinement_sequences_keep_campaign_topics_and_exclusions(monkeypatch, mocked_gemini):
    _configure_mock_gemini(monkeypatch, mocked_gemini)
    service = CampaignService(predictor=DummyPredictor())

    savings = service.create_campaign(
        "Plan a YouTube campaign for a savings account with a budget of ₹10 lakh."
    )
    assert savings.current_revision.constraints.campaign_topics == ["finance"]
    assert _selected_topics(savings) == {"finance"}
    savings = service.refine_campaign(savings.campaign_id, "No travel creators")
    assert savings.current_revision.constraints.campaign_topics == ["finance"]
    assert savings.current_revision.constraints.things_to_avoid == ["travel"]
    assert "travel" not in _selected_topics(savings)
    assert _selected_topics(savings) == {"finance"}
    travel_items = [
        item for item in savings.current_revision.items if item.primary_topic == "travel"
    ]
    assert travel_items
    assert all(
        item.selection_status == "excluded"
        and item.status_reason.startswith("Excluded by manager's avoid constraint")
        for item in travel_items
    )
    savings = service.refine_campaign(savings.campaign_id, "Cut the budget to 6 lakh")
    assert savings.current_revision.constraints.campaign_topics == ["finance"]
    assert savings.current_revision.constraints.things_to_avoid == ["travel"]
    assert savings.current_revision.budget_inr == 600_000
    assert _selected_topics(savings) == {"finance"}

    running = service.create_campaign(
        "Plan a YouTube campaign for running shoes with a budget of ₹10 lakh."
    )
    assert running.current_revision.constraints.campaign_topics == ["fitness"]
    assert _selected_topics(running) == {"fitness"}
    running = service.refine_campaign(running.campaign_id, "Cut the budget to 8 lakh")
    assert running.current_revision.constraints.campaign_topics == ["fitness"]
    assert _selected_topics(running) == {"fitness"}
    running = service.refine_campaign(running.campaign_id, "Cut the budget to 6 lakh")
    assert running.current_revision.constraints.campaign_topics == ["fitness"]
    assert running.current_revision.budget_inr == 600_000
    assert _selected_topics(running) == {"fitness"}

    sunscreen = service.create_campaign(
        "We are launching a sunscreen for college students and we have ₹10 lakh."
    )
    sunscreen_topics = ["skincare", "beauty", "student life"]
    assert sunscreen.current_revision.constraints.campaign_topics == sunscreen_topics
    assert _selected_topics(sunscreen) <= set(sunscreen_topics)
    sunscreen = service.refine_campaign(sunscreen.campaign_id, "No gaming creators")
    assert sunscreen.current_revision.constraints.campaign_topics == sunscreen_topics
    assert sunscreen.current_revision.constraints.things_to_avoid == ["gaming"]
    assert "gaming" not in _selected_topics(sunscreen)
    gaming_items = [
        item for item in sunscreen.current_revision.items if item.primary_topic == "gaming"
    ]
    assert gaming_items
    assert all(
        item.selection_status == "excluded"
        and item.status_reason.startswith("Excluded by manager's avoid constraint")
        for item in gaming_items
    )
    sunscreen = service.refine_campaign(sunscreen.campaign_id, "Allow gaming creators again")
    assert sunscreen.parsed.brief.budget_inr == 1_000_000
    assert sunscreen.current_revision.budget_inr == 1_000_000
    assert sunscreen.current_revision.constraints.campaign_topics == sunscreen_topics
    assert sunscreen.current_revision.constraints.things_to_avoid == []
    assert "gaming" not in _selected_topics(sunscreen)
    assert _selected_topics(sunscreen) <= set(sunscreen_topics)
    assert sunscreen.current_revision.excluded_by_avoid == 0
    assert sunscreen.assistant_response.changed == [
        "Allowing gaming creators again (removed avoid constraint)."
    ]


def test_no_x_creators_excludes_x_and_keeps_topics_for_every_fixed_topic(monkeypatch):
    _configure_mock_gemini(monkeypatch, False)
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(
        "Plan a YouTube campaign for a savings account with a budget of ₹10 lakh."
    )
    campaign_id = campaign.campaign_id
    initial_topics = ["finance"]
    assert campaign.current_revision.constraints.campaign_topics == initial_topics

    for topic in FIXED_TOPICS:
        excluded = service.refine_campaign(campaign_id, f"No {topic} creators")
        revision = excluded.current_revision
        topic_items = [item for item in revision.items if item.primary_topic == topic]
        assert topic_items
        assert all(
            item.selection_status == "excluded"
            and not item.selected
            and item.status_reason.startswith("Excluded by manager's avoid constraint")
            for item in topic_items
        )
        assert topic in revision.constraints.things_to_avoid
        assert revision.constraints.campaign_topics == initial_topics
        assert topic not in _selected_topics(excluded)

        allowed = service.refine_campaign(campaign_id, f"Allow {topic} creators again")
        allowed_revision = allowed.current_revision
        assert allowed_revision.constraints.things_to_avoid == []
        assert allowed_revision.constraints.campaign_topics == initial_topics
        assert allowed_revision.excluded_by_avoid == 0
        assert topic not in allowed_revision.constraints.things_to_avoid
        if topic == "finance":
            assert _selected_topics(allowed) == {"finance"}
        else:
            assert _selected_topics(allowed) == {"finance"}


def test_campaign_topics_change_only_for_explicit_brief_or_add_category(monkeypatch):
    _configure_mock_gemini(monkeypatch, False)
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(
        "Plan a YouTube campaign for a savings account with a budget of ₹10 lakh."
    )

    def fake_interpret(sentence, current_brief=None, **kwargs):
        return {
            "Change the product to running shoes": MessageInterpretation(
                action="update_brief", product="running shoes"
            ),
            "Make it for college students": MessageInterpretation(
                action="update_brief", audience="college students"
            ),
            "Change topics to travel": MessageInterpretation(
                action="update_brief", topics=["travel"]
            ),
        }.get(sentence)

    monkeypatch.setattr(intent_parser.llm, "llm_interpret_message", fake_interpret)

    product_changed = service.refine_campaign(
        campaign.campaign_id, "Change the product to running shoes"
    )
    assert product_changed.current_revision.constraints.campaign_topics == ["fitness"]
    assert _selected_topics(product_changed) == {"fitness"}

    audience_changed = service.refine_campaign(campaign.campaign_id, "Make it for college students")
    assert audience_changed.current_revision.constraints.campaign_topics == [
        "student life",
        "fitness",
    ]

    topics_changed = service.refine_campaign(campaign.campaign_id, "Change topics to travel")
    assert topics_changed.current_revision.constraints.campaign_topics == ["travel"]
    assert _selected_topics(topics_changed) == {"travel"}
    assert topics_changed.current_revision.constraints.things_to_avoid == []

    monkeypatch.setattr(intent_parser.llm, "llm_interpret_message", lambda *a, **k: None)
    base = service.create_campaign(
        "Plan a YouTube campaign for a savings account with a budget of ₹10 lakh."
    )
    added = service.refine_campaign(base.campaign_id, "Add more tech creators")
    assert added.current_revision.version == 2
    assert "tech" in added.current_revision.constraints.campaign_topics
    assert "finance" in added.current_revision.constraints.campaign_topics
    assert _selected_topics(added) == {"finance", "tech"}
