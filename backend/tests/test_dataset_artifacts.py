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
    llm = payload["llm_guessing_baseline"]
    assert llm["status"] in {"NOT RUN", "RUN", "FAILED"}
    if llm["status"] == "RUN":
        assert llm["n"] == payload["llm_fixed_sample"]["n"]
        assert llm["mae_log1p"] > 0
        assert llm["rmse_log1p"] > 0
    else:
        assert "mae_log1p" not in llm
        assert "rmse_log1p" not in llm


def test_campaign_baseline_compares_our_picks_with_most_followed():
    payload = json.loads((REPO / "docs/research/model_eval.json").read_text())
    baseline = payload["campaign_level_baseline"]
    assert baseline["budget_inr"] == 1_000_000.0
    assert "SIMULATED" in baseline["pricing"]
    our_picks = baseline["our_model_optimised_picks"]
    most_followed = baseline["most_followed_greedy_baseline"]
    recent_picks = baseline["recent_average_optimised_picks"]
    for campaign in (our_picks, most_followed, recent_picks):
        assert campaign["creators_selected"] > 0
        assert campaign["simulated_spend_inr"] <= baseline["budget_inr"]
        assert campaign["remaining_budget_inr"] == round(
            baseline["budget_inr"] - campaign["simulated_spend_inr"], 2
        )
        assert campaign["realized_total_views_proxy"] > 0
        assert campaign["predicted_total_views"] > 0
    assert baseline["candidate_creators_with_test_target"] == 2622


def test_prompt5_blend_and_disjoint_calibration_groups_are_documented():
    payload = json.loads((REPO / "docs/research/model_eval.json").read_text())
    blend = payload["blend_method"]
    assert "w(n)" in blend["formula"]
    assert blend["weight_for_n0"] == 0.0
    assert blend["weight_for_history"] in blend["weight_grid"]
    assert blend["recent_average_window"] == 5
    selection = blend["selection_split"]
    conformal = blend["conformal_split"]
    assert "== 0" in selection["rule"] and "== 1" in conformal["rule"]
    assert selection["group_a_history_creators"] > 0
    assert conformal["group_b_history_creators"] > 0
    assert selection["group_a_history_rows"] > 0
    assert conformal["group_b_history_rows"] > 0
    assert selection["group_a_creators"] > 0 and conformal["group_b_creators"] > 0
    assert payload["split_definitions"]["train"]["usable_history_rows"] == 0
    assert payload["leakage_checks"]["weight_and_conformal_calibration_creator_groups_disjoint"]
    assert payload["leakage_checks"]["history_requires_outcome_window_completed_before_target"]
    assert "after upload" in payload["temporal_timing_disclosure"].lower()
    assert len(blend["caveats"]) >= 3


def test_prompt5_coverage_and_failure_breakdown_are_complete():
    payload = json.loads((REPO / "docs/research/model_eval.json").read_text())
    all_n = payload["test_metrics"]["n"]
    assert all_n == payload["split_definitions"]["test"]["rows"] == 5954
    groups = payload["test_group_metrics"]
    group_names = (
        "insufficient_history_0",
        "limited_history_1_to_2",
        "sufficient_history_3plus",
    )
    assert sum(groups[name]["n"] for name in group_names) == all_n
    for name in group_names:
        assert 0.0 <= groups[name]["blended_model"]["interval_coverage_80"] <= 1.0
        assert groups[name]["blended_model"]["mean_interval_width_log1p"] > 0
    assert groups["all_rows"]["blended_model"]["mae_log1p"] == payload["test_metrics"]["mae_log1p"]
    failure = payload["failure_analysis"]
    for key in ("by_category", "by_size_band", "by_history_count"):
        breakdown = failure[key]
        assert breakdown
        assert sum(entry["n"] for entry in breakdown.values()) == all_n
        for entry in breakdown.values():
            assert 0.0 <= entry["interval_coverage_80"] <= 1.0
            assert entry["mae_log1p"] > 0


def test_prompt5_robustness_and_llm_sample_contracts():
    payload = json.loads((REPO / "docs/research/model_eval.json").read_text())
    robustness = payload["robustness_random_pools"]
    assert robustness["n_pools"] == 500
    assert robustness["pool_size"] == 200
    assert robustness["original_single_result_kept"] is True
    assert robustness["budget_inr"] == payload["campaign_level_baseline"]["budget_inr"]
    assert robustness["pricing"] == payload["campaign_level_baseline"]["pricing"]
    assert set(robustness["strategies"]) == {"model", "most_followed", "recent_average"}
    win_rate_sum = 0.0
    for strategy in robustness["strategies"].values():
        distribution = strategy["realised_total_views_proxy"]
        assert distribution["n_pools"] == 500
        assert distribution["median"] > 0
        assert 0.0 <= strategy["win_rate"] <= 1.0
        assert 0.0 <= strategy["strict_win_rate"] <= strategy["win_rate"]
        win_rate_sum += strategy["win_rate"]
    assert abs(win_rate_sum - 1.0) < 1e-4
    sample = payload["llm_fixed_sample"]
    assert sample["n"] == 60
    assert sample["seed"] == 20261231
    assert 0 < sample["unique_creators"] <= sample["n"]
    for key in ("blended_model_metrics", "model_only_point", "recent_creator_avg_baseline"):
        assert sample[key]["n"] == sample["n"]


def test_prompt5_topic_manual_check_is_pseudonymous_and_incomplete():
    payload = json.loads((REPO / "docs/research/topic_manual_check_50.json").read_text())
    entries = payload["entries"]
    assert payload["sample_size"] == len(entries) == 50
    assert payload["status"] == "pending_manual_review"
    fixed_topics = set(payload["topics"])
    for entry in entries:
        assert set(entry) == {
            "creator_id",
            "assigned_topic",
            "confidence",
            "manual_topic",
            "manual_correct",
        }
        assert entry["creator_id"].startswith("CP-")
        assert entry["assigned_topic"] in fixed_topics
        assert 0.0 <= entry["confidence"] <= 1.0
        assert entry["manual_topic"] is None
        assert entry["manual_correct"] is None
    text = (REPO / "docs/research/topic_manual_check_50.json").read_text().lower()
    forbidden_fields = (
        "creator_name",
        "channel_name",
        "channel_title",
        "video_title",
        "raw_channel",
    )
    for forbidden in forbidden_fields:
        assert forbidden not in text
    assert "backend/data/processed/" in payload["titles_file_gitignored"]
    gitignore = (REPO / ".gitignore").read_text()
    assert "backend/data/processed/*" in gitignore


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
        "history_recent_avg_views_proxy",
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
