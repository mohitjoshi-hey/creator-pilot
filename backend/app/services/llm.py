"""Optional Gemini integration. Never logs or exposes API keys."""

from __future__ import annotations

import json
import os
from typing import Any


def llm_available() -> bool:
    """Return whether a Gemini key is present without exposing its value."""
    return bool(os.environ.get("GEMINI_API_KEY"))


def _client() -> Any | None:
    if not llm_available():
        return None
    try:
        from google import genai

        return genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    except Exception:
        return None


def llm_parse_intent(sentence: str) -> dict[str, Any] | None:
    """Optional LLM extraction; returns None on any failure so caller falls back."""
    client = _client()
    if client is None:
        return None
    try:
        prompt = (
            "Extract campaign intent from this sentence as strict JSON with keys "
            "budget_inr (number or null), priorities (array of short strings), "
            "goal (short string), excluded_creators, included_creators. "
            "Use only YouTube. Do not invent a budget if none is stated.\n\n"
            f"Sentence: {sentence}"
        )
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
        )
        text = getattr(response, "text", "") or ""
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
            return None
        data = json.loads(text[start : end + 1])
        return data if isinstance(data, dict) else None
    except Exception:
        return None
