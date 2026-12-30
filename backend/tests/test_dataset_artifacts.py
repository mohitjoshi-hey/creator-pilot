import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent


def test_dataset_validation_evidence():
    payload = json.loads((REPO / "docs/research/dataset_validation.json").read_text())
    assert payload["source"]["checksum_verified"] is True
    assert payload["source"]["md5_actual"] == "c87a70e4ff0c437d58513f5e60830225"
    assert payload["source"]["loaded_in_sandbox"] is True
    assert payload["schema"]["has_upload_date_column"] is False
    assert payload["observations"]["approx_day7_proxy"]["verified_day7_outcome"] is False
    assert payload["dataset_gate"]["passed"] is True
    assert payload["dataset_gate"]["test_creators_with_ge3_usable_earlier_videos"] >= 100
    duration = payload["duration_seconds"]
    assert duration["non_null"] > 0
    assert duration["median"] > 0
    assert duration["median"] == duration["median"]  # not NaN
    splits = payload["temporal_splits"]
    assert splits["purge_gaps"]["train_to_calibration_days"] >= 1
    assert splits["purge_gaps"]["calibration_to_test_days"] >= 1
    assert splits["train"]["outcome_window_end"] < splits["calibration"]["start"]
    assert splits["calibration"]["outcome_window_end"] < splits["test"]["start"]


def test_model_eval_evidence_is_honest_and_measured():
    payload = json.loads((REPO / "docs/research/model_eval.json").read_text())
    assert payload["target"]["approximate_day7_proxy"] is True
    assert payload["target"]["verified_day7_outcome"] is False
    assert payload["test_metrics"]["n"] > 0
    assert 0.0 <= payload["test_metrics"]["interval_coverage_80"] <= 1.0
    assert payload["test_metrics"]["mae_log1p"] > 0
    assert payload["leakage_checks"]["temporal_split_assertions_passed"] is True
    assert payload["llm_guessing_baseline"]["status"] in {"NOT RUN", "RUN", "FAILED"}
    if payload["llm_guessing_baseline"]["status"] != "RUN":
        assert "metrics" not in payload["llm_guessing_baseline"]


def test_campaign_baseline_compares_our_picks_with_most_followed():
    payload = json.loads((REPO / "docs/research/model_eval.json").read_text())
    baseline = payload["campaign_level_baseline"]
    assert baseline["budget_inr"] == 1_000_000.0
    assert "SIMULATED" in baseline["pricing"]
    our_picks = baseline["our_model_optimised_picks"]
    most_followed = baseline["most_followed_greedy_baseline"]
    for campaign in (our_picks, most_followed):
        assert campaign["creators_selected"] > 0
        assert campaign["simulated_spend_inr"] <= baseline["budget_inr"]
        assert campaign["realized_total_views_proxy"] > 0
        assert campaign["predicted_total_views"] > 0
    assert our_picks["simulated_spend_inr"] == most_followed["simulated_spend_inr"]


def test_demo_catalog_uses_pseudonymous_ids_and_aggregate_fields_only():
    payload = json.loads((REPO / "backend/app/data/demo_creators.json").read_text())
    assert payload["as_of_date"] == "2024-12-10"
    creators = payload["creators"]
    assert len(creators) >= 20
    allowed_keys = {
        "id",
        "category_id",
        "category_name",
        "tags",
        "primary_topic",
        "topic_confidence",
        "subscribers",
        "median_duration_seconds",
        "median_title_chars",
        "median_title_words",
        "history_count",
        "history_avg_views_proxy",
        "audit_metrics",
    }
    ids = [creator["id"] for creator in creators]
    assert len(ids) == len(set(ids))
    assert len(creators) > 1000
    fixed_topics = {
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
    }
    classification = payload["topic_classification"]
    assert set(classification["fixed_topics"]) == fixed_topics
    llm_labelled = classification["llm_labelled_creators"]
    assert classification["keyword_labelled_creators"] + llm_labelled == len(creators)
    assert llm_labelled >= 0
    assert (
        "sandbox" in classification["llm_note"].lower()
        or "gemini" in classification["llm_note"].lower()
    )
    assert sum(classification["topic_counts"].values()) == len(creators)
    for creator in creators:
        assert set(creator.keys()) == allowed_keys
        assert creator["id"].startswith("CP-")
        assert creator["primary_topic"] in fixed_topics
        assert 0.0 <= creator["topic_confidence"] <= 1.0


def test_no_creator_names_or_channel_titles_in_committed_research():
    for relative in (
        "docs/research/dataset_validation.json",
        "docs/research/model_eval.json",
        "docs/research/llm_baseline.json",
    ):
        path = REPO / relative
        if not path.exists():
            continue
        text = path.read_text().lower()
        for forbidden in ("creator_name", "channel_name", "raw_channel", "raw_video"):
            assert forbidden not in text
