"""Optional Gemini integration. Never logs or exposes API keys."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable
from typing import Any

from app.schemas.campaign import CampaignBrief, MessageInterpretation

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_TIMEOUT_MS = 6000
# The Gemini API rejects manually set request deadlines below 10 seconds. We keep
# the HTTP deadline at least that high for background cleanup, while the helper
# below enforces the much shorter user-facing timeout in a daemon thread.
MIN_HTTP_TIMEOUT_MS = 10_000
QUOTA_FALLBACK_NOTICE = (
    "Gemini free-tier limit reached. Showing the deterministic fallback for this reply."
)
DEFAULT_QUOTA_COOLDOWN_SECONDS = 60.0
_quota_limited_until = 0.0


def llm_available() -> bool:
    """Return whether a Gemini key is present without exposing its value."""
    return bool(os.environ.get("GEMINI_API_KEY"))


def gemini_model() -> str:
    """Return the configured Gemini model code, falling back to the default."""
    configured = os.environ.get("GEMINI_MODEL", "").strip()
    return configured or DEFAULT_GEMINI_MODEL


def gemini_timeout_ms() -> int:
    """Return the per-call Gemini request timeout in milliseconds."""
    configured = os.environ.get("GEMINI_TIMEOUT_MS", "").strip()
    if not configured:
        return DEFAULT_GEMINI_TIMEOUT_MS
    try:
        value = int(float(configured))
    except ValueError:
        return DEFAULT_GEMINI_TIMEOUT_MS
    return max(100, value)


def _run_with_timeout[T](fn: Callable[[], T], timeout_ms: int) -> T:
    """Run a blocking SDK call but stop waiting after timeout_ms.

    The Gemini SDK turns a client timeout under 10s into an API 400 error, so
    the short timeout is enforced here. A daemon worker may finish its request
    later; the caller gets control back within the timeout either way.
    """
    result: dict[str, Any] = {}
    done = threading.Event()

    def runner() -> None:
        try:
            result["value"] = fn()
        except BaseException as exc:  # noqa: BLE001 - re-raised on caller thread
            result["error"] = exc
        finally:
            done.set()

    worker = threading.Thread(target=runner, daemon=True)
    worker.start()
    if not done.wait(timeout_ms / 1000.0):
        raise TimeoutError("Gemini request timed out")
    if "error" in result:
        raise result["error"]
    return result["value"]


def _quota_cooldown_seconds() -> float:
    try:
        configured = float(os.environ.get("GEMINI_QUOTA_COOLDOWN_SECONDS", ""))
    except ValueError:
        return DEFAULT_QUOTA_COOLDOWN_SECONDS
    return configured if configured > 0 else DEFAULT_QUOTA_COOLDOWN_SECONDS


def llm_quota_limited() -> bool:
    """Whether the free-tier quota/rate-limit cooldown is currently active."""
    return time.monotonic() < _quota_limited_until


def fallback_notice() -> str:
    """User-facing notice shown when Gemini hit a free-tier limit."""
    if llm_quota_limited():
        return QUOTA_FALLBACK_NOTICE
    return ""


def reset_quota_state() -> None:
    """Reset the in-process quota cooldown (used by tests)."""
    global _quota_limited_until
    _quota_limited_until = 0.0


def _is_quota_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code in (429, "429"):
        return True
    text = str(exc).lower()
    return any(
        marker in text
        for marker in (
            "429",
            "resource_exhausted",
            "resource exhausted",
            "quota",
            "rate limit",
            "rate_limit",
            "too many requests",
        )
    )


def _log_failure(action: str, exc: Exception) -> None:
    """Log only the exception type so request details or keys never leak."""
    logger.warning("Gemini %s failed (%s)", action, type(exc).__name__)


def _mark_quota_limited(action: str, exc: Exception) -> None:
    global _quota_limited_until
    cooldown = _quota_cooldown_seconds()
    _quota_limited_until = time.monotonic() + cooldown
    _log_failure(action, exc)
    logger.warning(
        "Gemini free-tier limit reached; deterministic fallback active for %.0fs", cooldown
    )


def _handle_failure(action: str, exc: Exception) -> None:
    if _is_quota_error(exc):
        _mark_quota_limited(action, exc)
    else:
        _log_failure(action, exc)


def _client() -> Any | None:
    if not llm_available() or llm_quota_limited():
        return None
    try:
        from google import genai
        from google.genai import types

        return genai.Client(
            api_key=os.environ["GEMINI_API_KEY"],
            http_options=types.HttpOptions(timeout=max(gemini_timeout_ms(), MIN_HTTP_TIMEOUT_MS)),
        )
    except Exception as exc:
        _handle_failure("client initialisation", exc)
        return None


def _catalog_values() -> tuple[list[str], list[str]]:
    from app.services.catalog import list_creators

    creators = list_creators()
    categories = sorted(
        {str(c.get("category_name", "")) for c in creators if c.get("category_name")}
    )
    tags = sorted({str(tag) for c in creators for tag in c.get("tags", [])})
    return categories, tags


def _brief_from_response(response: Any) -> CampaignBrief | None:
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, CampaignBrief):
        return parsed
    if isinstance(parsed, dict):
        return CampaignBrief.model_validate(parsed)
    text = getattr(response, "text", "") or ""
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return None
    return CampaignBrief.model_validate(json.loads(text[start : end + 1]))


def llm_parse_brief(
    sentence: str,
    current_brief: CampaignBrief | None = None,
    catalog_categories: list[str] | None = None,
    catalog_tags: list[str] | None = None,
) -> CampaignBrief | None:
    """Extract or update a structured brief; return None on any failure."""
    client = _client()
    if client is None:
        return None
    try:
        from google.genai import types

        default_categories, default_tags = _catalog_values()
        categories = sorted(catalog_categories or default_categories)
        tags = sorted(catalog_tags or default_tags)
        context = (
            "Update the current brief using the manager's message."
            if current_brief is not None
            else "Create a brief for the manager's initial campaign request."
        )
        current = (
            json.dumps(current_brief.model_dump(mode="json"), ensure_ascii=False)
            if current_brief is not None
            else "null"
        )
        prompt = (
            f"{context} Return one strict JSON object matching the schema.\n"
            "Rules:\n"
            "- Never invent a budget, metric, creator ID or catalog value. Use null for "
            "budget_inr if no budget is stated in an initial request.\n"
            "- For refinements, preserve fields the message does not change and return "
            "the full updated brief.\n"
            "- include_creators and exclude_creators may only contain real catalog CP-### "
            "IDs mentioned by the manager.\n"
            "- Map topics to catalog_tags and creator_categories to catalog_categories.\n"
            "- things_to_avoid contains concrete content/category restrictions.\n"
            "- assumptions contains only honest notes, e.g. missing budget or mapped terms.\n\n"
            f"Allowed catalog_categories: {json.dumps(categories, ensure_ascii=False)}\n"
            f"Allowed catalog_tags: {json.dumps(tags, ensure_ascii=False)}\n"
            f"Current brief: {current}\n"
            f"Manager message: {sentence}"
        )
        response = _run_with_timeout(
            lambda: client.models.generate_content(
                model=gemini_model(),
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=CampaignBrief,
                    temperature=0.1,
                ),
            ),
            gemini_timeout_ms(),
        )
        brief = _brief_from_response(response)
        if brief is None:
            logger.warning("Gemini brief parsing returned no structured object")
        return brief
    except Exception as exc:
        _handle_failure("brief parsing", exc)
        return None


def _interpretation_from_response(response: Any) -> MessageInterpretation | None:
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, MessageInterpretation):
        return parsed
    if isinstance(parsed, dict):
        return MessageInterpretation.model_validate(parsed)
    text = getattr(response, "text", "") or ""
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return None
    return MessageInterpretation.model_validate(json.loads(text[start : end + 1]))


def llm_interpret_message(
    sentence: str,
    current_brief: CampaignBrief | None = None,
    catalog_categories: list[str] | None = None,
    catalog_tags: list[str] | None = None,
) -> MessageInterpretation | None:
    """Understand every chat message with Gemini; None on unavailability or failure."""
    client = _client()
    if client is None:
        return None
    try:
        from google.genai import types

        default_categories, default_tags = _catalog_values()
        categories = sorted(catalog_categories or default_categories)
        tags = sorted(catalog_tags or default_tags)
        current = (
            json.dumps(current_brief.model_dump(mode="json"), ensure_ascii=False)
            if current_brief is not None
            else "null"
        )
        prompt = (
            "Understand what the marketing manager's chat message asks for in a "
            "creator-campaign planner. Return one strict JSON object matching the schema.\n"
            "Rules:\n"
            "- Choose one action from the allowed schema values.\n"
            "- Chat messages can never approve a plan. If the manager mentions approval or "
            "finalisation without another concrete change, use approval_mention; if they say "
            "they are not ready to approve, use not_ready_to_approve.\n"
            "- If the message both mentions approval and asks for a concrete change (for "
            "example cutting the budget), choose the concrete change action.\n"
            "- Questions beginning with why, what, how, should or is are informational and "
            "must not set change fields, even if they mention budgets or categories; use "
            "ask_question or hypothetical_budget instead. Polite requests such as 'Can you "
            "remove gaming creators?' are actionable exclude_categories requests, not "
            "questions.\n"
            "- If the manager negates a removal (e.g. 'Don't remove gaming creators'), never "
            "use exclude_categories or avoid_add for that category; use no_change or "
            "allow_categories instead.\n"
            "- Polite requests such as 'Can you remove gaming creators?' are actionable "
            "exclude_categories requests, not questions.\n"
            "- allow_categories undoes an earlier avoid restriction (e.g. allow gaming again) "
            "and lists the terms in avoid_remove.\n"
            "- ask_for_budget is for requests like 'make it cheaper' that give no amount; "
            "never invent a budget.\n"
            "- hypothetical_budget is for what-if budget questions; put the stated amount in "
            "budget_inr and do not treat it as a saved plan change.\n"
            "- what_if_go_live is for what-if or hypothetical questions about a go-live or "
            "launch date (for example 'What if we go live on 5 January?' or 'Should we go "
            "live next week?'); do not set change fields and do not save a plan change.\n"
            "- add_categories is for requests like 'add more tech creators'; map the request "
            "to catalog_categories in creator_categories_add and catalog tags/priorities in "
            "priorities_add when appropriate.\n"
            "- explain_limitation is for requests the app cannot measure honestly, such as "
            "prioritising trust over reach. Never put trust in priorities_add.\n"
            "- For relative budget changes such as 'reduce the budget by 2 lakh', 'increase "
            "the budget by 1 lakh' or 'add 2 lakh to the budget', use action change_budget, "
            "put the stated amount in budget_delta_inr (negative for reduce/cut/lower, "
            "positive for increase/raise/add) and leave budget_inr null. Never calculate the "
            "new total yourself; Python applies the delta to the current budget.\n"
            "- Use change_budget with budget_inr only when the manager states an explicit new "
            "total budget (e.g. 'cut the budget to 6 lakh').\n"
            "- Map avoid terms to catalog_tags or catalog_categories. For the fixed creator "
            "topics (skincare, beauty, student life, study, tech, fitness, gaming, finance, "
            "food, travel, other), use the fixed topic label itself in avoid_add or "
            "avoid_remove, e.g. 'No travel creators' -> avoid_add ['travel']. Never invent "
            "creator IDs, metrics or numbers. Only include creator IDs mentioned by the manager.\n"
            "- For editable planner assumptions, use action update_brief and set "
            "max_budget_share_per_creator as a fraction (for example 20% -> 0.2) and/or "
            "minimum_creators as an integer when the manager states those changes; otherwise "
            "leave them null.\n"
            "- Use product/audience/goal_metric/topics/creator_categories only when the "
            "message explicitly changes the campaign brief; otherwise leave them empty or null.\n\n"
            f"Allowed catalog_categories: {json.dumps(categories, ensure_ascii=False)}\n"
            f"Allowed catalog_tags: {json.dumps(tags, ensure_ascii=False)}\n"
            f"Current brief: {current}\n"
            f"Manager message: {sentence}"
        )
        response = _run_with_timeout(
            lambda: client.models.generate_content(
                model=gemini_model(),
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=MessageInterpretation,
                    temperature=0.1,
                ),
            ),
            gemini_timeout_ms(),
        )
        interpretation = _interpretation_from_response(response)
        if interpretation is None:
            logger.warning("Gemini message interpretation returned no structured object")
        return interpretation
    except Exception as exc:
        _handle_failure("message interpretation", exc)
        return None


def llm_parse_intent(sentence: str) -> dict[str, Any] | None:
    """Backward-compatible dict wrapper around structured brief parsing."""
    brief = llm_parse_brief(sentence)
    return brief.model_dump(mode="json") if brief is not None else None


def llm_compose_answer(question: str, context: dict[str, Any]) -> str | None:
    """Compose an answer using only supplied computed values; None on failure."""
    client = _client()
    if client is None:
        return None
    try:
        from google.genai import types

        serialized = json.dumps(context, ensure_ascii=False, sort_keys=True, default=str)
        prompt = (
            "You are explaining a creator campaign plan. Answer the manager's question "
            "using ONLY facts and numbers present in the JSON context. Do not invent, "
            "calculate or reformat a number that is not in the context. Do not mention "
            "real creator names, channel names or video titles. Write in plain language "
            "for a marketing manager; never mention internal field names or say 'delta'. "
            "Keep the answer to 2-4 short sentences. If the context lacks the answer, "
            "say so briefly.\n\n"
            f"Question: {question}\n"
            f"Computed context JSON: {serialized}"
        )
        response = _run_with_timeout(
            lambda: client.models.generate_content(
                model=gemini_model(),
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.1, max_output_tokens=400),
            ),
            gemini_timeout_ms(),
        )
        text = (getattr(response, "text", "") or "").strip()
        return text or None
    except Exception as exc:
        _handle_failure("answer generation", exc)
        return None
