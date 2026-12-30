import json
import re

from fastapi.testclient import TestClient

from app.core.config import AS_OF_DATE, TREND_SNAPSHOT_PATH
from app.main import app
from app.services.trend_forecast import TREND_TOPICS

FORBIDDEN_KEYS = {
    "creator_name",
    "channel_name",
    "channel_title",
    "video_title",
    "raw_channel",
    "raw_channel_id",
    "raw_video",
    "raw_video_id",
    "youtube_channel_id",
    "youtube_video_id",
    "channel_url",
    "video_url",
}
RAW_ID_PATTERNS = (
    re.compile(r"\bUC[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"youtube\.com", re.IGNORECASE),
    re.compile(r"youtu\.be", re.IGNORECASE),
)


def _walk(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield ("key", key)
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item)
    elif isinstance(value, str):
        yield ("value", value)


def _assert_no_identity_leak(payload) -> None:
    for kind, token in _walk(payload):
        if kind == "key":
            assert token not in FORBIDDEN_KEYS, f"Forbidden field exposed: {token}"
            assert "channel_name" not in token.lower()
            assert "video_title" not in token.lower()
        else:
            for pattern in RAW_ID_PATTERNS:
                assert not pattern.search(token), f"Raw identifier pattern leaked: {token[:80]}"


def test_public_campaign_flow_is_compact_safe_and_keeps_history_and_chat(caplog):
    client = TestClient(app)
    with caplog.at_level("DEBUG"):
        created = client.post(
            "/api/campaigns",
            json={
                "sentence": (
                    "Plan a YouTube campaign for an AI productivity app with a budget of "
                    "₹10 lakh, prioritising education and technology."
                )
            },
        )
        assert created.status_code == 200
        payload = created.json()
        _assert_no_identity_leak(payload)
        assert len(created.content) < 1_000_000
        campaign_id = payload["campaign_id"]
        revision = payload["current_revision"]
        assert revision["version"] == 1
        assert revision["go_live"]["date"]
        assert revision["go_live"]["source"] in {"manager", "assumed"}
        assert revision["go_live"]["forecast_window_start"]
        assert revision["go_live"]["forecast_window_end"]
        assert "timing_assessments" in revision["go_live"]
        for item in revision["items"]:
            assert item["creator_id"].startswith("CP-")
            assert not re.search(r"\bUC[A-Za-z0-9_-]{20,}\b", json.dumps(item))

        refined = client.post(
            f"/api/campaigns/{campaign_id}/refine",
            json={"sentence": "Reduce budget to ₹6 lakh."},
        )
        assert refined.status_code == 200
        refined_payload = refined.json()
        _assert_no_identity_leak(refined_payload)
        assert refined_payload["current_revision"]["version"] == 2
        assert refined_payload["current_revision"]["budget_inr"] == 600_000
        assert len(refined_payload["revisions"]) == 2

        chat = client.post(
            f"/api/campaigns/{campaign_id}/refine",
            json={"sentence": "Why not CP-1234?"},
        )
        assert chat.status_code == 200
        chat_payload = chat.json()
        _assert_no_identity_leak(chat_payload)
        assert chat_payload["current_revision"]["version"] == 2
        assert chat_payload["assistant_response"]["route"] == "answer_question"
        assert len(chat_payload["revisions"]) == 2

        approved = client.post(f"/api/campaigns/{campaign_id}/approve")
        assert approved.status_code == 200
        approved_payload = approved.json()
        _assert_no_identity_leak(approved_payload)
        assert approved_payload["revisions"][-1]["approved"] is True
        assert len(approved_payload["revisions"]) == 2

        fetched = client.get(f"/api/campaigns/{campaign_id}")
        assert fetched.status_code == 200
        fetched_payload = fetched.json()
        _assert_no_identity_leak(fetched_payload)
        assert fetched_payload["status"] == "approved"
        assert [rev["version"] for rev in fetched_payload["revisions"]] == [1, 2]

    for pattern in RAW_ID_PATTERNS:
        assert not pattern.search(caplog.text)


def test_trend_snapshot_reports_all_topics_as_of_coverage_and_both_baselines():
    snapshot = json.loads(TREND_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    fixed_keys = {topic["key"] for topic in TREND_TOPICS}
    assert {topic["key"] for topic in snapshot["topics"]} == fixed_keys
    assert snapshot["as_of_date"] == AS_OF_DATE == "2024-12-10"
    total_windows = 0
    model_wins = 0
    naive_wins = 0
    for topic in snapshot["topics"]:
        assert max(topic["dates"]) <= AS_OF_DATE
        backtest = topic["backtest"]
        assert backtest is not None
        assert backtest["window_count"] >= 1
        assert backtest["last_cutoff"] <= AS_OF_DATE
        assert backtest["horizon_days"] == 14
        assert "last 14" in backtest["baseline"]
        assert backtest["model_mae_log1p"] >= 0
        assert backtest["naive_mae_log1p"] >= 0
        assert backtest["model_rmse_log1p"] >= 0
        assert backtest["naive_rmse_log1p"] >= 0
        total_windows += backtest["window_count"]
        model_wins += backtest.get("model_wins", 0)
        naive_wins += backtest.get("naive_wins", 0)
    summary = snapshot["backtest_summary"]
    assert summary["topic_count"] == len(TREND_TOPICS)
    assert summary["window_count_total"] == total_windows
    assert summary["model_wins"] + summary["naive_wins"] <= total_windows
    assert summary["mean_model_mae_log1p"] >= 0
    assert summary["mean_naive_mae_log1p"] >= 0
    assert summary["mean_model_rmse_log1p"] >= 0
    assert summary["mean_naive_rmse_log1p"] >= 0
    assert "proxy" in snapshot["proxy_note"].lower()
    assert model_wins <= summary["model_wins"]
    assert naive_wins <= summary["naive_wins"]
